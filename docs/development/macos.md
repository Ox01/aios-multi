# Developing on macOS

macOS on Apple silicon is a build target (`macos-arm64` in `build/targets.json`) that is being
ported ([ADR 0018](../adr/0018-build-targets.md)) and does not ship yet. It needs **macOS 15
(Sequoia) or later** on an Apple silicon Mac (ADR 0018, D7); Intel Macs are not supported. Development and the tests
run here: CI runs the Python, TypeScript and end-to-end suites on a macOS runner (on `main`, nightly,
and on pull requests labelled `ci:macos`, since GitHub's macOS runners are scarce). The desktop app
runs on the development fallback platform until the macOS platform layer lands, and there is no
installer yet.

This guide has not yet been followed on a Mac by hand; the CI runs are the check. If a step
differs on your machine, correct it here.

Commands that are the same on every OS are in the [README](../../README.md#everyday-commands).

## 1. Install the tools (once per machine)

| Tool | Version | Why this version |
| --- | --- | --- |
| Xcode command line tools | current | git, the C/C++ compiler (`xcode-select --install`) |
| Node.js | **22** (pinned in `.nvmrc`) | Node 23+ breaks Electron's install; `pnpm` refuses other versions |
| pnpm | 9.12.0 | Comes from corepack (pinned in `package.json`) |
| uv | latest | Installs Python 3.12 and the Python packages |
| ninja, cmake | any recent | Only to build llama-server or whisper-server yourself |

```bash
xcode-select --install

# Node 22 through fnm (lets you keep other Node versions side by side)
brew install fnm
# add `eval "$(fnm env --use-on-cd)"` to ~/.zshrc, open a new terminal, then:
fnm install 22
fnm use 22
node -v                      # must print v22.x

# pnpm 9.12 through corepack
corepack enable
corepack prepare pnpm@9.12.0 --activate

# uv (Python manager)
brew install uv
uv python install 3.12

brew install ninja cmake     # only for engine builds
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

The same three commands as on the other systems, each in its own terminal: `pnpm dev:backend`
(prints `READY`), `pnpm dev:ui` (http://localhost:5173, simulated data) and `pnpm dev:desktop`
(the desktop window on its own backend).

The backend uses the macOS platform layer (`aios_common/platforms/macos/`): data in
`~/Library/Application Support/AIOS`, keys in the login Keychain, hardware read with sysctl, and
Metal as the GPU build. macOS is not shipped yet, so the backend's desktop profile refuses to
start; development and test profiles run. Electron main and the UI still use the development
fallback (Windows wording) until their macOS layers land.

## What is not there yet

- The Electron and UI macOS layers (how the app bundle starts the backend, macOS wording).
- A fit rule for unified memory (the graphics processor shares the system memory).
- Metal builds of the engines.
- An app bundle and a disk image (unsigned at first; signing and notarisation are ADR 0018, D2).
