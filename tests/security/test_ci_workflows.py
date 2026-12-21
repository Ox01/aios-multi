"""Rules for the GitHub workflow files and the branch ruleset (supply chain, B-02).

- Every action is pinned to a full commit SHA, so a moved or hijacked tag cannot run in CI or in
  the release job (which holds the signing secrets). Dependabot keeps the pins current.
- Every job has a time limit, so a hung engine or model test cannot run for GitHub's six hours.
  A job that calls a reusable workflow cannot have one (GitHub refuses it): the jobs it calls do.
- Every check the ruleset requires (tools/github/main-ruleset.json) is a job CI really runs.
  A renamed job would otherwise leave a required check that never reports, and no pull request
  could merge.
- nightly-alert waits for every other CI job, so any failed nightly run reaches it.
"""

import itertools
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
RULESET = ROOT / "tools" / "github" / "main-ruleset.json"
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def _load(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text("utf-8"))
    assert isinstance(data, dict), path.name
    return data


def _jobs(path: Path) -> dict[str, dict[str, Any]]:
    return _load(path)["jobs"]


def _triggers(path: Path) -> Any:
    data = _load(path)
    return data.get("on", data.get(True))  # YAML 1.1 reads the key `on` as True


def _uses(job: dict[str, Any]) -> list[str]:
    found = [job["uses"]] if "uses" in job else []  # a reusable workflow
    found += [step["uses"] for step in job.get("steps", []) if "uses" in step]
    return found


def check_contexts(job_id: str, job: dict[str, Any]) -> list[str]:
    """The check names GitHub shows for a job: its name, then its matrix values in brackets. A job
    that calls a reusable workflow shows each called job as "<caller> / <called job>". A part
    written as an expression (``${{ matrix.engine }}``) can be any text there."""
    name = job.get("name", job_id)
    called = job.get("uses", "")
    if called.startswith("./.github/workflows/"):
        inner = _jobs(ROOT / called.removeprefix("./"))
        return [
            f"{name} / {c}"
            for inner_id, inner_job in inner.items()
            for c in check_contexts(inner_id, inner_job)
        ]
    matrix = job.get("strategy", {}).get("matrix", {})
    axes = [v for k, v in matrix.items() if k not in ("include", "exclude") and isinstance(v, list)]
    if not axes or "${{ matrix." in name:  # a name that uses the matrix gets no values appended
        return [name]
    return [f"{name} ({', '.join(str(v) for v in combo)})" for combo in itertools.product(*axes)]


def _reports(context: str, check: str) -> bool:
    """True if a job whose check name is ``context`` reports ``check``: an expression in it stands
    for any text (a matrix computed while the run starts, such as each target's engine builds)."""
    parts = re.split(r"\$\{\{.*?\}\}", context)
    return re.fullmatch(".+".join(re.escape(p) for p in parts), check) is not None


def test_there_are_workflows() -> None:
    assert WORKFLOWS


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_commit(path: Path) -> None:
    loose = [
        f"{job_id}: {uses}"
        for job_id, job in _jobs(path).items()
        for uses in _uses(job)
        if not uses.startswith(("./", "docker://")) and not PINNED.match(uses)
    ]
    assert not loose, f"pin these to a full commit SHA, with the version as a comment: {loose}"


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_job_has_a_time_limit(path: Path) -> None:
    missing = [
        job_id
        for job_id, job in _jobs(path).items()
        if "timeout-minutes" not in job and "uses" not in job  # a caller: its called jobs have one
    ]
    assert not missing, f"add timeout-minutes to: {missing}"


def test_every_required_check_is_a_ci_job() -> None:
    ruleset = json.loads(RULESET.read_text("utf-8"))
    required = {
        check["context"]
        for rule in ruleset["rules"]
        if rule["type"] == "required_status_checks"
        for check in rule["parameters"]["required_status_checks"]
    }
    produced = {
        context
        for path in WORKFLOWS
        if "pull_request" in _triggers(path)
        for job_id, job in _jobs(path).items()
        for context in check_contexts(job_id, job)
    }
    never_reported = sorted(r for r in required if not any(_reports(c, r) for c in produced))
    assert not never_reported, (
        f"required by tools/github/main-ruleset.json but no pull-request job reports them: "
        f"{never_reported}. Rename them there too, then re-apply the ruleset "
        "(tools/github/apply-main-ruleset.ps1)."
    )


def test_nightly_alert_waits_for_every_ci_job() -> None:
    jobs = _jobs(ROOT / ".github" / "workflows" / "ci.yml")
    others = set(jobs) - {"nightly-alert"}
    assert set(jobs["nightly-alert"]["needs"]) == others


def test_check_contexts_follow_github_naming() -> None:
    job = {"strategy": {"matrix": {"os": ["ubuntu-latest", "windows-latest"]}}}
    assert check_contexts("py-unit", job) == ["py-unit (ubuntu-latest)", "py-unit (windows-latest)"]
    assert check_contexts("audit", {}) == ["audit"]


def test_reusable_workflow_checks_are_named_after_the_caller() -> None:
    caller = {"name": "win-x64 engines", "uses": "./.github/workflows/engines.yml"}
    contexts = check_contexts("engines-win-x64", caller)
    assert any(_reports(c, "win-x64 engines / llama cpu") for c in contexts)
    assert not any(_reports(c, "macos-arm64 engines / llama cpu") for c in contexts)
