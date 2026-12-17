#!/bin/sh
# Local Assist voice services on the Echo Show:
#   - whisper-server (whisper.cpp HTTP, port 8090, model base-q5_1)
#   - wyoming-whisper.py (Wyoming ASR bridge, port 10300)
HA=/data/ha
HACFG=/data/ha-config
STARTED=0

mkdir -p /run
if [ -f /run/whisper-server.pid ] && kill -0 "$(cat /run/whisper-server.pid)" 2>/dev/null; then
  :
else
  chroot "$HA" /usr/bin/whisper-server \
    -m /config/whisper-models/ggml-base-q5_1.bin -l de -t 4 \
    --host 127.0.0.1 --port 8090 \
    >> "$HACFG/whisper-server.log" 2>&1 </dev/null &
  echo $! > /run/whisper-server.pid
  STARTED=1
fi

if [ "$STARTED" = 1 ]; then
  sleep 2
fi

if [ -f /run/wyoming-whisper.pid ] && kill -0 "$(cat /run/wyoming-whisper.pid)" 2>/dev/null; then
  :
else
  chroot "$HA" /usr/local/bin/python3 /config/wyoming-whisper.py \
    >> "$HACFG/wyoming-whisper.log" 2>&1 </dev/null &
  echo $! > /run/wyoming-whisper.pid
fi
