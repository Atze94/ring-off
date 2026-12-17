#!/usr/bin/env python3
"""Minimal Wyoming ASR server that proxies to a local whisper.cpp HTTP server.

Home Assistant's Wyoming integration talks to this on tcp://127.0.0.1:10300.
Audio chunks (16 kHz, mono, 16-bit PCM) are collected into a WAV file and sent
to whisper-server (http://127.0.0.1:8090/inference).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import tempfile
import urllib.request
import uuid
import wave

from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer

WHISPER_URL = os.environ.get("WHISPER_URL", "http://127.0.0.1:8090/inference")
HOST = os.environ.get("WYOMING_HOST", "127.0.0.1")
PORT = int(os.environ.get("WYOMING_PORT", "10300"))
DEFAULT_LANGUAGE = os.environ.get("WHISPER_LANGUAGE", "de")
LANGUAGES = ["de", "en"]

_LOGGER = logging.getLogger("wyoming-whisper")


def _multipart(fields: dict[str, str], file_field: str, filename: str,
               content_type: str, data: bytes) -> tuple[bytes, str]:
    boundary = f"----wyoming{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode()
        )
    parts.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{file_field}"; '
            f'filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        + data
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), boundary


def transcribe_pcm(audio: bytes, rate: int, width: int, channels: int,
                   language: str) -> str:
    """Write PCM to a temporary WAV and POST it to whisper-server."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(width)
            wf.setframerate(rate)
            wf.writeframes(audio)
        with open(wav_path, "rb") as f:
            wav_bytes = f.read()
    finally:
        try:
            os.unlink(wav_path)
        except OSError:
            pass

    lang = (language or DEFAULT_LANGUAGE).split("-")[0].lower() or DEFAULT_LANGUAGE
    body, boundary = _multipart(
        {"language": lang, "response_format": "json"},
        "file", "audio.wav", "audio/wav", wav_bytes,
    )
    req = urllib.request.Request(
        WHISPER_URL,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = resp.read().decode("utf-8", errors="replace")
    try:
        text = json.loads(payload).get("text", "")
    except json.JSONDecodeError:
        text = payload
    return text.strip()


class WhisperHandler(AsyncEventHandler):
    def __init__(self, reader: asyncio.StreamReader,
                 writer: asyncio.StreamWriter) -> None:
        super().__init__(reader, writer)
        self._language = DEFAULT_LANGUAGE
        self._rate = 16000
        self._width = 2
        self._channels = 1
        self._audio = bytearray()
        self._recording = False

    async def handle_event(self, event: Event) -> bool:
        if Describe.is_type(event.type):
            info = Info(
                asr=[
                    AsrProgram(
                        name="whisper.cpp",
                        description="Local Whisper (whisper.cpp)",
                        attribution=Attribution(
                            name="ggerganov/whisper.cpp",
                            url="https://github.com/ggerganov/whisper.cpp",
                        ),
                        installed=True,
                        version="1.9.3",
                        models=[
                            AsrModel(
                                name="base-q5_1",
                                description="Whisper base multilingual (quantized)",
                                attribution=Attribution(
                                    name="OpenAI Whisper",
                                    url="https://huggingface.co/ggerganov/whisper.cpp",
                                ),
                                installed=True,
                                version="base-q5_1",
                                languages=LANGUAGES,
                            )
                        ],
                    )
                ]
            )
            await self.write_event(info.event())
            return True

        if Transcribe.is_type(event.type):
            transcribe = Transcribe.from_event(event)
            self._language = transcribe.language or DEFAULT_LANGUAGE
            self._audio.clear()
            self._recording = False
            return True

        if AudioStart.is_type(event.type):
            start = AudioStart.from_event(event)
            self._rate = start.rate
            self._width = start.width
            self._channels = start.channels
            self._audio.clear()
            self._recording = True
            return True

        if AudioChunk.is_type(event.type):
            chunk = AudioChunk.from_event(event)
            if self._recording and chunk.audio:
                self._audio.extend(chunk.audio)
            return True

        if AudioStop.is_type(event.type):
            self._recording = False
            audio = bytes(self._audio)
            self._audio.clear()
            if not audio:
                await self.write_event(Transcript(text="").event())
                return True
            try:
                text = await asyncio.to_thread(
                    transcribe_pcm,
                    audio, self._rate, self._width, self._channels, self._language,
                )
            except Exception:
                _LOGGER.exception("whisper-server transcription failed")
                text = ""
            _LOGGER.info("Transcribed %d bytes -> %r", len(audio), text)
            await self.write_event(Transcript(text=text).event())
            return True

        return True


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    server = AsyncServer.from_uri(f"tcp://{HOST}:{PORT}")
    _LOGGER.info("Listening on tcp://%s:%d -> %s", HOST, PORT, WHISPER_URL)
    await server.run(WhisperHandler)


if __name__ == "__main__":
    asyncio.run(main())
