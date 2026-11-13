"""Mikrofon va dinamik bilan ishlash (PyAudio)."""

import asyncio

import pyaudio

from .config import Settings
from .echo import EchoGate, rms

FORMAT = pyaudio.paInt16
CHANNELS = 1
SEND_SAMPLE_RATE = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE = 1024


def query_devices() -> list[tuple[int, str, bool, bool]]:
    """[(indeks, nom, kirish_bor, chiqish_bor), ...]"""
    pya = pyaudio.PyAudio()
    try:
        result = []
        for i in range(pya.get_device_count()):
            info = pya.get_device_info_by_index(i)
            result.append((i, info["name"],
                           info["maxInputChannels"] > 0,
                           info["maxOutputChannels"] > 0))
        return result
    finally:
        pya.terminate()


class AudioIO:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._pya = pyaudio.PyAudio()
        self._mic = None
        self._speaker = None
        self.mic_level = 0.0   # oxirgi mikrofon bo'lagi RMS (GUI uchun)
        self.out_level = 0.0
        self.user_muted = False
        self.gate = EchoGate(
            enabled=settings.echo_gate,
            threshold=settings.voice_threshold,
            tail=settings.mute_tail,
            sample_rate=RECEIVE_SAMPLE_RATE,
        )

    def list_devices(self) -> None:
        for i in range(self._pya.get_device_count()):
            info = self._pya.get_device_info_by_index(i)
            kinds = []
            if info["maxInputChannels"] > 0:
                kinds.append("kirish")
            if info["maxOutputChannels"] > 0:
                kinds.append("chiqish")
            print(f"[{i}] {info['name']} ({', '.join(kinds)})")

    async def open(self) -> None:
        in_idx = self.settings.input_device
        if in_idx is None:
            in_idx = self._pya.get_default_input_device_info()["index"]

        self._mic = await asyncio.to_thread(
            self._pya.open,
            format=FORMAT, channels=CHANNELS, rate=SEND_SAMPLE_RATE,
            input=True, input_device_index=in_idx,
            frames_per_buffer=CHUNK_SIZE,
        )
        out_kwargs = {}
        if self.settings.output_device is not None:
            out_kwargs["output_device_index"] = self.settings.output_device
        self._speaker = await asyncio.to_thread(
            self._pya.open,
            format=FORMAT, channels=CHANNELS, rate=RECEIVE_SAMPLE_RATE,
            output=True, **out_kwargs,
        )

    async def read_mic(self) -> bytes:
        data = await asyncio.to_thread(
            self._mic.read, CHUNK_SIZE, exception_on_overflow=False
        )
        self.mic_level = 0.0 if self.user_muted else rms(data)
        return data

    async def write_speaker(self, pcm: bytes) -> None:
        self.out_level = rms(pcm)
        await asyncio.to_thread(self._speaker.write, pcm)

    def close(self) -> None:
        for stream in (self._mic, self._speaker):
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
        self._pya.terminate()
