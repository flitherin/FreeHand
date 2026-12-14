"""Personal workbench features use isolated homes and offline providers."""
from __future__ import annotations

import pytest

from freehand import cli, profiles, session
import test_web_workbench as web
from test_workbench import create, get, post

client = web.client
chrome_page = web.chrome_page


def test_profile_versions_scopes_and_snapshots(client, tmp_path, monkeypatch):
    project = client.hub.cwd
    monkeypatch.chdir(project)
    change = dict(operation="save", name="Ревью", template="Check", model="test-model", reasoning_effort="low")
    assert post(client, "profiles", **change, revision=0)[0] == 200
    assert post(client, "profiles", **change, revision=0)[0] == 400
    assert post(client, "profiles", operation="assign", name="Ревью", folder=str(project), revision=1)[0] == 200
    assert profiles.selection(tmp_path) == (None, {})
    assert profiles.selection(project, "") == (None, {})
    assert get(client, "profiles")[1]["projects"][str(project)] == "Ревью"
    first = client.hub.controller(create(client))
    assert (first.dir / "prompt.md").read_text().startswith("Check")
    assert first.agent.cfg["model"] == "test-model"
    change["template"] = "Inspect"
    data = post(client, "profiles", **change, revision=2)[1]
    assert data["items"]["Ревью"]["history"][0]["template"] == "Check"
    assert (first.dir / "prompt.md").read_text().startswith("Check")
    assert (client.hub.controller(create(client)).dir / "prompt.md").read_text().startswith("Inspect")
    assert client.request("/api/sessions", {"profile": "missing"})[0] in (400, 409)
    monkeypatch.setattr(cli, "run_print", lambda task, cwd, overrides, *args, **kwargs:
                        (overrides["model"], kwargs["template"]))
    assert cli.main(["--profile", "Ревью", "--model", "custom", "-p", "task"]) == ("custom", "Inspect")
    assert cli.main(["--system-prompt", "Override", "-p", "task"]) == ("test-model", "Override")
    with pytest.raises(SystemExit):
        cli.main(["--profile", "Ревью", "--continue"])
    assert post(client, "profiles", operation="delete", name="Ревью", revision=3)[1]["projects"] == {}
    assert profiles.selection(project) == (None, {})
    assert session.read_prompt() == ""


def test_library_profiles(client, chrome_page):
    page = chrome_page
    web.start(page, client, create(client))
    page.eval("void openSettings('studio')")
    page.wait_for("Boolean(document.querySelector('.library-editor textarea'))")
    page.eval("document.querySelector('.library-editor .wb-row button').click()")
    page.eval("document.querySelector('.library-editor .ink').click()")
    page.wait_for("Boolean(view.overview.profiles?.items?.length)")
    page.wait_for("Boolean(document.querySelector('.library-editor .danger'))")
    page.eval("dialog.close(); newConversation()")
    page.wait_for("!$('assistant-profile').hidden && !view.session")
    page.eval("$('assistant-profile').click()")
    page.eval("document.querySelector('.pop .raw').click()")
    assert page.eval("$('assistant-profile').textContent") == "Developer"
    page.eval("void ensureSession()")
    page.wait_for("Boolean(view.state && view.session)")
    sid = page.eval("view.session")
    assert "Implement the requested change" in (client.hub.controller(sid).dir / "prompt.md").read_text()
    assert not page.exceptions
