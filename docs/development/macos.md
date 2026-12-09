# Developing on macOS

macOS on Apple silicon is a build target (`macos-arm64` in `build/targets.json`) that is being
ported ([ADR 0018](../adr/0018-build-targets.md)). It does not work for development yet.

**What is missing:** the encrypted database. `uv sync` installs no SQLCipher build on macOS
(`services/backend/pyproject.toml` pins one for Windows and one for Linux only), so the backend
cannot open `chats.db`. Choosing and pinning a macOS build is the first macOS step (ADR 0018, D6).
Until then, the parts that need no database work: the TypeScript packages (`pnpm install`,
`pnpm check`) and the UI in the browser (`pnpm dev:ui`).

The tools are the same as on Linux ([linux.md](linux.md)): Git, Node.js 22 through fnm, pnpm 9.12
through corepack, and uv, installed with Homebrew or the installers on their sites. Building the
engines needs the Xcode command line tools (`xcode-select --install`) and ninja.

This page is completed when the macOS development set-up works.
