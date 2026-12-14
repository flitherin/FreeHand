"""Personal workbench features use isolated homes and offline providers."""
from __future__ import annotations

import pytest

from freehand import cli, profiles, session, workbench_state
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


def test_text_files_and_documents(client, tmp_path):
    from freehand import usercommands
    sid = create(client)
    project = client.hub.cwd
    target = project / "file.txt"
    target.write_bytes(b"\xef\xbb\xbfhello\r\n")
    target.chmod(0o755)
    data = get(client, "edit-file", sid, path="file.txt")[1]
    assert data["text"] == "hello\n"
    change = dict(path="file.txt", text="updated\n", version=data["version"])
    assert post(client, "edit-file", sid, **change)[0] == 200
    assert target.read_bytes() == b"\xef\xbb\xbfupdated\r\n"
    assert target.stat().st_mode & 0o111
    assert post(client, "edit-file", sid, **change)[0] == 400
    (project / "other").symlink_to(target)
    assert get(client, "edit-file", sid, path="other")[0] == 403
    assert get(client, "edit-file", sid, path=tmp_path)[0] == 403
    assert post(client, "commands", name="../test", text="no")[0] == 400
    assert post(client, "commands", name="settings", text="no")[0] == 400
    assert post(client, "commands", name="explain", text="Explain $ARGUMENTS")[0] == 200
    assert usercommands.expand(project, "/explain code") == "Explain code"
    result = post(client, "knowledge", name="Записки", text="Декабрь и новый год")[1]
    assert get(client, "knowledge", q="запи ГОД")[1]["items"][0]["name"] == "Записки"
    assert post(client, "knowledge", name="Записки", text="overwrite")[0] == 400
    assert post(client, "knowledge", name="Записки", version=result["version"], delete=True)[0] == 200
    assert get(client, "knowledge")[1]["items"] == []


def test_edit_and_search_in_browser(client, chrome_page):
    page = chrome_page
    folder = client.hub.cwd / "source"
    folder.mkdir()
    target = folder / "test.py"
    target.write_text("def function(): pass")
    sid = create(client)
    web.start(page, client, sid)
    page.eval("freehandWorkbench.open('files')")
    page.wait_for("Boolean(document.querySelector('.branch-toggle'))")
    page.eval("document.querySelector('.branch-toggle').click()")
    page.wait_for("Boolean(document.querySelector('.file-branch .edit-source'))")
    page.eval("document.querySelector('.edit-source').click()")
    page.wait_for("Boolean(document.querySelector('.source-editor .t-k'))")
    page.eval("const editArea = document.querySelector('.source-editor textarea'); "
              "editArea.value='print(42)'; editArea.dispatchEvent(new Event('input')); "
              "document.querySelector('.source-editor .ink').click()")
    page.wait_for("document.querySelector('.source-editor .note').textContent === 'Saved'")
    assert target.read_text() == "print(42)"
    page.eval("document.querySelector('.source-editor').close()")
    post(client, "knowledge", name="Entry", text="Important text")
    page.eval("void openSettings('studio', null, 'knowledge')")
    page.wait_for("Boolean(document.querySelector('.library-results button'))")
    page.eval("document.querySelector('.library-results button').click()")
    page.wait_for("document.querySelector('.library-editor textarea').value === 'Important text'")
    page.eval("document.querySelector('.library-editor .settings-actions button:nth-child(2)').click()")
    page.wait_for("input.value === 'Important text'")
    assert client.hub.controller(sid).agent.meta["model_calls"] == 0
    assert not page.exceptions


def test_compare_is_explicit_tool_free_and_ordered(client, chrome_page):
    from fakes import FakeResponses, say
    def respond(body):
        return [say(body["model"] + " answer")]
    fake = FakeResponses([respond, respond])
    try:
        session.save_setting("api_base", fake.url)
        sid = create(client)
        page = chrome_page
        web.start(page, client, sid)
        assert post(client, "compare", models=["same", "same"], question="test")[0] == 400
        assert post(client, "compare", models=["a", "b"], question="test", scope="changed")[0] == 400
        assert not fake.requests
        page.eval("void freehandStudio.compare()")
        page.eval("document.querySelectorAll('.comparison input').forEach((node, index) => "
                  "node.value = 'model' + index); document.querySelector('.comparison textarea').value = 'test'; "
                  "document.querySelector('.comparison .ink').click()")
        page.wait_for("document.querySelectorAll('.comparison article').length === 2")
        assert page.eval("Array.from(document.querySelectorAll('.comparison pre'), node => node.textContent)") == [
            "model0 answer", "model1 answer"]
        assert len(fake.requests) == 2
        assert all(not request.get("tools") and len(request["input"]) == 1 for request in fake.requests)
        assert client.hub.controller(sid).agent.meta["model_calls"] == 0
        assert not page.exceptions
    finally:
        fake.close()


def test_organize_search_and_usage(client, chrome_page):
    sid = create(client)
    session._atomic_write_json(session.sessions_dir() / sid / "messages.json", [{"time": 1, "text": "Task"}])
    page = chrome_page
    web.start(page, client, sid)
    page.eval("void freehandStudio.organize(view.session, view.state)")
    page.eval("document.querySelectorAll('dialog input').forEach((node, index) => "
              "node.value = index ? '#review, review' : 'Backlog'); dialog.querySelector('form').requestSubmit()")
    page.wait_for("!dialog.open && view.state.folder === 'Backlog'")
    assert client.hub.search("#review")[0]["tags"] == ["review"]
    assert client.hub.search("backlog")[0]["id"] == sid
    assert page.eval("document.querySelector('.chat-folder summary').textContent") == "Backlog"
    page.eval("keep('freehand.alertUSD', 1); setState({...view.state, context_window: 128000, context_share: .5})")
    page.wait_for("$('context-meter').textContent === '50%'")
    page.eval("setState({...view.state, cost_usd: 1.23})")
    page.wait_for("$('context-meter').classList.contains('warning') && "
                  "$('toasts').textContent.includes('Conversation budget reached')")
    assert not page.exceptions


def test_russian_interface_preserves_user_data_and_color(client, chrome_page):
    page = chrome_page
    sid = create(client)
    workbench_state.patch({"freehand.appearance": '{"language":"en"}'})
    session.set_title(client.hub.controller(sid).dir, "Save")
    web.start(page, client, sid)
    page.eval("setInput('Settings'); void openSettings('appearance')")
    page.wait_for("Boolean(document.querySelector('select[aria-label=Language]'))")
    assert page.eval("document.querySelector('select[aria-label=Font]').value") == "system"
    page.eval("const locale = document.querySelector('select[aria-label=Language]'); locale.value='ru'; "
              "locale.dispatchEvent(new Event('change'))")
    page.wait_for("$('settings').textContent === 'Настройки' && document.documentElement.lang === 'ru'")
    assert page.eval("$('title').textContent") == "Save"
    assert page.eval("input.value") == "Settings"
    page.wait_for("Boolean(document.querySelector('select[aria-label=Язык]'))")
    page.eval("const color = document.querySelector('input[type=color]'); color.value='#1267a2'; "
              "color.dispatchEvent(new Event('input')); freehandStorage.flush()")
    page.eval("dialog.close(); commandPalette(); const queryField = document.querySelector('.palette-search'); "
              "queryField.value='сравнить'; queryField.dispatchEvent(new Event('input'))")
    page.wait_for("$('dialog').textContent.includes('Сравнить модели')")
    page.eval("queryField.value='изменить системный промпт'; queryField.dispatchEvent(new Event('input'))")
    page.wait_for("dialog.querySelector('.palette-option .name')?.textContent === '/prompt'")
    page.eval("dialog.close()")
    web.start(page, client, sid)
    page.wait_for("$('settings').textContent === 'Настройки'")
    assert page.eval("document.documentElement.style.getPropertyValue('--custom-accent')") == "#1267a2"
    page.eval("void openSettings('studio')")
    page.wait_for("dialog.textContent.includes('База знаний') && !!dialog.querySelector('.library-editor textarea')")
    assert page.eval("[...dialog.querySelectorAll('.library-editor .wb-field > span')].every(label => "
                     "label.getBoundingClientRect().bottom <= label.nextElementSibling.getBoundingClientRect().top)")
    page.set_viewport(390, 780)
    assert page.eval("dialog.scrollWidth <= dialog.clientWidth")
    page.eval("dialog.querySelector('[data-tab=appearance]').click()")
    page.wait_for("Boolean(dialog.querySelector('select[aria-label=Шрифт]'))")
    assert page.eval("[...dialog.querySelectorAll('[data-section=appearance] .card .what')].every(label => "
                     "label.clientWidth >= 180)")
    assert page.eval("dialog.scrollWidth <= dialog.clientWidth")
    page.eval("freehandLanguage('zh')")
    page.wait_for("$('settings').textContent === '设置'")
    page.eval("freehandLanguage('en')")
    page.wait_for("$('settings').textContent === 'Settings'")
    assert not page.exceptions
