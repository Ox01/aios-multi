"""Linux: being ported, not shipped yet (ADR 0018).

Data in $XDG_DATA_HOME/AIOS (normally ~/.local/share/AIOS), operator settings in /etc/aios, keys
in the desktop's Secret Service (GNOME Keyring, KWallet), hardware from /proc and /sys
(``hardware``), the GPU build is Vulkan. Child processes start as on every POSIX system
(``posix``); no kill-on-close job yet (ADR 0018, D1). Without a Secret Service the key store is
refused (ADR 0018, D5): there is no fallback to a file.
"""

import os
from pathlib import Path

from aios_common.platforms.base import Hardware
from aios_common.platforms.linux.hardware import hardware
from aios_common.platforms.posix import PosixPlatform

__all__ = ["LinuxPlatform"]


class LinuxPlatform(PosixPlatform):
    id = "linux"
    shipped = False
    keyring_backend = "keyring.backends.SecretService.Keyring"
    gpu_build = "vulkan"
    # The systemd user manager adopts orphans of the session instead of init.
    orphan_parent_names = ("systemd",)

    def data_dir(self) -> Path:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        return Path(base) / "AIOS"

    def operator_dir(self) -> Path:
        return Path("/etc/aios")

    def hardware(self, disk: Path) -> Hardware:
        return hardware(disk)
