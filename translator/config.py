"""Sozlamalar va buyruq qatori argumentlari."""

import argparse
from dataclasses import dataclass

MODEL = "models/gemini-3.5-live-translate-preview"


@dataclass(frozen=True)
class Settings:
    api_key: str
    target_lang: str = "en"
    model: str = MODEL
    input_device: int | None = None
    output_device: int | None = None
    echo_gate: bool = True       # quloqchinsiz ishlaganda aks-sadoni kesish
    voice_threshold: float = 400.0  # ovoz deb hisoblanadigan RMS chegarasi
    mute_tail: float = 0.5       # ijrodan keyin mikrofonni yana necha soniya o'chirish
    debug: bool = False
    captions: bool = False       # brauzerda caption sahifasi
    captions_port: int = 8765
    captions_lan: bool = False   # tarmoqdagi boshqa qurilmalar ham ochsin


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Gemini Live real vaqt tarjimon")
    p.add_argument("--lang", default="en",
                   help="maqsad til kodi: en, ru, tr, de, ... (default: en)")
    p.add_argument("--input-device", type=int, default=None,
                   help="mikrofon indeksi (--list-devices bilan toping)")
    p.add_argument("--output-device", type=int, default=None,
                   help="dinamik/quloqchin indeksi")
    p.add_argument("--headphones", action="store_true",
                   help="quloqchin bilan ishlash: aks-sado himoyasi o'chiriladi, "
                        "to'xtovsiz gapirish mumkin")
    p.add_argument("--voice-threshold", type=float, default=400.0,
                   help="tarjima ovozi chegarasi (default: 400)")
    p.add_argument("--mute-tail", type=float, default=0.5,
                   help="ijrodan keyin mikrofon o'chiq turadigan vaqt, soniya")
    p.add_argument("--captions", action="store_true",
                   help="caption sahifasini yoqish (brauzerda ochiladi)")
    p.add_argument("--captions-port", type=int, default=8765,
                   help="caption serveri porti (default: 8765)")
    p.add_argument("--captions-lan", action="store_true",
                   help="tarmoqdagi boshqa qurilmalar (telefon, noutbuk) ham ocha olsin")
    p.add_argument("--list-devices", action="store_true",
                   help="audio qurilmalar ro'yxatini ko'rsatib chiqish")
    p.add_argument("--debug", action="store_true",
                   help="batafsil diagnostika (server xabarlari, ovoz balandligi)")
    return p


def settings_from_args(args: argparse.Namespace, api_key: str) -> Settings:
    return Settings(
        api_key=api_key,
        target_lang=args.lang,
        input_device=args.input_device,
        output_device=args.output_device,
        echo_gate=not args.headphones,
        voice_threshold=args.voice_threshold,
        mute_tail=args.mute_tail,
        debug=args.debug,
        captions=args.captions,
        captions_port=args.captions_port,
        captions_lan=args.captions_lan,
    )
