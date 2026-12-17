#!/usr/bin/env python3
"""Move finished Ring Off clips from local staging (/videos) to the FRITZ!Box
disk over FTP, prune NAS clips past the retention window, and clean the local
playback cache. The TECHO5 kernel has no CIFS client, so FTP is the bridge.

Environment (set by the supervisor):
  NAS_FTP_HOST, NAS_FTP_PORT, NAS_FTP_USER, NAS_FTP_PASS, NAS_FTP_ROOT
  VIDEO_PATH (default /videos), SETTINGS_FILE (default /app/data/settings.json)
"""
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from ftplib import FTP, error_perm
from pathlib import Path

NAS_HOST = os.getenv("NAS_FTP_HOST", "").strip()
NAS_PORT = int(os.getenv("NAS_FTP_PORT", "21"))
NAS_USER = os.getenv("NAS_FTP_USER", "").strip()
NAS_PASS = os.getenv("NAS_FTP_PASS", "")
NAS_ROOT = (os.getenv("NAS_FTP_ROOT", "/RingOff").strip() or "/RingOff").rstrip("/")
VIDEO_PATH = Path(os.getenv("VIDEO_PATH", "/videos"))
SETTINGS_FILE = Path(os.getenv("SETTINGS_FILE", "/app/data/settings.json"))
CACHE_DIR = VIDEO_PATH / ".cache"

STABLE_SECONDS = 10
SCAN_INTERVAL = 5
RETENTION_INTERVAL = 3600
CACHE_MAX_BYTES = 300 * 1024 * 1024
CACHE_KEEP_BYTES = 250 * 1024 * 1024
CACHE_MAX_AGE = 2 * 3600

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text())
    except Exception:
        return {}


def connect():
    ftp = FTP()
    ftp.connect(NAS_HOST, NAS_PORT, timeout=20)
    ftp.login(NAS_USER, NAS_PASS)
    ftp.set_pasv(True)
    return ftp


def close(ftp):
    try:
        ftp.quit()
    except Exception:
        try:
            ftp.close()
        except Exception:
            pass


def parse_list(lines):
    """Yield (name, is_dir, size, mtime_epoch) from FRITZ!Box LIST output."""
    now = datetime.now(timezone.utc)
    for line in lines:
        parts = line.split(None, 8)
        if len(parts) < 9:
            continue
        perms, _, _, _, size_s, mon, day, year_or_time, name = parts
        if name in (".", ".."):
            continue
        try:
            size = int(size_s)
        except ValueError:
            size = 0
        mtime = None
        try:
            month = MONTHS.get(mon[:3].lower())
            if month:
                if ":" in year_or_time:
                    hh, mm = year_or_time.split(":", 1)
                    dt = datetime(now.year, month, int(day), int(hh), int(mm),
                                  tzinfo=timezone.utc)
                    if dt > now + timedelta(days=1):
                        dt = dt.replace(year=now.year - 1)
                else:
                    dt = datetime(int(year_or_time), month, int(day),
                                  tzinfo=timezone.utc)
                mtime = dt.timestamp()
        except Exception:
            pass
        yield name.rstrip("/"), perms.startswith("d"), size, mtime


def ensure_dir(ftp, path):
    """mkdir -p over FTP (FRITZ!Box returns 550 if it already exists)."""
    parts = [p for p in path.split("/") if p]
    cur = ""
    for part in parts:
        cur += "/" + part
        try:
            ftp.mkd(cur)
        except error_perm as e:
            if not str(e).startswith("550"):
                raise


def list_remote(ftp, path):
    lines = []
    ftp.retrlines(f"LIST {path}", lines.append)
    return list(parse_list(lines))


def remote_size(ftp, remote_dir, filename):
    """Size from LIST (FRITZ!Box SIZE replies are unreliable)."""
    for name, is_dir, size, _mtime in list_remote(ftp, remote_dir):
        if not is_dir and name == filename:
            return size
    return None


def quota_available(ftp):
    """Free bytes on the FRITZ!Box NAS, via its SITE QUOTA extension."""
    try:
        resp = ftp.sendcmd("SITE QUOTA")
        m = re.search(r"Available:\s*(\d+)", resp)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return None


def list_all_clips(ftp):
    """Return (mtime, device_id, filename, size) for every NAS clip."""
    clips = []
    try:
        devices = [n for n, is_dir, _, _ in list_remote(ftp, NAS_ROOT) if is_dir]
    except Exception:
        return clips
    for device_id in devices:
        path = f"{NAS_ROOT}/{device_id}"
        try:
            entries = list_remote(ftp, path)
        except Exception:
            continue
        for name, is_dir, size, mtime in entries:
            if is_dir or not name.lower().endswith(".mp4"):
                continue
            clips.append((mtime or 0.0, device_id, name, size))
    return clips


def ensure_nas_space(ftp, needed, reserve=64 * 1024 * 1024):
    """Prune the oldest NAS clips if the disk is nearly full.

    The FRITZ!Box disk is only ~1.5 GB, so the 30-day retention window is
    normally capped by free space long before 30 days. Never delete a clip
    just for being old here (prune_nas handles the retention window); only
    make room for a new upload.
    """
    avail = quota_available(ftp)
    if avail is None:
        return True
    if avail >= needed + reserve:
        return True
    clips = list_all_clips(ftp)
    clips.sort(key=lambda c: (c[0], c[2]))
    deleted = 0
    for _mtime, device_id, name, size in clips:
        if avail >= needed + reserve:
            break
        try:
            ftp.delete(f"{NAS_ROOT}/{device_id}/{name}")
            avail += size
            deleted += 1
        except Exception as e:
            log(f"space prune: delete {device_id}/{name} failed: {e}")
    if deleted:
        log(f"space prune: deleted {deleted} oldest NAS clip(s), "
            f"{avail // 1024 // 1024} MB now available")
    return avail >= needed + reserve


def upload_clip(ftp, local_path, device_id):
    filename = local_path.name
    remote_dir = f"{NAS_ROOT}/{device_id}"
    ensure_dir(ftp, remote_dir)
    remote = f"{remote_dir}/{filename}"
    size = local_path.stat().st_size

    # Already there completely? Then only drop the local copy.
    if remote_size(ftp, remote_dir, filename) == size:
        return True

    tmp_name = filename + ".part"
    tmp = f"{remote_dir}/{tmp_name}"
    try:
        ftp.delete(tmp)
    except Exception:
        pass
    with local_path.open("rb") as fh:
        ftp.storbinary(f"STOR {tmp}", fh, blocksize=65536)
    # The FRITZ!Box directory listing can lag briefly behind the 226 reply;
    # poll for the finished part file instead of failing on the first LIST.
    tmp_size = None
    for _ in range(12):
        tmp_size = remote_size(ftp, remote_dir, tmp_name)
        if tmp_size == size:
            break
        time.sleep(0.5)
    if tmp_size != size:
        try:
            ftp.delete(tmp)
        except Exception:
            pass
        raise RuntimeError(f"size mismatch after upload: {tmp_size} != {size}")
    try:
        ftp.delete(remote)
    except Exception:
        pass
    ftp.rename(tmp, remote)
    final_size = remote_size(ftp, remote_dir, filename)
    if final_size != size:
        raise RuntimeError(f"size mismatch after rename: {final_size} != {size}")
    return True


def prune_nas(ftp, retention_days):
    cutoff = time.time() - retention_days * 86400
    deleted = 0
    try:
        devices = [n for n, is_dir, _, _ in list_remote(ftp, NAS_ROOT) if is_dir]
    except Exception as e:
        log(f"retention: cannot list {NAS_ROOT}: {e}")
        return 0
    for device_id in devices:
        path = f"{NAS_ROOT}/{device_id}"
        try:
            entries = list_remote(ftp, path)
        except Exception:
            continue
        for name, is_dir, _size, mtime in entries:
            if is_dir or not name.lower().endswith(".mp4"):
                continue
            if mtime is not None and mtime < cutoff:
                try:
                    ftp.delete(f"{path}/{name}")
                    deleted += 1
                except Exception as e:
                    log(f"retention: delete {device_id}/{name} failed: {e}")
    if deleted:
        log(f"retention: deleted {deleted} NAS clip(s) older than {retention_days} days")
    return deleted


_last_sizes = {}


def upload_local(ftp):
    global _last_sizes
    uploaded = 0
    if not VIDEO_PATH.exists():
        return 0
    now = time.time()
    new_sizes = {}
    for device_dir in sorted(VIDEO_PATH.iterdir()):
        if not device_dir.is_dir() or device_dir.name.startswith("."):
            continue
        for clip in sorted(device_dir.glob("*.mp4")):
            try:
                st = clip.stat()
            except OSError:
                continue
            key = str(clip)
            new_sizes[key] = st.st_size
            if now - st.st_mtime < STABLE_SECONDS or st.st_size < 32 * 1024:
                continue
            # Only upload once the size stopped changing between two scans.
            if _last_sizes.get(key) != st.st_size:
                continue
            if not ensure_nas_space(ftp, st.st_size):
                log(f"upload {device_dir.name}/{clip.name} skipped: NAS is full")
                continue
            try:
                upload_clip(ftp, clip, device_dir.name)
                clip.unlink(missing_ok=True)
                new_sizes.pop(key, None)
                uploaded += 1
                log(f"uploaded {device_dir.name}/{clip.name} ({st.st_size // 1024} KB) -> {NAS_ROOT}")
            except Exception as e:
                log(f"upload {device_dir.name}/{clip.name} failed: {e}")
                _last_sizes = new_sizes
                raise
    _last_sizes = new_sizes
    return uploaded


def cleanup_cache():
    if not CACHE_DIR.exists():
        return
    files = []
    now = time.time()
    for p in CACHE_DIR.glob("*/*"):
        if not p.is_file():
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if now - st.st_mtime > CACHE_MAX_AGE:
            p.unlink(missing_ok=True)
            continue
        files.append((st.st_mtime, st.st_size, p))
    total = sum(sz for _, sz, _ in files)
    if total > CACHE_MAX_BYTES:
        for _mtime, sz, p in sorted(files):
            if total <= CACHE_KEEP_BYTES:
                break
            p.unlink(missing_ok=True)
            total -= sz


def main():
    if not NAS_HOST or not NAS_USER:
        log("NAS_FTP_HOST/NAS_FTP_USER not set — NAS sync disabled")
        return
    log(f"NAS sync starting: {NAS_USER}@{NAS_HOST}:{NAS_PORT}{NAS_ROOT} "
        f"<- {VIDEO_PATH}")
    last_retention = 0
    while True:
        ftp = None
        try:
            # Always run cache cleanup, even when the router is unreachable.
            cleanup_cache()
            ftp = connect()
            upload_local(ftp)
            if time.time() - last_retention >= RETENTION_INTERVAL:
                retention_days = int(load_settings().get("retention_days", 30) or 0)
                if retention_days > 0:
                    prune_nas(ftp, retention_days)
                last_retention = time.time()
        except Exception as e:
            log(f"NAS cycle error: {e}")
        finally:
            if ftp is not None:
                close(ftp)
        time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    main()
