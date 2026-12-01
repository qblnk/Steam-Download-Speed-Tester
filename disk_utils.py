from __future__ import annotations

import ctypes
import logging
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import i18n

try:
    import psutil
except ImportError:
    psutil = None

LOGGER = logging.getLogger(__name__)

BYTES_IN_MB = 1024 * 1024


class DiskError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class DiskInfo:

    path: Path
    total_bytes: int
    free_bytes: int
    label: str = ""

    @property
    def free_gb(self) -> float:
        return self.free_bytes / (1024**3)

    @property
    def total_gb(self) -> float:
        return self.total_bytes / (1024**3)


def format_bytes(value: float, decimals: int = 1) -> str:
    units = i18n.byte_units()
    number = float(max(value, 0))
    unit = units[0]
    for unit in units:
        if number < 1024.0 or unit == units[-1]:
            break
        number /= 1024.0
    return f"{number:.{decimals}f} {unit}"


def format_disk_label(disk: DiskInfo) -> str:
    name = str(disk.path)
    prefix = f"{disk.label} " if disk.label else ""
    return i18n.t(
        "disk.label",
        prefix=prefix,
        name=name,
        free=format_bytes(disk.free_bytes),
        total=format_bytes(disk.total_bytes),
    )


def _windows_volume_label(root: str) -> str:
    if sys.platform != "win32":
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(261)
        ctypes.windll.kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(root),
            buffer,
            261,
            None,
            None,
            None,
            None,
            0,
        )
        return buffer.value.strip()
    except (AttributeError, OSError, ValueError):
        return ""


def _windows_roots_without_psutil() -> list[str]:
    roots: list[str] = []
    try:
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for index in range(26):
            if bitmask & (1 << index):
                roots.append(f"{chr(ord('A') + index)}:\\")
    except (AttributeError, OSError, ValueError):
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            root = f"{letter}:\\"
            if os.path.exists(root):
                roots.append(root)
    return roots


def _add_disk(
    disks: list[DiskInfo], seen: set[str], path: Path, label: str = ""
) -> None:
    try:
        resolved = path.resolve(strict=False)
        key = os.path.normcase(str(resolved))
        if key in seen or not resolved.exists():
            return
        usage = shutil.disk_usage(resolved)
        if usage.total <= 0:
            return
        seen.add(key)
        disks.append(
            DiskInfo(
                path=resolved,
                total_bytes=usage.total,
                free_bytes=usage.free,
                label=label,
            )
        )
    except (OSError, ValueError) as exc:
        LOGGER.debug("Cannot inspect disk %s: %s", path, exc)


def get_disks() -> list[DiskInfo]:
    disks: list[DiskInfo] = []
    seen: set[str] = set()

    if psutil is not None:
        try:
            partitions = psutil.disk_partitions(all=False)
        except (OSError, RuntimeError) as exc:
            LOGGER.warning("psutil.disk_partitions failed: %s", exc)
            partitions = []
        for partition in partitions:
            mountpoint = partition.mountpoint
            options = (partition.opts or "").lower()
            if sys.platform == "win32" and (
                "cdrom" in options or not partition.fstype
            ):
                continue
            label = (
                _windows_volume_label(mountpoint)
                if sys.platform == "win32"
                else ""
            )
            _add_disk(disks, seen, Path(mountpoint), label)

    if sys.platform == "win32":
        for root in _windows_roots_without_psutil():
            _add_disk(disks, seen, Path(root), _windows_volume_label(root))
    else:
        _add_disk(disks, seen, Path("/"))
        home = Path.home()
        _add_disk(disks, seen, home)
        if sys.platform == "darwin":
            volumes = Path("/Volumes")
            if volumes.is_dir():
                for child in volumes.iterdir():
                    if child.is_dir():
                        _add_disk(disks, seen, child)


    def sort_key(disk: DiskInfo) -> tuple[str, str]:
        return (str(disk.path).lower(), disk.label.lower())

    disks.sort(key=sort_key)
    if not disks:


        _add_disk(disks, seen, Path.home())
    return disks


def disk_info_for_path(path: Path) -> DiskInfo:
    path = Path(path).expanduser()
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        raise DiskError(i18n.t("disk.free_error", path=path, error=exc)) from exc
    label = _windows_volume_label(str(path.anchor)) if sys.platform == "win32" else ""
    return DiskInfo(path=path, total_bytes=usage.total, free_bytes=usage.free, label=label)


def validate_target(path: Path, min_free_mb: int = 512) -> DiskInfo:
    target = Path(path).expanduser()
    try:
        target = target.resolve(strict=False)
    except OSError as exc:
        raise DiskError(i18n.t("disk.invalid_path", path=path)) from exc

    if not target.exists():
        raise DiskError(i18n.t("disk.not_exist", target=target))
    if not target.is_dir():
        raise DiskError(i18n.t("disk.not_dir", target=target))

    probe_path: Path | None = None
    try:
        fd, probe_name = tempfile.mkstemp(
            prefix=".steam-speed-write-test-", suffix=".tmp", dir=target
        )
        probe_path = Path(probe_name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(b"\0" * BYTES_IN_MB)
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as exc:
        raise DiskError(
            i18n.t("disk.no_write", target=target, error=exc)
        ) from exc
    finally:
        if probe_path is not None:
            try:
                probe_path.unlink(missing_ok=True)
            except OSError:
                LOGGER.debug("Could not remove write probe %s", probe_path)

    try:
        info = disk_info_for_path(target)
    except DiskError:
        raise
    required = max(0, int(min_free_mb)) * BYTES_IN_MB
    if info.free_bytes < required:
        raise DiskError(
            i18n.t(
                "disk.not_enough",
                free=format_bytes(info.free_bytes),
                required=format_bytes(required),
            )
        )
    return info


class TempWorkspace:

    def __init__(self, target: Path) -> None:
        self.target = Path(target)
        self.path: Path | None = None
        self._failed_cleanup: list[Path] = []

    def create(self) -> Path:
        if self.path is not None:
            return self.path
        try:
            self.target.mkdir(parents=True, exist_ok=True)
            self.path = Path(
                tempfile.mkdtemp(prefix=".steam-download-speed-test-", dir=self.target)
            )
        except OSError as exc:
            raise DiskError(
                i18n.t("disk.temp_create", target=self.target, error=exc)
            ) from exc
        LOGGER.info("Temporary workspace: %s", self.path)
        return self.path

    def file_path(self, name: str) -> Path:
        if self.path is None:
            raise DiskError(i18n.t("disk.temp_not_created"))
        safe_name = Path(name).name
        if not safe_name:
            raise DiskError(i18n.t("disk.temp_empty_name"))
        return self.path / safe_name

    def free_bytes(self) -> int:
        try:
            return shutil.disk_usage(self.path or self.target).free
        except OSError:
            return 0

    def cleanup(self) -> None:
        if self.path is None:
            return
        path = self.path
        self.path = None
        if not path.exists():
            return
        try:
            for child in path.iterdir():
                try:
                    if child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child, ignore_errors=True)
                    else:
                        child.unlink(missing_ok=True)
                except OSError as exc:
                    self._failed_cleanup.append(child)
                    LOGGER.warning("Could not remove temp file %s: %s", child, exc)
            path.rmdir()
            LOGGER.info("Temporary workspace removed: %s", path)
        except OSError as exc:
            LOGGER.warning("Could not remove temp workspace %s: %s", path, exc)
        if self._failed_cleanup:
            LOGGER.warning(
                "Some temporary files could not be deleted: %s",
                ", ".join(str(item) for item in self._failed_cleanup),
            )

    def __enter__(self) -> "TempWorkspace":
        self.create()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.cleanup()


def probe_disks(disks: Iterable[DiskInfo]) -> list[DiskInfo]:
    refreshed: list[DiskInfo] = []
    for disk in disks:
        try:
            usage = shutil.disk_usage(disk.path)
            refreshed.append(
                DiskInfo(
                    path=disk.path,
                    total_bytes=usage.total,
                    free_bytes=usage.free,
                    label=disk.label,
                )
            )
        except OSError:
            refreshed.append(disk)
    return refreshed
