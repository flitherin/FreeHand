"""System prompts belong to the person and are snapshotted once per conversation."""
from __future__ import annotations

import io
from pathlib import Path
import sys

import pytest

from fakes import FakeResponses, say
from freehand import cli, session
from repl_driver import Driver, wait_until


def test_custom_prompt_is_personal_and_only_new_sessions_pick_up_changes(tmp_path, isolated_home):
    default = session.PROMPT.read_text(encoding="utf-8")
    (tmp_path / "system-prompt.md").write_text("From the project")
    session.set_trust(tmp_path, True)
    assert session.base_prompt() == default
    template = 'До\n{default_prompt}\nПосле {"key": "value"}'
    session.save_prompt(template)
    assert (isolated_home / "system-prompt.md").read_text(encoding="utf-8") == template
    effective = template.replace("{default_prompt}", default)
    first = session.create(tmp_path, interactive=True, web=True)
    expected = effective + session.DISPLAY_NOTE + session.INTERACTIVE_NOTE
    assert (first / "prompt.md").read_text() == expected
    assert "После" not in (first / "config.json").read_text()
    session.save_prompt("Replacement")
    second = session.create(tmp_path, interactive=False)
    assert (second / "prompt.md").read_text() == "Replacement"
    session.prompt_path().write_bytes(b"\xff")
    branch = session.fork(first)
    assert (branch / "prompt.md").read_text() == (first / "prompt.md").read_text() == expected
    session.save_prompt(" \t\n")
    assert not session.prompt_path().exists()
    assert session.base_prompt() == default


def test_headless_prompt_reaches_model_and_resume_keeps_the_snapshot(tmp_path, monkeypatch):
    server = FakeResponses([[say("done")] for _ in range(4)])
    try:
        monkeypatch.chdir(tmp_path)
        session.save_setting("api_base", server.url)
        session.save_prompt("Personal {transcript_path} {image_part}")
        assert cli.main(["-p", "first"]) == 0
        directory = session.for_cwd(tmp_path, interactive_only=False)[0]["path"]
        instructions = server.requests[0]["instructions"]
        assert instructions.startswith(f"Personal {directory / 'transcript.json'} ")
        assert "{image_part}" not in instructions
        session.save_prompt("New default")
        assert cli.main(["-c", "-p", "resume"]) == 0
        assert server.requests[1]["instructions"] == instructions
        assert cli.main(["--system-prompt", "One run", "-p", "second"]) == 0
        assert server.requests[2]["instructions"] == "One run"
        source = tmp_path / "custom rules.md"
        source.write_text("For one run\n{default_prompt}")
        assert cli.main(["--system-prompt-file", str(source), "-p", "third"]) == 0
        assert server.requests[3]["instructions"].startswith("For one run\nYou are a coding agent.")
        assert session.read_prompt() == "New default"
    finally:
        server.close()


def test_prompt_cli_import_preview_export_and_reset(tmp_path, monkeypatch, capsys):
    source = tmp_path / "rules.md"
    source.write_text("\ufeff{default_prompt}\r\nПривет\n", encoding="utf-8")
    assert cli.main(["prompt", "--set", str(source)]) == 0
    capsys.readouterr()
    assert cli.main(["prompt", "--raw"]) == 0
    assert capsys.readouterr().out == "{default_prompt}\nПривет\n"
    assert cli.main(["prompt"]) == 0
    assert capsys.readouterr().out == session.PROMPT.read_text() + "\nПривет\n"
    monkeypatch.setattr(sys, "stdin", io.StringIO("Use concise answers."))
    assert cli.main(["prompt", "--set", "-"]) == 0
    assert session.read_prompt() == "Use concise answers."
    assert cli.main(["prompt", "--set", str(tmp_path / "missing")]) == 2
    assert session.read_prompt() == "Use concise answers."
    assert cli.main(["prompt", "--reset"]) == 0
    assert not session.prompt_path().exists()


@pytest.mark.parametrize("invalid", [b"\xff", b"\0", b"x" * (session.PROMPT_LIMIT + 1), b"{default_prompt}" * 2])
def test_bad_template_never_overwrites_a_good_one_or_creates_a_partial_session(tmp_path, invalid, capsys):
    path = tmp_path / "bad.md"
    path.write_bytes(invalid)
    session.save_prompt("Keep me")
    assert cli.main(["prompt", "--set", str(path)]) == 2
    assert session.read_prompt() == "Keep me"
    session.prompt_path().write_bytes(invalid)
    assert cli.main(["-p", "task"]) == 2
    assert str(session.prompt_path()) in capsys.readouterr().err
    assert not list(session.sessions_dir().glob("*"))
    assert cli.main(["prompt", "--reset"]) == 0


def test_prompt_overrides_do_not_silently_change_existing_sessions():
    with pytest.raises(SystemExit, match="2"):
        cli.main(["--system-prompt", "new prompt", "--resume", "abc", "-p", "question"])
    with pytest.raises(SystemExit, match="2"):
        cli.main(["-p", "question", "--system-prompt", "custom", "--system-prompt-file", "rules.md"])


def test_prompt_editor_only_applies_after_new(tmp_path, monkeypatch):
    def edit(argv):
        assert argv[:-1] == ["my-editor", "--wait"]
        draft = Path(argv[-1])
        assert draft.read_text().startswith("{default_prompt}")
        draft.write_text("Custom rules")
        return 0

    monkeypatch.setenv("VISUAL", "my-editor --wait")
    monkeypatch.setattr(cli.subprocess, "call", edit)
    session.save_setting("api_base", "http://127.0.0.1:1/v1")
    original = session.create(tmp_path, interactive=True)
    driver = Driver(original, tmp_path)
    try:
        driver.send("/prompt\r")
        wait_until(lambda: session.read_prompt() == "Custom rules", what="prompt saved")
        assert driver.app.agent.prompt.startswith("You are a coding agent.")
        driver.send("/new\r")
        wait_until(lambda: driver.app.agent.prompt.startswith("Custom rules"), what="new session")
        assert driver.app.dir != original
        assert driver.app.agent.meta["model_calls"] == 0
    finally:
        driver.quit()


def test_editor_failure_or_concurrent_save_preserves_saved_template(monkeypatch, isolated_home, capsys):
    def edit(argv):
        Path(argv[-1]).write_text("Draft")
        session.save_prompt("Another window")
        return 0

    session.save_prompt("Initial")
    monkeypatch.setattr(cli.subprocess, "call", lambda argv: 1)
    assert cli.main(["prompt", "--edit"]) == 2
    assert session.read_prompt() == "Initial"
    monkeypatch.setattr(cli.subprocess, "call", edit)
    assert cli.main(["prompt", "--edit"]) == 2
    assert session.read_prompt() == "Another window"
    saved, = isolated_home.glob("prompt-draft-*.md")
    assert saved.read_text() == "Draft" and str(saved) in capsys.readouterr().err
