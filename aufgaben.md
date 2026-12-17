# Ring-Off-Migration auf Echo Show 8 — Aufgaben

Stand: **17.12.2026** — Abhaken erst, wenn erledigt **und getestet** (siehe `doku.md`).
Betriebsmodell: **C — TECHO5-Umstieg** (64-bit Mainline Alpine, nativ ohne Container-Overhead).
Referenzen: `NOTIZEN.md` (besonders §1–6 + Migrationsschritte 1–12), `doku.md` (Befunde).

**Legende:** `[ ]` offen · `[~]` angefangen · `[x]` fertig + getestet

---

## Phase 0 — Show-Inspektion & Vorentscheidungen ✅ (erledigt)

- [x] Show via adb inspizieren (USB `G091GG102314048E` + WLAN `192.168.178.33:5555`)
- [x] Modell geklärt: **athena** (Show 8 2. Gen), LineageOS 18.1, `adb root` ✓, SELinux permissive
- [x] Partitionslayout via by-name dokumentiert (boot p20, system p21, userdata p23, recovery p7, lk p18)
- [x] Multi-Arch-Check: alle 6 Images haben arm64 (HA nur über ghcr) → NOTIZEN.md §6
- [x] Betriebsmodell C entschieden (TECHO5: Haupt-Repo + techo5-athena Front-Page-Repo)
- [x] RAM-/Speicher-Budget + RAM-Hebel `pm disable me.jxl.kiosk_satellite` notiert

## Phase 1 — TWRP-/Unlock-Verifikation ✅ (erledigt)

- [x] `rec.img` (Recovery-Partition, 40 MB) per adb gedumpt + Layout analysiert
      (Header ANDROID!, gzip-Kernel @0x800, 4× FDT v17, LZMA-Ramdisk @0x990800)
- [x] Ramdisk extrahiert (`rec_ramdisk_extract.py`, LZMA-alone → 45,9 MB newc-cpio, 3.474 Einträge)
- [x] TWRP offline verifiziert: `sbin/recovery` (935 KB), `libminuitwrp`, `twres/` (85 Einträge),
      `etc/recovery.fstab` + `etc/twrp.flags`, `init.recovery.mt8183.rc` (MT8183 ✓), **Version `3.7.0_9-0`**
      → identisch mit saiyaku-athena-v1.1.1 → **TWRP liegt bereits auf der Unit**
- [x] **Endgültiger Beweis:** `adb reboot recovery` → TWRP-UI gebootet (Framebuffer-Dump
      `/dev/graphics/fb0` = Hauptmenü, **Version 3.7.0_9-0**, Sprache `de`, 800×1280),
      `adb devices` listet Gerät als `recovery`, `adb shell getprop ro.twrp.version` = `3.7.0_9-0`
- [x] TWRP-Verifikation abgeschlossen (UI visuell per Framebuffer bestätigt, by-name vollständig)
- [x] **Fallback** (nicht nötig): TWRP bootet direkt, Unit bootet Recovery, kein saiyaku nötig
- [x] **Fire-OS-Version vor Unlock nicht updaten!** → **obsolet:** TECHO5 geflasht (Phase 4),
      Unit bootet Alpine, Fire OS läuft nicht mehr (Historie: Unit hing auf `7.5.4.9`,
      `7.5.6.9` mit Profil `PS75741.7080N`; Quelle: ftvdb.com/echo/firmware/)

## Phase 2 — Backup (Pflicht vor dem Flash) ✅ (erledigt)

- [x] `backups/G091GG102314048E/partitions/` angelegt + per `adb exec-out dd` gedumpt:
      `recovery.img` (40 MB), `misc.img` (512 KB), `lk.img` + `lk2.img` (je 1 MB),
      `p20-boot.img` (16 MB, Lineage-Boot!), `p21-system.img` (3,25 GB),
      `p23-userdata.img` (3,5 GB, exakte Partitionsgöße via `blockdev --getsize64`)
- [x] `SHA256SUMS.txt` (7 Einträge) angelegt; **On-device-Verifikation ✓**: recovery,
      p20-boot, p21-system — lokale Hashes identisch mit `sha256sum` auf dem Blockgerät
      (p23 weicht ab: userdata ist live gemountet → Point-in-time-Diff, kein Befund s. Doku §2.6)
- [x] App-Daten als tar.gz gesichert → `backups/G091GG102314048E/appdata/`
      (`me.jxl.kiosk_satellite` u. 3 weitere; On-device tarren nach `/data/local/tmp` + pull,
      da `tar czf -` via exec-out 0 Bytes liefert) + eigene `SHA256SUMS.txt`
- [x] Befund-Doku des aktuellen Boot-Verhaltens: doku.md §2.1–2.6 (LineageOS 18.1 läuft,
      Kiosk-Satellite als Launcher)

## Phase 3 — Speaker-Tuning

- [x] Prüfen, ob Installer-Tabelle aus **Lineage-Boot-Image** extrahierbar ist (#535-Pfad)
      → **JA, kein Fire-OS-Boot nötig:** `--show-amp-tables p20-boot.img` findet Tabelle
      1163 Einträge/2322 B, roher sha256 `40bed67e…`; mit den 2 Trailing-Einträgen abgeschnitten
      = bekannter Hash `5f3f4ddb…` (**Fire OS 7080, Tabelle B**) → Installer nimmt sie direkt
- [x] Falls nicht: `--stock-boot` entfällt (Lineage-Boot reicht, Firmware = 7080)
- [x] JD9365-Unit (Panel `jd936x_id=0x31` = JD9365 KD/HSD glass, **getestet**) →
      **speaker-config 1 / Tabelle B** (#753, Fire OS 7080); Device-Tree bestätigt
      (`amzn,athena-pvt`: `speaker-config [1]`)
- [x] Unbekannter Hash: Nein — Hash ist in `KNOWN_AMP_TABLES`, kein Zusatz/Issue nötig

## Phase 4 — TECHO5-Flash (Betriebsmodell C)

- [x] `saiyaku-athena-v1.1.1.zip` laden — **entfällt:** TWRP `3.7.0_9-0` ist bereits auf der Unit
- [x] Unlock-OS-Wahl: entfällt (kein Unlock-Schritt nötig, Unit ist im TWRP-Recovery)
- [x] techo5-Repo frisch klonen → `/tmp/opencode/techo5` (Stand `56153a2`, Remote HuskerMinion/techo5)
- [x] `python3 tools/install-athena.py --dry-run --name ring-off --serial G091GG102314048E`
      → **grün:** athena in TWRP, boot p20 / system p21 (3104 MiB), Screen JD9365 KD/HSD
      (`jd936x_id=0x31`, getestet), Release **v1.6.78** signiert + Hash geprüft
      (system 284 MiB, boot 12,9 MB), Speaker-Tuning Tabelle B in Boot-Slot, Boot-Logo TECHO5
- [x] Installer-Prüfpunkte bestätigt: `by-name` hat boot p20 / system p21 / userdata p23 /
      tee1_real / lk_real / lk / lk2_real (Dry-Run bestand die Partitionsprüfung)
- [x] Echtes Flash (17.12.2026): `install-athena.py --name ring-off --wifi "Home Base"
      --wifi-passphrase-file … --ssh-key ~/.ssh/id_ed25519_techo5.pub --no-watch --force`
      → Backup 3615 MiB gelesen (p12-vendor etc.; `mmcblk1boot0` nicht lesbar = /dev/null, nie
      geschrieben), `system` p21 geschrieben + zurückgelesen + SHA256 ✓ + grow_store ✓,
      `boot` p20 geschrieben + zurückgelesen + SHA256 ✓, Settings geschrieben
      (Name `ring-off`, HA-Key in `backups/G091GG102314048E/home-assistant.key`, SSH-Key,
      WLAN `Home Base`), Boot-Logo in `lk` p18 geschrieben ✓, Reboot
- [x] **Nur `boot` (p20) + `system` (p21)** (plus Installer-Logo-Slot in `lk`) — `tee1`, Preloader,
      `vendor`, `recovery` unberührt (Installer bestätigt)
- [x] Boot-Logo: TECHO5-Logo in `lk` p18 geschrieben und zurückgelesen
- [x] Rescue: USB-Serial-Console vorhanden (`/dev/ttyACM0` auf PC), RNDIS `172.16.42.1` aktiv (usb0)
- [x] **Flash erfolgreich, Unit bootet Alpine** (17.12.2026): Kernel `6.18.56-techo5-athena`
      aarch64, Alpine 3.24.2; SSH `root@192.168.178.33` mit `~/.ssh/id_ed25519_techo5` ✓;
      `/usr/local/sbin/slotctl`: `active a · booted a · slot a: good · slot b: empty`;
      `/store/userdata/techo5` existiert (+ `techo5-linux/`, `misc/techo5/name=ring-off`);
      WLAN `Home Base` verbunden, IP `.33`; `echod` läuft, Port 6053 offen

## Phase 5 — Stack auf dem Show

- [x] Router-Festplatte nutzbar: FRITZ!Box-FTP (`fritz0086`, `/RingOff`) verifiziert;
      NFS/SMB-Mount auf dem Show nicht möglich (TECHO5-Kernel ohne CIFS/FUSE, FRITZ ohne NFS)
      → **Userspace-FTP-Sync** statt Mount
- [x] DHCP-Reservation für die Show (`.33`, MAC `08:91:15:01:de:d9`) in der FRITZ!Box gesetzt
      (Web-API `/api/v0/generic/landevice/landevice/landevice8330`: `static_dhcp=1`, `ip=192.168.178.33`; verifiziert)
- [x] Alpine-**armv7**-Chroot `/data/alpine` (3.24.4) statt Container/Mount; Node 24,
      Python 3.14, ffmpeg 8.1, Mosquitto 2.1, go2rtc 1.11, ring-mqtt 5.9.3, Webapp, Recorder
- [x] Recorder-Ablauf: lokal nach `/videos` aufnehmen → `nas_sync.py` lädt per FTP nach
      `/RingOff/<device_id>/` → lokale Datei löschen; bei Platzmangel älteste NAS-Clips
      prunen (64 MB Reserve; `SITE QUOTA` 1540 MiB / ~1356 MiB frei)
- [x] Retention 30 T als Obergrenze implementiert; effektiver Speicherbedarf durch NAS-Platz
      (~1,5 GB) begrenzt, nicht ~9 GB (Doku §2.9)
- [x] ring-off-Files zurückspielen: `data/ring-state.json` + `config.json` (kein Re-Login),
      `config/camera.js`, Go2RTC-Config, Webapp-Daten, `settings.json`
- [x] camera.js-Patch vor jedem Start (Supervisor kopiert `/config/camera.js` nach
      `/app/ring-mqtt/devices/camera.js`) + ChildWorker-Shim für armv7-`worker_threads`-SIGILL
- [x] `ha_url`/`ha_token` in `settings.json`: `ha_url=http://127.0.0.1:8123`, Token gesetzt;
      `/api/status` → `ring_configured:true`, `ha_configured:true`
- [x] Autostart: `/data/techo5-linux/rc.local` (Firewall 8080/8123/8555, Chroot-Mounts,
      Supervisor/Watchdog für ring-off + HA); nach Reboot getestet
- [x] `diff -q /config/camera.js /app/ring-mqtt/devices/camera.js` → identisch (sha256 `9acd9122…`)
- [x] MQTT-Motion-Test: `motion/state ON` → Recorder schreibt 60-s-Clip → NAS-Upload →
      lokale Löschung → Webapp listet Clip, Range 206; nach Reboot wiederholt ✅
- [x] URL-Basis `localhost`/`ring-mqtt` im Chroot-`/etc/hosts` (127.0.0.1) gesetzt

## Phase 6 — Home Assistant

- [x] HA-Dashboard/Config: `.storage/` (inkl. `entity_registry`, `restore_state`,
      `lovelace.kamera`, `lovelace.map`), `configuration.yaml`, `secrets.yaml`, DB gesichert
      und in `/data/ha-config` auf den Show übernommen
- [x] `llt_token.txt` + Webapp-`ha_token` intakt; HA-REST `/api/config` = `2026.7.2`, `RUNNING`
- [x] HA nativ im arm64-Alpine-Chroot `/data/ha` (Image 2026.7.2 arm64, auf ~1,8 GB gekürzt;
      Config-Bind-Mount `/data/ha-config → /data/ha/config`; `--skip-pip`)
- [x] Sprachassistent HA Assist: Ursache „Assistent kann nicht antworten“ = fehlende
      STT/TTS-Engine in der Pipeline; lokal gelöst mit `whisper-server` (base-q5_1) +
      Wyoming-Bridge (`stt.whisper_cpp`), Pico TTS (`tts.pico_tts_de_de`), Pipeline `de`,
      Conversation `de`; STT→Intent→TTS getestet („Wie spät ist es?“ → „Es ist 11:55“),
      Wetter freigegeben („8,3 Grad und bewölkt“); Autostart via `start-voice.sh` in `rc.local`
- [x] **HA-Umstellung PC → Show (17.12.2026):** PC-HA gestoppt (`podman stop homeassistant`,
      User-Unit `container-homeassistant.service` disabled); Show-HA übernimmt via `rc.local`-Loop,
      `:8123` LISTEN. Config **unverändert** gegenüber dem PC-Klon (`mqtt:` → `localhost:1883`,
      `go2rtc:` → `localhost:1984` treffen auf dem Show den lokalen Stack); 5 `ring-*`-Container
      auf dem PC Exited (Ports 1883/1984 frei)
- [x] UUID-Kollision behoben: neue UUID `07a4544765154ffb823a0bb4d70186f5`
      (`/data/ha-config/.storage/core.uuid`, Backup `core.uuid.bak_pcclone`), live verifiziert
- [x] Snapshot-Test ✅: `/api/camera_proxy/camera.localhost` → HTTP 200, 88 KB JPEG 1920×1080
- [x] Live-Stream-Test ✅: `switch.vorderseite_live_stream` on → ESTABLISHED zu `:8554`
      (HA → go2rtc → ring-mqtt → Kamera); off → off
- [x] Befunde dokumentiert (Doku §2.12): Ding-Pfad tot auf Stick Up Cam → `record_ding` = No-op,
      nur `record_motion` triggert bei `motion/state ON`; `camera.turn_on` → `NotImplementedError`
      (harmlos, Stream läuft); Altbestand `button.vorderseite_take_snapshot` +
      `number.vorderseite_snapshot_interval` = `unknown` (PC-Klon, bewusst nicht bereinigt)
- [ ] ESPHome-Integration: Device Port 6053 (`echod`) — optional/nicht Teil des ring-off-Stacks
- [ ] Live-Schalter Stereo (2 Speaker, Mono default, kein Restart) — optional, nicht umgesetzt
- [x] HA-REST-Check: `curl -H "Authorization: Bearer …" http://192.168.178.33:8123/api/…`
      → 420 States, 11 `vorderseite`-Entities, `camera.localhost` (Stand 17.12.2026, Show-HA);
      Snapshot-Proxy `/api/camera_proxy/camera.localhost` → HTTP 200 JPEG 1920×1080 (~90 KB)

## Phase 7 — Endverifikation (NOTIZEN.md §5, Schritte 9–12)

- [x] 9.  camera.js-Patch aktiv (`diff` = identisch, ChildWorker-Import aktiv)
- [x] 10. Motion-Event → Clip auf NAS `/RingOff/649a63298e6e/<timestamp>_motion.mp4`
      (lokales Staging danach gelöscht; 11 Clips in Webapp, Range-Playback 206)
- [x] 11. HA: 11 `vorderseite`-Entities + `camera.localhost` + Snapshot-Proxy (JPEG 200)
- [x] 12. Autostart nach Reboot: ring-mqtt, go2rtc, Mosquitto, Recorder, Webapp, NAS-Sync
      und HA laufen ohne manuellen Eingriff; Webapp `:8080` / HA `:8123` extern erreichbar
- [x] Kamera ohne Re-Login geblieben (`ring-state.json` intakt, online, Battery ~91 %)
- [ ] Live-Betrieb über mehrere Tage beobachten (Retention 30 T / Platz-Pruning auf ~1,5 GB)
- [x] `pytest` (184 Tests) grün nach NAS-Webapp-Patch

---

## Offene Fragen / Risiken — Stand 17.12.2026

_(Alle Punkte durch TECHO5-Flash + Show-HA erledigt — hier als Historie.)_

- **Fire-OS-Version:** obsolet — Unit bootet TECHO5/Alpine, Fire OS läuft nicht mehr.
- **Unlock-Path:** geklärt — kein saiyaku nötig, Installer-Flow auf bestehendem TWRP
  `3.7.0_9-0` funktioniert (Phase 4 ✅).
- **Speaker-Tabelle:** geklärt (Phase 3) — Tabelle B aus Lineage-Boot extrahiert,
  speaker-config 1, in den Boot-Slot geschrieben.
- **Panel:** JD9365 (`jd936x_id=0x31`) — TECHO5 hat Display + Speaker korrekt angesprochen.
- **PC-Daten als Offline-Kopie:** PC-Stack stillgelegt, Daten (HA-Config, `ring-state.json`,
  `data/`) liegen unverändert auf dem PC. Notfall-Reaktivierung bräuchte Ports 1883/1984
  auf dem Show vorher frei (Doku §6).