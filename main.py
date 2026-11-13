"""Gemini Live real vaqt tarjimon: kirish nuqtasi.

    python main.py                     # inglizchaga
    python main.py --lang ru           # ruschaga
    python main.py --headphones        # quloqchin bilan
    python main.py --list-devices      # audio qurilmalar
    python main.py --debug             # diagnostika
"""

import asyncio
import logging
import os
import sys

from translator.audio import AudioIO
from translator.captions import CaptionServer
from translator.config import build_parser, settings_from_args
from translator.env import load_env
from translator.session import TranslatorSession


async def amain(settings, audio: AudioIO) -> None:
    server = None
    if settings.captions:
        server = CaptionServer(settings.captions_port, settings.captions_lan,
                               settings.target_lang)
        try:
            await server.start()
            logging.info("Caption ekrani: %s  (brauzerda oching, F11 - to'liq ekran)",
                         server.url)
        except OSError as exc:
            logging.error("Caption serverini ishga tushirib bo'lmadi (port band?): %s", exc)
            server = None
    try:
        await audio.open()
        await TranslatorSession(
            settings, audio, on_caption=server.publish if server else None
        ).run()
    finally:
        if server:
            await server.stop()


def main() -> int:
    load_env()  # .env dagi GEMINI_API_KEY ni yuklaydi
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(message)s",
    )
    logging.getLogger("websockets").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.list_devices:
        from translator.config import Settings
        audio = AudioIO(Settings(api_key=""))
        audio.list_devices()
        audio.close()
        return 0

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY topilmadi. Loyiha papkasida .env fayl yarating:\n"
              "  GEMINI_API_KEY=kalitingiz")
        return 1

    settings = settings_from_args(args, api_key)
    audio = AudioIO(settings)
    try:
        asyncio.run(amain(settings, audio))
    except KeyboardInterrupt:
        print("\nTo'xtatildi.")
    except Exception as exc:
        logging.error("Xato: %s: %s", type(exc).__name__, exc)
        if args.debug:
            raise
        return 1
    finally:
        audio.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
