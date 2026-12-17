# Ring-Off-Migration auf Echo Show 8 — Doku (ongoing)

Letzte Aktualisierung: **17.12.2026**
Arbeitsdatei für laufende Befunde, Entscheidungen und Ergebnisse der Migration
(PC → jailbreakter Echo Show 8, Router-Festplatte als NAS).
Ergänzt `NOTIZEN.md` (Setup-Notizen + Migrationsszenario) und `aufgaben.md` (Checklisten).

---

## 1. Ziel & Betriebsmodell

- **Ausgangslage:** Ring-Kamera „Vorderseite" (Stick Up Cam 3rd Gen, Device-ID `649a63298e6e`)
  läuft lokal ohne Ring-Cloud auf dem PC: ring-mqtt (MQTT) + go2rtc + Recorder + Webapp + HA,
  6 Container, `unless-stopped`, 11 vorderseite-Entities + `camera.localhost` verifiziert.
- **Ziel:** Stack (ring-off + HA) auf den **Echo Show 8 (2. Gen, „athena")** verlagern,
  Clips auf die **Router-Festplatte** (NAS-Mount), Webapp/HA-Anbindung bleibt.
- **Betriebsmodell C — TECHO5-Umstieg:** 64-bit Mainline Alpine nativ statt Container-Overhead,
  repos: `HuskerMinion/techo5` (Haupt) + `techo5-athena` (Front-Page-Repo).
- **Kamera bleibt gepairt:** `data/ring-state.json` + `data/` mitnehmen (kein Re-Login).

## 2. Befunde (Stand 16.12.2026)

### 2.1 Show-Inspektion via adb

- **Zugang:** USB `G091GG102314048E` bzw. WLAN `192.168.178.33:5555`; `adb root` → uid=0,
  SELinux permissive, Userdebug-Build. **Kein `su`-Binär** (root reicht via adbd).
- **OS:** LineageOS 18.1 (`lineage_athena-userdebug 11`), Kernel `4.4.146-kiosksatellite-athena-2026.12.3`,
  `skip_initramfs`, Kiosk-Satellite (`me.jxl.kiosk_satellite`) läuft als Launcher.
- **RAM:** ~1,33 GB avail + Zram 400 MB; `/data` 3,2 GB frei; FUSE ✓; **keine Usernamespaces**
  → rootless podman faktisch tot (Grund für Betriebsmodell C).
- **Unlock-Indizien:** `ro.boot.flash.locked=1` ABER `androidboot.unlocked_kernel=true` +
  `rpmb_state=2`; TWRP liegt nachweislich in `recovery` → vermutlich **kein saiyaku nötig**.
- **Panel:** `/proc/cmdline` → `jd936x_id=0x31` = JD9365 KD/HSD glass → JD9365-Unit =
  **speaker-config 1 / Tabelle B** (#753, Fire OS 7080).

### 2.2 Partitionslayout (by-name, Lineage-Stand)

| Partition | by-name | Größe | Sektor |
|---|---|---|---|
| boot | p20 | 32768 (16 MB) | p20 |
| system | p21 | 6356992 (~3 GB) | p21 |
| userdata | p23 | 7343711 (~3,5 GB) | p23 |
| recovery | mmcblk1p7 | 81920 (40 MB) | p7 |
| lk / lk2 | p18 | 2048 | p18 |
| tee1 / tee2 | — | 10240 | — |
| cache | — | 524288 | — |
| misc | — | 1024 | — |

Achtung: unter Lineage `mmcblk1`, **unter TECHO5 `mmcblk0`** (Installer kennt beide Pfade).

### 2.3 Multi-Arch-Check (2026-12-16)

Alle 6 Images haben arm64 ✅ (Tabelle in `NOTIZEN.md` §6).
Wichtig: HA **nur über `ghcr.io/home-assistant/home-assistant:stable`** (Docker-Hub-Referenz
verweigerte anonymous pull).

### 2.4 TWRP-Verifikation offline (rec.img-Analyse) ✅

Recovery-Partition via adb gedumpt (`/tmp/opencode/rec.img`, 40 MB) und analysiert:

- **Header:** ANDROID! gültig, page_size 2048, kernel_size 10025626, ramdisk_size 9045156.
- **Layout:** gzip-Kernel @0x800..0x907f19 · 4× FDT v17 @0x907f19/0x92a04b/0x94c1db/0x96e15d
  (Ende 0x97029a) · **LZMA-alone-Ramdisk @0x990800..0x1230ca4** (9045156 B = exakt
  `ramdisk_size`) · Tail-Strings ab 0x97029a.
- **Dekodierung:** `lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)` → `rec_ramdisk.bin`
  = 45.907.712 B, newc-cpio-Magie `070701` → `cpio -i -H newc -D <dir> < rec_ramdisk.bin`
  → `/tmp/opencode/rec_rd` (2169 Dateien, Exit 0). (Die `subprocess.run`-Variante in
  `rec_rd_check.py` scheiterte stumm — capture_output/timeout-Pfad; direkt via Shell ok.)
- **TWRP-Beweis:** `/sbin/recovery` (935704 B), `sbin/twrp`, `libminuitwrp.so` (UI),
  `libtwrpmtp-ffs.so`, `libbootloader_message_twrp.so`, `twres/` (85 Einträge),
  `etc/recovery.fstab` (by-name/boot/recovery/misc/system/vendor/userdata/cache + USB-OTG +
  external_sd), `etc/twrp.flags` (`/system_image`, `/vendor_image`, `/nvcfg`, `/persist`,
  `/lk`, `/lk2`, `/tee1`, `/tee2`), `init.recovery.mt8183.rc` (MT8183 = Echo Show 8 2. Gen ✓),
  `init`, `sbin/adbd`, `sbin/ueventd`, `sepolicy`, `ramdisk-files.sha256sum`.
- **Version im Binary:** `3.7.0_9-0` — **identisch mit der in saiyaku-athena-v1.1.1
  gepackten TWRP** → saiyaku-Unlock vermutlich nur Fallback, TWRP liegt bereits auf der Unit.
- **UI-Beweis (16./17.12.):** Gerät via `adb reboot recovery` gestartet, `adb devices` → `recovery`;
  `getprop ro.twrp.version` = `3.7.0_9-0`; `/dev/graphics/fb0`-Dump (800×1280, 32 bpp, Seite 0)
  zeigt das TWRP-Hauptmenü (Neustart/Erweitert/Einstellungen/Einbinden/Wiederherstellen/Sichern/
  Löschen/Installieren, Sprache `de`) → **TWRP-UI visuell bestätigt**.

### 2.5 TECHO5-Installer-Recherche

- Repos geklont: `/tmp/opencode/techo5` (Haupt) + techo5-athena (Front-Page);
  Doku `docs/install-athena.md`, Unlock-Doku `/tmp/opencode/unlocking.md` (athena ab Z. 216).
- **Flash-Regeln:** nur `boot` (p20) + `system` (p21); **`tee1`, `lk`, Preloader nie schreiben**
  (Brick). Boot-Logo macht nur der Installer (`--amazon-logo` skipped es).
- **Installer-Tuning (Step 4):** `KNOWN_AMP_TABLES`, `MAX_TRAILING=8`,
  `SPEAKER_CONFIG_TABLE={0:'A',1:'B'}`, `--show-amp-tables <boot.img>`, `--stock-boot`.
  Unbekannte Hashes → `KNOWN_AMP_TABLES` ergänzen + Issue.
- **Installer-Start:** `python3 tools/install-athena.py --name ring-off --wifi <SSID>/<PW>
  --ssh-key <key.pub>` (optional `--let-home-assistant-add`, ESPHome-Device, Port 6053);
  vorher `--dry-run`.
- **Unlock-Fallback:** `saiyaku-athena-v1.1.1.zip` (R0rt1z2, XDA-Thread-Anhang #4766687);
  Unlock-OS = **Linux (Ubuntu live)** (unter Windows verschwindet COM-Port, ModemManager stoppen).
- **Fire-OS-Version (Issue #753):** vor Unlock-Test nicht updaten — Unit hängt auf
  `7.5.4.9 (PS7549/2498)` im stage2-Timeout-Loop; `7.5.6.9 (PS7569/4942)` funktioniert mit
  Fallback-Profil `PS75741.7080N`. Liste: https://ftvdb.com/echo/firmware/com.amazon.athena.android.os/
- **Backup-Pflicht:** Unlock-Tool/Installer sichert alle Partitionen nach
  `backups/<serial>/partitions/` → Rückweg zu Fire-OS + Speaker-Tuning-Quelle (`p20-boot.img`).
- **Rescue:** USB-Serial-Console = Root-Shell, RNDIS `172.16.42.1`.

### 2.6 Phase-2-Backup ✅ (2026-12-16, vor dem Flash)

- **Layout:** `backups/G091GG102314048E/partitions/` — Methode:
  `adb -s G091GG102314048E exec-out "dd if=/dev/block/mmcblk1pXX bs=1M" > Datei`
  (Blockgeräte via `by-name`: boot p20, system p21, userdata p23, recovery p7, misc p6,
  lk p18, lk2 p19).

| Datei | Größe | SHA256 (Anfang) |
|---|---|---|
| `recovery.img` | 40 MB | `aaecd9f0…` |
| `misc.img` | 512 KB | (Nullen — kein Pending-Bootcommand) |
| `lk.img` | 1 MB | — |
| `lk2.img` | 1 MB | — |
| `p20-boot.img` | 16 MB | `e4615940…` |
| `p21-system.img` | 3,25 GB | `999cb0df…` |
| `p23-userdata.img` | 3.759.980.032 B | `bec1e3c8…` (Dump) |

- **Verifikation:** `SHA256SUMS.txt` (7 Einträge) angelegt; On-device gegenprobe via
  `adb shell sha256sum /dev/block/mmcblk1pXX` — recovery, p20-boot, p21-system:
  **Hashes identisch lokal vs. On-device** ✓.
- **p23-Hash-Divergenz (Befund, kein Problem):** On-device-Live-Hash `096b9ae1…` ≠ lokaler
  Dump `bec1e3c8…` — userdata ist gemountet/aktiv, der On-device-Hash lief später (zeitversetzt)
  →Dump ist Point-in-time-Snapshot; `SHA256SUMS.txt` enthält den lokalen Dump-Hash.
  Keine Korruption indiziert. Dump-Größe exakt = `blockdev --getsize64` (3759980032 B) ✓.
- **App-Daten:** 4 jxl-Apps als tar.gz → `backups/G091GG102314048E/appdata/` (+ eigene
  `SHA256SUMS.txt`): `me.jxl.kiosk_satellite` (10866 B, einziger mit Inhalt),
  `me.jxl.echo.service` (223 B), 2 Overlays (~175 B).
  **Workaround:** `adb exec-out "tar czf - …"` liefert 0 Bytes (toybox 0.8.3 tar + Pipe)
  → on-device nach `/data/local/tmp/` tarren, dann `adb pull`.
- **Hinweis Restore:** `p20-boot.img` ist der **LineageOS-Boot** (aktuell installiert), nicht
  zwingend das Fire-OS-Original → Speaker-Tuning-Quelle ggf. Fire-OS-Boot via `--stock-boot`
  (Phase 3).

### 2.7 Phase 3 (Speaker-Tuning) + Dry-Run ✅ (17.12.2026)

- **Amp-Tabelle aus Lineage-Boot (`p20-boot.img`, sha256 `e4615940…`):**
  `python3 tools/install-athena.py --show-amp-tables` findet in der Device-Tree-Sektion
  `amzn,athena-pvt` → `speaker-config [1]`; Tabelle @0xdf6b78: 1163 Einträge, 2 Delays,
  2322 B, roher sha256 `40bed67ef3599969391e8c928e5103dd9f9cff31f61e6dcfae480e4de1692706`.
  Der Installer probiert bis `MAX_TRAILING=8` Abschneidungen: mit 2 weggelassenen
  Trailing-Einträgen (`00=00 00=7f`) = **`5f3f4ddb…` = Fire OS 7080, Tabelle B** (bekannt).
  → **kein Fire-OS-Boot nötig, kein `KNOWN_AMP_TABLES`-Zusatz** (#535-Pfad bestätigt).
- **Panel:** `jd936x_id=0x31` → JD9365 KD/HSD glass (`jd936x_wxga_dsi_vdo_athena_st_kd_hsd`,
  getestet), Speaker-Config 1/Tabelle B passt.
- **Dry-Run (Release v1.6.78, Repo-Stand `56153a2`):** grün —
  athena in TWRP, boot `/dev/block/mmcblk1p20`, system `p21` (3104 MiB), userdata gemountet;
  Manifest signiert, system 284 MiB / boot 12,9 MB Hash-geprüft; Tuning in Boot-Slot
  (sha256 Boot 538a412b…); Boot-Logo = TECHO5. Es wurde **nichts** auf die Unit geschrieben.

### 2.8 Phase 4 — TECHO5-Flash ✅ (17.12.2026, Release v1.6.78)

- **Aufruf:** `python3 tools/install-athena.py --name ring-off --serial G091GG102314048E
  --wifi "Home Base" --wifi-passphrase-file <tmp> --ssh-key ~/.ssh/id_ed25519_techo5.pub
  --backups <ring-off>/backups --no-watch --force` (Exit 0; ca. 12 min inkl. Backup).
- **Installer-Backup** in `backups/G091GG102314048E/partitions/` (≈3615 MiB gelesen:
  system 3104 MiB, vendor 286 MiB, boot, lk/lk2, misc, recovery …; `mmcblk1boot0` =
  `/dev/null` in TWRP → nicht lesbar, nie geschrieben), `SHA256SUMS` neu, `vendor` dabei.
  Alte Dateien (p20/p21/p23) bleiben erhalten; p23-userdata wird vom Installer nicht angefasst.
- **Schreiben:** `system` p21 (284 MiB Image) + grow_store → 3,0 GiB sauber; `boot` p20
  (12,9 MB, Tuning-Slot Tabelle B); je zurückgelesen + SHA256 ✓. Settings nach
  `/store/userdata/techo5/misc/techo5/` (Name `ring-off`, `psk`, SSH-Key, `state.json`);
  HA-Key = `backups/G091GG102314048E/home-assistant.key`. Boot-Logo in `lk` p18 (nur Logo-Slot).
- **Kein `--let-home-assistant-add`:** Standardweg gewählt → SSH sofort an, HA-Key liegt
  lokal; HA kann später als ESPHome-Gerät (Port 6053) mit dem Key hinzugefügt werden.
- **Erster Boot:** Alpine 3.24.2, Kernel `6.18.56-techo5-athena` aarch64; WLAN `Home Base`,
  IP `192.168.178.33`; SSH `root@192.168.178.33` mit `~/.ssh/id_ed25519_techo5` (Dropbear);
  `slotctl status`: active a, booted a, slot a good, slot b empty; `/store` ro, `/store/userdata`;
  `echod` läuft (ESPHome-API 6053), USB-Serial `/dev/ttyACM0` + usb0 `172.16.42.1`.
- **Rückweg Fire OS:** in `docs/install-athena.md` / Installer-Ausgabe (TWRP: p21-system.img,
  p20-boot.img zurück; TWRP bleibt in recovery).

### 2.9 Phase 5 — Stack auf dem Show ✅ (17.12.2026)

- **Chroot statt Container:** TECHO5 hat kein nutzbares apk/podman und keine CIFS/FUSE-Module
  (`/proc/filesystems` nur nfs/nfs4; FRITZ!Box bietet kein NFS). Daher eigener
  Alpine-**armv7**-Chroot unter `/data/alpine` (armhf-Chroot schied mit SIGILL aus; armv7
  läuft, 3.24.4). Enthalten: Node v24.24.0, Python 3.14.11, ffmpeg 8.1.4, Mosquitto 2.1.2,
  go2rtc 1.11.0 (`go2rtc_linux_arm`), ring-mqtt 5.9.3, Webapp + Recorder + NAS-Sync.
  `/store` bleibt read-only; `/data/alpine` ist `/store/userdata` (3,4 GB, 2,6 GB frei).
- **Node-Befund:** `worker_threads` crasht in diesem armv7-Node sofort mit SIGILL (rc=132),
  auch mit `--jitless`/`--no-opt`. Ersatz: `lib/child-worker.js` (Child-Prozess + IPC statt
  Thread) + `lib/worker-compat.js` (`parentPort`/`workerData`). ring-mqtt-Patches auf dem
  Gerät: `devices/camera.js` (ChildWorker + Snapshot-/localhost-Patch aus `config/camera.js`),
  `devices/camera-livestream.js`, `lib/streaming/webrtc-connection.js`; `ffmpeg-for-homebridge`
  liefert `/usr/bin/ffmpeg` (x64-Binary entfernt). Dateien + Anleitung: `show/`.
- **NAS ohne Mount:** FRITZ!Box-Zugang per FTP (Port 21), Upload/Download/MKD/DELE/RNFR/RMD
  verifiziert. Recorder schreibt lokal nach `/videos`; `nas_sync.py` verschiebt fertige Clips
  per FTP nach `/RingOff/<device_id>/`, löscht die lokale Kopie danach und räumt NAS-Retention
  sowie den Webapp-Cache auf. Credentials liegen nur auf dem Gerät in
  `/opt/ring-off/nas.env` (chmod 600, in `.gitignore`).
- **FRITZ!Box-Eigenheiten:** `SIZE` liefert bei `.mp4`/Mehrfachaufrufen zu große Werte
  (z. B. 7969577 statt 7938842) → Größenprüfung nur über `LIST`; `REST`-Downloads liefern
  ebenfalls zu viele Bytes. `SITE QUOTA` meldet 1540 MiB Limit / ~1356 MiB frei. Daher:
  30-Tage-Retention als Obergrenze **plus** `ensure_nas_space()` mit 64-MB-Reserve, das vor
  einem Upload die ältesten NAS-Clips löscht (effektiv ~1,5 GB statt ~9 GB).
- **Webapp-NAS:** `webapp/main.py` vereinigt lokale + NAS-Clips in `/api/recordings`, holt
  Clips beim Abspielen per On-Demand-Cache nach `/videos/.cache/<device_id>/` (Größencheck
  per `LIST`) und löscht auf Wunsch lokal, Cache und NAS. HTTP-Range (206) und Download (200)
  auf NAS-Clips getestet; Cache-Limit 300 MB / 2 h in `nas_sync.py`.
- **Start/Logs:** `/data/techo5-linux/rc.local` wartet auf Default-Route, öffnet im
  `TECHO5-IN`-Firewall die Ports 8080/8123/8555, mountet `proc`/`dev`/`sys` und startet
  `/opt/ring-off/supervise.sh` mit Watchdog. Supervisor startet Mosquitto, ring-mqtt,
  go2rtc, Recorder, Webapp und NAS-Sync mit 3-s-Neustart; Logs unter
  `/data/alpine/var/log/ring-off/`. `camera.js` wird vor ring-mqtt-Start aus `/config/`
  kopiert, damit der Patch Neustarts überlebt.
- **Ring-Pairing:** `ring-state.json` + `config.json` unverändert übernommen; Kamera online,
  Battery ~91 %, kein Re-Login.

### 2.10 Phase 6 — Home Assistant auf dem Show ✅ (17.12.2026)

- **Kein PC-Container mehr:** PC-HA-Container (`homeassistant`, `stable` = 2026.7.2)
  gestoppt; Config (`.storage/`, `llt_token.txt`, `configuration.yaml`, DB) gesichert und
  auf den Show kopiert. HA läuft native im **arm64**-Alpine-Chroot `/data/ha`
  (Kernel aarch64, kein QEMU), Config per Bind-Mount `/data/ha-config` → `/data/ha/config`.
- **Image/Platz:** `ghcr.io/home-assistant/home-assistant:2026.7.2` (arm64) entpackt 2,5 GB;
  ungenutzte optionale Pakete entfernt → ~1,8 GB (von 3,4 GB `/data` bleiben ~0,8 GB frei;
  `hass_frontend` 296 MB bleibt). Nach dem Pruning fehlende Pakete (`aiohasupervisor`,
  `esphome_dashboard_api`, `bleak_esphome`, `backoff`, `typer`) aus dem Original-Tar
  nachgeliefert; HA startet mit `--skip-pip`.
- **Laufzeit:** `default_config` lädt 158 Komponenten; `/api/config` = `2026.7.2`, `RUNNING`,
  `Europe/Berlin`; 32 States, darunter alle 11 `vorderseite`-MQTT-Entities und
  `camera.localhost` (Generic Camera: `rtsp://ring-mqtt:8554/<device_id>_live` via
  Chroot-`/etc/hosts`). Snapshot-Proxy `/api/camera_proxy/camera.localhost` liefert HTTP 200
  JPEG 1920×1080 (~90 KB). Webapp-`ha_url` steht auf `http://127.0.0.1:8123`; Status
  `ha_configured:true`.
- **Autostart:** `rc.local` bindet `/data/ha-config` ein und startet HA in einer eigenen
  Watchdog-Schleife (Log `/data/techo5-linux/ha.log`, Konsole `console.log` im Config-Dir).
- **Nicht umgesetzt (optional):** ESPHome-Integration des TECHO5 (`echod`, Port 6053) und
  Stereo-Schalter; für den Ring-/Recorder-Betrieb nicht erforderlich.

### 2.11 Phase 7 — Endverifikation ✅ (17.12.2026)

- **Patch-Diff:** `diff -q /data/alpine/config/camera.js
  /data/alpine/app/ring-mqtt/devices/camera.js` = identisch (sha256 `9acd9122…`); ChildWorker-
  Import und Snapshot-/localhost-Patch aktiv.
- **Motion-Test nach Reboot:** MQTT `motion/state ON` → Recorder nimmt 60-s-Clip auf
  (`20261217_012625_motion.mp4`, 8.116.384 B), `nas_sync` lädt nach
  `/RingOff/649a63298e6e/` hoch, lokale Datei wird gelöscht. Webapp `/api/recordings` listet
  11 Clips, Range-Request `0-1023` → HTTP 206, HA `binary_sensor.vorderseite_motion` = `on`
  während der Bewegung, `camera.localhost` Snapshot 200 JPEG.
- **Reboot-Autostart:** Kaltstart getestet — `rc.local` startet beide Chroots; ring-mqtt,
  go2rtc (8554 intern + 8556/1984 extern), Mosquitto, Recorder, Webapp, NAS-Sync und HA
  laufen ohne manuellen Eingriff; Webapp/HA extern erreichbar (`:8080`, `:8123`);
  ~580 MB RAM belegt (1,9 GB verfügbar), `/data` 2,5 GB belegt / ~0,8 GB frei.
- **Tests:** `pytest` (184 Tests) nach dem NAS-Webapp-Patch grün; angepasst wurde nur die
  HTTP-Status-Erwartung für Nicht-MP4-Dateien (404 statt 400).
- **DHCP-Reservation:** gesetzt. TR-064 `Hosts:1` hat keine Static-Lease-Aktion; Login an
  der FRITZ!Box-Weboberfläche per PBKDF2 (SHA-256, ohne Challenge-Präfix) und PUT auf
  `/api/v0/generic/landevice/landevice/landevice8330` (`static_dhcp=1`, `ip=192.168.178.33`) →
  Gerät „Echo-Schow-8“ danach mit `static_dhcp=1`, `.33` verifiziert.
- **Offen:** Live-Betrieb über mehrere Tage beobachten.

### 2.12 HA-Umstellung PC → Show + finale PC-Stilllegung ✅ (17.12.2026)

- **PC-HA stillgelegt:** `podman stop homeassistant` + User-Unit
  (`container-homeassistant.service`) disabled — die Show-HA übernimmt.
- **Show-HA übernimmt:** via `rc.local`-Loop gestartet; `:8123` LISTEN. Config **unverändert**
  gegenüber dem PC-Klon: `mqtt:` → `localhost:1883` und `go2rtc: url: http://localhost:1984`
  treffen auf dem Show den lokalen Stack — keine Adressumstellung nötig.
- **UUID-Kollision behoben:** Show-HA war initial ein 1:1-Klon der PC-HA (identische
  `core.uuid`). Neue UUID `07a4544765154ffb823a0bb4d70186f5` geschrieben und live verifiziert
  (`/data/ha-config/.storage/core.uuid`); Backup `core.uuid.bak_pcclone` im selben Verzeichnis.
- **Ding-Pfad tot auf Stick Up Cam (befundet):** 180-s-Capture ohne `ding/`-Topics,
  HA-Entity-Liste ohne Ding-Entity und Codecheck (`ding`-Block nur bei `isDoorbot`) →
  toter Pfad. **Semantik:** `record_ding` ist auf dieser Kamera ein No-op; tatsächlich
  triggert nur `record_motion` bei `motion/state ON`.
- **`camera.turn_on` → `NotImplementedError` (harmlos):** `switch.vorderseite_live_stream`
  ruft intern `camera.turn_on` auf; Generic-Camera-Integration wirft `NotImplementedError`
  (`/data/ha-config/console.log`) — der Stream läuft trotzdem an.
- **Snapshot-Test ✅:** `/api/camera_proxy/camera.localhost` → HTTP 200, 88 KB JPEG 1920×1080.
- **Live-Stream-Test ✅:** `switch.vorderseite_live_stream` turn_on → `on` + ESTABLISHED zu
  `:8554`; turn_off → `off`. Beweist HA → go2rtc → ring-mqtt → Kamera.
- **Finaler Entity-Stand (Show-HA):** 420 States, **11** `vorderseite`-Entities +
  `camera.localhost` (idle) + `camera.einfahrt_ring_off_camera` (idle, online). Altbestand
  `button.vorderseite_take_snapshot` + `number.vorderseite_snapshot_interval` = `unknown`
  (aus PC-Klon, inaktiv — bewusst nicht bereinigt).
- **Finale PC-Stilllegung:** 5 `ring-*`-Container gestoppt (Exited); Ports 1883/1984 auf dem
  PC lauschen nicht mehr. PC-Daten bleiben als Offline-Kopie liegen (siehe §6).

### 2.13 Sprachassistent (HA Assist) auf dem Show ✅ (17.12.2026)

- **Ursache „Assistent kann nicht antworten“:** TECHO5 weckt bei „Alexa“ lokal über
  `echod`/ESPHome und schickt den Ton an die HA-Assist-Pipeline. Diese hatte noch keine
  STT-/TTS-Engine (`validation-error: the pipeline does not support speech-to-text`);
  Alexa selbst läuft nicht auf dem Show.
- **Lokales STT:** Alpine-Paket `whisper-server` (whisper.cpp 1.9.3) im arm64-HA-Chroot,
  Modell `ggml-base-q5_1.bin` unter `/data/ha-config/whisper-models/`, HTTP auf
  `127.0.0.1:8090` (`-l de -t 4`). `show/wyoming-whisper.py` übersetzt Wyoming-ASR
  (`tcp://127.0.0.1:10300`) auf den whisper-server; HA-Integration `wyoming` (Entry
  `whisper.cpp`) nutzt sie als `stt.whisper_cpp`.
- **Lokales TTS:** HA-Integration `picotts` (`tts.pico_tts_de_de`, `pico2wave` ist im
  HA-Image enthalten, Sprache `de-DE`).
- **Pipeline:** „Home Assistant“ auf `language=de`, `conversation_engine=conversation.home_assistant`
  (`conversation_language=de`), `stt_engine=stt.whisper_cpp`, `stt_language=de`,
  `tts_engine=tts.pico_tts_de_de`, `tts_language=de-DE`, `prefer_local_intents=true`.
  Wetter-Entity `weather.forecast_home` für Assist freigegeben.
- **Verifiziert:** Wyoming-Transkription „Wie spät ist es?“ exakt, HA-Pipeline
  STT → Intent → TTS liefert „Es ist 11:55“ (Antwortzeit ~5 s auf dem Show);
  Konversation „Wie ist das Wetter?“ → „8,3 Grad und bewölkt“.
- **Autostart:** `show/start-voice.sh` startet whisper-server + Wyoming-Bridge mit
  PID-Dateien in `/run`; `rc.local` startet sie vor HA und überwacht sie alle 20 s.
  Logs: `/data/ha-config/whisper-server.log`, `/data/ha-config/wyoming-whisper.log`.
  `/data` belegt ~2,7 GB (Modelle ~90 MB), RAM ~920 MB belegt / ~810 MB frei.
- **Hinweis:** `wyoming==1.9.0` wurde per `pip` in die HA-Site-Packages nachinstalliert
  (HA läuft weiter mit `--skip-pip`). Der Piper-Tarball unter `/data/ha-config/piper`
  wird nicht genutzt und kann entfernt werden.

## 3. Migration — Plan

### Schritt-für-Schritt (Detail: `NOTIZEN.md` §5 + Checkliste: `aufgaben.md`)

1. **TWRP-Boot-Test** (Phase 1): `adb reboot recovery` + Vol-Up → UI verifizieren.
2. **Backup** (Phase 2): `p20-boot.img` + `p21-system.img` + `data/` sichern (Restore-Pfad Fire-OS).
3. **Speaker-Tuning** (Phase 3): Tabelle aus Lineage-Boot extrahierbar (#535) oder
   `--stock-boot` mit Fire-OS-Boot; JD9365 → speaker-config 1 / Tabelle B.
4. **TECHO5-Flash** (Phase 4): `--dry-run` → echtes Flash, nur boot+system.
5. **Stack** (Phase 5): NAS-Mount (NFS/SMB) → Recorder-Volume `data/videos/` umhängen;
   ring-off-Files zurückspielen; `ring-mqtt-init.sh` vor `exec /init`; `ha_url`/`ha_token` anpassen.
6. **HA** (Phase 6): `.storage/`-Inhalt zurückspielen, ESPHome-Device (Port 6053),
   LLT-Token, Stereo-Live-Schalter.
7. **Endverifikation** (Phase 7): NOTIZEN.md §5 Schritte 9–12 (Patch-Diff, Motion-Clip → NAS,
   HA-Entities + Snapshot, Autostart nach Reboot).

### RAM-/Ressourcen-Budget

| Prozess | ~RAM |
|---|---|
| ring-mqtt (Node) | 300–400 MB (+20–30 MB/Stream) |
| go2rtc (remuxt, kein Transcode) | minimal |
| HA Core | ~1–1,3 GB |

→ knapp bis voll unter TECHO5/Alpine: Hebel `pm disable me.jxl.kiosk_satellite`
(~1,0–1,1 GB frei), Zram 400 MB, ggf. Recorder/Webapp via HA-Automation ersetzen.

## 4. Wichtige Pfade & Artefakte

| Artefakt | Pfad |
|---|---|
| ring-off-Projekt | `/var/home/bazzite/Schreibtisch/Arbeit/Project x/Ring Kamera/ring-off/` |
| Ring-Token | `.../ring-off/data/ring-state.json` (auf Show: `/data/alpine/ring-mqtt-data/...` → `/data/...`) |
| camera.js-Patch | `.../ring-off/config/camera.js` (+ `.orig`, `ring-mqtt-init.sh`) · Show: `show/ring-mqtt/` |
| Show-Deployment | `.../ring-off/show/` (README, rc.local, supervise.sh, nas_sync, ring-mqtt-Patches) |
| Show-Daten | `/data/alpine/` (armv7 ring-off) · `/data/ha/` (arm64 HA) · `/data/ha-config/` · `/data/techo5-linux/rc.local` |
| NAS-Sync | `recorder/nas_sync.py` (Show: `/data/alpine/opt/ring-off/nas_sync.py`) |
| NAS-Zugang Show | `/data/alpine/opt/ring-off/nas.env` (chmod 600, nicht in Git) |
| Notizen/Plan/Doku | `NOTIZEN.md`, `PLAN.md`, `CHANGELOG.md`, `doku.md`, `aufgaben.md` |
| TWRP-Ramdisk (entpackt) | `/tmp/opencode/rec_rd/` (2169 Dateien) |
| Ramdisk-Binär | `/tmp/opencode/rec_ramdisk.bin` (45,9 MB newc-cpio) |
| rec.img-Dump | `/tmp/opencode/rec.img` (40 MB) |
| Extrakt-/Sonden-Skripte | `/tmp/opencode/rec_ramdisk_extract.py`, `rec_probe.py`, `rec_probe2.py` |
| TECHO5-Repo | `/tmp/opencode/techo5/` (+ `docs/install-athena.md`) |
| Unlock-Doku | `/tmp/opencode/unlocking.md` (athena-Sektion ab Z. 216) |
| LLT-Token (PC) | `/var/home/bazzite/homeassistant/llt_token.txt` |
| HA-Service (PC, stillgelegt) | `/home/bazzite/.config/systemd/user/container-homeassistant.service` (Unit disabled, Container Exited) |
| Fire-OS-Restore | `backups/<serial>/partitions/p20-boot.img` + `p21-system.img` |
| Partition-Backups | `backups/G091GG102314048E/partitions/` (+ `SHA256SUMS.txt`) |
| App-Daten-Backups | `backups/G091GG102314048E/appdata/` (4 jxl-Tarballs) |

### adb / Shell-Hinweise

- adb: `/home/bazzite/.local/bin/adb`; `-s G091GG102314048E` (USB) oder `-s 192.168.178.33:5555` (WLAN)
- Blockgeräte: Lineage `mmcblk1` (boot p20, system p21, userdata p23, recovery p7, lk p18) · TECHO5 `mmcblk0`
- `misc = Nullen` → kein Pending-Bootcommand; `adb reboot recovery` schreibt es
- ring-mqtt-Container: `/app/ring-mqtt/` nur im Container; Neustart via `podman exec ring-mqtt pkill node`
- Patch-Check: `podman exec ring-mqtt diff -q /config/camera.js /app/ring-mqtt/devices/camera.js`
- HA-REST: `curl -H "Authorization: Bearer $(cat .../llt_token.txt)" http://localhost:8123/api/…`
- HA-Netz (PC): ring-mqtt 10.89.0.3, go2rtc 10.89.0.4, HA host-Netz, rootlessport

## 5. Chronik

| Datum | Ereignis |
|---|---|
| 15.12.2026 | PC-Setup fertig: Cloud-Cleanup, Webapp-HA, Ghost-Cleanup, snapshot-Entity + camera.js-Patch, 6 Container autostart, HA via systemd, Motion-Test (7 Clips), 11 Entities + `camera.localhost` verifiziert |
| 16.12.2026 | `data/`-Backup → `backup/config-2026-12-16.json`; Show-Inspektion (Lineage 18.1, adb root, Layout); Multi-Arch-Check; NOTIZEN.md-Migrationssektion (1–6, 12 Schritte); TECHO5-Recherche + rec.img-Analyse; **TWRP offline verifiziert** (`3.7.0_9-0`); `aufgaben.md` + `doku.md` angelegt |
| 16.12.2026 | **Phase-2-Backup ✅** (§2.6): 7 Partition-Dumps + `SHA256SUMS.txt`, On-device-Verifikation recovery/p20/p21 identisch, p23-Hash-Divergenz als Point-in-time-Effekt aufgeklärt; 4 jxl-App-Tarballs (tar-Workaround via `/data/local/tmp`); `doku.md` §2.6 + `aufgaben.md` Phase 2 |
| 17.12.2026 | **TWRP-UI bestätigt** (fb0-Dump, `3.7.0_9-0`, Hauptmenü DE); **Phase 3 ✅**: Amp-Tabelle aus Lineage-Boot = Fire OS 7080 Tabelle B (2 Trailing-Einträge), `speaker-config [1]`, JD9365 KD/HSD getestet; **Dry-Run v1.6.78 grün** (nichts geschrieben); Gerät wartet in TWRP |
| 17.12.2026 | **Phase 4 ✅ Flash:** TECHO5 v1.6.78 (`install-athena.py`, Backup 3615 MiB, system+boot geschrieben/verifiziert, Logo in lk, Settings inkl. HA-Key/SSH-Key/WLAN); Gerät bootet Alpine (`6.18.56-techo5-athena`), IP `.33`, SSH mit `~/.ssh/id_ed25519_techo5`, `slot a good`, `echod` oder 6053 |
| 17.12.2026 | **Phase 5 ✅ Stack auf Show:** Alpine-armv7-Chroot `/data/alpine` (Node-`worker_threads`-SIGILL per ChildWorker-Shim umgangen), ring-mqtt 5.9.3 live, go2rtc/ffmpeg/Recorder/Webapp; NAS per FTP-Sync + Platz-Pruning (FRITZ `SIZE`/`REST` unzuverlässig, `SITE QUOTA` 1,5 GB); Webapp-NAS-Playback/Delete; `rc.local`-Autostart |
| 17.12.2026 | **Phase 6 ✅ HA auf Show:** arm64-Alpine-Chroot `/data/ha` (HA 2026.7.2 arm64, auf ~1,8 GB gekürzt), Config aus PC-Container per Bind-Mount; 158 Komponenten, 32 States, 11 vorderseite-Entities + `camera.localhost` + Snapshot-Proxy |
| 17.12.2026 | **Phase 7 ✅ Endverifikation:** Reboot-Autostart (ring-off + HA), Motion → Aufnahme → NAS-Upload → lokale Löschung → Webapp Range-Playback (206), Patch-Diff identisch, 184 pytest grün; Doku/Code ins Repo; DHCP-Reservation `.33` („Echo-Schow-8“, `static_dhcp=1`) gesetzt; offen: optionale ESPHome-/Stereo-Anbindung, Live-Beobachtung |
| 17.12.2026 | **HA-Umstellung PC → Show + finale PC-Stilllegung ✅** (§2.12): PC-HA gestoppt (User-Unit disabled), 5 `ring-*`-Container Exited; Show-HA übernimmt (Config unverändert, `:8123` LISTEN); UUID-Kollision per neuer UUID behoben (Backup `core.uuid.bak_pcclone`); Ding-Pfad auf Stick Up Cam tot befundet (`record_ding` = No-op); `camera.turn_on` → `NotImplementedError` als harmlos eingeordnet; Snapshot-Test (200, JPEG 1920×1080) + Live-Stream-Test (ESTABLISHED `:8554`) bestanden; finaler Stand 420 States / 11 Entities (2 Altbestand-`unknown` bewusst stehengelassen) |
| 17.12.2026 | **Sprachassistent auf dem Show ✅ (§2.13):** Wyoming-whisper-Server (whisper.cpp `ggml-base-q5_1`, HTTP `:8090`, Bridge `wyoming-whisper.py` → `tcp://:10300`), Pico TTS `de`; STT→Intent→TTS verifiziert („Wie spät ist es?“ → „Es ist 11:55“, Wetter-Antwort); Autostart via `show/start-voice.sh` in `rc.local` |

## 6. Offene Risiken / Fragen

_Stand 17.12.2026 — die vier Flash-Risiken sind erledigt und nur noch als Historie notiert:_

- ~~**Unlock-Path:**~~ erledigt — kein saiyaku nötig, Installer-Flow auf bestehendem
  TWRP `3.7.0_9-0` funktioniert (Phase 4 ✅).
- ~~**Fire-OS-Version:**~~ obsolet — Unit bootet TECHO5/Alpine, Fire OS läuft nicht mehr.
- ~~**Speaker-Tabelle:**~~ erledigt (Phase 3) — Tabelle B (Fire OS 7080) in den Boot-Slot
  geschrieben, `speaker-config 1`.
- ~~**Panel:**~~ erledigt — JD9365 (`jd936x_id=0x31`), TECHO5 hat Display + Speaker korrekt
  angesprochen.
- **NAS-Kapazität:** Die FRITZ!Box-Festplatte hat nur ~1,5 GB; die 30-Tage-Retention wird
  bei Bewegung durch das Platz-Pruning vorzeitig begrenzt (Reserve 64 MB). Bei Bedarf
  Retention senken oder größere Platte-/FTP-Ziel konfigurieren.
- **DHCP-Reservation:** Show-MAC `08:91:15:01:de:d9` → `.33` ist in der FRITZ!Box gesetzt
  (`static_dhcp=1`, Gerät „Echo-Schow-8“, `landevice8330`).
- **HA-Ressourcen:** HA läuft mit ~0,3–0,4 GB RAM zusätzlich zu ring-off (~0,6 GB gesamt);
  knapp, aber stabil. Bei Erweiterungen (ESPHome, viele Add-ons) RAM/Platz prüfen.
- **Optionale Funktionen:** ESPHome-Device (`echod`, 6053) und Stereo-Schalter wurden bewusst
  nicht Teil der Migration; sie können später in HA eingerichtet werden.
- **PC-Daten als Offline-Kopie:** PC-Stack ist stillgelegt, aber die Daten (HA-Config,
  `ring-state.json`, `data/`) liegen unverändert auf dem PC. Reaktivierung nur als
  Notfall-/Testbetrieb: Ports 1883/1984 sind auf dem Show belegt, d. h. gleiche IP/Ports
  bräuchten den Show-Stack vorher gestoppt.