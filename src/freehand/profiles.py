"""Personal, versioned assistant profiles and explicit per-folder defaults."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from freehand import session
from freehand.runtime import auth

EFFORTS = ("", "none", "minimal", "low", "medium", "high", "xhigh", "max")


def path() -> Path:
    return auth.home() / "profiles.json"


def read() -> dict:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
        if (isinstance(data, dict) and type(data.get("revision")) is int
                and all(isinstance(data.get(field), dict) for field in ("items", "projects"))
                and all(isinstance(item, dict) and isinstance(item.get("template"), str)
                        for item in data["items"].values())):
            return data
    except FileNotFoundError:
        return {"revision": 0, "items": {}, "projects": {}}
    except (OSError, ValueError):
        pass
    raise session.SettingsError(f"Cannot read {path()}. Check the profiles file.")


def checked(value: Any, limit: int = 64) -> str:
    if not isinstance(value, str) or len(value) > limit or (value and not value.isprintable()):
        raise session.SettingsError("Invalid profile name or model.")
    return value.strip()


def selection(cwd: Path | None, name: str | None = None) -> tuple[str | None, dict]:
    if name == "" or (cwd is None and name is None):
        return None, {}
    data = read()
    if name is None and cwd is not None:
        name = data["projects"].get(str(cwd.resolve()))
    if name is None:
        return None, {}
    item = data["items"].get(checked(name))
    if not item:
        raise session.SettingsError("Unknown assistant profile. Select a saved profile or use the global settings.")
    return item["template"], {key: item[key] for key in ("model", "reasoning_effort") if item.get(key)}


def overview(cwd: Path | None) -> dict:
    data = read()
    return {"selected": data["projects"].get(str(cwd.resolve()), "") if cwd else "",
            "items": [{"name": name, "model": item.get("model"), "reasoning_effort": item.get("reasoning_effort")}
                      for name, item in data["items"].items()]}


def update(change: dict, project: Path | None) -> dict:
    name = checked(change.get("name"))
    operation = change.get("operation")
    with session._settings_lock():
        data = read()
        if change.get("revision") != data["revision"]:
            raise session.SettingsError("Profiles changed elsewhere. Reopen the library before saving.")
        items, projects = data["items"], data["projects"]
        if operation == "assign" and project and (not name or name in items):
            if name:
                projects[str(project.resolve())] = name
            else:
                projects.pop(str(project.resolve()), None)
        elif operation == "delete" and name in items:
            del items[name]
            data["projects"] = {folder: value for folder, value in projects.items() if value != name}
        elif operation == "save" and name:
            template = change.get("template")
            effort = change.get("reasoning_effort", "")
            if not isinstance(template, str) or effort not in EFFORTS:
                raise session.SettingsError("Invalid template or reasoning effort.")
            item = {"template": session.prompt_template(template), "model": checked(change.get("model", ""), 256),
                    "reasoning_effort": effort, "updated": int(time.time())}
            previous = items.get(name)
            if previous:
                history = previous.pop("history", [])
                item["history"] = [previous, *history[:9]]
            items[name] = item
        else:
            raise session.SettingsError("Select a project or enter a valid profile name.")
        data["revision"] += 1
        if len(items) > 100 or len(json.dumps(data, ensure_ascii=False).encode()) > 16 * 1024 * 1024:
            raise session.SettingsError("The profile library is full. Export and remove unused profiles.")
        session._atomic_write_json(path(), data)
        return data
