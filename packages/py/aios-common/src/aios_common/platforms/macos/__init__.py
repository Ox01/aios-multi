"""macOS on Apple silicon: being ported, not shipped yet (ADR 0022).

Data in ~/Library/Application Support/AIOS, keys in the login Keychain, hardware from sysctl
(``hardware``), the GPU build is Metal. Child processes start as on every POSIX system
(``posix``). Nothing kills them yet when the backend is killed outright: the base job does
nothing, and orphans are ended at the next start (IPC-52; IPC-50 on POSIX is ADR 0022, D1).
"""

import os
from pathlib import Path

from aios_common.platforms.base import Hardware
from aios_common.platforms.macos.hardware import hardware
from aios_common.platforms.posix import PosixPlatform

__all__ = ["MacOSPlatform"]


class MacOSPlatform(PosixPlatform):
    id = "macos"
    shipped = False
    keyring_backend = "keyring.backends.macOS.Keyring"
    gpu_build = "metal"
    gpu_shares_memory = True  # Apple silicon: the graphics processor uses the system memory

    def data_dir(self) -> Path:
        return Path.home() / "Library" / "Application Support" / "AIOS"

    def operator_dir(self) -> Path:
        return Path("/Library/Application Support/AIOS")

    def hardware(self, disk: Path) -> Hardware:
        return hardware(disk)

    def child_env(
        self, bin_dir: Path, temp_dir: Path, *, key_store: bool = False
    ) -> dict[str, str]:
        env = super().child_env(bin_dir, temp_dir)
        if key_store:
            # The Keychain finds the user's login keychain through HOME, so a child that reads
            # its key there needs the real home folder, not the private one it gets otherwise.
            import pwd  # POSIX only: the module still imports on Windows, for the tests there

            env["HOME"] = pwd.getpwuid(os.getuid()).pw_dir
        return env
