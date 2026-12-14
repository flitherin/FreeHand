"""Local text documents for the human-operated workbench."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
import tempfile

from freehand import session, usercommands
from freehand.runtime import auth

LIMIT = 512 * 1024


def validate(text: str) -> bytes:
    if not isinstance(text, str) or "\0" in text or len(text.encode()) > LIMIT:
        raise ValueError("Use a UTF-8 text file up to 512 KiB.")
    return text.encode()


def read(path: Path) -> dict:
    if not path.is_file() or path.is_symlink():
        raise session.SettingsError("Choose a regular text file.")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    try:
        text = raw.decode("utf-8-sig")
        if len(raw) > LIMIT or "\0" in text:
            raise ValueError()
    except ValueError:
        raise session.SettingsError("Use a UTF-8 text file up to 512 KiB.") from None
    return {"text": text.replace("\r\n", "\n"), "version": hashlib.sha256(raw).hexdigest(),
            "bom": raw.startswith(b"\xef\xbb\xbf"), "crlf": b"\r\n" in raw}


def save(path: Path, data: dict, *, personal: bool = False) -> dict:
    with session._settings_lock():
        original = read(path) if path.exists() or path.is_symlink() else {}
        if not personal and not original or original.get("version") != data.get("version"):
            raise ValueError("File changed elsewhere. Copy your edits and reopen the file.")
        if personal and data.get("delete") is True and original:
            path.unlink()
            return {"deleted": True}
        raw = validate(data.get("text"))
        if personal and not raw.strip():
            raise ValueError("Enter some text first.")
        if original.get("crlf"):
            raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        if original.get("bom"):
            raw = b"\xef\xbb\xbf" + raw
        if len(raw) > LIMIT:
            raise ValueError("Use a UTF-8 text file up to 512 KiB.")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
        try:
            temp.write_bytes(raw)
            if original:
                temp.chmod(stat.S_IMODE(path.stat().st_mode) & 0o777)
                if read(path)["version"] != original["version"]:
                    raise ValueError("File changed elsewhere. Copy your edits and reopen the file.")
                os.replace(temp, path)
            else:
                os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        return read(path)


def folder(kind: str) -> Path:
    root = auth.home() / kind
    if kind not in ("knowledge", "commands") or root.is_symlink():
        raise session.SettingsError("Unknown library folder.")
    return root


def personal_path(kind: str, name: str) -> Path:
    if (not isinstance(name, str) or not name.strip() or name.strip() != name or not name.isprintable()
            or len(name) > 100 or name.startswith(".") or any(char in name for char in '/\\:*?"<>|')):
        raise session.SettingsError("Invalid document name.")
    if kind == "commands":
        from freehand import ui
        from freehand.server import PAGE_COMMANDS
        if not usercommands.NAME.fullmatch(name) or name in PAGE_COMMANDS or "/" + name in ui.COMMANDS:
            raise session.SettingsError("Choose an unused command name with lowercase letters, digits, - or _.")
    return folder(kind) / (name + ".md")


def library(kind: str, query: str) -> dict:
    terms = query.casefold().split()
    items = []
    for path in sorted(folder(kind).glob("*.md")):
        if path.is_symlink() or not path.is_file() or path.name.startswith("."):
            continue
        try:
            text = read(path)["text"]
        except (OSError, ValueError):
            continue
        haystack = (path.stem + "\n" + text).casefold()
        if all(word in haystack for word in terms):
            start = max(0, text.casefold().find(terms[0]) - 40) if terms else 0
            items.append({"name": path.stem, "snippet": text[start:start + 160]})
        if len(items) == 200:
            break
    return {"items": items}
