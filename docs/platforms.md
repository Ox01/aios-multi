# Platforms: one repository, every operating system

AIOS ships for **Windows 10 and 11**. macOS (Apple silicon) and Linux are being ported from the
same repository ([ADR 0022](adr/0022-build-targets.md)). Everything that depends on the operating
system lives in two kinds of place, and tests fail if it appears anywhere else:

- **Platform layers**, one per language, for the code that runs (ADR 0013).
- **Build targets** and `build/platforms/<os>/`, for how the app is built, packaged and signed.

## Build targets

A build target is an operating system plus an architecture. `build/targets.json` lists them; it is
the single source for the build tools, packaging, the update feed and CI.

| Target | Platform id | Engine variants | Status |
| --- | --- | --- | --- |
| `win-x64` | `windows` | `cpu`, `vulkan` | shipped |
| `macos-arm64` | `macos` | `cpu`, `metal` | not shipped |
| `linux-x64` | `linux` | `cpu`, `vulkan` | not shipped |

`uv run python build/targets.py --list` shows them. Every tool that depends on the target takes
`--target <id>` and defaults to this machine's: `build/engines/build.py`, `build/package.py`,
`tools/release/sbom.py`, `tools/smoke_backend.py`, and the packaging config through `AIOS_TARGET`.
Only this machine's target can be built (no cross-builds). A packaged target that does not ship
yet is a **test build**: it carries `build/platforms/test-build.txt`, which lets the app and the
backend start on that OS and makes the app say it is a test build at every start. CI runs `engines.yml` and
`package.yml` once per target from `ci.yml`. How the folders fit together:
[build/README.md](../build/README.md).

## The three platform layers

| Layer | Where | Windows | Shared by macOS and Linux | What it decides |
| --- | --- | --- | --- | --- |
| Python (backend) | `packages/py/aios-common/src/aios_common/platforms/` | `windows/` (`hardware.py`, `job.py`) | `posix.py`; also `nvml.py`, `smbios.py` | Data, operator and models folders, the key store the app must use, the hardware, the GPU engine build, how engines start and die with the backend (program suffix, minimal environment, kill-on-close job, orphans) |
| Electron main | `apps/desktop/src/main/platform/` | `windows.ts` | `posix.ts` | How the backend starts (program, environment) and how its process tree stops; the platform id the UI gets |
| UI wording | `apps/ui/src/lib/platform/` | `windows.ts` | | Every OS word the screens show: key store, folders, disk encryption, installer, shortcuts, verifier command; the GPU build |

All three use the platform ids of `build/targets.json`: `windows`, `macos`, `linux`.

Each code layer also has a **development fallback** called `generic`. It lets developers and CI
run the dev and test profiles, the CLI, `pnpm dev:desktop` and all tests on an OS whose port is
not finished. It is never shipped:

- The Python desktop profile raises `UnsupportedPlatform` on it.
- The installed Electron app shows "This version of AIOS runs on Windows only" and quits.
- The UI keeps the Windows wording for it.

**The rule for everyone else:** never check the OS yourself. Ask the layer:

- Python: `aios_common.platforms.current()`
- Electron main: `currentPlatform()`
- UI: `platform` from `@/lib/platform`, read while rendering (it is chosen before the first
  render from `system.platform()`)

## What the guards check

| Test | Fails when |
| --- | --- |
| `packages/py/aios-common/tests/test_platforms.py` | `winreg`, `windll`, `sys.platform`, `os.name`, `LOCALAPPDATA`, `XDG_`, `darwin`, `Library/Application Support`, `/etc/aios` or `sysctl` appear in backend or shared code outside `platforms/`; the Windows key store check is missing |
| `apps/desktop/tests/unit/platform.test.ts` | `process.platform`, `.exe`, `SystemRoot`, `LOCALAPPDATA`, `taskkill`, `darwin`, `Contents/`, `/Library/` or a process-group kill appear in `src/` outside `src/main/platform/` |
| `apps/ui/tests/platformWording.test.ts` | Windows, macOS or Linux wording (Credential Manager, `%LOCALAPPDATA%`, BitLocker, Keychain, FileVault, GNOME Keyring, the Command key sign, and so on) or shortcut labels appear in `src/` outside `lib/platform/` (the browser simulation's sample data is allowed) |
| `tests/build/test_targets.py`, `apps/desktop/tests/unit/targets.test.ts` | `build/targets.json` breaks its schema, or a target's `shipped` or GPU build disagrees with the Python or Electron layer, or a shipped target has no shipping SQLCipher pin |
| `tests/build/test_ci.py` | A shipped target is not built and packaged in CI, or a required check names a job that does not exist |

## What is the same on every OS

These need no change for a port:

- The API, the bridge contract, the database and its migrations.
- The Project Package, Recovery Package and Evidence Wire Format contracts.
- The screens.
- The model catalogue.

File paths are built with `pathlib` and `node:path`, never with hard-coded separators. The
model fit rule (`apps/models/fit.py`) is the same everywhere, with one input the platform sets:
on Apple silicon the graphics processor shares the system memory (`Hardware.unified_memory`), so
card and system memory are one budget there.

## Adding another OS (checklist)

1. **Build target:** add an entry per architecture (`<os>-<arch>`) to `build/targets.json`, with
   `shipped: false`.
2. **Python:** add `platforms/<os>/` implementing `Platform` (on `PosixPlatform` for a POSIX system):
   - `data_dir`, `operator_dir` and `installed_models_dir` (default: the data folder);
   - `hardware` (set `unified_memory` where the graphics processor shares the system memory);
   - `keyring_backend`: for example `keyring.backends.macOS.Keyring`, or the Secret Service backend on Linux;
   - `gpu_build`: the engine build for the graphics card, as in `build/targets.json`;
   - engine processes: `exe_suffix`, `child_env` (minimal environment, IPC-32), `kill_on_close_job`
     (the engine dies with the backend, IPC-50; Windows uses a Job Object) and `orphan_parent_pid` (IPC-52);
   - `network_reader` (Network security, ADR 0018): the base reads connections and listening ports;
     the firewall and shared folders are "Could not check" until the OS reads them too
     (Windows: `platforms/windows/network.py`);
   - `network_logs` (Network security v2, administrator mode, ADR 0020 and 0021): the base reads no
     log, so the skill offers no administrator mode there (Windows: `platforms/windows/network_logs.py`).

   Register it in `_BY_SYS_PLATFORM` and `_BY_ID` in `platforms/__init__.py`.
3. **Electron main:** add `src/main/platform/<os>.ts` implementing `DesktopPlatform`:
   - the packaged backend program and its minimal environment;
   - the dev Python path;
   - how to stop the process tree (POSIX: spawn `detached` and use `stopProcessGroup` from `posix.ts`).

   Register it in `BY_NODE_PLATFORM`.
4. **UI:** add `apps/ui/src/lib/platform/<os>.ts` (the OS's `PlatformText`) and register it in
   `PLATFORM_TEXT`. The browser preview shows it with `?platform=<id>`.
5. **Build:**
   - `build/platforms/<os>/settings.py`: the OS's engine CMake flags and shipped files, its
     program suffix and, once it ships, the probes of the backend smoke test (the shared tools
     load it and never check the OS); a new GPU variant goes in `build/engines/build.py`;
   - `build/sqlcipher/pin.json` (with `services/backend/pyproject.toml` and `uv.lock`): the
     SQLCipher build for each target; `ships: true` and its `cipher_version` before it ships;
   - `build/platforms/<os>/electron-builder.mjs`: installer, icons and signing, merged by
     `apps/desktop/electron-builder.config.mjs`;
   - root `package.json`: a `package:<os>` script.
6. **CI:** add the target's `engines` and `package` jobs to `ci.yml`, and its runner to the
   `py-unit`, `ts-unit` and `e2e` matrices. Where its runners are scarce, give it a workflow of
   its own instead, as `macos.yml` does: one job for those suites, and on pull requests only
   with a label (`ci:macos`). Add the OS to the `cross-os` jobs too, so a backup and a Project
   Package made there open on every other OS and the reverse (`tests/test_cross_os.py`). Signing
   and notarisation go in `release.yml`.
7. **Security review:** the key store, file permissions on the data folder, and the threat-model
   limits shown in Settings > About (CODEOWNERS covers all three layers and `build/`).
8. **Ship:** set `shipped = True` in both code layers and in `build/targets.json` (tests check
   they agree), add the target's checks to `tools/github/main-ruleset.json`, and update the "runs
   on Windows only" message and this page.

Setting up a development machine: [docs/development/](development/) (Windows, Linux, macOS).
