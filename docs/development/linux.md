# Developing on Linux

Linux is a build target (`linux-x64` in `build/targets.json`) that does not ship yet. Development
and every test run here (CI runs on Ubuntu). The platform layers for Linux exist
(`aios_common/platforms/linux/`, `apps/desktop/src/main/platform/linux.ts`,
`apps/ui/src/lib/platform/linux.ts`): keys in the desktop's Secret Service (GNOME Keyring or
KWallet; without one, the key store is refused, ADR 0018 D5), Vulkan as the GPU build, and the
Linux wording. There is no installer yet. The backend, the test suites and the CPU engine builds
were checked on Ubuntu 24.04, x86-64.

Commands that are the same on every OS are in the [README](../../README.md#everyday-commands).

## 1. Install the tools (once per machine)

| Tool | Version | Why this version |
| --- | --- | --- |
| Git | any | |
| Node.js | **22** (pinned in `.nvmrc`) | Node 23+ breaks Electron's install; `pnpm` refuses other versions |
| pnpm | 9.12.0 | Comes from corepack (pinned in `package.json`) |
| uv | latest | Installs Python 3.12 and the Python packages |
| ninja, a C/C++ compiler | any recent | Only to build llama-server or whisper-server yourself |

```bash
sudo apt-get install -y git curl build-essential ninja-build cmake

# Node 22 through fnm (lets you keep other Node versions side by side)
curl -fsSL https://fnm.vercel.app/install | bash
# open a new terminal, then:
fnm install 22
fnm use 22
node -v                      # must print v22.x

# pnpm 9.12 through corepack
corepack enable
corepack prepare pnpm@9.12.0 --activate
pnpm -v                      # 9.12.0

# uv (Python manager)
curl -LsSf https://astral.sh/uv/install.sh | sh
# open a new terminal, then:
uv python install 3.12
```

## 2. Get the code and install dependencies

```bash
git clone https://github.com/tryaios-dev/aios-windows.git
cd aios-windows

uv sync --frozen --all-packages --all-extras    # Python 3.12 + packages exactly from uv.lock
pnpm install --frozen-lockfile                  # Node packages exactly from pnpm-lock.yaml (includes Electron)
pnpm check:all                                  # must end green (includes pnpm test:e2e)
```

`uv sync` installs `sqlcipher3` 0.6.4, the same SQLCipher build (4.19.0 community) as on every
other target (`build/sqlcipher/pin.json`).

## 3. Run and verify

Three terminals, all in the repository folder: the same commands as on Windows.

| Terminal | Command | Expected |
| --- | --- | --- |
| 1 - backend | `pnpm dev:backend` | `READY {"api_port": 8765, ...}`; `curl http://127.0.0.1:8765/health` answers `"backend":"ok"` |
| 2 - UI in the browser | `pnpm dev:ui` | http://localhost:5173 shows the first-run wizard on simulated data |
| 3 - the desktop app | `pnpm dev:desktop` | A window with the first-run wizard, on a backend Electron starts itself (needs a desktop session) |

The UI in the browser shows another OS's wording with `?platform=<id>` (once that OS has its own
wording in `apps/ui/src/lib/platform/`).

Where the Linux layer keeps things:

| What | Where |
| --- | --- |
| Data (desktop profile) | `$XDG_DATA_HOME/AIOS`, normally `~/.local/share/AIOS` |
| Operator settings | `$XDG_CONFIG_HOME/AIOS`, normally `~/.config/AIOS` |
| Dev database (`pnpm dev:backend`) | `services/backend/.dev/chats.db` (fixed dev key, throw-away data) |

Linux is not shipped yet, so an installed app (other than a test build) and the backend's desktop
profile refuse to start. Development and test profiles run.

## 4. Engines and the backend program

```bash
pnpm build:llama cpu          # build/out/llama/cpu/llama-server
pnpm build:whisper cpu        # build/out/whisper/cpu/whisper-server
pnpm build:backend            # build/out/backend/ and build/out/evidence-writer/ (PyInstaller)
uv run python tools/smoke_backend.py
```

The smoke test checks that the evidence writer starts and enforces its token, and that the
backend program starts and then refuses this OS with the platform error, as it must until Linux
ships.

## 5. A test build of the app

Linux does not ship yet, so a packaged app is a **test build**: it says so at every start and
must not be used with real data. Until the package formats are decided (ADR 0018, D3) it is an
unpacked folder and a `.tar.gz` of it, with no auto-update.

```bash
pnpm package:linux   # engines (cpu, vulkan), backend, UI, then apps/desktop/release/aios-<version>-x64.tar.gz
```

The `vulkan` engines need the Vulkan SDK (`VULKAN_SDK` set; CI installs the LunarG version
pinned in `build/engines/llama/manifest.json`). CI builds the same as the
`aios-linux-x64-unsigned` artefact of the `linux-x64 package` job.

Unpack it anywhere and run `./aios`. On **Ubuntu 23.10 and later** the Electron sandbox cannot
start as an ordinary program, and AIOS never runs without it. Use one of:

```bash
# the sandbox helper setuid root (as a .deb package would install it)
sudo chown root:root chrome-sandbox && sudo chmod 4755 chrome-sandbox
```

```bash
# or the AppArmor profile that ships with the build (edit the path in it first)
sudo cp resources/apparmor-aios /etc/apparmor.d/aios && sudo apparmor_parser -r /etc/apparmor.d/aios
```

The evidence verifier ships inside the app: `resources/verifier/aios-verify.sh export.zip`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `pnpm dev:ui` exits at once | Port 5173 is taken. Find it with `ss -ltnp \| grep 5173` |
| `pnpm dev:desktop` shows no window | It needs a desktop session (a display); over SSH or in a container use `pnpm test:e2e` instead |
| Health shows `"database":"locked"` | A `chats.db` exists in the data folder but its key is not in the key store. Delete the data folder (test machines only) |
