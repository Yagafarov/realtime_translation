"""Caption serveri: brauzer sahifasini beradi va matnni WebSocket orqali uzatadi.

Bitta port ikkala vazifani bajaradi:
    http://localhost:8765/     caption sahifasi
    ws://localhost:8765/ws     matn oqimi
"""

import json
import logging
import socket
from collections import deque
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import broadcast, serve

log = logging.getLogger("translator")

PAGE_PATH = Path(__file__).parent / "web" / "captions.html"
MAX_CURRENT_CHARS = 800


def local_ip() -> str:
    """Mahalliy tarmoqdagi IP manzil (boshqa qurilmalar ulanishi uchun)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))  # paket yuborilmaydi
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class CaptionServer:
    def __init__(self, port: int = 8765, lan: bool = False, lang: str = ""):
        self.port = port
        self.lan = lan
        self.lang = lang.upper()
        self.host = "0.0.0.0" if lan else "127.0.0.1"
        self._clients: set = set()
        self._lines: deque[str] = deque(maxlen=20)
        self._current = ""
        self._status = ""
        self._server = None
        self._html = ""

    @property
    def url(self) -> str:
        return f"http://{local_ip() if self.lan else 'localhost'}:{self.port}"

    async def start(self) -> None:
        self._html = PAGE_PATH.read_text(encoding="utf-8")
        self._server = await serve(
            self._handler, self.host, self.port,
            process_request=self._process_request,
        )
        log.info("Caption sahifasi: %s", self.url)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    # ---------------------------------------------------------------- HTTP/WS
    def _process_request(self, connection, request):
        path = request.path.split("?", 1)[0]
        if path == "/ws":
            return None  # WebSocket qo'l siqishuvini davom ettirish
        if path in ("/", "/index.html"):
            response = connection.respond(HTTPStatus.OK, self._html)
            del response.headers["Content-Type"]  # Headers qiymatni almashtirmaydi, qo'shadi
            response.headers["Content-Type"] = "text/html; charset=utf-8"
            response.headers["Cache-Control"] = "no-store"
            return response
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found\n")

    async def _handler(self, ws) -> None:
        self._clients.add(ws)
        try:
            await ws.send(json.dumps({
                "t": "init",
                "lines": list(self._lines),
                "current": self._current,
                "status": self._status,
                "lang": self.lang,
            }, ensure_ascii=False))
            async for _ in ws:  # mijozdan xabar kutilmaydi, faqat uzilishni kuzatamiz
                pass
        finally:
            self._clients.discard(ws)

    # ----------------------------------------------------------------- matn
    def publish(self, event: dict) -> None:
        """{"t": "text", "text": ...} | {"t": "end"} | {"t": "status", "text": ...}"""
        kind = event.get("t")
        if kind == "text":
            self._status = ""
            self._current = (self._current + event.get("text", ""))[-MAX_CURRENT_CHARS:]
        elif kind == "end":
            if self._current.strip():
                self._lines.append(self._current.strip())
            self._current = ""
        elif kind == "status":
            self._status = event.get("text", "")
        if self._clients:
            broadcast(set(self._clients), json.dumps(event, ensure_ascii=False))

    def clear(self) -> None:
        self._lines.clear()
        self._current = ""
        self._status = ""
        if self._clients:
            broadcast(set(self._clients), json.dumps({
                "t": "init",
                "lines": [],
                "current": "",
                "status": "",
                "lang": self.lang,
            }, ensure_ascii=False))
