"""Gemini Live sessiyasi: yuborish, qabul qilish, ijro etish, qayta ulanish."""

import asyncio
import logging
import time
from collections.abc import Callable

from google import genai
from google.genai import errors, types

from .audio import SEND_SAMPLE_RATE, AudioIO
from .config import Settings
from .echo import rms

log = logging.getLogger("translator")

MAX_CONSECUTIVE_FAILURES = 5
STABLE_AFTER_SECONDS = 30.0
IDLE_PASSES_LIMIT = 200
FATAL_CODES = {400, 401, 403, 404, 1007}


class TranslatorSession:
    def __init__(self, settings: Settings, audio: AudioIO,
                 on_state: Callable[[str], None] | None = None,
                 on_caption: Callable[[dict], None] | None = None):
        self.settings = settings
        self.audio = audio
        # "connected" / "reconnecting" holatlari haqida xabar beradi
        self._on_state = on_state or (lambda state: None)
        # matn hodisalari: {"t": "text"|"end"|"status", ...}
        self._on_caption = on_caption or (lambda event: None)
        self._transcription = settings.captions and on_caption is not None
        self.client = genai.Client(
            http_options={"api_version": "v1beta"},
            api_key=settings.api_key,
        )
        self.config = self._build_config()

    def _build_config(self) -> types.LiveConnectConfig:
        extra = {}
        if self._transcription:
            extra["output_audio_transcription"] = types.AudioTranscriptionConfig()
        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            translation_config=types.TranslationConfig(
                target_language_code=self.settings.target_lang,
            ),
            **extra,
        )

    # ------------------------------------------------------------------ run
    async def run(self) -> None:
        """Sessiyani ishga tushiradi; uzilsa, qayta ulanadi."""
        failures = 0
        while True:
            started = time.monotonic()
            error = None
            try:
                await self._run_once()
            except ExceptionGroup as eg:
                error = eg.exceptions[0]
            except Exception as exc:
                error = exc

            was_stable = (time.monotonic() - started > STABLE_AFTER_SECONDS)
            if was_stable:
                failures = 0

            # Model matn (transcription) ni qo'llamasa: captionsiz davom etamiz
            if (error is not None and self._transcription and isinstance(error, errors.APIError)
                    and getattr(error, "code", None) == 1007):
                self._transcription = False
                self.config = self._build_config()
                log.warning("Model matn (transcription) ni qo'llamaydi. "
                            "Tarjima captionsiz davom etadi.")
                self._on_caption({"t": "status",
                                  "text": "Bu model matn bermaydi: faqat ovozli tarjima"})
                continue

            if error is not None and isinstance(error, errors.APIError) and \
                    getattr(error, "code", None) in FATAL_CODES:
                raise error  # sozlama/kalit xatosi: qayta urinish befoyda

            if error is not None:
                failures += 1
                if failures > MAX_CONSECUTIVE_FAILURES:
                    raise error

            # Agar barqaror ishlagan bo'lsa (masalan, har 5 daqiqalik server chegarasi):
            # kechikishsiz (0s) va holatni "reconnecting" deb miltillatmasdan darhol ulanamiz
            if was_stable and (error is None or failures <= 1):
                log.info("Sessiya yangilandi. Darhol uzluksiz qayta ulanmoqda...")
                continue

            self._on_state("reconnecting")
            delay = min(2 ** max(1, failures), 15)
            log.warning("Aloqa uzildi (%s: %s). %d soniyadan keyin qayta "
                        "ulanaman... (%d/%d)", type(error).__name__, error,
                        delay, failures, MAX_CONSECUTIVE_FAILURES)
            await asyncio.sleep(delay)

    async def _run_once(self) -> None:
        async with self.client.aio.live.connect(
            model=self.settings.model, config=self.config
        ) as session:
            log.info("Serverga ulandi (til: %s). To'xtatish: Ctrl+C",
                     self.settings.target_lang)
            self._on_state("connected")
            playback: asyncio.Queue[bytes] = asyncio.Queue()
            async with asyncio.TaskGroup() as tg:
                tg.create_task(self._send_mic(session))
                tg.create_task(self._receive(session, playback))
                tg.create_task(self._play(playback))

    # --------------------------------------------------------------- tasks
    async def _send_mic(self, session) -> None:
        log.info("Mikrofon tayyor. Gapiring...")
        while True:
            data = await self.audio.read_mic()
            if self.audio.user_muted or self.audio.gate.muted:
                data = bytes(len(data))  # sukunat: mikrofon o'chiq yoki aks-sado himoyasi
            await session.send_realtime_input(
                audio=types.Blob(
                    data=data,
                    mime_type=f"audio/pcm;rate={SEND_SAMPLE_RATE}",
                )
            )

    async def _receive(self, session, playback: asyncio.Queue) -> None:
        idle_passes = 0
        while True:
            got_message = False
            async for msg in session.receive():
                got_message = True

                if getattr(msg, "go_away", None):
                    raise ConnectionError("server sessiyani yopmoqda (go_away)")

                content = msg.server_content
                if content is not None:
                    if getattr(content, "interrupted", False):
                        while not playback.empty():
                            playback.get_nowait()
                    transcript = getattr(content, "output_transcription", None)
                    if transcript is not None and transcript.text:
                        print(transcript.text, end="", flush=True)
                        self._on_caption({"t": "text", "text": transcript.text})
                    if (getattr(content, "turn_complete", False)
                            or getattr(content, "generation_complete", False)):
                        self._on_caption({"t": "end"})

                data = msg.data
                if data:
                    playback.put_nowait(data)
                    log.debug("audio: %d bayt, rms=%.0f", len(data), rms(data))
                elif content is not None:
                    log.debug("server_content: interrupted=%s turn_complete=%s",
                              getattr(content, "interrupted", None),
                              getattr(content, "turn_complete", None))

            if got_message:
                idle_passes = 0
            else:
                idle_passes += 1
                if idle_passes >= IDLE_PASSES_LIMIT:
                    raise ConnectionError("server xabar yubormayapti")
                await asyncio.sleep(0.05)

    async def _play(self, playback: asyncio.Queue) -> None:
        while True:
            chunk = await playback.get()
            self.audio.gate.on_playback(chunk)
            await self.audio.write_speaker(chunk)
