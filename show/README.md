# Echo Show 8 (TECHO5) Deployment

Betriebsmodell C aus `doku.md` / `NOTIZEN.md`: Der Show läuft mit TECHO5 (aarch64-Kernel,
Alpine 3.24) und beherbergt den kompletten ring-off-Stack ohne PC.

## Aufbau auf dem Gerät

| Pfad | Inhalt |
|---|---|
| `/data/techo5-linux/rc.local` | Autostart-Hook (aus `show/rc.local`): Firewall-Ports, Chroot-Mounts, Start von HA + ring-off-Supervisor |
| `/data/alpine/` | armv7-Alpine-Chroot: Node 24, Python 3.14, ffmpeg, go2rtc, Mosquitto, ring-mqtt 5.9.3, Webapp, Recorder |
| `/data/alpine/opt/ring-off/supervise.sh` | Startet Mosquitto, ring-mqtt, go2rtc, Recorder, Webapp und `nas_sync.py` mit Watchdog |
| `/data/alpine/opt/ring-off/nas_sync.py` | Verschiebt fertige Clips per FTP auf die FRITZ!Box, Retention + Cache-Cleanup |
| `/data/alpine/opt/ring-off/nas.env` | Zugangsdaten der FRITZ!Box (chmod 600, nicht im Repo) |
| `/data/ha/` | arm64-Alpine-Chroot mit Home Assistant 2026.7.2 (geprüfte Pakete) |
| `/data/ha-config/` | HA-Config (per Bind-Mount auf `/data/ha/config`), inkl. `.storage`, `llt_token.txt`, DB |
| `/data/ha-config/whisper-models/` | whisper.cpp-Modell `ggml-base-q5_1.bin` für lokales STT |
| `/data/techo5-linux/start-voice.sh` | Startet whisper-server + Wyoming-ASR-Bridge (aus `show/start-voice.sh`) |
| `/videos` (im armv7-Chroot) | Kurzzeitiges Aufnahme-Staging; Clips werden nach dem Upload auf die NAS gelöscht |
| `/videos/.cache/<device_id>/` | On-Demand-Cache der Webapp für NAS-Wiedergabe (max. 300 MB, 2 h) |

Die NAS ist per FTP eingebunden (`/RingOff/<device_id>/` auf der FRITZ!Box), weil der
TECHO5-Kernel kein CIFS/FUSE mitbringt und die FRITZ!Box kein NFS anbietet. Die
FRITZ!Box-`SIZE`-Antwort ist unzuverlässig; Größenprüfungen nutzen daher `LIST` und
`SITE QUOTA`. Wenn der 1,5-GB-NAS-Speicher knapp wird, löscht `nas_sync.py` vor einem
Upload die ältesten Clips (Reserve 64 MB); die 30-Tage-Retention ist damit die Obergrenze,
kein garantierter Speicherbedarf.

## Ring-mqtt-Patches (Show)

Unter `show/ring-mqtt/` liegen die auf dem Show eingesetzten Dateien:

| Datei | Ziel im armv7-Chroot | Zweck |
|---|---|---|
| `camera.js` | `/app/ring-mqtt/devices/camera.js` und `/config/camera.js` | Snapshot-Entity aus, `streamSourceUrlBase=localhost` (aus `config/camera.js`) + `ChildWorker` |
| `child-worker.js` | `/app/ring-mqtt/lib/child-worker.js` | Child-Process-Ersatz für `worker_threads` (armv7-Node crasht mit SIGILL) |
| `worker-compat.js` | `/app/ring-mqtt/lib/worker-compat.js` | `parentPort`/`workerData` für Child-Prozesse |
| `camera-livestream.js` | `/app/ring-mqtt/devices/camera-livestream.js` | Import auf `worker-compat.js` umgestellt |
| `webrtc-connection.js` | `/app/ring-mqtt/lib/streaming/webrtc-connection.js` | Import auf `worker-compat.js` umgestellt |
| `ffmpeg-for-homebridge-index.js` | `/app/ring-mqtt/node_modules/ffmpeg-for-homebridge/index.js` | Liefert `/usr/bin/ffmpeg` statt x64-Binary |

`/etc/hosts` im Chroot muss `ring-mqtt`, `mosquitto`, `go2rtc`, `localhost` und `techo5`
auf `127.0.0.1` auflösen (Dienste teilen sich den Host-Netzwerk-Stack).

## Home Assistant

HA läuft nativ im arm64-Chroot (nicht unter QEMU/armv7):

```sh
mount -t proc proc /data/ha/proc
mount --bind /dev /data/ha/dev
mount --bind /sys /data/ha/sys
mount --bind /data/ha-config /data/ha/config
chroot /data/ha /bin/sh -c \
  'cd /config && TZ=Europe/Berlin exec /usr/local/bin/python3.14 -m homeassistant --config /config --skip-pip'
```

Der `rc.local` übernimmt Mounts und Watchdog. Die Config wurde aus dem PC-Container
(`/var/home/bazzite/homeassistant`) übernommen; der Generic-Camera-Eintrag nutzt
`rtsp://ring-mqtt:8554/<device_id>_live` und funktioniert über den Chroot-`/etc/hosts`-Eintrag.
Der `default_config`-Start setzt 158 Komponenten und liefert `camera.localhost` sowie die
11 `vorderseite`-MQTT-Entities. Der Grafik-Frontend-Stack ist auf ARM64 lauffähig; der
Rootfs wurde auf ~1,8 GB eingekürzt (unbenutzte optionale Integrationen entfernt).

## Sprachassistent (HA Assist)

TECHO5/echod weckt lokal auf „Alexa“ und leitet den Ton an die HA-Assist-Pipeline weiter
(kein Amazon-Alexa). Damit der Assistent antwortet, laufen STT/TTS komplett lokal auf dem Show:

- **STT:** Alpine-Paket `whisper-server` (whisper.cpp) im arm64-Chroot, Modell
  `/data/ha-config/whisper-models/ggml-base-q5_1.bin`, HTTP `127.0.0.1:8090`.
- **Wyoming-Bridge:** `show/wyoming-whisper.py` → `/data/ha-config/wyoming-whisper.py`,
  lauscht auf `127.0.0.1:10300`; in HA als Integration `wyoming` (Host `127.0.0.1`, Port `10300`)
  eingerichtet, Entity `stt.whisper_cpp`.
- **TTS:** HA-Integration `picotts` (`pico2wave`, `de-DE`) → Entity `tts.pico_tts_de_de`.
- **Pipeline:** Sprache `de`, Conversation `conversation.home_assistant` (`de`),
  STT `stt.whisper_cpp` (`de`), TTS `tts.pico_tts_de_de` (`de-DE`), `prefer_local_intents`.
- **Start:** `show/start-voice.sh` (PID-Dateien in `/run`), von `rc.local` vor HA gestartet
  und alle 20 s überwacht. Logs: `/data/ha-config/whisper-server.log` und
  `/data/ha-config/wyoming-whisper.log`.

## Check/Inbetriebnahme

```sh
ssh -i ~/.ssh/id_ed25519_techo5 root@192.168.178.33
/data/alpine/var/log/ring-off/*.log     # ring-mqtt, recorder, nas-sync, webapp, go2rtc
/data/techo5-linux/rc.local.log         # Supervisor-Start
/data/techo5-linux/ha.log               # HA-Watchdog
curl http://192.168.178.33:8080/api/status
curl -H "Authorization: Bearer $(jq -r .ha_token /data/alpine/app/data/settings.json)" \
     http://192.168.178.33:8123/api/config
```

Dateien ohne `scp` (Dropbear): `tar -C dir -cf - . | ssh root@… 'tar -C /ziel -xf -'`.

## Offen / Grenzen

- DHCP-Reservation für die Show (`08:91:15:01:de:d9` → `.33`) ist in der FRITZ!Box gesetzt
  (Gerät „Echo-Schow-8“, `static_dhcp=1`).
- ESPHome-Anbindung des TECHO5 (`echod`, Port 6053) und der Stereo-Schalter sind nicht
  Teil des ring-off-Stacks und bleiben optional.
- NAS-Speicher ist ~1,5 GB; die 30-Tage-Retention wird bei Bewegung daher vorzeitig durch
  das Platz-Pruning begrenzt.
