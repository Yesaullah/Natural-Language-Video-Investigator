import json

import pytest

from scripts import freeze_record as fr


def test_held_out_paths_are_refused():
    with pytest.raises(ValueError):
        fr.allowed("index/team-media/ac-02-skate-paris.webm")
    assert fr.allowed("index\\demo-extra\\inputs.json".replace("\\", "/")) == "index/demo-extra/inputs.json"


def test_a_changed_or_new_file_shows_up_as_a_difference():
    recorded = {"code_files": {"a.py": "1", "b.py": "2"}, "choice": {"x": 1}}
    current = {"code_files": {"a.py": "1", "b.py": "3", "c.py": "4"}, "choice": {"x": 1}}
    assert fr.differences(recorded, current) == ["code_files / b.py", "code_files / c.py"]
    assert fr.differences(recorded, recorded) == []


def test_tree_digest_changes_with_content_and_with_file_names(tmp_path):
    directory = tmp_path / "idx"
    directory.mkdir()
    (directory / "a.bin").write_bytes(b"one")
    first = fr.tree_digest(tmp_path, "idx")
    (directory / "a.bin").write_bytes(b"two")
    second = fr.tree_digest(tmp_path, "idx")
    (directory / "a.bin").rename(directory / "b.bin")
    third = fr.tree_digest(tmp_path, "idx")
    assert first["files"] == 1 and len({first["sha256"], second["sha256"], third["sha256"]}) == 3


def test_an_existing_record_is_not_overwritten(tmp_path):
    target = tmp_path / "record.json"
    target.write_text(json.dumps({}), encoding="utf-8")
    with pytest.raises(SystemExit):
        fr.write(tmp_path, "record.json", None)


def test_code_files_skip_uploaded_clips_and_caches(tmp_path):
    for name in ("app/server.py", "app/uploads/u1/x.py", "app/__pycache__/y.py", "vi/z.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    assert sorted(fr.code_files(tmp_path)) == ["app/server.py", "vi/z.py"]
