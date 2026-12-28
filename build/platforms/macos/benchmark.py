"""Measure the Metal engine's cache type and step size on a physical Mac (ADR 0023, D8).

    uv run --no-project --python 3.12 build/platforms/macos/benchmark.py

AIOS runs models on Metal with a q8_0 cache (-ctk/-ctv) and steps of 512 tokens (-b/-ub). Both were
chosen from measurements on Vulkan. This compares q8_0 with f16, and steps of 512, 2048 and 4096, on
the models AIOS offers. It changes nothing in AIOS or in this repository.

It builds llama-bench from the llama.cpp version AIOS pins, with the flags of its Metal engine, and
places the model as AIOS does (1 GiB of graphics memory left free, a context of 16,384 tokens). For
each setting it measures:

- reading a prompt of 4,096 tokens and writing 128 tokens (-p 4096 -n 128);
- the same with 12,288 tokens already in the conversation, where the cache type matters most;
- the memory the engine needs next to the model.

Every setting runs twice, the second time in reverse order, so a Mac that gets warmer does not favour
the settings that ran first.

Needs: the Xcode command line tools, cmake, ninja and uv (docs/development/macos.md, section 1).
Everything it makes is in build/out/: the report and the raw numbers in build/out/benchmark/, which
hold no names and no paths.
"""

import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "build" / "engines"), str(ROOT / "build")]
import targets  # noqa: E402  # build/targets.py

import build as engine_build  # noqa: E402  # build/engines/build.py: the same source and flags

CATALOGUE = ROOT / "services/backend/aios_backend/apps/models/catalogue_dev.json"
OUT = ROOT / "build" / "out" / "benchmark"
AIOS_MODELS = Path.home() / "Library" / "Application Support" / "AIOS" / "models"

GIB = 1024**3
CONTEXT, PROMPT, WRITE, LONG = 16384, 4096, 128, 12288
CARD_MARGIN_MIB = 1024  # as llama-server --fit leaves free on each device
CACHES, STEPS = ("q8_0", "f16"), (512, 2048, 4096)
TODAY = ("q8_0", 512)  # what AIOS uses on Metal now
#: Smaller differences than this are not worth a decision, however steady the numbers are.
NOISE = 0.03

Setting = tuple[str, int]
#: The four speeds of a setting: (what, tokens already in the conversation).
READ, WRITES, READ_LONG, WRITES_LONG = ("read", 0), ("write", 0), ("read", LONG), ("write", LONG)
SPEEDS = (READ, WRITES, READ_LONG, WRITES_LONG)


@dataclass(frozen=True)
class Model:
    name: str
    tier: str
    filename: str
    size: int
    min_ram_gb: int
    url: str = ""
    sha256: str = ""


@dataclass
class Result:
    """What was measured for one model and setting; one list of samples per pass."""

    speeds: dict[tuple[str, int], list[list[float]]] = field(default_factory=dict)
    memory_mib: float | None = None

    def add(self, key: tuple[str, int], samples: list[float]) -> None:
        self.speeds.setdefault(key, []).append(samples)

    def samples(self, key: tuple[str, int]) -> list[float]:
        return [s for run in self.speeds.get(key, []) for s in run]

    def spread(self, key: tuple[str, int]) -> float:
        """Half the range of the samples, as a share of their median."""
        s = self.samples(key)
        return (max(s) - min(s)) / 2 / median(s)


def text(*cmd: str) -> str:
    """The output of a small system tool; empty if it is not there or fails."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


# ---------------------------------------------------------------- this computer
def machine() -> tuple[str, int]:
    """A line for the report (nothing that names the person or the computer), and the memory."""
    if sys.platform != "darwin":
        return f"{platform.system()} {platform.machine()} (not a Mac: for trying the script)", 0
    ram = int(text("sysctl", "-n", "hw.memsize") or 0) // GIB
    cores = re.search(
        r"Total Number of Cores: (\d+)", text("system_profiler", "SPDisplaysDataType")
    )
    gpu = f", {cores.group(1)} graphics cores" if cores else ""
    chip = text("sysctl", "-n", "machdep.cpu.brand_string") or "unknown chip"
    return f"{chip}{gpu}, {ram} GB, macOS {text('sw_vers', '-productVersion')}", ram


def problems() -> list[str]:
    """Why numbers measured now would not be right for this Mac."""
    found = []
    if sys.platform != "darwin":
        return found
    if text("sysctl", "-n", "kern.hv_vmm_present") == "1":
        found.append("This is a virtual machine: its graphics are not those of a real Mac.")
    if "AC Power" not in text("pmset", "-g", "batt"):
        found.append("The Mac runs on its battery: connect the charger.")
    if re.search(r"^\s*(lowpowermode|powermode)\s+1\b", text("pmset", "-g"), re.M):
        found.append("Low Power Mode is on: turn it off in System Settings > Battery.")
    if text("pgrep", "-x", "llama-server"):
        found.append("An AI model is loaded (llama-server): quit AIOS first.")
    return found


# ---------------------------------------------------------------- llama-bench and the models
def bench_program(variant: str) -> Path:
    """llama-bench for ``variant``, built once from the pinned source with AIOS's own flags."""
    missing = [t for t in ("git", "cmake", "ninja") if shutil.which(t) is None]
    if missing:
        raise SystemExit(f"Install {', '.join(missing)} first (docs/development/macos.md).")
    engine, target = engine_build.ENGINES["llama"], targets.host_target()
    manifest = json.loads((engine_build.HERE / "llama" / "manifest.json").read_text("utf-8"))
    out = engine_build.work_dir(engine) / f"bench-{variant}"
    program, built = out / "bin" / "llama-bench", out / "built-from.txt"
    if program.is_file() and built.is_file() and built.read_text("utf-8") == manifest["commit"]:
        return program
    src = engine_build.checkout(engine, manifest)
    flags = engine_build.cmake_flags(engine, target, src, variant)
    shutil.rmtree(out, ignore_errors=True)
    engine_build.run("cmake", "-S", src, "-B", out, "-G", "Ninja", *flags)
    engine_build.run("cmake", "--build", out, "--target", "llama-bench")
    built.write_text(manifest["commit"], "utf-8")
    return program


def catalogue() -> list[Model]:
    """AIOS's models that have bigger steps to choose from."""
    entries = json.loads(CATALOGUE.read_text("utf-8"))["entries"]
    return [
        Model(
            e["display_name"],
            e["tier"],
            e["artefact"]["filename"],
            e["artefact"]["size_bytes"],
            e["min_ram_gb"],
            e["artefact"]["mirror_url"],
            e["artefact"]["sha256"],
        )
        for e in entries
        if e.get("card_step_bytes")
    ]


def on_disk(model: Model) -> Path | None:
    """The model file, if this script or AIOS downloaded it before."""
    for folder in (OUT / "models", AIOS_MODELS):
        path = folder / model.filename
        if path.is_file() and path.stat().st_size == model.size:
            return path
    return None


def checked(path: Path, model: Model) -> Path:
    if model.sha256:
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != model.sha256:
                raise SystemExit(f"{path.name} is damaged: delete it and start again.")
    return path


def download(model: Model) -> Path:
    path = OUT / "models" / model.filename
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    print(f"\nDownloading {model.name} ({model.size / 1e9:.1f} GB)", flush=True)
    curl = ["curl", "--fail", "--location", "--proto", "=https", "--retry", "5"]
    get = [*curl, "--continue-at", "-", "--output", str(part), model.url]
    complete = part.is_file() and part.stat().st_size == model.size
    if not complete and subprocess.run(get, check=False).returncode:
        raise SystemExit("The download failed. Start again: it goes on where it stopped.")
    checked(part, model)
    part.replace(path)
    return path


# ---------------------------------------------------------------- measuring
def command(program: Path, path: Path, setting: Setting) -> list[str]:
    """The settings AIOS starts its engine with (aios_backend/engine/launcher.py)."""
    cache, step = setting
    cmd = [str(program), "-m", str(path), "-ctk", cache, "-ctv", cache, "-fa", "on"]
    cmd += ["-b", str(step), "-ub", str(step)]
    return [*cmd, "-fitt", str(CARD_MARGIN_MIB), "-fitc", str(CONTEXT)]


def run(cmd: list[str]) -> tuple[str, str]:
    done = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if done.returncode:
        raise RuntimeError("\n".join(done.stderr.strip().splitlines()[-5:]) or "no message")
    return done.stdout, done.stderr


def memory_mib(cmd: list[str]) -> float | None:
    """The cache and the working buffers at AIOS's context size, as the engine reports them. In a
    run of its own that reads one token: only the detailed log says it, and that could slow it."""
    return buffers(run([*cmd, "-p", "1", "-n", "0", "-r", "1", "--no-warmup", "-v"])[1])


def buffers(log: str) -> float | None:
    """The buffers of the last context in ``log``: placing the model makes trial ones first. Some
    models keep two caches, or a state (RS) instead of one, so every line counts."""
    last = log.rpartition("constructing llama_context")[2]
    sizes = re.findall(r"(KV|RS|rotation|compute) buffer size += +([\d.]+) MiB", last)
    return sum(float(mib) for _, mib in sizes) if len(sizes) > 1 else None


def speeds(cmd: list[str], repeat: int, long: bool) -> list[dict[str, Any]]:
    depths = f"0,{LONG}" if long else "0"
    ask = ["-p", str(PROMPT), "-n", str(WRITE), "-d", depths, "-r", str(repeat), "-o", "json"]
    rows: list[dict[str, Any]] = json.loads(run([*cmd, *ask])[0])
    for row in rows:
        row["model_filename"] = Path(row["model_filename"]).name  # no folder names in the results
    return rows


def key_of(row: dict[str, Any]) -> tuple[str, int]:
    return ("read" if row["n_prompt"] else "write", row["n_depth"])


# ---------------------------------------------------------------- the report
def cell(result: Result, today: Result | None, key: tuple[str, int]) -> str:
    """The speed, and the change against today's setting where it is more than noise."""
    if not result.samples(key):
        return ""
    speed = median(result.samples(key))
    shown = f"{speed:,.0f}" if speed >= 100 else f"{speed:.1f}"
    if today is None or result is today or not today.samples(key):
        return shown
    change = speed / median(today.samples(key)) - 1
    if abs(change) <= max(NOISE, result.spread(key), today.spread(key)):
        return f"{shown} (same)"
    return f"{shown} ({change:+.0%})"


def drift(results: dict[Setting, Result]) -> float:
    """The biggest change between the first and the second pass of the same setting."""
    changes = [
        abs(median(runs[-1]) / median(runs[0]) - 1)
        for r in results.values()
        for runs in r.speeds.values()
        if len(runs) > 1
    ]
    return max(changes, default=0.0)


def report(line: str, version: str, args: argparse.Namespace, found: dict[str, Any]) -> str:
    out = [
        "# Metal engine settings, measured",
        "",
        f"- **Computer:** {line}",
        f"- **Engine:** llama.cpp {version}, {args.variant}, flash attention on",
        f"- **Measured:** {date.today().isoformat()}, {args.passes} passes of {args.repeat} runs; "
        "the numbers are medians",
    ]
    out += [f"- **Careful:** {w}" for w in found["warnings"]]
    if args.quick:
        out.append("- **Careful:** a quick try-out, not for a decision.")
    out += [
        "",
        "Speeds are tokens a second. The change is against today's setting (**bold**); *same* means "
        "that the difference is within the noise.",
    ]
    for name, results in found["models"].items():
        today = results.get(TODAY)
        out += [
            "",
            f"## {name}",
            "",
            f"| Cache | Step | Reads {PROMPT:,} tokens | Writes | Reads, long conversation "
            "| Writes, long conversation | Memory next to the model |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for setting, r in results.items():
            cache, step = setting
            cells = [cache, str(step), *(cell(r, today, k) for k in SPEEDS)]
            mem = "" if r.memory_mib is None else f"{r.memory_mib:,.0f} MiB"
            if r is not today and today is not None and mem and today.memory_mib:
                mem += f" ({r.memory_mib - today.memory_mib:+,.0f})"
            cells.append(mem)
            if setting == TODAY:
                cells = [f"**{c}**" if c else "" for c in cells]
            out.append("| " + " | ".join(cells) + " |")
        moved = drift(results)
        if moved > 0.05:
            out += [
                "",
                f"The two passes differ by up to {moved:.0%}: the Mac was probably warm or busy. "
                "Let it cool down, close other programs and measure again.",
            ]
    out += [
        "",
        f"*Long conversation*: {LONG:,} tokens are already in it. *Memory next to the model*: the "
        f"cache for {CONTEXT:,} tokens and the working buffers.",
        "",
    ]
    return "\n".join(out)


# ---------------------------------------------------------------- the whole run
def arguments() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Measure the Metal engine's settings on this Mac.")
    p.add_argument(
        "--models",
        nargs="+",
        choices=["small", "medium", "large"],
        default=["small", "medium"],
        help="AIOS's models by size (default: small medium; large is a download of over 20 GB)",
    )
    p.add_argument("--model-file", type=Path, help="measure this .gguf file instead")
    p.add_argument("--quick", action="store_true", help="one short pass, to try the script out")
    p.add_argument("--yes", action="store_true", help="do not ask before downloading and starting")
    p.add_argument("--anyway", action="store_true", help="go on where the numbers may be wrong")
    p.add_argument("--pause", type=int, default=10, help="seconds to cool down between runs")
    p.add_argument("--variant", choices=["metal", "cpu"], default="metal", help=argparse.SUPPRESS)
    args = p.parse_args()
    args.repeat, args.passes = (1, 1) if args.quick else (3, 2)
    return args


def chosen(args: argparse.Namespace, ram_gb: int) -> list[Model]:
    if args.model_file:
        path = args.model_file
        if not path.is_file():
            raise SystemExit(f"There is no file {path}")
        return [Model(path.stem, "", path.name, path.stat().st_size, 0)]
    models = [m for m in catalogue() if m.tier in args.models]
    for m in models:
        if ram_gb and ram_gb < m.min_ram_gb:
            print(f"Left out: {m.name} needs a Mac with {m.min_ram_gb} GB.")
    return [m for m in models if not ram_gb or ram_gb >= m.min_ram_gb]


def main() -> int:
    args = arguments()
    if args.variant == "metal" and (sys.platform, platform.machine()) != ("darwin", "arm64"):
        raise SystemExit("This needs a Mac with Apple silicon.")
    line, ram_gb = machine()
    warnings = problems()
    print(line)
    for w in warnings:
        print(f"  ! {w}")
    if warnings and not args.anyway:
        raise SystemExit("Fix this and start again, or add --anyway.")

    models = chosen(args, ram_gb)
    if not models:
        raise SystemExit("No model to measure.")
    missing = [m for m in models if not args.model_file and on_disk(m) is None]
    size = sum(m.size for m in missing)
    print(f"\nModels: {', '.join(m.name for m in models)}")
    print(f"To download: {size / 1e9:.1f} GB" if missing else "To download: nothing")
    print("Leave the Mac alone while it measures: other work makes the numbers wrong.")
    OUT.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(OUT).free < size + 5 * GIB:
        raise SystemExit("There is not enough free space on the disk.")
    if not args.yes and input("Start? [y/N] ").strip().lower() not in ("y", "yes"):
        return 1

    program = bench_program(args.variant)
    files = [
        args.model_file or (checked(p, m) if (p := on_disk(m)) else download(m)) for m in models
    ]
    awake = None
    if sys.platform == "darwin":  # no sleep while it measures; ends with this program
        awake = subprocess.Popen(["caffeinate", "-ims"])
    settings: list[Setting] = [(c, s) for c in CACHES for s in STEPS]
    found: dict[str, Any] = {"warnings": warnings, "models": {}}
    raw: list[dict[str, Any]] = []
    manifest = json.loads((engine_build.HERE / "llama" / "manifest.json").read_text("utf-8"))
    name = f"{'quick-' if args.quick else ''}{time.strftime('%Y-%m-%d-%H%M')}"

    def save() -> str:
        """After every step, so nothing measured is lost if the run is cut short."""
        written = report(line, manifest["llama_cpp_release"], args, found)
        (OUT / f"{name}.md").write_text(written, "utf-8")
        numbers = {"computer": line, "engine": manifest["llama_cpp_release"], "runs": raw}
        (OUT / f"{name}.json").write_text(json.dumps(numbers, indent=1), "utf-8")
        return written

    total, done, started = len(models) * len(settings) * args.passes, 0, time.monotonic()
    try:
        for model, path in zip(models, files, strict=True):
            results = {s: Result() for s in settings}
            found["models"][model.name] = results
            for number in range(args.passes):
                for setting in settings if number % 2 == 0 else reversed(settings):
                    left = (time.monotonic() - started) / done * (total - done) if done else 0
                    about = f", about {max(1, round(left / 60))} min left" if done else ""
                    label = f"{model.name}, cache {setting[0]}, step {setting[1]}"
                    print(f"[{done + 1}/{total}] {label}{about}", flush=True)
                    cmd = command(program, path, setting)
                    try:
                        if number == 0:
                            results[setting].memory_mib = memory_mib(cmd)
                        rows = speeds(cmd, args.repeat, long=not args.quick)
                    except RuntimeError as exc:
                        print(f"      did not run: {exc}", flush=True)
                        rows = []
                    for row in rows:
                        results[setting].add(key_of(row), row["samples_ts"])
                    raw += rows
                    done += 1
                    save()
                    if done < total:
                        time.sleep(0 if args.quick else args.pause)
    except KeyboardInterrupt:
        print("\nStopped. The report has what was measured so far.")
        warnings.append("Stopped before the end.")
    finally:
        if awake is not None:
            awake.terminate()
    if not raw:
        raise SystemExit("Nothing was measured.")

    print(f"\n{save()}\nReport: {OUT / f'{name}.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
