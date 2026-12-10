"""tools/release/compare_packages.py: what a later build installs and ships against an earlier one."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "aios_compare_packages", ROOT / "tools" / "release" / "compare_packages.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(root: Path, app_files: list[str], engine_files: list[str]) -> Path:
    for name in app_files:
        (root / "app" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "app" / name).write_text("x")
    manifest = root / "pkg" / "build" / "out" / "llama" / "manifest-cpu.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"files": [{"name": n} for n in engine_files]}))
    return root


def run(tool: ModuleType, before: Path, after: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "x",
            str(before / "pkg"),
            str(after / "pkg"),
            "--unpacked",
            str(before / "app"),
            str(after / "app"),
        ],
    )
    return int(tool.main())


def test_a_build_that_only_adds_passes(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = build(
        tmp_path / "b", ["AIOS.exe", "resources/backend/backend.exe"], ["llama-server.exe"]
    )
    after = build(
        tmp_path / "a",
        ["AIOS.exe", "resources/backend/backend.exe", "resources/new.txt"],
        ["llama-server.exe"],
    )
    assert run(tool, before, after, monkeypatch) == 0


def test_a_lost_file_or_engine_change_fails(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = build(
        tmp_path / "b",
        ["AIOS.exe", "resources/whisper/cpu/whisper-server.exe"],
        ["llama-server.exe", "ggml.dll"],
    )
    after = build(tmp_path / "a", ["AIOS.exe"], ["llama-server.exe"])
    assert run(tool, before, after, monkeypatch) == 1
