"""Ovoz balandligini o'lchash va aks-sado himoyasi (pyaudio'ga bog'liq emas)."""

import array
import math
import time


def rms(pcm: bytes) -> float:
    """16-bit PCM ma'lumotning o'rtacha kvadratik amplitudasi."""
    n = len(pcm) // 2
    if n == 0:
        return 0.0
    samples = array.array("h")
    samples.frombytes(pcm[: n * 2])
    return math.sqrt(sum(s * s for s in samples) / n)


class EchoGate:
    """Tarjima OVOZI ijro etilayotgan paytda mikrofonni "o'chiradi".

    Faqat haqiqiy ovozni (RMS > threshold) hisobga oladi. Model tinch paytda
    sukunat kadrlarini yuborsa ham, mikrofon bloklanib qolmaydi.
    """

    def __init__(self, enabled: bool, threshold: float, tail: float,
                 sample_rate: int):
        self.enabled = enabled
        self.threshold = threshold
        self.tail = tail
        self.sample_rate = sample_rate
        self._muted_until = 0.0

    def on_playback(self, pcm: bytes) -> None:
        if not self.enabled or rms(pcm) < self.threshold:
            return
        duration = len(pcm) / 2 / self.sample_rate
        until = time.monotonic() + duration + self.tail
        self._muted_until = max(self._muted_until, until)

    @property
    def muted(self) -> bool:
        return self.enabled and time.monotonic() < self._muted_until
