"""Minimal .env o'quvchi (qo'shimcha kutubxonasiz)."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path | None = None) -> bool:
    """`.env` faylidagi KEY=VALUE juftliklarini os.environ ga yuklaydi.

    Mavjud muhit o'zgaruvchilarini o'zgartirmaydi.
    Fayl topilsa True qaytaradi.
    """
    env_file = path or PROJECT_ROOT / ".env"
    if not env_file.is_file():
        return False

    # utf-8-sig: Windows Notepad qo'shadigan BOM belgisini olib tashlaydi
    for raw in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)
    return True
