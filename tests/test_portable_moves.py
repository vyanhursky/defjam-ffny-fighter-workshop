"""Inspect portable moves using the selected runtime's capability manifest."""

import base64
import json
from pathlib import Path

import pytest

from defjam_caf import portable_moves
from defjam_caf.cli import main
from defjam_caf.container import SaveError


def test_exports_only_the_component_that_the_runtime_inspected(tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    scripts = runtime / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "fighter-contract.py").touch()
    manifest = scripts / "fighter-contract.json"
    manifest.write_text(
        json.dumps({"api": 1, "recipe_format": "caf-fighter-1", "commands": ["inspect-workshop-moves"]})
    )
    data, workspace = tmp_path / "data", tmp_path / "workspace"
    (data / "extracted").mkdir(parents=True)
    (data / "untouched").write_bytes(b"profile")
    project = tmp_path / "example.ffnyfighter"
    original = json.dumps({"move_pack": base64.b64encode(b"invented").decode()}).encode()
    project.write_bytes(original)
    destination = tmp_path / "export.ffnymoves"
    calls = []

    def receipt(runtime_path, arguments, staging, work):
        assert runtime_path == runtime and work == workspace
        assert Path(staging).is_dir()
        assert Path(arguments[-1]).read_bytes() == b"invented"
        assert Path(arguments[-1]).parent == Path(staging)
        calls.append(arguments[:-1])
        return {"ok": True, "schema": "workshop-moves-1", "runtime_ready": False, "native_compilation": False}

    monkeypatch.setattr(portable_moves, "contract", receipt)
    args = [
        "inspect-moves",
        str(project),
        "--runtime",
        str(runtime),
        "--data",
        str(data),
        "--workspace",
        str(workspace),
        "--out",
        str(destination),
    ]
    assert main(args) == 0
    assert calls == [["inspect-workshop-moves", "--game", str(data / "extracted"), "--portable-moves"]]
    assert destination.read_bytes() == b"invented"
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2 and destination.read_bytes() == b"invented"
    assert (data / "untouched").read_bytes() == b"profile"
    assert project.read_bytes() == original
    assert not list(workspace.iterdir())


def test_rejects_project_without_valid_portable_component(tmp_path):
    project = tmp_path / "bad.ffnyfighter"
    project.write_text('{"move_pack":"not base64"}')
    with pytest.raises(SaveError, match="cannot be read"):
        portable_moves.portable_moves_bytes(project)
    project.write_text('{"vertex_count":3}')
    with pytest.raises(SaveError, match="no portable moves"):
        portable_moves.portable_moves_bytes(project)


def test_requires_the_requested_runtime_to_advertise_inspection(tmp_path):
    data = tmp_path / "data"
    (data / "extracted").mkdir(parents=True)
    component = tmp_path / "moves.bin"
    component.write_bytes(b"invented")
    with pytest.raises(SaveError, match="advertises portable moves inspection"):
        portable_moves.inspect_portable_moves(component, tmp_path / "old-runtime", data, tmp_path / "work")
