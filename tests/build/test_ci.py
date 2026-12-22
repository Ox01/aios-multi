"""CI covers the build targets (ADR 0022), and the required checks name jobs that exist.

ci.yml calls .github/workflows/engines.yml and package.yml once per target, as jobs named
"<target> engines" and "<target> package". Read as text: no YAML parser is a dependency.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
CI = (WORKFLOWS / "ci.yml").read_text("utf-8")
# Every workflow that runs per-target jobs (macOS runs in its own workflow, ADR 0022).
TARGET_WORKFLOWS = CI + (WORKFLOWS / "macos.yml").read_text("utf-8")
RULESET = json.loads((ROOT / "tools" / "github" / "main-ruleset.json").read_text("utf-8"))
JOB = re.compile(
    r"^  [\w-]+:(?: +#.*)?\n    name: (\S+) (engines|package)\n    (?:needs: .*\n    )?(?:if: .*\n    )?uses: (\S+)",
    re.M,
)


@pytest.fixture(scope="module")
def targets() -> ModuleType:
    spec = importlib.util.spec_from_file_location("aios_build_targets", ROOT / "build/targets.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def target_jobs() -> set[tuple[str, str]]:
    found = set()
    for target, kind, uses in JOB.findall(TARGET_WORKFLOWS):
        assert uses == f"./.github/workflows/{kind}.yml", (target, kind, uses)
        found.add((target, kind))
    return found


def test_every_target_job_names_a_known_target(targets: ModuleType) -> None:
    known = set(targets.load())
    jobs = target_jobs()
    assert jobs, "no per-target jobs found in ci.yml"
    assert {target for target, _ in jobs} <= known


def test_every_shipped_target_is_built_and_packaged_in_ci(targets: ModuleType) -> None:
    jobs = target_jobs()
    for t in targets.load().values():
        if t.shipped:
            assert (t.id, "engines") in jobs and (t.id, "package") in jobs, t.id


def test_required_checks_name_jobs_that_exist() -> None:
    jobs = target_jobs()
    rules = [r for r in RULESET["rules"] if r["type"] == "required_status_checks"]
    contexts = [c["context"] for r in rules for c in r["parameters"]["required_status_checks"]]
    for context in contexts:
        caller = context.split(" / ")[0]
        if " " in caller and not caller.endswith(")"):  # "<target> engines" or "<target> package"
            target, kind = caller.split(" ")
            assert (target, kind) in jobs, context
        else:  # a job of ci.yml itself, e.g. "py-unit (windows-latest)"
            assert re.search(rf"^  {re.escape(caller.split(' ')[0])}:", CI, re.M), context


def test_github_outputs(targets: ModuleType) -> None:
    outputs = targets.github_outputs(targets.by_id("win-x64"))
    assert outputs["runner"] == "windows-latest"
    assert outputs["exe_suffix"] == ".exe"
    assert outputs["sign"] == "azure"
    assert targets.github_outputs(targets.by_id("macos-arm64"))["sign"] == ""
    assert json.loads(outputs["variants"]) == ["cpu", "vulkan"]
    assert outputs["gpu"] == "vulkan"
    assert targets.github_outputs(targets.by_id("macos-arm64"))["gpu"] == "metal"
    assert targets.github_outputs(targets.by_id("linux-x64"))["exe_suffix"] == ""


def test_macos_ci_is_its_own_workflow_and_ci_ignores_labels(targets: ModuleType) -> None:
    """Labelling a pull request must not restart ci.yml (ADR 0022): only macos.yml listens."""
    assert not re.search(r"types: \[.*\blabeled\b", CI)  # ci.yml does not run on labelling
    assert not re.search(r"runs-on: macos", CI)  # and runs nothing on macOS
    assert ("macos-arm64", "engines") in target_jobs() and (
        "macos-arm64",
        "package",
    ) in target_jobs()


def test_release_builds_with_the_same_workflows_as_ci() -> None:
    """release.yml reuses engines.yml and package.yml (with signing on), so a release is built
    and tested exactly as CI builds it, and never by a copy of its own (ADR 0022)."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text("utf-8")
    assert "uses: ./.github/workflows/engines.yml" in release
    assert re.search(r"uses: ./.github/workflows/package.yml\n\s+with: \{[^}]*sign: true", release)
    assert "secrets: inherit" in release
    for own_build in ("build/engines/build.py", "build:llama", "build:whisper", "pyinstaller"):
        assert own_build not in release, own_build


def test_macos_cross_os_runs_only_after_the_mac_made_its_packages() -> None:
    """A macOS checks job GitHub cancelled for want of a runner made no packages: the jobs that
    open them must not run then, or they fail on a missing artefact (ADR 0022)."""
    macos = (WORKFLOWS / "macos.yml").read_text("utf-8")
    job = re.search(r"^  cross-os:\n(?:    .*\n|\s*\n)*?    if: (.*)$", macos, re.M)
    assert job is not None
    condition = job.group(1)
    assert "needs.checks.result == 'success'" in condition
    assert "needs.checks.result == 'failure'" in condition
    assert "!= 'skipped'" not in condition and "cancelled'" not in condition
