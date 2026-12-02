"""This machine's paths, from config/local.toml (environment variables override: SBP_BOOK_INBOX, SBP_SELFMADE,
SBP_KOODO_LIBRARY, SBP_EPUBCHECK, SBP_JAVA)."""
import os
import shutil
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_CONF = tomllib.loads((ROOT / "config" / "local.toml").read_text(encoding="utf-8"))


def _path(section, key, env):
    v = os.environ.get(env) or _CONF.get(section, {}).get(key, "")
    p = Path(v)
    return p if p.is_absolute() else ROOT / p


BOOK_INBOX = _path("paths", "book_inbox", "SBP_BOOK_INBOX")
SELFMADE = _path("paths", "selfmade", "SBP_SELFMADE")
KOODO_LIBRARY = _path("paths", "koodo_library", "SBP_KOODO_LIBRARY")
EPUBCHECK = _path("tools", "epubcheck", "SBP_EPUBCHECK")
_java = _path("tools", "java", "SBP_JAVA")
JAVA = str(_java) if _java.exists() else (shutil.which("java") or "java")
