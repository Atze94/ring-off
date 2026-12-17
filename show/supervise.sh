#!/bin/sh
# Native ring-off service supervisor (runs inside the armv7 Alpine chroot).
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export TZ=Europe/Berlin
export LANG=C.UTF-8
export PYTHONUNBUFFERED=1

# NAS (FRITZ!Box FTP) — credentials/server live in nas.env (chmod 600, not in Git)
if [ -f /opt/ring-off/nas.env ]; then
  . /opt/ring-off/nas.env
fi
export NAS_FTP_HOST="${NAS_FTP_HOST:-}"
export NAS_FTP_PORT="${NAS_FTP_PORT:-21}"
export NAS_FTP_USER="${NAS_FTP_USER:-}"
export NAS_FTP_PASS="${NAS_FTP_PASS:-}"
export NAS_FTP_ROOT="${NAS_FTP_ROOT:-/RingOff}"

# ring-off paths
export VIDEO_PATH=/videos
export SETTINGS_FILE=/app/data/settings.json
export MQTT_HOST=mosquitto
export MQTT_PORT=1883
export GO2RTC_URL=http://127.0.0.1:1984
export GO2RTC_WS_URL=ws://127.0.0.1:1984
export GO2RTC_CONFIG=/config/go2rtc.yaml
export RING_MQTT_CONFIG=/ring-mqtt-data/config.json
export RING_MQTT_STATE=/ring-mqtt-data/ring-state.json
export RTSP_HOST=ring-mqtt
export RTSP_PORT=8554
export GO2RTC_RTSP_HOST=ring-mqtt
export STREAM_WAKE_TIMEOUT=90
export WEBRTC_CANDIDATE_HOST=192.168.178.33
export WEBRTC_PORT=8555

# ring-mqtt container-mode environment
export RUNMODE=docker
export BRANCH=builtin
export DEBUG='ring-mqtt,ring-rtsp,ring-wrtc'
export FORCE_COLOR=2

LOG=/var/log/ring-off
mkdir -p "$LOG" /mosquitto/data /videos
rm -f /tmp/ring-mqtt-*.lock
chown -R mosquitto:mosquitto /mosquitto/data 2>/dev/null || true
for f in "$LOG"/*.log; do
  [ -f "$f" ] && mv -f "$f" "$f.1"
done

# Persistent camera.js patch, applied before ring-mqtt starts.
if [ -f /config/camera.js ] && [ -f /app/ring-mqtt/devices/camera.js ]; then
  cp /config/camera.js /app/ring-mqtt/devices/camera.js
fi

run_mosquitto() { mosquitto -c /config/mosquitto.conf; }
run_ring_mqtt() { cd /app/ring-mqtt || exit 1; node ring-mqtt.js; }
run_go2rtc() { /usr/local/bin/go2rtc -config /config/go2rtc.yaml; }
run_recorder() { python3 /app/recorder.py; }
run_webapp() { cd /app || exit 1; uvicorn main:app --host 0.0.0.0 --port 8080; }
run_nas_sync() { python3 /opt/ring-off/nas_sync.py; }

start_service() {
  name="$1"
  shift
  (
    while true; do
      echo "[supervisor] $(date '+%F %T') starting $name"
      "$@"
      echo "[supervisor] $(date '+%F %T') $name exited rc=$? — restarting in 3s"
      sleep 3
    done
  ) >> "$LOG/$name.log" 2>&1 &
}

echo "[supervisor] starting ring-off stack"
start_service mosquitto run_mosquitto
sleep 2
start_service ring-mqtt run_ring_mqtt
sleep 2
start_service go2rtc run_go2rtc
start_service recorder run_recorder
start_service webapp run_webapp
start_service nas-sync run_nas_sync
wait
