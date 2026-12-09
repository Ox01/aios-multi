"""Download a pinned test model for the engine tests and check its SHA-256 (CI, any OS).

uv run python tools/fetch_test_model.py <url> <sha256> <destination>
"""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    url, expected, dest = sys.argv[1], sys.argv[2].lower(), Path(sys.argv[3])
    if not url.startswith("https://"):
        raise SystemExit("only https URLs")
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(url, timeout=300) as resp, partial.open("wb") as out:  # noqa: S310
        shutil.copyfileobj(resp, out)
    h = hashlib.sha256()
    with partial.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != expected:
        partial.unlink()
        raise SystemExit(f"test model digest mismatch: {h.hexdigest()}")
    partial.replace(dest)
    print(f"{dest.name}: {dest.stat().st_size} bytes, SHA-256 ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
