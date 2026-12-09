"""The platform layer: Windows ships, other OSes run dev tools only, and no OS checks leak out."""

import importlib
import os
import re
import sys
from pathlib import Path

import pytest

from aios_common import keystore, platforms
from aios_common.platforms import (
    GenericPlatform,
    LinuxPlatform,
    MacOSPlatform,
    PosixPlatform,
    UnsupportedPlatform,
    WindowsPlatform,
)
from aios_common.platforms.windows import GIB, ram_gb

ROOT = Path(__file__).resolve().parents[4]
PLATFORM_DIR = ROOT / "packages/py/aios-common/src/aios_common/platforms"
# Production Python code (tests and build tools may name an OS).
SOURCES = [
    ROOT / "packages/py/aios-common/src",
    ROOT / "services/backend/aios_backend",
    ROOT / "services/backend/db",
]
OS_SPECIFIC = re.compile(
    r"\bwinreg\b|\bwindll\b|getwindowsversion|sys\.platform|os\.name\b|LOCALAPPDATA|XDG_"
    r"|\bdarwin\b|Library/Application Support|/etc/aios|\bsysctl"
)


def test_only_windows_ships() -> None:
    assert WindowsPlatform.shipped is True
    assert GenericPlatform.shipped is False
    assert MacOSPlatform.shipped is False  # being ported (ADR 0018)
    assert LinuxPlatform.shipped is False
    assert platforms.require_shipped(WindowsPlatform()).id == "windows"
    with pytest.raises(UnsupportedPlatform):
        platforms.require_shipped(GenericPlatform())


def test_current_platform_matches_this_machine() -> None:
    expected = {"win32": "windows", "darwin": "macos", "linux": "linux"}.get(
        sys.platform, "generic"
    )
    assert platforms.current().id == expected


def test_windows_data_folder_is_under_local_app_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert WindowsPlatform().data_dir() == tmp_path / "AIOS"


def test_windows_operator_folder_is_machine_wide(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """G-06: settings an operator sets for every user (the Company AI server) live outside the
    per-user data folder, in the machine-wide program-data folder."""
    monkeypatch.setenv("ProgramData", str(tmp_path))
    assert WindowsPlatform().operator_dir() == tmp_path / "AIOS"


def test_generic_operator_folder_is_the_config_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert GenericPlatform().operator_dir() == tmp_path / "AIOS"


def test_hardware_of_this_machine(tmp_path: Path) -> None:
    hw = platforms.current().hardware(tmp_path / "models")
    assert hw.cores >= 1 and hw.ram_gb >= 0 and hw.free_disk_gb >= 0 and hw.cpu and hw.os
    if sys.platform == "win32":
        assert hw.os.startswith("Windows") and hw.ram_gb > 0


@pytest.mark.parametrize(
    ("installed_gib", "usable_gib", "expected"),
    [
        (8, 7.4, 8),  # 8 GB laptop, graphics take a share: still 8 GB (test findings, issue 2)
        (8, 6.0, 8),  # 2 GB kept for the graphics
        (16, 15.8, 16),
        (20, 19.7, 20),
        (4, 3.6, 4),  # still under the 8 GB minimum
        (None, 7.4, 8),  # Windows cannot say what is installed: usable, rounded up
        (None, 3.6, 4),
    ],
)
def test_memory_is_what_is_installed_not_what_windows_can_use(
    installed_gib: int | None, usable_gib: float, expected: int
) -> None:
    installed_kib = installed_gib * 1024 * 1024 if installed_gib else None
    assert ram_gb(installed_kib, int(usable_gib * GIB)) == expected


@pytest.mark.skipif(sys.platform != "win32", reason="reads this Windows machine")
def test_installed_memory_is_at_least_the_usable_memory() -> None:
    # The module, not the hardware() function the package also exports under that name.
    hardware = importlib.import_module("aios_common.platforms.windows.hardware")

    usable = hardware._usable_bytes()
    assert usable > 0
    assert hardware.ram_gb(hardware._installed_kib(), usable) >= usable // GIB


def test_installed_windows_app_keeps_models_in_its_install_folder(tmp_path: Path) -> None:
    exe = tmp_path / "AIOS" / "resources" / "backend" / "backend.exe"
    assert WindowsPlatform().installed_models_dir(exe) == tmp_path / "AIOS" / "models"


def test_elsewhere_models_live_in_the_data_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # An app bundle (macOS) or a system install folder cannot be written to.
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    exe = Path("/Applications/AIOS.app/Contents/Resources/backend/backend")
    assert GenericPlatform().installed_models_dir(exe) == tmp_path / "AIOS" / "models"


def test_posix_children_get_a_private_minimal_environment(tmp_path: Path) -> None:
    env = PosixPlatform.child_env(GenericPlatform(), tmp_path / "bin", tmp_path / "tmp")
    assert env["PATH"].startswith(f"{tmp_path / 'bin'}:")  # its own folder first
    assert {env["HOME"], env["TMPDIR"], env["XDG_CONFIG_HOME"]} == {str(tmp_path / "tmp")}
    assert not any(k.startswith(("LD_", "DYLD_")) for k in env)  # libraries come from rpath
    assert GenericPlatform.orphan_parent_pid == 1


def test_the_key_store_child_keeps_the_real_home_only_on_macos(tmp_path: Path) -> None:
    """The evidence writer reads its key from the Keychain, which is found through HOME; the
    engines keep their private HOME (child_env)."""
    pwd = pytest.importorskip("pwd")

    assert MacOSPlatform().keystore_env() == {"HOME": pwd.getpwuid(os.getuid()).pw_dir}
    assert GenericPlatform().keystore_env() == {}  # the base: nothing more is needed


def test_no_hardware_claims_unified_memory_by_default(tmp_path: Path) -> None:
    assert GenericPlatform().hardware(tmp_path).unified_memory is False


def test_os_specific_code_lives_only_in_the_platform_layer() -> None:
    offenders = [
        f"{path.relative_to(ROOT)}:{n}"
        for source in SOURCES
        for path in source.rglob("*.py")
        if PLATFORM_DIR not in path.parents
        for n, line in enumerate(path.read_text("utf-8").splitlines(), 1)
        if OS_SPECIFIC.search(line)
    ]
    assert offenders == [], "move OS-specific code into aios_common/platforms: " + ", ".join(
        offenders
    )


def test_shipped_platform_refuses_an_unexpected_key_store(monkeypatch: pytest.MonkeyPatch) -> None:
    class PlaintextKeyring:  # what a misconfigured machine could fall back to
        pass

    monkeypatch.setattr(platforms, "current", WindowsPlatform)
    monkeypatch.setattr(keystore.keyring, "get_keyring", PlaintextKeyring)
    keystore._checked.cache_clear()
    try:
        with pytest.raises(keystore.KeystoreUnavailable):
            keystore.get_secret("db-key")
    finally:
        keystore._checked.cache_clear()


def test_macos_folders_keystore_and_gpu_build() -> None:
    mac = MacOSPlatform()
    assert mac.data_dir() == Path.home() / "Library" / "Application Support" / "AIOS"
    assert mac.operator_dir() == Path("/Library/Application Support/AIOS")
    assert mac.keyring_backend == "keyring.backends.macOS.Keyring"
    assert mac.gpu_build == "metal"
    assert mac.orphan_parent_pid == 1  # launchd
    exe = Path("/Applications/AIOS.app/Contents/Resources/backend/backend")
    assert mac.installed_models_dir(exe) == mac.data_dir() / "models"  # never inside the bundle


def test_macos_hardware_from_sysctl(tmp_path: Path) -> None:
    from aios_common.platforms.macos.hardware import hardware

    strings = {"machdep.cpu.brand_string": "Apple M2 Pro", "kern.osproductversion": "15.2"}
    numbers = {"hw.memsize": 32 * GIB, "hw.physicalcpu": 12}
    hw = hardware(tmp_path, strings.get, numbers.get)
    assert (hw.cpu, hw.ram_gb, hw.usable_ram_bytes, hw.physical_cores) == (
        "Apple M2 Pro",
        32,
        32 * GIB,
        12,
    )
    assert hw.unified_memory is True and hw.vram_gb is None
    assert hw.gpu_name == "Apple M2 Pro graphics" and hw.gpu_driver_ok is True
    assert hw.memory_bandwidth_gbs == hw.gpu_bandwidth_gbs == 200.0
    assert hw.os == "macOS 15.2"


def test_macos_hardware_of_an_unknown_chip(tmp_path: Path) -> None:
    from aios_common.platforms.macos.hardware import hardware

    hw = hardware(
        tmp_path, {"machdep.cpu.brand_string": "Apple M9"}.get, {"hw.memsize": 8 * GIB}.get
    )
    assert hw.memory_bandwidth_gbs is None and hw.ram_gb == 8 and hw.unified_memory is True


@pytest.mark.skipif(sys.platform != "darwin", reason="reads this Mac")
def test_this_mac_is_read_with_sysctl(tmp_path: Path) -> None:
    hw = MacOSPlatform().hardware(tmp_path)
    assert hw.ram_gb > 0 and hw.cpu and hw.os.startswith("macOS")


def test_a_test_build_may_start_on_an_os_that_does_not_ship() -> None:
    with pytest.raises(UnsupportedPlatform):
        platforms.require_shipped(MacOSPlatform())
    assert platforms.require_shipped(MacOSPlatform(), test_build=True).id == "macos"


def test_linux_folders_keystore_and_gpu_build(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    linux = LinuxPlatform()
    assert linux.data_dir() == tmp_path / "AIOS"
    assert linux.operator_dir() == Path("/etc/aios")
    assert linux.keyring_backend == "keyring.backends.SecretService.Keyring"
    assert (linux.gpu_build, linux.orphan_parent_pid, linux.orphan_parent_names) == (
        "vulkan",
        1,
        ("systemd",),
    )


def test_linux_hardware_from_proc_and_sys(tmp_path: Path) -> None:
    from aios_common.platforms.linux.hardware import hardware

    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "cpuinfo").write_text("processor\t: 0\nmodel name\t: AMD Ryzen 7 7840U\n")
    (proc / "meminfo").write_text("MemTotal:       32617036 kB\nMemFree: 1 kB\n")
    drm = tmp_path / "drm"
    for card, vendor, vram in (("card0", "0x1002", str(8 * GIB)), ("card1", "0x8086", None)):
        dev = drm / card / "device"
        dev.mkdir(parents=True)
        (dev / "vendor").write_text(vendor + "\n")
        (dev / "driver").mkdir()
        if vram:
            (dev / "mem_info_vram_total").write_text(vram)
    (drm / "card0-HDMI-A-1").mkdir()  # a connector, not a card
    hw = hardware(tmp_path / "disk", proc=proc, drm=drm, dmi=tmp_path / "no-dmi")
    assert (hw.cpu, hw.ram_gb, hw.gpu_name, hw.vram_gb, hw.gpu_driver_ok) == (
        "AMD Ryzen 7 7840U",
        31,
        "AMD graphics",
        8,
        True,
    )
    assert hw.memory_label is None and hw.unified_memory is False  # no root: no SMBIOS
