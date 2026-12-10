"""macOS build settings (ADR 0018): what the shared build tools need to know about macOS.

Loaded by path through ``targets.platform_settings(target)`` (``build/`` is not a package).
macOS does not ship yet: there is no shipped-backend smoke test for it (tools/smoke_backend.py).
"""

from pathlib import Path

#: Appended to program names: none.
EXE_SUFFIX = ""

#: Oldest macOS the engines run on: AIOS's minimum, macOS 15 Sequoia (ADR 0018, D7). Without it
#: they would require the build machine's macOS. electron-builder.mjs asks the same of the app.
DEPLOYMENT_TARGET = "15.0"


def engine_cmake_flags(src: Path, variant: str) -> list[str]:
    """CMake flags for an engine (llama.cpp, whisper.cpp) on macOS, any variant."""
    flags = [
        # The program finds its libraries next to itself, wherever it is installed (CMake's
        # default build rpath is the absolute build folder, which does not exist after install).
        "-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON",
        "-DCMAKE_INSTALL_RPATH=@loader_path",
        f"-DCMAKE_OSX_DEPLOYMENT_TARGET={DEPLOYMENT_TARGET}",
    ]
    if variant == "cpu":
        flags.append("-DGGML_METAL=OFF")  # upstream turns Metal on by default on macOS
    return flags


def engine_files(program: str, bin_dir: Path) -> list[Path]:
    """The files that ship from an engine's build folder."""
    return [bin_dir / program, *bin_dir.glob("*.dylib")]
