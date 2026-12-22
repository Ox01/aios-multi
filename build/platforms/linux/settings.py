"""Linux build settings (ADR 0100, ADR 0019 Linux port): what the shared build tools need to know
about Linux.

Loaded by path through ``targets.platform_settings(target)`` (``build/`` is not a package).
The engines ship in the .deb (B12), built on the pinned ubuntu-24.04 runner: a C/C++ compiler,
cmake, ninja-build and git; the vulkan variant also needs the pinned Vulkan SDK (VULKAN_SDK set).
Linux does not ship yet (B14): its packaged test build is what the smoke test starts
(tools/smoke_backend.py --packaged).
"""

import os
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

#: Appended to program names: none.
EXE_SUFFIX = ""

#: The packaged app's resources folder, under apps/desktop/release.
PACKAGED_RESOURCES = "linux-unpacked/resources"


def engine_cmake_flags(src: Path, variant: str) -> list[str]:
    """CMake flags for an engine (llama.cpp, whisper.cpp) on Linux. The same run-time CPU
    selection as Windows. Libraries carry no version suffix (no symlinks to package) and are
    found next to the program ($ORIGIN, wherever it is installed; CMake's default build rpath is
    the absolute build folder, which does not exist after install); the backend also sets
    LD_LIBRARY_PATH to the engine's folder."""
    flags = [
        "-DGGML_BACKEND_DL=ON",
        "-DGGML_CPU_ALL_VARIANTS=ON",
        "-DCMAKE_PLATFORM_NO_VERSIONED_SONAME=ON",
        "-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON",
        "-DCMAKE_INSTALL_RPATH=$ORIGIN",
    ]
    if variant == "vulkan":
        flags += _vulkan_loader()
    return flags


def engine_files(program: str, bin_dir: Path) -> list[Path]:
    """The files that ship from an engine's build folder: unversioned libraries only."""
    return [bin_dir / program, *bin_dir.glob("*.so")]


def _vulkan_loader() -> list[str]:
    """The pinned Linux SDK keeps its loader in lib/VulkanLoader/lib/, where CMake's FindVulkan
    does not look. The program links against the soname libvulkan.so.1, which Ubuntu's libvulkan1
    package provides at run time (a dependency of the .deb)."""
    sdk = os.environ.get("VULKAN_SDK")
    if not sdk:
        return []
    for lib in (
        Path(sdk) / "lib" / "libvulkan.so",
        Path(sdk) / "lib/VulkanLoader/lib/libvulkan.so",
    ):
        if lib.exists():
            return [f"-DVulkan_LIBRARY={lib}"]
    return []


# ---------------------------------------------------------------- packaged test build smoke test
@contextmanager
def smoke_session(programs: list[Path]) -> Iterator[tuple[dict[str, str], Path]]:
    """The environment the packaged app gives the backend (apps/desktop/src/main/platform/linux.ts)
    and its data folder: a private home, session bus and login keyring (``gnome-keyring``, ``dbus``),
    so nothing of the person running this is read or written."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        bus = subprocess.Popen(
            ["dbus-daemon", "--session", "--nofork", "--print-address=1"],
            stdout=subprocess.PIPE,
            text=True,
        )
        keyring = None
        try:
            assert bus.stdout is not None
            address = bus.stdout.readline().strip()
            env = {
                "HOME": str(home),
                "XDG_DATA_HOME": str(home / "share"),
                "DBUS_SESSION_BUS_ADDRESS": address,
            }
            keyring = subprocess.Popen(
                ["gnome-keyring-daemon", "--unlock", "--foreground", "--components=secrets"],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={**env, "PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(home)},
                text=True,
            )
            assert keyring.stdin is not None
            keyring.stdin.write("smoke")  # the login password: makes the keyring, unlocked
            keyring.stdin.close()
            subprocess.run(
                ["gdbus", "wait", "--session", "--timeout", "20", "org.freedesktop.secrets"],
                env={"DBUS_SESSION_BUS_ADDRESS": address, "PATH": os.environ["PATH"]},
                check=True,
            )
            yield env, home / "share" / "aios"
        finally:
            for proc in (keyring, bus):
                if proc is not None:
                    proc.terminate()
                    proc.wait(10)
