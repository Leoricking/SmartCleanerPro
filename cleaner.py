import os
import shutil
import subprocess
import ctypes
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Tuple


@dataclass
class FileItem:
    path: str
    size: int
    category_key: str
    category_name: str


@dataclass
class ScanResult:
    files: List[FileItem]
    total_size: int
    failed_count: int


def bytes_to_mb(value: int) -> float:
    return value / (1024 * 1024)


def safe_exists(path: str) -> bool:
    try:
        return os.path.exists(path)
    except Exception:
        return False


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_forbidden_path(path: str) -> bool:
    normalized = os.path.abspath(path).lower()

    forbidden = [
        r"c:\windows\system32",
        r"c:\windows\winsxs",
        r"c:\program files",
        r"c:\program files (x86)",
        r"c:\windows\installer",
    ]

    for item in forbidden:
        if normalized == item or normalized.startswith(item + os.sep):
            return True

    return False


def iter_files_under_path(path: str) -> Iterable[str]:
    if not safe_exists(path):
        return

    if is_forbidden_path(path):
        return

    if os.path.isfile(path):
        yield path
        return

    if os.path.isdir(path):
        for root, _, files in os.walk(path, topdown=True):
            if is_forbidden_path(root):
                continue

            for name in files:
                full_path = os.path.join(root, name)
                if not is_forbidden_path(full_path):
                    yield full_path


def scan_targets(
    category_paths: Dict[str, Tuple[str, List[str]]],
    progress_callback: Optional[Callable[[str, int, int], None]] = None,
    stop_flag: Optional[Callable[[], bool]] = None,
) -> ScanResult:
    files: List[FileItem] = []
    total_size = 0
    failed_count = 0

    for category_key, (category_name, paths) in category_paths.items():
        if stop_flag and stop_flag():
            break

        for base_path in paths:
            if stop_flag and stop_flag():
                break

            for file_path in iter_files_under_path(base_path) or []:
                if stop_flag and stop_flag():
                    break

                try:
                    size = os.path.getsize(file_path)
                    item = FileItem(
                        path=file_path,
                        size=size,
                        category_key=category_key,
                        category_name=category_name,
                    )
                    files.append(item)
                    total_size += size

                    if progress_callback:
                        progress_callback(file_path, size, len(files))

                except Exception:
                    failed_count += 1

    files.sort(key=lambda x: x.size, reverse=True)

    return ScanResult(
        files=files,
        total_size=total_size,
        failed_count=failed_count,
    )


def remove_empty_dirs(paths: List[str]) -> None:
    for base in paths:
        if not os.path.isdir(base):
            continue

        if is_forbidden_path(base):
            continue

        for root, dirs, _ in os.walk(base, topdown=False):
            for dirname in dirs:
                target = os.path.join(root, dirname)
                try:
                    if not is_forbidden_path(target):
                        os.rmdir(target)
                except Exception:
                    pass


def clean_files(
    files: List[FileItem],
    progress_callback: Optional[Callable[[FileItem, int, int, float, Dict[str, float]], None]] = None,
    stop_flag: Optional[Callable[[], bool]] = None,
) -> Dict[str, object]:
    removed = 0
    failed = 0
    freed_bytes = 0
    total = len(files)

    stats: Dict[str, float] = {}

    for index, item in enumerate(files, start=1):
        if stop_flag and stop_flag():
            return {
                "stopped": True,
                "removed": removed,
                "failed": failed,
                "freed_mb": round(bytes_to_mb(freed_bytes), 2),
                "stats": stats,
            }

        try:
            if is_forbidden_path(item.path):
                failed += 1
                continue

            if os.path.isfile(item.path):
                os.remove(item.path)

                removed += 1
                freed_bytes += item.size

                stats[item.category_name] = stats.get(item.category_name, 0.0) + bytes_to_mb(item.size)

                if progress_callback:
                    progress_callback(
                        item,
                        index,
                        total,
                        bytes_to_mb(freed_bytes),
                        stats.copy(),
                    )
            else:
                failed += 1

        except Exception:
            failed += 1

    return {
        "stopped": False,
        "removed": removed,
        "failed": failed,
        "freed_mb": round(bytes_to_mb(freed_bytes), 2),
        "stats": {k: round(v, 2) for k, v in stats.items()},
    }


def run_windows_component_cleanup() -> Tuple[bool, str]:
    if not is_admin():
        return (
            False,
            "Windows Component Cleanup 需要系統管理員權限。\n\n"
            "請用以下方式啟動：\n"
            "1. 關閉目前程式\n"
            "2. 右鍵 run.bat 或 SmartCleanerPro.exe\n"
            "3. 選擇「以系統管理員身分執行」\n"
            "4. 再按一次 Windows Component Cleanup"
        )

    command = [
        "dism",
        "/online",
        "/cleanup-image",
        "/startcomponentcleanup",
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="mbcs",
            errors="replace",
        )

        output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()

        if result.returncode == 0:
            return (
                True,
                "Windows Component Cleanup 已完成。\n\n"
                "DISM 已安全清理 Windows 元件殘留。"
            )

        return (
            False,
            "Windows Component Cleanup 執行失敗。\n\n"
            f"Return code: {result.returncode}\n\n"
            f"{output}"
        )

    except Exception as exc:
        return False, f"Windows Component Cleanup 發生錯誤：\n{exc}"


def empty_recycle_bin() -> Tuple[bool, str]:
    command = (
        'powershell -NoProfile -ExecutionPolicy Bypass '
        '-Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"'
    )

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding="mbcs",
            errors="replace",
        )
        output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()

        if result.returncode == 0:
            return True, output or "Recycle Bin emptied."

        return False, output or "Failed to empty Recycle Bin."

    except Exception as exc:
        return False, str(exc)