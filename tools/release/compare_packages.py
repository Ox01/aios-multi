"""Compare two packaged builds of AIOS: which files the app installs, and which files each engine
build ships (ADR 0018). Used to prove that a change to the build left a target's package as it
was, e.g. the multi-platform restructure (win-x64: nothing dropped or moved).

    uv run python tools/release/compare_packages.py <before> <after>

<before> and <after> are folders holding a package artefact as CI uploads it (package.yml):
the installer or disk image, ``build/out/backend`` and the engine manifests. On Windows the NSIS
installer is unpacked with 7-Zip first (``--unpacked`` names the unpacked app folders instead).
Prints the differences; exits 1 when a file disappeared that the "before" build installed.
"""

import argparse
import collections
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def files(root: Path) -> dict[str, int]:
    return {
        p.relative_to(root).as_posix(): p.stat().st_size for p in root.rglob("*") if p.is_file()
    }


def unpack_installer(folder: Path, into: Path) -> Path | None:
    """The app folder inside an NSIS installer (electron-builder packs it as app-64.7z)."""
    installer = next(folder.rglob("*Setup*.exe"), None)
    if installer is None or shutil.which("7z") is None:
        return None
    subprocess.run(
        ["7z", "x", str(installer), f"-o{into / 'nsis'}", "-y"], check=True, capture_output=True
    )
    app = next((into / "nsis").rglob("app-64.7z"), None)
    if app is None:
        return None
    subprocess.run(
        ["7z", "x", str(app), f"-o{into / 'app'}", "-y"], check=True, capture_output=True
    )
    return into / "app"


def compare(label: str, before: Path, after: Path) -> list[str]:
    x, y = files(before), files(after)
    gone, new = sorted(set(x) - set(y)), sorted(set(y) - set(x))
    print(f"== {label}: {len(x)} files before, {len(y)} after")
    print(f"   only before ({len(gone)}):", *(f"\n     - {f}" for f in gone))
    print(f"   only after ({len(new)}):", *(f"\n     + {f}" for f in new))
    top = collections.Counter(f.split("/")[0] for f in set(x) & set(y))
    print("   in both, by top folder:", dict(sorted(top.items())))
    print(f"   in both with another size: {sum(1 for f in set(x) & set(y) if x[f] != y[f])}")
    return gone


def manifests(before: Path, after: Path) -> list[str]:
    differ = []
    for m in sorted(after.rglob("manifest-*.json")):
        engine, variant = m.parent.name, m.stem.removeprefix("manifest-")
        old = next(before.rglob(f"{engine}/manifest-{variant}.json"), None)
        names = [
            sorted(f["name"] for f in json.loads(p.read_text("utf-8"))["files"]) if p else None
            for p in (old, m)
        ]
        same = names[0] == names[1]
        print(
            f"== {engine} {variant}: shipped files {'equal' if same else 'differ'} ({len(names[0] or [])} / {len(names[1])})"
        )
        if not same:
            print("   before:", names[0], "\n   after: ", names[1])
            differ.append(f"{engine} {variant}")
    return differ


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--unpacked", nargs=2, type=Path, metavar=("BEFORE_APP", "AFTER_APP"))
    args = parser.parse_args()
    lost: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        apps = args.unpacked or [
            unpack_installer(f, Path(tmp) / side)
            for f, side in ((args.before, "b"), (args.after, "a"))
        ]
        if all(apps):
            lost += compare("installed app", apps[0], apps[1])
        else:
            print(
                "== installed app: no installer to unpack (7-Zip needed) and no --unpacked folders given"
            )
        backends = [next(f.rglob("build/out/backend"), None) for f in (args.before, args.after)]
        if all(backends):
            lost += compare("built backend", backends[0], backends[1])
        lost += manifests(args.before, args.after)
    print(
        "\nnothing the earlier build installed is missing"
        if not lost
        else f"\n{len(lost)} missing or changed: see above"
    )
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
