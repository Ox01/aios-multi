"""Linux hardware, read from /proc and /sys (no program is started).

Processor and memory from /proc; graphics cards from /sys/class/drm (AMD cards report their own
memory there); an NVIDIA card's memory bandwidth from the driver's NVML; memory type and speed
from the firmware's SMBIOS table when it is readable (usually only by root). Nothing leaves the
machine.
"""

import ctypes
import os
import platform
import shutil
from pathlib import Path

from aios_common.platforms import nvml
from aios_common.platforms.base import Hardware, physical_cores
from aios_common.platforms.smbios import parse_memory

GIB = 1024**3
PROC = Path("/proc")
DRM = Path("/sys/class/drm")
DMI_TABLE = Path("/sys/firmware/dmi/tables/DMI")
# PCI vendor ids of graphics cards.
VENDORS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}


def cpu_name(cpuinfo: str) -> str | None:
    for line in cpuinfo.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "model name" and value.strip():
            return value.strip()
    return None


def mem_total_bytes(meminfo: str) -> int:
    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            return int(line.split()[1]) * 1024  # kB
    return 0


def gpus(drm: Path = DRM) -> list[tuple[str, int | None, bool]]:
    """(vendor, memory in bytes or None, driver loaded) of each graphics card."""
    found = []
    for card in sorted(drm.glob("card[0-9]*")):
        if "-" in card.name:  # card0-HDMI-A-1: a connector, not a card
            continue
        device = card / "device"
        vendor = _read(device / "vendor")
        if vendor is None:
            continue
        vram = _read(device / "mem_info_vram_total")  # AMD
        found.append(
            (
                VENDORS.get(vendor, f"PCI vendor {vendor}"),
                int(vram) if vram and vram.isdigit() else None,
                (device / "driver").exists(),
            )
        )
    return found


def _read(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except OSError:
        return None


def _best_gpu(drm: Path = DRM) -> tuple[str | None, int | None, bool]:
    """The card with the most memory of its own (a separate card), else the first one."""
    cards = gpus(drm)
    if not cards:
        return None, None, False
    vendor, vram, driver = max(cards, key=lambda c: c[1] or 0)
    return f"{vendor} graphics", round(vram / GIB) if vram else None, driver


def _nvidia_bandwidth_gbs() -> float | None:
    try:
        library = ctypes.CDLL("libnvidia-ml.so.1")
    except OSError:
        return None
    return nvml.max_memory_bandwidth_gbs(library)


def hardware(disk: Path, proc: Path = PROC, drm: Path = DRM, dmi: Path = DMI_TABLE) -> Hardware:
    """This machine's hardware. ``disk``: a folder on the drive models are stored on."""
    disk.mkdir(parents=True, exist_ok=True)
    memory = mem_total_bytes(_read(proc / "meminfo") or "")
    gpu_name, vram_gb, driver_ok = _best_gpu(drm)
    try:
        smbios = parse_memory(dmi.read_bytes())
    except (OSError, ValueError, IndexError):
        smbios = None
    return Hardware(
        cpu=cpu_name(_read(proc / "cpuinfo") or "") or platform.machine() or "Unknown processor",
        cores=os.cpu_count() or 1,
        physical_cores=physical_cores(),
        ram_gb=round(memory / GIB),
        gpu_name=gpu_name,
        vram_gb=vram_gb,
        gpu_driver_ok=driver_ok,
        free_disk_gb=shutil.disk_usage(disk).free // GIB,
        os=f"Linux {platform.release()}",
        usable_ram_bytes=memory,
        memory_label=smbios.label if smbios else None,
        memory_bandwidth_gbs=smbios.bandwidth_gbs if smbios else None,
        gpu_bandwidth_gbs=_nvidia_bandwidth_gbs() if gpu_name == "NVIDIA graphics" else None,
    )
