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
- [ ] **Endgültiger Beweis:** `adb reboot recovery` + Vol-Up-Taste halten → TWRP-UI bootet,
      `adb devices` listet Gerät als `recovery` (misc ist clean, kein Pending-Bootcommand)
- [ ] TWRP-Verifikation abgeschlossen markieren (nur wenn UI visuell bestätigt)
- [ ] **Fallback** (nur falls Recovery nicht bootet / Unit als locked erscheint):
      `saiyaku-athena-v1.1.1.zip` laden (XDA-Thread #4766687, websearch nach Direktlink,
      webfetch → 403), `pip install -r requirements.txt`, Start via `meta-step.sh`
- [ ] **Fire-OS-Version vor Unlock nicht updaten!** (Issue #753) — Unit hängt auf
      `7.5.4.9 (PS7549/2498)` im stage2-Timeout-Loop; `7.5.6.9 (PS7569/4942)` funktioniert
      mit Fallback-Profil `PS75741.7080N` → Liste: ftvdb.com/echo/firmware/com.amazon.athena.android.os/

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

- [ ] Prüfen, ob Installer-Tabelle aus **Lineage-Boot-Image** extrahierbar ist (#535-Pfad)
      → dann kein Fire-OS-Boot-Image nötig
- [ ] Falls nicht: `p20-boot.img` von Fire-OS (aus Phase 2) via `--show-amp-tables <boot.img>`
      bzw. `--stock-boot` ins TECHO5-Repo
- [ ] JD9365-Unit (Panel `jd936x_id=0x31` = JD9365 KD/HSD glass, **getestet**) →
      **speaker-config 1 / Tabelle B** (#753, Fire OS 7080)
- [ ] Unbekannten Hash ggf. in `KNOWN_AMP_TABLES` ergänzen + Issue im techo5-Repo

## Phase 4 — TECHO5-Flash (Betriebsmodell C)

- [ ] `saiyaku-athena-v1.1.1.zip` laden — **oder** Verzicht, wenn Phase 1 final bestätigt ist
      (Installer kann auf bestehendes TWRP laufen; saiyaku nur als Fallback nötig)
- [ ] Unlock-OS-Wahl: **Linux (Ubuntu live)** empfohlen; unter Windows verschwindet COM-Port;
      ModemManager stoppen
- [ ] techo5-Repo frisch klonen → `/tmp/opencode/techo5`
- [ ] `python3 tools/install-athena.py --dry-run` — alles muss grün durchlaufen
- [ ] Installer-Prüfpunkte bestätigen: TWRP sieht `boot` p20 / `system` p21 / `userdata` p23 /
      `tee1_real` p3 / `lk_real` p18
- [ ] Echtes Flash: `python3 tools/install-athena.py --name ring-off --wifi <SSID>/<PW>
      --ssh-key ~/.ssh/id_*.pub` (+ optional `--let-home-assistant-add` für ESPHome-Device, Port 6053)
- [ ] **Nur `boot` (p20) + `system` (p21) flashen** — `tee1`, `lk`, Preloader **nie schreiben** (Brick!)
- [ ] Boot-Logo macht nur der Installer (`--amazon-logo` skipped es)
- [ ] Rescue-Plan bereitlegen: USB-Serial-Console = Root-Shell, RNDIS 172.16.42.1
- [ ] Flash erfolgreich: Unit bootet Alpine, SSH per WLAN erreichbar, `slotctl` vorhanden,
      `/data/techo5` existiert ✅ getestet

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