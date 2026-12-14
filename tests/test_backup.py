import json
from zipfile import ZipFile

from freehand import backup, cli, session, workbench_state


def test_backup_and_recovery(isolated_home, tmp_path, monkeypatch):
    session.write_settings({"theme": "light", "model": "chosen", "mcp_servers": {}, "request_extra": {}})
    workbench_state.patch({"freehand.appearance": '{"language":"ru"}', "freehand.drafts": "{}"})
    session.save_prompt("Hello")
    chat = session.create(tmp_path, interactive=True)
    session._atomic_write_json(chat / "messages.json", [{"time": 5, "text": "message"}])
    (isolated_home / "knowledge").mkdir()
    (isolated_home / "knowledge" / "notes.md").write_text("my notes")
    (isolated_home / "knowledge" / "alias.md").symlink_to(chat / "prompt.md")
    archive = tmp_path / "saved.zip"
    assert cli.main(["backup", str(archive)]) == 0
    assert cli.main(["backup", str(archive)]) == 2
    with ZipFile(archive) as saved:
        assert "auth.json" not in saved.namelist()
        assert "knowledge/alias.md" not in saved.namelist()
        assert json.loads(saved.read("config.json")) == {"theme": "light", "model": "chosen"}
    new = tmp_path / "new"
    assert cli.main(["backup", str(archive), "--restore", str(new)]) == 0
    assert cli.main(["backup", str(archive), "--restore", str(new)]) == 2
    monkeypatch.setenv("FREEHAND_HOME", str(new))
    assert session.read_settings()["theme"] == "light"
    assert session.read_prompt() == "Hello"
    assert (new / "knowledge" / "notes.md").read_text() == "my notes"
    assert workbench_state.read() == {"freehand.appearance": '{"language":"ru"}'}
    info = session.all_sessions()[0]
    assert info["id"] == chat.name and info["project"] is None
    assert info["cwd"] == str(new / "workspaces" / chat.name)
    assert (info["path"] / "messages.json").read_bytes() == (chat / "messages.json").read_bytes()


def test_invalid_archive_leaves_no_recovered_home(tmp_path):
    archive = tmp_path / "unexpected.zip"
    with ZipFile(archive, "w") as saved:
        saved.writestr("manifest.json", json.dumps({"format": backup.FORMAT}))
        saved.writestr("knowledge/../other.md", "bad")
    new = tmp_path / "new"
    assert cli.main(["backup", str(archive), "--restore", str(new)]) == 2
    assert not new.exists()
