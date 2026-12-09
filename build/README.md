# build/

Everything needed to turn the repository into an installable AIOS, for each build target
([ADR 0018](../docs/adr/0018-build-targets.md)). Output goes to `build/out/` (not committed).

| Path | What it is |
| --- | --- |
| `targets.json`, `targets.schema.json`, `targets.py` | The build targets (OS plus architecture). `uv run python build/targets.py --list` |
| `engines/build.py` | Builds llama-server or whisper-server from its pinned source: `uv run python build/engines/build.py llama [cpu] [vulkan]` |
| `engines/llama/`, `engines/whisper/` | Each engine's pinned source (`manifest.json`), patches and README |
| `backend/` | PyInstaller specs for the backend and the evidence writer (`pnpm build:backend`) |
| `sqlcipher/pin.json` | The SQLCipher build for each target |
| `icons/` | App icons and the script that makes them |
| `platforms/windows/` | Windows only: NSIS installer additions (`installer/`) and Authenticode signing (`signing/`) |

Platform-specific build files live only under `platforms/<os>/`. Every tool that depends on the
target takes `--target <id>` and defaults to this machine's target.
