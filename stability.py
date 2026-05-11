"""
stability.py – System Stability / IO 分流 backend for SmartCleanerPro.

Covers:
  - Drive safety checks (type, free space, SMART)
  - Folder creation on target drive
  - User & system TEMP/TMP redirection (registry + broadcast)
  - Crash-dump registry configuration (CrashControl)
  - Pagefile via WMI/PowerShell
  - Backup & rollback of all modified settings
  - Log append to <drive>:\\SmartCleanerPro\\Logs\\stability.log
"""

import ctypes
import os
import shutil
import subprocess
import winreg
from datetime import datetime
from typing import Dict, List, Tuple

CRASH_CTRL_KEY = r"SYSTEM\CurrentControlSet\Control\CrashControl"
SYS_ENV_KEY    = r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
USER_ENV_KEY   = "Environment"


# ──────────────────────────────────────────────────────────────────────────────
# Utilities
# ──────────────────────────────────────────────────────────────────────────────

def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _write_log(drive: str, lines: List[str]) -> None:
    log_dir = os.path.join(f"{drive.upper()}:\\", "SmartCleanerPro", "Logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "stability.log")
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_path, "a", encoding="utf-8") as fh:
            for line in lines:
                fh.write(f"[{ts}] {line}\n")
    except Exception:
        pass


def _reg_read(hive, subkey: str, name: str, default: str = "") -> str:
    try:
        with winreg.OpenKey(hive, subkey) as k:
            val, _ = winreg.QueryValueEx(k, name)
            return str(val)
    except Exception:
        return default


def _broadcast_env_change() -> None:
    try:
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        SMTO_ABORTIFHUNG = 0x0002
        result = ctypes.c_long(0)
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment",
            SMTO_ABORTIFHUNG, 5000, ctypes.byref(result),
        )
    except Exception:
        pass


# ──────────────────────────────────────────────────────────────────────────────
# Current settings reader
# ──────────────────────────────────────────────────────────────────────────────

def get_current_settings() -> Dict:
    return {
        "user_temp":    _reg_read(winreg.HKEY_CURRENT_USER,  USER_ENV_KEY,   "TEMP"),
        "user_tmp":     _reg_read(winreg.HKEY_CURRENT_USER,  USER_ENV_KEY,   "TMP"),
        "sys_temp":     _reg_read(winreg.HKEY_LOCAL_MACHINE, SYS_ENV_KEY,    "TEMP"),
        "sys_tmp":      _reg_read(winreg.HKEY_LOCAL_MACHINE, SYS_ENV_KEY,    "TMP"),
        "dump_enabled": _reg_read(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, "CrashDumpEnabled", "?"),
        "dump_file":    _reg_read(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, "DumpFile",         "?"),
        "minidump_dir": _reg_read(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, "MinidumpDir",      "?"),
        "pagefile":     _get_pagefile_info(),
    }


def _get_pagefile_info() -> str:
    ps = (
        "Get-WmiObject Win32_PageFileSetting | "
        "Select-Object Name, InitialSize, MaximumSize | Format-List"
    )
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=15)
        return (r.stdout or "").strip() or "（找不到 Pagefile 設定）"
    except Exception as exc:
        return f"Error: {exc}"


def _get_pagefile_settings_structured() -> List[Dict]:
    ps = (
        "Get-WmiObject Win32_PageFileSetting | "
        "ForEach-Object { Write-Output ($_.Name + '|' + $_.InitialSize + '|' + $_.MaximumSize) }"
    )
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=15)
        results = []
        for line in (r.stdout or "").strip().splitlines():
            parts = line.strip().split("|")
            if len(parts) == 3:
                try:
                    results.append({
                        "name":    parts[0].strip(),
                        "initial": int(parts[1].strip()),
                        "maximum": int(parts[2].strip()),
                    })
                except ValueError:
                    pass
        return results
    except Exception:
        return []


def format_settings_display(s: Dict) -> str:
    dump_map = {"1": "Complete (1)", "2": "Kernel (2)", "3": "Small (3)", "7": "Automatic (7)"}
    dump_str = dump_map.get(str(s.get("dump_enabled", "")), s.get("dump_enabled", "?"))
    lines = [
        "── TEMP / TMP ─────────────────────────────────────────",
        f"  User  TEMP : {s.get('user_temp', '?')}",
        f"  User  TMP  : {s.get('user_tmp',  '?')}",
        f"  Sys   TEMP : {s.get('sys_temp',  '?')}",
        f"  Sys   TMP  : {s.get('sys_tmp',   '?')}",
        "",
        "── Crash Dump ──────────────────────────────────────────",
        f"  Type        : {dump_str}",
        f"  DumpFile    : {s.get('dump_file',    '?')}",
        f"  MinidumpDir : {s.get('minidump_dir', '?')}",
        "",
        "── Pagefile ────────────────────────────────────────────",
        s.get("pagefile", "?"),
    ]
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# Drive safety check
# ──────────────────────────────────────────────────────────────────────────────

def check_drive(drive: str) -> Tuple[bool, str, Dict]:
    """Returns (ok, message, details). ok=True with ⚠ prefix = SMART warning."""
    drive = drive.upper().rstrip(":\\")
    root  = f"{drive}:\\"
    details: Dict = {}

    if not os.path.exists(root):
        return False, f"磁碟 {drive}: 不存在。", {}

    # Drive type
    try:
        dt = ctypes.windll.kernel32.GetDriveTypeW(root)
        type_map = {0: "Unknown", 1: "NoRootDir", 2: "Removable/USB",
                    3: "Fixed",   4: "Remote/Network", 5: "CD-ROM", 6: "RAM Disk"}
        type_name = type_map.get(dt, str(dt))
        details["drive_type"] = type_name
        if dt != 3:
            return False, (
                f"磁碟 {drive}: 類型為「{type_name}」，"
                "需為固定磁碟（不支援 USB / 卸除式 / 網路磁碟）。"
            ), details
    except Exception as exc:
        details["drive_type_error"] = str(exc)

    # Free space ≥ 50 GB
    try:
        usage  = shutil.disk_usage(root)
        free_gb = usage.free / (1024 ** 3)
        details["free_gb"] = round(free_gb, 1)
        if free_gb < 50:
            return False, (
                f"磁碟 {drive}: 可用空間不足，"
                f"目前 {free_gb:.1f} GB，需要至少 50 GB。"
            ), details
    except Exception as exc:
        details["disk_usage_error"] = str(exc)

    # SMART (best-effort — warning only, never block)
    smart_ok, smart_msg = _check_smart(drive)
    details["smart"] = smart_msg
    free_label = f"{details.get('free_gb', '?')} GB 可用"
    if not smart_ok:
        return True, (
            f"⚠ SMART 警告：{smart_msg}\n"
            f"磁碟 {drive}: 通過基本檢查（{free_label}），"
            "但建議確認磁碟健康狀態後再繼續。"
        ), details

    return True, f"✓ 磁碟 {drive}: 通過所有安全檢查。（{free_label}，{smart_msg}）", details


def _check_smart(drive: str) -> Tuple[bool, str]:
    ps = (
        f"$p = Get-Partition -DriveLetter {drive} -ErrorAction SilentlyContinue; "
        f"if ($p) {{ $d = $p | Get-Disk -ErrorAction SilentlyContinue; "
        f"if ($d) {{ Write-Output ($d.HealthStatus + '|' + $d.OperationalStatus) }} "
        f"else {{ Write-Output 'DISK_NOT_FOUND' }} }} "
        f"else {{ Write-Output 'PARTITION_NOT_FOUND' }}"
    )
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=20)
        output = (r.stdout or "").strip()
        if not output or "NOT_FOUND" in output:
            return True, "無法取得 SMART 資訊"
        parts  = output.split("|")
        health = parts[0].strip() if parts else output
        if health.lower() in ("unhealthy", "failed", "critical"):
            return False, f"磁碟狀態異常: {health}"
        return True, f"健康狀態: {health}"
    except Exception as exc:
        return True, f"SMART 查詢失敗: {exc}"


# ──────────────────────────────────────────────────────────────────────────────
# Folder creation
# ──────────────────────────────────────────────────────────────────────────────

def create_folders(drive: str) -> Tuple[bool, List[str]]:
    drive = drive.upper().rstrip(":\\")
    folders = [
        f"{drive}:\\Temp",
        f"{drive}:\\CrashDump",
        f"{drive}:\\CrashDump\\Minidump",
        f"{drive}:\\SmartCleanerPro\\Logs",
    ]
    logs: List[str] = []
    errors: List[str] = []
    for folder in folders:
        try:
            os.makedirs(folder, exist_ok=True)
            logs.append(f"CREATE_DIR OK : {folder}")
        except Exception as exc:
            errors.append(folder)
            logs.append(f"CREATE_DIR ERR: {folder} – {exc}")
    if errors:
        return False, logs + [f"資料夾建立失敗: {', '.join(errors)}"]
    return True, logs


# ──────────────────────────────────────────────────────────────────────────────
# User TEMP / TMP
# ──────────────────────────────────────────────────────────────────────────────

def set_user_temp(drive: str) -> Tuple[bool, List[str]]:
    drive = drive.upper().rstrip(":\\")
    path  = f"{drive}:\\Temp"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, USER_ENV_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "TEMP", 0, winreg.REG_EXPAND_SZ, path)
            winreg.SetValueEx(k, "TMP",  0, winreg.REG_EXPAND_SZ, path)
        os.environ["TEMP"] = path
        os.environ["TMP"]  = path
        _broadcast_env_change()
        return True, [f"SET USER TEMP/TMP → {path}"]
    except Exception as exc:
        return False, [f"SET USER TEMP/TMP FAIL: {exc}"]


# ──────────────────────────────────────────────────────────────────────────────
# System TEMP / TMP
# ──────────────────────────────────────────────────────────────────────────────

def set_system_temp(drive: str) -> Tuple[bool, List[str]]:
    if not is_admin():
        return False, ["SET SYSTEM TEMP SKIP: 需要系統管理員權限"]
    drive = drive.upper().rstrip(":\\")
    path  = f"{drive}:\\Temp"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SYS_ENV_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "TEMP", 0, winreg.REG_EXPAND_SZ, path)
            winreg.SetValueEx(k, "TMP",  0, winreg.REG_EXPAND_SZ, path)
        _broadcast_env_change()
        return True, [f"SET SYSTEM TEMP/TMP → {path}"]
    except Exception as exc:
        return False, [f"SET SYSTEM TEMP/TMP FAIL: {exc}"]


# ──────────────────────────────────────────────────────────────────────────────
# Crash Dump
# ──────────────────────────────────────────────────────────────────────────────

def set_crash_dump(drive: str, dump_type: int = 3) -> Tuple[bool, List[str]]:
    """dump_type: 2 = Kernel dump, 3 = Small memory dump (recommended)."""
    if not is_admin():
        return False, ["SET CRASH DUMP SKIP: 需要系統管理員權限"]
    drive        = drive.upper().rstrip(":\\")
    dump_file    = f"{drive}:\\CrashDump\\MEMORY.DMP"
    minidump_dir = f"{drive}:\\CrashDump\\Minidump"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "CrashDumpEnabled", 0, winreg.REG_DWORD,      dump_type)
            winreg.SetValueEx(k, "DumpFile",         0, winreg.REG_EXPAND_SZ,  dump_file)
            winreg.SetValueEx(k, "MinidumpDir",      0, winreg.REG_EXPAND_SZ,  minidump_dir)
        return True, [
            f"SET CRASH DUMP type={dump_type}",
            f"  DumpFile    → {dump_file}",
            f"  MinidumpDir → {minidump_dir}",
        ]
    except Exception as exc:
        return False, [f"SET CRASH DUMP FAIL: {exc}"]


# ──────────────────────────────────────────────────────────────────────────────
# Pagefile
# ──────────────────────────────────────────────────────────────────────────────

def configure_pagefile(
    drive: str,
    mode: str,
    c_min: int = 2048,
    c_max: int = 4096,
    d_min: int = 16384,
    d_max: int = 32768,
) -> Tuple[bool, List[str]]:
    """mode: 'skip' | 'recommended' | 'custom'"""
    if mode == "skip":
        return True, ["PAGEFILE: 不修改 (skip)"]
    if not is_admin():
        return False, ["SET PAGEFILE SKIP: 需要系統管理員權限"]

    drive = drive.upper().rstrip(":\\")
    ps = f"""
$ErrorActionPreference = 'Stop'
try {{
    $cs = Get-WmiObject Win32_ComputerSystem
    $cs.AutomaticManagedPagefile = $false
    $cs.Put() | Out-Null
    Get-WmiObject Win32_PageFileSetting | ForEach-Object {{ $_.Delete() | Out-Null }}
    Set-WmiInstance -Class Win32_PageFileSetting -Arguments @{{
        Name='C:\\pagefile.sys'; InitialSize={c_min}; MaximumSize={c_max}
    }} | Out-Null
    Set-WmiInstance -Class Win32_PageFileSetting -Arguments @{{
        Name='{drive}:\\pagefile.sys'; InitialSize={d_min}; MaximumSize={d_max}
    }} | Out-Null
    Write-Output 'PAGEFILE_OK'
}} catch {{
    Write-Error $_.Exception.Message
}}
"""
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=60)
        if "PAGEFILE_OK" in (r.stdout or ""):
            return True, [
                f"SET PAGEFILE C: {c_min}–{c_max} MB",
                f"SET PAGEFILE {drive}: {d_min}–{d_max} MB",
            ]
        err = ((r.stderr or "") + (r.stdout or "")).strip() or "Unknown error"
        return False, [f"SET PAGEFILE FAIL: {err}"]
    except Exception as exc:
        return False, [f"SET PAGEFILE FAIL: {exc}"]


def _restore_pagefile(settings: List[Dict]) -> List[str]:
    if not settings:
        return ["ROLLBACK PAGEFILE: 無備份資料，略過"]
    entries = "\n".join([
        f"    Set-WmiInstance -Class Win32_PageFileSetting -Arguments @{{"
        f"Name='{s['name']}'; InitialSize={s['initial']}; MaximumSize={s['maximum']}"
        f"}} | Out-Null"
        for s in settings
    ])
    ps = f"""
$ErrorActionPreference = 'Stop'
try {{
    $cs = Get-WmiObject Win32_ComputerSystem
    $cs.AutomaticManagedPagefile = $false
    $cs.Put() | Out-Null
    Get-WmiObject Win32_PageFileSetting | ForEach-Object {{ $_.Delete() | Out-Null }}
{entries}
    Write-Output 'PAGEFILE_ROLLBACK_OK'
}} catch {{
    Write-Error $_.Exception.Message
}}
"""
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=60)
        if "PAGEFILE_ROLLBACK_OK" in (r.stdout or ""):
            return ["ROLLBACK PAGEFILE: 已還原"]
        err = ((r.stderr or "") + (r.stdout or "")).strip() or "Unknown error"
        return [f"ROLLBACK PAGEFILE FAIL: {err}"]
    except Exception as exc:
        return [f"ROLLBACK PAGEFILE FAIL: {exc}"]


# ──────────────────────────────────────────────────────────────────────────────
# Backup / Rollback
# ──────────────────────────────────────────────────────────────────────────────

def get_backup() -> Dict:
    s = get_current_settings()
    s["pagefile_settings"] = _get_pagefile_settings_structured()
    return s


def rollback(backup: Dict) -> Tuple[bool, List[str]]:
    logs:   List[str] = ["=== Rollback 開始 ==="]
    errors: List[str] = []

    # User TEMP/TMP (no admin needed)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, USER_ENV_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if backup.get("user_temp"):
                winreg.SetValueEx(k, "TEMP", 0, winreg.REG_EXPAND_SZ, backup["user_temp"])
            if backup.get("user_tmp"):
                winreg.SetValueEx(k, "TMP",  0, winreg.REG_EXPAND_SZ, backup["user_tmp"])
        logs.append(f"ROLLBACK USER TEMP → {backup.get('user_temp')}")
        _broadcast_env_change()
    except Exception as exc:
        errors.append(f"User TEMP rollback failed: {exc}")
        logs.append(f"ROLLBACK USER TEMP FAIL: {exc}")

    if is_admin():
        # System TEMP/TMP
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SYS_ENV_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if backup.get("sys_temp"):
                    winreg.SetValueEx(k, "TEMP", 0, winreg.REG_EXPAND_SZ, backup["sys_temp"])
                if backup.get("sys_tmp"):
                    winreg.SetValueEx(k, "TMP",  0, winreg.REG_EXPAND_SZ, backup["sys_tmp"])
            logs.append(f"ROLLBACK SYSTEM TEMP → {backup.get('sys_temp')}")
        except Exception as exc:
            errors.append(f"System TEMP rollback failed: {exc}")
            logs.append(f"ROLLBACK SYSTEM TEMP FAIL: {exc}")

        # Crash dump
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, 0, winreg.KEY_SET_VALUE) as k:
                de = backup.get("dump_enabled", "?")
                if de and de != "?":
                    try:
                        winreg.SetValueEx(k, "CrashDumpEnabled", 0, winreg.REG_DWORD, int(de))
                    except (ValueError, TypeError):
                        pass
                df = backup.get("dump_file", "?")
                if df and df != "?":
                    winreg.SetValueEx(k, "DumpFile", 0, winreg.REG_EXPAND_SZ, df)
                md = backup.get("minidump_dir", "?")
                if md and md != "?":
                    winreg.SetValueEx(k, "MinidumpDir", 0, winreg.REG_EXPAND_SZ, md)
            logs.append("ROLLBACK CRASH DUMP: 已還原")
        except Exception as exc:
            errors.append(f"Crash dump rollback failed: {exc}")
            logs.append(f"ROLLBACK CRASH DUMP FAIL: {exc}")

        # Pagefile
        pf_logs = _restore_pagefile(backup.get("pagefile_settings", []))
        logs.extend(pf_logs)
    else:
        logs.append("ROLLBACK SYSTEM/DUMP/PAGEFILE SKIP: 需要系統管理員權限")

    logs.append("=== Rollback 完成 ===")
    return (len(errors) == 0), logs


# ──────────────────────────────────────────────────────────────────────────────
# Main apply
# ──────────────────────────────────────────────────────────────────────────────

def apply_io_diversion(
    drive: str,
    pagefile_mode: str = "recommended",
    dump_type: int = 3,
    c_min: int = 2048,
    c_max: int = 4096,
    d_min: int = 16384,
    d_max: int = 32768,
) -> Tuple[bool, List[str]]:
    drive = drive.upper().rstrip(":\\")
    logs: List[str] = [
        f"=== Apply IO Diversion | drive={drive} | pagefile={pagefile_mode} | dump_type={dump_type} ===",
        f"    is_admin={is_admin()}",
    ]

    ok, sub = create_folders(drive)
    logs.extend(sub)
    if not ok:
        logs.append("ABORT: 資料夾建立失敗，後續步驟已取消。")
        _write_log(drive, logs)
        return False, logs

    _, sub = set_user_temp(drive);   logs.extend(sub)
    _, sub = set_system_temp(drive); logs.extend(sub)
    _, sub = set_crash_dump(drive, dump_type); logs.extend(sub)
    _, sub = configure_pagefile(drive, pagefile_mode, c_min, c_max, d_min, d_max); logs.extend(sub)

    logs.append("=== 完成。部分設定需重新開機才完整生效。===")
    _write_log(drive, logs)
    return True, logs


# ──────────────────────────────────────────────────────────────────────────────
# v2: Drive Scanner
# ──────────────────────────────────────────────────────────────────────────────

def scan_drives() -> List[Dict]:
    """Scan C, D, E drives and return a list of info dicts."""
    return [_scan_single_drive(letter) for letter in ["C", "D", "E"]]


def _scan_single_drive(letter: str) -> Dict:
    letter = letter.upper()
    root   = f"{letter}:\\"
    info: Dict = {
        "letter": letter, "exists": False,
        "drive_type": "Unknown", "drive_type_code": 0,
        "free_gb": 0.0, "total_gb": 0.0,
        "smart_ok": False, "smart_msg": "",
        "is_ssd": None, "usable": False, "reason": "",
    }

    if not os.path.exists(root):
        info["reason"] = f"{letter}: 不存在"
        return info
    info["exists"] = True

    try:
        dt = ctypes.windll.kernel32.GetDriveTypeW(root)
        type_map = {0: "Unknown", 1: "NoRootDir", 2: "Removable/USB",
                    3: "Fixed", 4: "Remote/Network", 5: "CD-ROM", 6: "RAM Disk"}
        info["drive_type"]      = type_map.get(dt, str(dt))
        info["drive_type_code"] = dt
        if dt != 3:
            info["reason"] = f"{letter}: 類型為 {info['drive_type']}（不支援）"
            return info
    except Exception as exc:
        info["reason"] = f"{letter}: 無法取得磁碟類型: {exc}"
        return info

    try:
        usage = shutil.disk_usage(root)
        info["free_gb"]  = round(usage.free  / (1024 ** 3), 1)
        info["total_gb"] = round(usage.total / (1024 ** 3), 1)
        if info["free_gb"] < 50:
            info["reason"] = f"{letter}: 可用空間不足 ({info['free_gb']:.1f} GB < 50 GB)"
            return info
    except Exception as exc:
        info["reason"] = f"{letter}: 無法取得磁碟空間: {exc}"
        return info

    smart_ok, smart_msg, is_ssd = _check_smart_full(letter)
    info["smart_ok"] = smart_ok
    info["smart_msg"] = smart_msg
    info["is_ssd"]   = is_ssd

    if not smart_ok:
        info["reason"] = f"{letter}: SMART 狀態異常: {smart_msg}"
        return info

    info["usable"] = True
    return info


def _check_smart_full(drive: str) -> Tuple[bool, str, object]:
    """Returns (smart_ok, health_msg, is_ssd). is_ssd is True/False/None."""
    ps = (
        f"$p = Get-Partition -DriveLetter {drive} -ErrorAction SilentlyContinue; "
        f"if ($p) {{ "
        f"  $d = $p | Get-Disk -ErrorAction SilentlyContinue; "
        f"  if ($d) {{ "
        f"    $pd = Get-PhysicalDisk | Where-Object DeviceId -eq $d.Number "
        f"-ErrorAction SilentlyContinue; "
        f"    $media = if ($pd) {{ $pd.MediaType }} else {{ 'Unknown' }}; "
        f"    Write-Output ($d.HealthStatus + '|' + $d.OperationalStatus + '|' + $media) "
        f"  }} else {{ Write-Output 'DISK_NOT_FOUND' }} "
        f"}} else {{ Write-Output 'PARTITION_NOT_FOUND' }}"
    )
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="mbcs", errors="replace", timeout=20)
        output = (r.stdout or "").strip()
        if not output or "NOT_FOUND" in output:
            return True, "無法取得 SMART 資訊", None
        parts  = output.split("|")
        health = parts[0].strip() if len(parts) > 0 else output
        media  = parts[2].strip() if len(parts) > 2 else "Unknown"
        is_ssd = None
        if media.lower() in ("ssd", "solid state drive"):
            is_ssd = True
        elif media.lower() in ("hdd", "hard disk drive", "unspecified"):
            is_ssd = False
        if health.lower() in ("unhealthy", "failed", "critical"):
            return False, f"磁碟狀態異常: {health}", is_ssd
        return True, f"健康狀態: {health}", is_ssd
    except Exception as exc:
        return True, f"SMART 查詢失敗: {exc}", None


def _dir_size_gb(path: str, max_files: int = 5000) -> float:
    """Estimate directory size in GB. Stops early after max_files files."""
    total = 0
    count = 0
    try:
        for dirpath, _, filenames in os.walk(path):
            for fn in filenames:
                try:
                    total += os.path.getsize(os.path.join(dirpath, fn))
                    count += 1
                    if count >= max_files:
                        return total / (1024 ** 3)
                except Exception:
                    pass
    except Exception:
        pass
    return total / (1024 ** 3)


# ──────────────────────────────────────────────────────────────────────────────
# v2: Auto IO Plan builder
# ──────────────────────────────────────────────────────────────────────────────

def build_auto_io_plan(drives: List[Dict]) -> Dict:
    """
    Build a recommended IO plan from scanned drive list.
    Returns a plan dict with keys:
      temp_drive, dump_drive, pagefile_drives, reasons, warnings, viable
    """
    usable      = [d for d in drives if d["usable"]]
    non_c_usable = [d for d in usable if d["letter"] != "C"]

    plan: Dict = {
        "temp_drive": None, "dump_drive": None,
        "pagefile_drives": [], "reasons": {}, "warnings": [], "viable": False,
    }

    if not non_c_usable:
        c_info = next((d for d in drives if d["letter"] == "C"), None)
        if c_info and c_info["usable"]:
            plan["warnings"].append(
                "⚠ 只有 C: 可用，自動配置不會修改任何設定。建議新增第二顆磁碟。")
        else:
            plan["warnings"].append(
                "⚠ 找不到任何可用的目標磁碟（需固定磁碟、≥50 GB、SMART 正常）。")
            for d in drives:
                if not d["usable"] and d["exists"]:
                    plan["warnings"].append(f"  {d['letter']}: {d['reason']}")
        return plan

    def _score(d: Dict) -> float:
        s = d["free_gb"] * 0.5
        if d["is_ssd"] is True:
            s += 50
        elif d["is_ssd"] is False:
            s -= 10
        return s

    ranked = sorted(non_c_usable, key=_score, reverse=True)
    best   = ranked[0]

    plan["temp_drive"] = best["letter"]
    plan["dump_drive"] = best["letter"]
    speed_note = ("SSD" if best["is_ssd"] is True
                  else ("HDD" if best["is_ssd"] is False else "固定磁碟"))
    plan["reasons"][best["letter"]] = (
        f"最佳磁碟 ({speed_note}, {best['free_gb']:.0f} GB 可用, {best['smart_msg']})"
    )

    # Second usable drive → use for dump if it has more space
    if len(ranked) > 1:
        second = ranked[1]
        if second["free_gb"] > best["free_gb"]:
            plan["dump_drive"] = second["letter"]
            plan["reasons"][second["letter"]] = (
                f"空間最大 ({second['free_gb']:.0f} GB 可用, {second['smart_msg']})"
            )

    plan["pagefile_drives"] = [
        ("C", 2048, 4096),
        (best["letter"], 16384, 32768),
    ]
    plan["reasons"]["C"] = "保留 OS 磁碟的小型 Pagefile，減輕 C: 壓力"
    plan["viable"] = True
    return plan


def format_io_plan(plan: Dict) -> str:
    """Format a plan dict as human-readable text."""
    lines = ["═══ Recommended IO Plan ═══════════════════════════════════"]

    if not plan.get("viable"):
        lines.append("")
        for w in plan.get("warnings", []):
            lines.append(f"  {w}")
        return "\n".join(lines)

    temp    = plan.get("temp_drive")
    dump    = plan.get("dump_drive")
    pf      = plan.get("pagefile_drives", [])
    reasons = plan.get("reasons", {})

    lines += [
        "",
        f"  TEMP / TMP   → {temp}:\\Temp",
        f"  CrashDump    → {dump}:\\CrashDump",
        "",
        "  Pagefile:",
    ]
    for letter, mn, mx in pf:
        lines.append(f"    {letter}:\\pagefile.sys  {mn}–{mx} MB")

    lines += ["", "─── Reasons ───────────────────────────────────────────────"]
    for letter, reason in reasons.items():
        lines.append(f"  {letter}: {reason}")
    for w in plan.get("warnings", []):
        lines.append(f"  {w}")

    return "\n".join(lines)


def apply_io_plan(plan: Dict, dump_type: int = 3) -> Tuple[bool, List[str]]:
    """Apply the auto IO plan. Returns (ok, logs)."""
    logs: List[str] = ["=== Apply Auto IO Plan ===", f"    is_admin={is_admin()}"]

    if not plan.get("viable"):
        logs.append("ABORT: 計劃不可用，無法套用。")
        return False, logs

    temp_drive = plan.get("temp_drive")
    dump_drive = plan.get("dump_drive")
    pf_drives  = plan.get("pagefile_drives", [])

    for drv in {d for d in (temp_drive, dump_drive) if d}:
        ok, sub = create_folders(drv)
        logs.extend(sub)
        if not ok:
            logs.append(f"WARN: {drv}: 資料夾建立有問題，繼續執行...")

    if temp_drive:
        _, sub = set_user_temp(temp_drive);   logs.extend(sub)
        _, sub = set_system_temp(temp_drive); logs.extend(sub)

    if dump_drive:
        _, sub = set_crash_dump(dump_drive, dump_type); logs.extend(sub)

    if pf_drives and is_admin():
        c_entry     = next((e for e in pf_drives if e[0] == "C"), None)
        non_c_entry = next((e for e in pf_drives if e[0] != "C"), None)
        c_min = c_entry[1] if c_entry else 2048
        c_max = c_entry[2] if c_entry else 4096
        if non_c_entry:
            drv_l, d_min, d_max = non_c_entry
            _, sub = configure_pagefile(drv_l, "recommended", c_min, c_max, d_min, d_max)
            logs.extend(sub)
        else:
            logs.append("PAGEFILE: 沒有非 C 磁碟條目，略過。")
    elif pf_drives and not is_admin():
        logs.append("SET PAGEFILE SKIP: 需要系統管理員權限")

    log_drive = temp_drive or dump_drive or "C"
    logs.append("=== Auto IO Plan 套用完成。部分設定需重開機才完整生效。===")
    _write_log(log_drive, logs)
    return True, logs




# ──────────────────────────────────────────────────────────────────────────────
# Kernel Filter / Endpoint Protection Analyzer
# ──────────────────────────────────────────────────────────────────────────────

SUSPICIOUS_FS_FILTERS = {
    "rtp1": {
        "vendor": "Avira / Endpoint Protection",
        "risk": 20,
        "reason": "Avira/Endpoint Protection 即時防護 File System filter，直接掛在 NTFS I/O 路徑上。",
        "recommendation": "暫時完整移除 Avira / Endpoint Protection，重開機後用 fltmc filters 確認 rtp1 消失。",
    },
    "rtp2": {
        "vendor": "Avira / Endpoint Protection",
        "risk": 20,
        "reason": "Avira/Endpoint Protection 即時防護 File System filter，直接掛在 NTFS I/O 路徑上。",
        "recommendation": "暫時完整移除 Avira / Endpoint Protection，重開機後用 fltmc filters 確認 rtp2 消失。",
    },
    "bdsentry": {
        "vendor": "Avira / Bitdefender engine / Endpoint Protection SDK",
        "risk": 25,
        "reason": "BdSentry 是第三方防護核心監控驅動，屬於 File System filter，會攔截檔案讀寫。",
        "recommendation": "使用 Avira / Bitdefender 官方解除安裝工具清除殘留；不要直接手動刪 sys 檔。",
    },
    "avflt": {
        "vendor": "Avira",
        "risk": 20,
        "reason": "Avira 檔案系統掃描 filter。",
        "recommendation": "移除或更新 Avira，確認 filter 不再掛載。",
    },
    "avgntflt": {
        "vendor": "Avira",
        "risk": 20,
        "reason": "Avira 檔案系統掃描 filter。",
        "recommendation": "移除或更新 Avira，確認 filter 不再掛載。",
    },
}

WATCHLIST_KERNEL_DRIVERS = {
    "BlueStacksDr": {
        "risk": 10,
        "reason": "BlueStacks Hypervisor 類核心驅動，會增加 kernel / virtualization 路徑複雜度。",
        "recommendation": "若移除防毒後仍藍屏，再暫停或移除 BlueStacks 觀察。",
    },
    "FortiFilter": {
        "risk": 8,
        "reason": "FortiClient network filter driver。通常不是 Ntfs.sys 第一嫌疑，但屬於 kernel filter。",
        "recommendation": "若只有連 VPN 或 FortiClient 啟動時藍屏，再更新或暫停 FortiClient。",
    },
    "ft_vnic": {
        "risk": 5,
        "reason": "Fortinet 虛擬網路驅動。",
        "recommendation": "如需公司 VPN 可先保留，後續再交叉測試。",
    },
    "JnprVaMgr": {
        "risk": 5,
        "reason": "Juniper VPN virtual adapter manager。",
        "recommendation": "若問題持續，再檢查 VPN 類驅動。",
    },
    "PulseSAM": {
        "risk": 5,
        "reason": "Pulse Secure WFP driver。",
        "recommendation": "若問題持續，再檢查 VPN 類驅動。",
    },
    "vgk": {
        "risk": 10,
        "reason": "Riot Vanguard kernel anti-cheat。即使未執行，也屬高權限核心驅動。",
        "recommendation": "若仍藍屏且不玩 Riot 遊戲，可暫時移除 Vanguard 觀察。",
    },
}


def _run_text_command(cmd: List[str], timeout: int = 20) -> Tuple[int, str, str]:
    """Run a command and return (returncode, stdout, stderr). Never raises."""
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding="mbcs", errors="replace", timeout=timeout,
        )
        return r.returncode, r.stdout or "", r.stderr or ""
    except Exception as exc:
        return 999, "", str(exc)


def scan_file_system_filters() -> Dict:
    """
    Read `fltmc filters` and identify high-risk third-party file-system filters.
    Returns a dict safe for GUI formatting.
    """
    rc, out, err = _run_text_command(["fltmc", "filters"], timeout=15)
    filters: List[Dict] = []
    suspicious: List[Dict] = []

    if rc != 0 and not out:
        return {
            "ok": False, "error": err or "fltmc filters 執行失敗",
            "filters": filters, "suspicious": suspicious,
        }

    for raw in out.splitlines():
        line = raw.strip()
        if not line or line.startswith("---"):
            continue
        if "篩選器" in line or "Filter" in line or "名稱" in line:
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        name = parts[0].strip()
        if not name:
            continue
        entry = {"name": name, "instances": parts[1], "altitude": parts[2], "raw": line}
        filters.append(entry)
        meta = SUSPICIOUS_FS_FILTERS.get(name.lower())
        if meta:
            e = dict(entry)
            e.update(meta)
            suspicious.append(e)

    return {"ok": True, "error": "", "filters": filters, "suspicious": suspicious, "raw": out}


def scan_watchlist_kernel_drivers() -> Dict:
    """Detect running watchlist kernel drivers from sc query. Lightweight and non-invasive."""
    findings: List[Dict] = []
    for name, meta in WATCHLIST_KERNEL_DRIVERS.items():
        rc, out, err = _run_text_command(["sc", "query", name], timeout=8)
        text = (out + "\n" + err).lower()
        if "state" in text and "running" in text:
            item = {"name": name, "state": "Running"}
            item.update(meta)
            findings.append(item)
    return {"findings": findings}


def get_defender_status() -> Dict:
    """Return Microsoft Defender status using Get-MpComputerStatus. Does not change settings."""
    ps = (
        "$s = Get-MpComputerStatus -ErrorAction SilentlyContinue; "
        "if ($s) { "
        "  Write-Output ('AMServiceEnabled=' + $s.AMServiceEnabled); "
        "  Write-Output ('AntivirusEnabled=' + $s.AntivirusEnabled); "
        "  Write-Output ('RealTimeProtectionEnabled=' + $s.RealTimeProtectionEnabled); "
        "  Write-Output ('AMRunningMode=' + $s.AMRunningMode); "
        "  Write-Output ('IoavProtectionEnabled=' + $s.IoavProtectionEnabled); "
        "  Write-Output ('IsTamperProtected=' + $s.IsTamperProtected); "
        "} else { Write-Output 'NOT_AVAILABLE' }"
    )
    rc, out, err = _run_text_command(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        timeout=20,
    )
    status: Dict = {"ok": rc == 0, "raw": out or err}
    for line in (out or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            status[k.strip()] = v.strip()
    return status


def find_recent_minidumps() -> List[Dict]:
    """Find recent minidump files from common dump locations. Does not parse them."""
    candidates = [
        r"C:\Windows\Minidump",
        r"D:\CrashDump\Minidump",
        r"E:\CrashDump\Minidump",
    ]
    items: List[Dict] = []
    for folder in candidates:
        try:
            if not os.path.isdir(folder):
                continue
            for fn in os.listdir(folder):
                if not fn.lower().endswith(".dmp"):
                    continue
                path = os.path.join(folder, fn)
                try:
                    ts = os.path.getmtime(path)
                    items.append({
                        "path": path,
                        "size_mb": round(os.path.getsize(path) / (1024 ** 2), 2),
                        "mtime": datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S"),
                    })
                except Exception:
                    items.append({"path": path, "size_mb": 0, "mtime": "Unknown"})
        except Exception:
            pass
    items.sort(key=lambda x: x.get("mtime", ""), reverse=True)
    return items[:10]


def format_kernel_filter_report(filters_result: Dict, drivers_result: Dict, defender: Dict) -> str:
    """Standalone report for debug logs or future UI use."""
    lines = ["═══ Kernel Filter / Endpoint Protection Analysis ═════════════════════"]
    if not filters_result.get("ok"):
        lines.append(f"  fltmc filters 執行失敗: {filters_result.get('error')}")
    else:
        sus = filters_result.get("suspicious", [])
        if sus:
            lines.append("  高風險 File System filters:")
            for f in sus:
                lines.append(f"  - {f['name']}  altitude={f.get('altitude')}  vendor={f.get('vendor')}")
                lines.append(f"    {f.get('reason')}")
        else:
            lines.append("  未偵測到 rtp1 / rtp2 / BdSentry 等高風險 File System filter。")

    wl = drivers_result.get("findings", [])
    if wl:
        lines.append("")
        lines.append("  其他 watchlist kernel drivers:")
        for d in wl:
            lines.append(f"  - {d['name']} ({d['state']}): {d.get('reason')}")

    lines.append("")
    lines.append("  Microsoft Defender:")
    if defender.get("ok"):
        lines.append(f"  - AMRunningMode: {defender.get('AMRunningMode', 'Unknown')}")
        lines.append(f"  - AntivirusEnabled: {defender.get('AntivirusEnabled', 'Unknown')}")
        lines.append(f"  - RealTimeProtectionEnabled: {defender.get('RealTimeProtectionEnabled', 'Unknown')}")
    else:
        lines.append("  - 無法取得 Defender 狀態")
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# v2: BSOD Risk Analyzer
# ──────────────────────────────────────────────────────────────────────────────

def analyze_bsod_risk() -> Dict:
    """
    Analyze BSOD risk factors.
    Returns {score, level, factors:[{name,detail,weight}], recommendations:[str]}
    """
    factors:         List[Dict] = []
    recommendations: List[str]  = []
    total_weight = 0
    user = os.environ.get("USERNAME", "")

    # 1. C drive free space
    try:
        c_usage  = shutil.disk_usage("C:\\")
        c_free_gb  = c_usage.free  / (1024 ** 3)
        c_total_gb = c_usage.total / (1024 ** 3)
        if c_free_gb < 10:
            factors.append({"name": "C: 剩餘空間極低",
                             "detail": f"{c_free_gb:.1f} GB 剩餘", "weight": 25})
            total_weight += 25
            recommendations.append(
                "立即清理 C: 磁碟（使用 Windows Component Cleanup 或 System Temp 清理）")
        elif c_free_gb < 30:
            factors.append({"name": "C: 剩餘空間偏低",
                             "detail": f"{c_free_gb:.1f} GB 剩餘", "weight": 15})
            total_weight += 15
            recommendations.append("建議清理 C: 磁碟至 30 GB 以上可用空間")
    except Exception:
        pass

    # 2. Large directories on C
    large_dirs: List[str] = []
    check_dirs = [
        ("C:\\Program Files (x86)\\Steam", "Steam library on C:"),
        ("C:\\Program Files\\Steam",        "Steam library on C:"),
        ("C:\\Games",                        "Games folder on C:"),
        (f"C:\\Users\\{user}\\AppData\\Local\\conda", "Conda env on C:"),
        (f"C:\\Users\\{user}\\node_modules", "node_modules on C:"),
    ]
    for path, label in check_dirs:
        if os.path.isdir(path):
            try:
                sz_gb = _dir_size_gb(path, max_files=2000)
                if sz_gb > 5:
                    large_dirs.append(f"{label} ({sz_gb:.0f} GB)")
            except Exception:
                large_dirs.append(label)

    if large_dirs:
        factors.append({"name": "C: 有大型應用程式目錄",
                         "detail": "; ".join(large_dirs), "weight": 15})
        total_weight += 15
        if any("Steam" in d for d in large_dirs):
            recommendations.append(
                "將 Steam Library 移至非 C 磁碟（Steam → Settings → Storage → Add Drive）")
        if any("conda" in d.lower() for d in large_dirs):
            recommendations.append("將 Conda 環境移至非 C 磁碟")
        if any("node_modules" in d for d in large_dirs):
            recommendations.append("清理未使用的 node_modules 目錄")

    # 3. MEMORY.DMP / Minidump detected on C
    dump_files: List[str] = []
    if os.path.exists("C:\\Windows\\MEMORY.DMP"):
        dump_files.append("C:\\Windows\\MEMORY.DMP")
    try:
        mini_dir = "C:\\Windows\\Minidump"
        if os.path.isdir(mini_dir):
            count = len([f for f in os.listdir(mini_dir) if f.lower().endswith(".dmp")])
            if count > 0:
                dump_files.append(f"{mini_dir} ({count} 個 .dmp)")
    except Exception:
        pass
    if dump_files:
        factors.append({"name": "偵測到 Crash Dump 檔案",
                         "detail": "; ".join(dump_files), "weight": 10})
        total_weight += 10
        recommendations.append(
            "清理 Crash Dump，並將 CrashDump 路徑移至非 C 磁碟（System Stability 頁面）")

    # 4. TEMP/TMP still on C
    user_temp = _reg_read(winreg.HKEY_CURRENT_USER,  USER_ENV_KEY, "TEMP", "")
    sys_temp  = _reg_read(winreg.HKEY_LOCAL_MACHINE, SYS_ENV_KEY,  "TEMP", "")
    temp_on_c = (
        (not user_temp) or user_temp.upper().startswith("C:") or
        "%USERPROFILE%" in user_temp.upper() or "%SYSTEMROOT%" in user_temp.upper() or
        (not sys_temp)  or sys_temp.upper().startswith("C:")  or
        "%SYSTEMROOT%" in sys_temp.upper()
    )
    if temp_on_c:
        factors.append({"name": "TEMP/TMP 仍在 C:",
                         "detail": f"User TEMP: {user_temp or '(預設)'}", "weight": 15})
        total_weight += 15
        recommendations.append("將 TEMP/TMP 移至非 C 磁碟（System Stability 頁面）")

    # 5. Pagefile on C only
    try:
        pf_raw = _get_pagefile_info()
        if ("C:\\" in pf_raw and
                "D:\\" not in pf_raw and "E:\\" not in pf_raw and "F:\\" not in pf_raw):
            factors.append({"name": "Pagefile 僅在 C:",
                             "detail": "建議分流至第二磁碟", "weight": 15})
            total_weight += 15
            recommendations.append("將 Pagefile 移至非 C 磁碟（System Stability 頁面）")
    except Exception:
        pass

    # 6. CrashDump path on C
    dump_file = _reg_read(winreg.HKEY_LOCAL_MACHINE, CRASH_CTRL_KEY, "DumpFile", "")
    if (not dump_file or dump_file.upper().startswith("C:") or
            "%SYSTEMROOT%" in dump_file.upper()):
        factors.append({"name": "CrashDump 路徑在 C:",
                         "detail": dump_file or "(預設 %SystemRoot%\\MEMORY.DMP)", "weight": 10})
        total_weight += 10
        recommendations.append("將 CrashDump 路徑移至非 C 磁碟（System Stability 頁面）")

    # 7. SoftwareDistribution\Download too large
    sd_path = "C:\\Windows\\SoftwareDistribution\\Download"
    if os.path.isdir(sd_path):
        try:
            sz_gb = _dir_size_gb(sd_path, max_files=3000)
            if sz_gb > 2:
                factors.append({"name": "Windows Update 快取過大",
                                 "detail": f"SoftwareDistribution\\Download: {sz_gb:.1f} GB",
                                 "weight": 10})
                total_weight += 10
                recommendations.append(
                    "執行 Windows Component Cleanup（DISM）清理 Windows Update 快取")
        except Exception:
            pass

    # 8. AppData\Local\Temp too large
    user_profile = os.environ.get("USERPROFILE", f"C:\\Users\\{user}")
    user_temp_path = os.path.join(user_profile, "AppData", "Local", "Temp")
    if os.path.isdir(user_temp_path):
        try:
            sz_gb = _dir_size_gb(user_temp_path, max_files=3000)
            if sz_gb > 1:
                factors.append({"name": "使用者 Temp 目錄過大",
                                 "detail": f"{user_temp_path}: {sz_gb:.1f} GB", "weight": 10})
                total_weight += 10
                recommendations.append(
                    "清理使用者 Temp 目錄（SmartCleanerPro → System Temp 清理）")
        except Exception:
            pass

    # 9. high-risk file-system filters / endpoint protection conflicts
    filters_result = scan_file_system_filters()
    suspicious_filters = filters_result.get("suspicious", [])
    if suspicious_filters:
        names = ", ".join(f.get("name", "?") for f in suspicious_filters)
        detail_lines = []
        for f in suspicious_filters:
            detail_lines.append(
                f"{f.get('name')} ({f.get('vendor')}, altitude={f.get('altitude')}): {f.get('reason')}"
            )
        weight = min(55, 25 + 10 * len(suspicious_filters))
        factors.append({
            "name": "高風險 File System Filter / 防毒攔截器",
            "detail": "\n".join(detail_lines),
            "weight": weight,
        })
        total_weight += weight
        recommendations.append(
            f"偵測到 {names}。請完整移除或更新 Avira / Endpoint Protection，重開機後用 fltmc filters 確認這些 filter 消失。"
        )
        recommendations.append(
            "移除第三方防毒後，啟用 Microsoft Defender 即時防護與雲端保護即可先暫代，不建議同時安裝兩套即時防毒。"
        )

    # 10. watchlist kernel drivers that can complicate troubleshooting
    drivers_result = scan_watchlist_kernel_drivers()
    watch_drivers = drivers_result.get("findings", [])
    if watch_drivers:
        detail = "\n".join(
            f"{d.get('name')} ({d.get('state')}): {d.get('reason')}" for d in watch_drivers
        )
        weight = min(25, sum(int(d.get("risk", 5)) for d in watch_drivers))
        factors.append({
            "name": "其他 Kernel / Hypervisor / VPN 驅動需列入觀察",
            "detail": detail,
            "weight": weight,
        })
        total_weight += weight
        recommendations.append(
            "若移除 Avira/Endpoint Protection 後仍藍屏，再逐一停用 BlueStacks / VPN / 反作弊類核心驅動做交叉測試。"
        )

    # 11. recent minidump reminder
    recent_dumps = find_recent_minidumps()
    if recent_dumps:
        detail = "\n".join(
            f"{d['path']}  {d.get('size_mb')} MB  {d.get('mtime')}" for d in recent_dumps[:5]
        )
        factors.append({
            "name": "偵測到近期 Minidump，可用於確認 0x109 / Ntfs.sys 是否重現",
            "detail": detail,
            "weight": 10,
        })
        total_weight += 10
        recommendations.append(
            "若 BlueScreenView 顯示 0x109 + Ntfs.sys + Ntfs.sys+1a8670，優先處理 file system filter，再檢查 RAM/晶片組/儲存控制器。"
        )

    # 12. Defender status after third-party AV removal
    defender = get_defender_status()
    av_enabled = str(defender.get("AntivirusEnabled", "")).lower() == "true"
    rt_enabled = str(defender.get("RealTimeProtectionEnabled", "")).lower() == "true"
    running_mode = str(defender.get("AMRunningMode", "Unknown"))
    if not av_enabled or not rt_enabled:
        factors.append({
            "name": "Microsoft Defender 目前未完整啟用",
            "detail": f"AMRunningMode={running_mode}, AntivirusEnabled={defender.get('AntivirusEnabled', 'Unknown')}, RealTimeProtectionEnabled={defender.get('RealTimeProtectionEnabled', 'Unknown')}",
            "weight": 20,
        })
        total_weight += 20
        recommendations.append(
            "移除 Avira 後請到 Windows 安全性確認 Microsoft Defender 已回到主動模式，並啟用即時防護 / 雲端提供的保護。"
        )

    score = min(total_weight, 100)
    level = "Low" if score <= 30 else ("Medium" if score <= 70 else "High")

    if not recommendations:
        recommendations.append("✓ 目前系統風險低，無需立即處理。")
    elif level == "High":
        recommendations.insert(0, "🛡 建議立即執行「一鍵穩定模式」進行 IO 分流配置")

    return {"score": score, "level": level,
            "factors": factors, "recommendations": recommendations}


def format_bsod_report(result: Dict) -> str:
    """Format BSOD risk result as human-readable text."""
    score   = result.get("score", 0)
    level   = result.get("level", "Unknown")
    factors = result.get("factors", [])
    recs    = result.get("recommendations", [])

    icon = {"Low": "🟢", "Medium": "🟡", "High": "🔴"}.get(level, "⚪")
    lines = [
        "═══ BSOD Risk Analysis ════════════════════════════════",
        f"  風險等級: {icon} {level}  (分數: {score}/100)",
        "",
    ]

    if factors:
        lines.append("─── 風險因素 ────────────────────────────────────────────")
        for f in factors:
            lines.append(f"  ⚠ {f['name']} (+{f['weight']} pts)")
            lines.append(f"    {f['detail']}")
        lines.append("")
    else:
        lines += ["  ✓ 未發現明顯風險因素", ""]

    if recs:
        lines.append("─── 建議操作 ────────────────────────────────────────────")
        for rec in recs:
            lines.append(f"  → {rec}")

    return "\n".join(lines)
