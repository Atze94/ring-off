# Ring-Off-Migration auf Echo Show 8 — Aufgaben

Stand: **16.12.2026** — Abhaken erst, wenn erledigt **und getestet** (siehe `doku.md`).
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
- [ ] **Fire-OS-Version vor Unlock nicht updaten!** (nur noch Hinweis, falls doch Fire OS gebootet
      wird — aktuell TWRP aktiv, kein Update) — Unit hing auf `7.5.4.9`, `7.5.6.9` mit Profil
      `PS75741.7080N` (Quelle: ftvdb.com/echo/firmware/com.amazon.athena.android.os/)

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

- [ ] router-Festplatte: NAS (NFS oder SMB/CIFS) auf dem Router aktivieren
- [ ] DHCP-Reservation für die Show (IP statisch)
- [ ] NAS-Mount auf dem Show (bei TECHO5/Alpine: `/mnt/nas` bzw. `/var/mnt/nas`; NFS/CIFS-Client prüfen)
- [ ] Recorder-Volume umhängen: Compose-Override / Startskript → `data/videos/` → NAS-Pfad
      (Bind-Mount oder NFS-Mount direkt im Service)
- [ ] Retention 30 T prüfen (~9 GB bei Volllast)
- [ ] ring-off-Files zurückspielen: `data/` (inkl. `ring-state.json` = **Ring-Token**!),
      `config/camera.js` + `.orig` + `ring-mqtt-init.sh`, Compose-Files, `backup/`
- [ ] `ring-mqtt-init.sh` ins Startskript (camera.js-Patch **vor** `exec /init`)
- [ ] `ha_token` + `ha_url` in `data/webapp/settings.json` anpassen (Show-IP statt host.docker.internal)
- [ ] Autostart: Container/Services `unless-stopped` bzw. OpenRC/Init-Unit je nach Modell
- [ ] `podman exec ring-mqtt diff -q /config/camera.js /app/ring-mqtt/devices/camera.js` → Patch aktiv
- [ ] MQTT-Test: `motion/state ON` → Recorder schreibt Clip in NAS-Mount ✅
- [ ] URL-Basis `localhost` prüfen: Auf dem Show lösen Host-Netze auf — ggf. `127.0.0.1` belassen

## Phase 6 — Home Assistant

- [ ] HA-Dashboard: `.storage/`-Inhalt (`entity_registry`, `restore_state`, `lovelace.kamera`)
      → HA-Config-Verzeichnis zurücksichern
- [ ] `llt_token.txt` (LLT-Bearer-Token) an die neue Position bringen
- [ ] ESPHome-Integration: Device Port 6053 (bei `--let-home-assistant-add`)
- [ ] Live-Schalter Stereo: HA-Config-Karte oder Setup-Seite unter „Speaker and voice"
      (2 Speaker, Mono default, kein Restart nötig)
- [ ] HA-REST-Check: `curl -H "Authorization: Bearer $(cat .../llt_token.txt)"
      http://localhost:8123/api/…` + Snapshot `/api/camera_proxy/camera.localhost`

## Phase 7 — Endverifikation (NOTIZEN.md §5, Schritte 9–12)

- [ ] 9.  camera.js-Patch aktiv (diff = identisch)
- [ ] 10. Motion-Event → Clip auf NAS (`data/videos/<device_id>/<timestamp>_motion.mp4`)
- [ ] 11. HA: 11 vorderseite-Entities + `camera.localhost` + Snapshot-Proxy
- [ ] 12. Autostart nach Reboot: alle Services/Container laufen ohne manuellen Eingriff
- [ ] Kamera ohne Re-Login geblieben (`ring-state.json` intakt)
- [ ] Live-Betrieb über mehrere Tage beobachten (Retention 30 T → ~9 GB)

---

## Offene Fragen / Risiken

- **Fire-OS-Version:** nicht updaten (stage2-Timeout-Loop bei 7.5.4.9) — erst nach Unlock-Test
  bzw. gar nicht mehr anfassen, wenn TECHO5 ohnehin geflasht wird.
- **Unlock-Path unklar:** Unit zeigt `unlocked_kernel=true` + `rpmb_state=2`, TWRP liegt in
  `recovery` → vermutlich **kein saiyaku nötig**; Installer-Flow auf bestehendem TWRP prüfen.
- **Speaker-Tabelle:** Lineage-Boot-Image vs. Fire-OS-Boot-Image — erst in Phase 3 klären.
- **Panel:** JD9365 (`jd936x_id=0x31`) getestet — falls TECHO5 anderes Panel anspricht,
  Speaker-/Panel-Tabelle ggf. erneut prüfen.