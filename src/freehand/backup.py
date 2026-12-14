"""Portable, private archives of conversations and personal preferences."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from freehand import session, workbench_state
from freehand.runtime import auth

PREFERENCES = {"model", "provider", "reasoning_effort", "theme", "web_theme", "notify", "show_thinking",
               "editor_mode", "mouse", "progress_updates", "next_question", "session_titles", "compaction"}
INTERFACE = {"freehand." + key for key in ("appearance", "keybindings", "alertUSD", "favoritesByConnection",
                                           "favoriteModels", "recentByConnection", "sideWidth", "codeWrap")}
CHAT = {"session.json", "messages.json", "prompt.md", "transcript.json", ".state/meta.json", "log/journal.jsonl"}
PERSONAL = {"system-prompt.md", "profiles.json"}
FORMAT = "freehand-backup-1"


def allowed(name: str) -> bool:
    parts = name.split("/")
    if any(part in ("", ".", "..") or "\\" in part or not part.isprintable() for part in parts):
        return False
    if name in PERSONAL or name in ("config.json", "appearance.json", "manifest.json"):
        return True
    if len(parts) == 2 and parts[0] in ("knowledge", "commands"):
        return parts[1].endswith(".md")
    if len(parts) < 3 or parts[0] != "sessions" or not re.fullmatch(r"[a-zA-Z0-9_.-]+", parts[1]):
        return False
    return ("/".join(parts[2:]) in CHAT | {"config.json"}
            or len(parts) == 4 and parts[2] == "images" and Path(name).suffix in (".png", ".jpg", ".gif", ".webp"))


def preferences(data: dict) -> dict:
    return {key: value for key, value in data.items() if key in PREFERENCES}


def write(archive: ZipFile) -> int:
    from freehand.workbench import locked
    root = auth.home()
    archive.writestr("manifest.json", json.dumps({"format": FORMAT}))
    archive.writestr("config.json", json.dumps(preferences(session.read_settings())))
    state = {key: value for key, value in workbench_state.read().items() if key in INTERFACE}
    archive.writestr("appearance.json", json.dumps(state))

    def add(path: Path) -> None:
        name = path.relative_to(root).as_posix()
        if path.is_file() and path.resolve() == path.absolute() and allowed(name):
            archive.write(path, name)

    for name in PERSONAL:
        add(root / name)
    for folder in ("commands", "knowledge"):
        for path in (root / folder).glob("*.md"):
            add(path)
    count = 0
    for directory in session.sessions_dir().glob("*"):
        if directory.resolve() != directory.absolute() or not (directory / "session.json").is_file():
            continue
        if locked(directory):
            raise ValueError("Wait for running conversations to finish before backing up.")
        config = directory / "config.json"
        if config.is_symlink() or not allowed(config.relative_to(root).as_posix()):
            raise ValueError("Unsupported session folder.")
        archive.writestr(config.relative_to(root).as_posix(),
                         json.dumps(preferences(json.loads(config.read_text(encoding="utf-8")))))
        for name in CHAT:
            add(directory / name)
        for image in (directory / "images").glob("*"):
            add(image)
        count += 1
    return count


def create(target: Path) -> int:
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "backup.zip"
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            count = write(archive)
        path.chmod(0o600)
        os.link(path, target)
        return count


def restore(source: Path, target: Path) -> int:
    if target.exists() or target.is_symlink():
        raise ValueError("Choose a new, unused directory for recovery.")
    with ZipFile(source) as archive, tempfile.TemporaryDirectory(dir=target.parent) as temp:
        names = archive.namelist()
        if (len(set(names)) != len(names) or not all(allowed(name) for name in names)
                or "manifest.json" not in names or archive.getinfo("manifest.json").file_size > 1024
                or json.loads(archive.read("manifest.json")) != {"format": FORMAT}):
            raise ValueError("Invalid Freehand archive.")
        root = Path(temp) / "recovered"
        root.mkdir(mode=0o700)
        for name in names:
            if name == "manifest.json":
                continue
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as member, path.open("xb") as output:
                shutil.copyfileobj(member, output)
        config = root / "config.json"
        session._atomic_write_json(config, preferences(json.loads(config.read_text(encoding="utf-8"))))
        interface = root / "appearance.json"
        state = json.loads(interface.read_text(encoding="utf-8"))
        interface.unlink()
        workbench_state.initialize(root, {key: value for key, value in state.items() if key in INTERFACE})
        count = 0
        for directory in (root / "sessions").glob("*"):
            record = directory / "session.json"
            info = json.loads(record.read_text(encoding="utf-8"))
            workspace = target.resolve() / "workspaces" / directory.name
            (root / "workspaces" / directory.name).mkdir(parents=True)
            info.update(id=directory.name, cwd=str(workspace), project=None)
            info.pop("worktree", None)
            session._atomic_write_json(record, info)
            config = directory / "config.json"
            values = preferences(json.loads(config.read_text(encoding="utf-8")))
            values.update(workdir=str(workspace), project_instructions=False)
            session._atomic_write_json(config, values)
            count += 1
        root.rename(target)
        return count
