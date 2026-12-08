"""Smoke-test the built backend and evidence writer for one build target (ADR 0018).

    uv run python tools/smoke_backend.py [--target win-x64]   # default: this machine's target

Run after PyInstaller has built ``build/out/backend`` and ``build/out/evidence-writer``:

* evidence writer (every target, B-03 / AC-23): started from the built bundle with a handshake
  (development profile, a throw-away folder), it prints READY, answers with the derived token
  and refuses without it.
* backend on a shipped target (D-01 / AC-10): started the way Electron main starts it; checks
  the handshake, READY, token enforcement, no /docs, health with a running evidence writer, the
  bundled catalogue, loopback-only listeners, and that the token is in no command line,
  environment, log or stderr. The process and socket probes are Windows ones (the only shipped
  OS); a newly shipped OS adds its own.
* backend on any other target: the shipped program runs only on an OS AIOS ships for, so it
  must read the handshake and then refuse with the platform error and no READY line. Reaching
  that point proves the bundle imports and starts.

Exits non-zero if any check fails.
"""

import argparse
import base64
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "out"
sys.path.insert(0, str(ROOT / "build"))
import targets  # noqa: E402  # build/targets.py, loaded by path

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {'' if ok else detail}".rstrip())
    if not ok:
        failures.append(name)
    return ok


def get(port: int, path: str, token: str | None, timeout: float = 10) -> tuple[int, str]:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}")  # noqa: S310 - loopback only
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def writer(suffix: str) -> None:
    exe = OUT / "evidence-writer" / ("evidence-writer" + suffix)
    if not check("evidence-writer was built", exe.is_file(), str(exe)):
        return
    token = "ab" * 32
    with tempfile.TemporaryDirectory() as data:
        proc = subprocess.Popen(
            [str(exe), "--profile", "dev", "--data-dir", data],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps({"token": token}).encode() + b"\n")
        proc.stdin.close()
        line = proc.stdout.readline().decode()
        try:
            if check("evidence-writer prints READY", line.startswith("READY "), line):
                port = int(json.loads(line[6:])["api_port"])
                check("evidence-writer answers its token", get(port, "/status", token, 5)[0] == 200)
                check("evidence-writer refuses without it", get(port, "/status", None, 5)[0] == 401)
        finally:
            proc.kill()
            proc.wait(10)


def unshipped_backend(exe: Path) -> None:
    proc = subprocess.run(
        [str(exe)],
        input=json.dumps({"token": "A" * 43}).encode() + b"\n",
        capture_output=True,
        timeout=60,
        check=False,
    )
    check("backend starts and refuses an OS it does not ship for", proc.returncode != 0)
    check("backend prints no READY line there", b"READY" not in proc.stdout)
    check(
        "backend names the platform refusal",
        b"UnsupportedPlatform" in proc.stderr or b"Windows only" in proc.stderr,
        proc.stderr[-300:].decode("utf-8", "replace"),
    )


def powershell(command: str) -> str:
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True
    ).stdout.strip()


def start(exe: Path, data_dir: str, frame: bytes) -> subprocess.Popen[bytes]:
    # Same environment as the packaged Electron app (apps/desktop/src/main/platform/windows.ts).
    env = {"SystemRoot": os.environ["SystemRoot"], "LOCALAPPDATA": data_dir}
    proc = subprocess.Popen(
        [str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
    )
    assert proc.stdin is not None
    proc.stdin.write(frame)
    proc.stdin.close()
    return proc


def shipped_backend(exe: Path) -> None:
    token = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    with tempfile.TemporaryDirectory() as data_dir:
        bad = start(exe, data_dir, b'{"token": "too-short"}\n')
        code = bad.wait(60)
        assert bad.stdout is not None
        check(
            "Malformed handshake exits 2, no READY", code == 2 and b"READY" not in bad.stdout.read()
        )

        proc = start(exe, data_dir, json.dumps({"token": token, "api_port": 0}).encode() + b"\n")
        try:
            assert proc.stdout is not None
            started = time.monotonic()
            line = proc.stdout.readline().decode().strip()
            ready = check(
                "READY line within 30 s",
                line.startswith("READY "),
                f"{line} after {time.monotonic() - started:.1f} s",
            )
            if not ready:
                return
            port = int(json.loads(line[6:])["api_port"])

            status, body = get(port, "/health", None)
            check("No token -> 401", status == 401, str(status))
            status, _ = get(port, "/health", "wrong-token")
            check("Wrong token -> 401", status == 401, str(status))
            status, _ = get(port, "/docs", token)
            check("No /docs in the shipped exe", status == 404, str(status))
            # The backend starts evidence-writer.exe next to it (IPC-40); its pump reports "ok"
            # once the writer has answered.
            deadline = time.monotonic() + 30
            while True:
                status, body = get(port, "/health", token)
                health = json.loads(body) if status == 200 else {}
                if health.get("evidence_writer") == "ok" or time.monotonic() > deadline:
                    break
                time.sleep(0.5)
            check(
                "GET /health reports backend, engine, evidence writer (running)",
                status == 200
                and health.get("backend") == "ok"
                and health.get("engine") == "not_started"
                and health.get("evidence_writer") == "ok",
                body,
            )
            writer_ports = powershell(
                # Every unconnected socket the writer owns must be on 127.0.0.1, whatever state
                # Windows reports (its listener can show a blank state). Ports of an established
                # loopback pair are asyncio's internal socket pair, not listeners; Windows also
                # lists their bound half as 0.0.0.0.
                "Get-Process -Name evidence-writer | ForEach-Object { "
                "$c = Get-NetTCPConnection -OwningProcess $_.Id -ErrorAction SilentlyContinue; "
                "$pair = $c | Where-Object { $_.State -eq 'Established' } | ForEach-Object LocalPort; "
                "$c | Where-Object { $_.RemotePort -eq 0 -and $pair -notcontains $_.LocalPort } "
                "| ForEach-Object LocalAddress } | Sort-Object -Unique"
            )
            check(
                "evidence-writer listens on 127.0.0.1 only",
                writer_ports == "127.0.0.1",
                repr(writer_ports),
            )

            status, body = get(port, "/models/catalogue", token)
            entries = json.loads(body).get("entries", []) if status == 200 else []
            check(
                "GET /models/catalogue reads the bundled catalogue",
                status == 200 and len(entries) > 0,
                body[:200],
            )

            listen = powershell(
                # The listener is the unconnected socket on the READY port; some Windows builds
                # report its state as blank instead of Listen, so filter by remote port instead.
                f"(Get-NetTCPConnection -LocalPort {port} | Where-Object {{ $_.RemotePort -eq 0 }})"
                ".LocalAddress | Sort-Object -Unique"
            )
            check("Listens on 127.0.0.1 only", listen == "127.0.0.1", repr(listen))

            cmd = powershell(
                f"(Get-CimInstance Win32_Process -Filter 'ProcessId={proc.pid}').CommandLine"
            )
            check("Token not in the command line", bool(cmd) and token not in cmd, cmd)
            check(
                "Token not in the environment",
                token not in "".join(os.environ.values()),
                "only SystemRoot and LOCALAPPDATA passed",
            )
        finally:
            proc.terminate()
            proc.wait(30)

        logs = [
            p for p in Path(data_dir).rglob("*") if p.is_file() and p.suffix in {".log", ".txt"}
        ]
        leaked = [p.name for p in logs if token in p.read_text(errors="replace")]
        check("Token not in any log file", not leaked, f"{len(logs)} log files checked")
        assert proc.stderr is not None
        check("Token not in stderr", token.encode() not in proc.stderr.read())


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-test the built backend and writer.")
    parser.add_argument(
        "--target", help="target id from build/targets.json (default: this machine)"
    )
    args = parser.parse_args()
    target = targets.by_id(args.target) if args.target else targets.host_target()
    if target.py != sys.platform:
        raise SystemExit(f"{target.id} runs on {target.py}, not here ({sys.platform})")
    suffix = ".exe" if target.platform == "windows" else ""

    writer(suffix)
    exe = OUT / "backend" / ("backend" + suffix)
    if check("backend was built", exe.is_file(), str(exe)):
        if target.shipped:
            shipped_backend(exe)
        else:
            unshipped_backend(exe)
    print(f"{target.id}: {len(failures)} failed" if failures else f"{target.id}: all checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
