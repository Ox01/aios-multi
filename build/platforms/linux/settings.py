"""Linux build settings (ADR 0019): what the shared build tools need to know about Linux.

Loaded by path through ``targets.platform_settings(target)`` (``build/`` is not a package).
Linux does not ship yet: there is no shipped-backend smoke test for it (tools/smoke_backend.py).
"""

from pathlib import Path

#: Appended to program names: none.
EXE_SUFFIX = ""


def engine_cmake_flags(src: Path, variant: str) -> list[str]:
    """CMake flags for an engine (llama.cpp, whisper.cpp) on Linux, any variant."""
    # The program finds its libraries next to itself, wherever it is installed (CMake's default
    # build rpath is the absolute build folder, which does not exist after install).
    return ["-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON", "-DCMAKE_INSTALL_RPATH=$ORIGIN"]


def engine_files(program: str, bin_dir: Path) -> list[Path]:
    """The files that ship from an engine's build folder."""
    return [bin_dir / program, *bin_dir.glob("*.so*")]
