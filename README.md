# Smart Cleaner Pro

A Windows system cleaner with GUI.

## Features

- 🟢 Safe / Normal / Aggressive cleaning modes
- 🧹 Clean Temp / Cache / Dev files
- 🌐 Browser cleanup (Cache / Cookies / Sessions)
- 📊 Real-time progress bar and file list preview
- 🛑 Stop cleaning anytime
- ⚡ **System Stability / IO 分流** – redirect Temp, Crash Dump, and Pagefile to a secondary drive
- 🚀 **Auto IO Plan** – scan C/D/E drives and generate the optimal IO configuration automatically
- 🛡 **One-click Stable Mode** – auto-analyse → confirm → backup → apply → reboot prompt
- 🛑 **BSOD Risk Analyzer** – score 0–100, detect IO risks, crash dump residuals, Microsoft Defender status, recent Minidumps, and high-risk kernel/file-system filter drivers

---

## System Stability / IO 分流

Offloads high-IO operations from C: to D: or E:.  
One-click applies:

| Step | Action | Admin required |
|------|--------|----------------|
| 1 | Create `<Drive>:\Temp`, `<Drive>:\CrashDump`, `<Drive>:\SmartCleanerPro\Logs` | No |
| 2 | Set user `TEMP` / `TMP` to `<Drive>:\Temp` | No |
| 3 | Set system `TEMP` / `TMP` to `<Drive>:\Temp` | **Yes** |
| 4 | Configure Crash Dump path + type (Small or Kernel) | **Yes** |
| 5 | Configure Pagefile (C: small, D/E: large, or skip) | **Yes** |

**Safety checks** before applying:
- Target drive must exist and be a fixed disk (no USB/removable/network)
- At least 50 GB free space required
- SMART health check (warning shown if unavailable, allows manual override)

**Rollback** restores all modified settings (TEMP/TMP, Crash Dump, Pagefile) from the pre-apply snapshot.

A **reboot prompt** appears after applying — "Reboot later" or "Reboot now (30 s countdown)".

All changes are logged to `<Drive>:\SmartCleanerPro\Logs\stability.log`.

---

## v2 – Auto IO Plan & BSOD Risk Analyzer

### 🚀 Auto IO Plan

Click **「🚀 自動分析最佳 IO 配置」** to scan C/D/E drives and auto-generate the best IO layout.

The scanner evaluates each drive for:
- Existence and drive type (fixed disk only — no USB/network)
- Free space (≥ 50 GB required)
- SMART health status
- SSD vs HDD (boosts SSD drives in scoring)

The **Plan Preview** shows the recommended configuration before anything is changed:

```
Recommended Plan:
  TEMP / TMP   → E:\Temp
  CrashDump    → E:\CrashDump
  Pagefile:
    C:\pagefile.sys  2048–4096 MB
    E:\pagefile.sys  16384–32768 MB

Reasons:
  E: 最佳磁碟 (SSD, 450 GB 可用, 健康狀態: Healthy)
  C: 保留 OS 磁碟的小型 Pagefile，減輕 C: 壓力
```

If only C: is available, a warning is shown and no changes are made.

### 🛡 One-click Stable Mode

Click **「🛡 一鍵穩定模式」** to:
1. Run Auto IO Plan (or use existing plan)
2. Show confirmation dialog with full plan preview
3. Create a backup snapshot (for Rollback)
4. Apply TEMP / CrashDump / Pagefile settings
5. Write all changes to the log
6. Prompt for reboot

### 🛑 BSOD Risk Analyzer

Click **「🔍 分析藍畫面風險」** to score your system 0–100 across 8 risk factors:

| Factor | Weight |
|--------|--------|
| C: free space < 10 GB | +25 |
| C: free space < 30 GB | +15 |
| Large app dirs on C: (Steam / conda / node_modules) | +15 |
| Crash dump files detected on C: | +10 |
| TEMP/TMP still on C: | +15 |
| Pagefile on C: only | +15 |
| CrashDump path on C: | +10 |
| Windows Update cache > 2 GB | +10 |
| User AppData\Temp > 1 GB | +10 |

**Risk levels:** 🟢 Low (0–30) · 🟡 Medium (31–70) · 🔴 High (71–100)

Actionable recommendations are shown for every detected risk factor.

---

## Kernel Filter / Endpoint Protection Analyzer

SmartCleanerPro v3 extends the BSOD Risk Analyzer beyond IO layout. This is designed for cases where:

- `CRITICAL_STRUCTURE_CORRUPTION (0x109)` keeps recurring
- BlueScreenView points to `Ntfs.sys`
- Disk SMART and MemTest look healthy
- `fltmc filters` still shows third-party file-system filters

### New v3 checks

| Check | Why it matters | Risk impact |
|------|----------------|-------------|
| `rtp1` / `rtp2` | Avira / Endpoint Protection realtime file-system filters | High |
| `BdSentry` | Endpoint Protection / Bitdefender-engine file-system sentinel | High |
| BlueStacks / Vanguard / FortiClient / VPN drivers | High-privilege kernel drivers that can complicate troubleshooting | Medium |
| Recent Minidumps in `C:\Windows\Minidump`, `D:\CrashDump\Minidump`, `E:\CrashDump\Minidump` | Confirms BSOD is still active after IO tuning | Medium |
| Microsoft Defender status | Ensures Defender is active after removing Avira / third-party AV | Medium |

### Recommended workflow

1. Run SmartCleanerPro as Administrator.
2. Open **System Stability**.
3. Click **「🔍 分析藍畫面 / Filter 風險」**.
4. If the report shows `rtp1`, `rtp2`, or `BdSentry`, fully uninstall Avira / Endpoint Protection.
5. Reboot.
6. Run:

```bat
fltmc filters
```

7. Confirm these filters are gone:

```text
rtp1
rtp2
BdSentry
```

8. Verify Windows Security shows Microsoft Defender realtime protection enabled.

> Do not manually delete `.sys` driver files first. Use the vendor uninstaller or official removal tool, then reboot and verify with `fltmc filters`.

---

## Run

```bat
run.bat
```
> Right-click → **Run as administrator** for full functionality (System Stability features require admin).

Or directly:
```bash
python gui.py
```

---

## Build EXE

```bat
build.bat
```

Output: `dist/gui.exe`

---

## Cleaning Modes

| Mode | Categories | Risk |
|------|-----------|------|
| 🟢 Safe | System Temp, Windows Update cache | None |
| 🟡 Normal | + App cache, GPU shaders, Crash dumps, Browser cache | Low |
| 🔴 Aggressive | + Browser cookies & sessions | May log out |

> **Warning:** Aggressive mode may log out browser sessions. Passwords are never deleted.

---

## Testing — System Stability

1. Run `run.bat` as Administrator.
2. Open the **System Stability** tab.
3. **Check current settings** — verify the "目前系統設定" panel shows your real TEMP/dump/pagefile paths.
4. **Drive check** — select D: or E:, click "磁碟安全檢查". Confirm it shows ✓ for a valid fixed disk with ≥ 50 GB free, or a meaningful error for USB / missing drives.
5. **Apply** — choose a drive, keep default options, click "⚡ 套用設定". Confirm log shows each step.
6. **Verify** — after apply, the "目前系統設定" panel refreshes automatically; confirm paths changed to the selected drive.
7. **Rollback** — click "↩ Rollback 還原"; confirm settings return to pre-apply values.
8. **Non-admin test** — run `python gui.py` without elevation; click Apply; confirm the admin-warning dialog appears and system/dump/pagefile steps log "SKIP: 需要系統管理員權限".
9. **Reboot prompt** — confirm "立即重新開機" triggers a 30-second `shutdown /r` (cancel with `shutdown /a`).

## Testing — v2 Features

10. **Auto IO Plan** — click "🚀 自動分析最佳 IO 配置". Confirm scan runs in background, Plan Preview shows drive assignments and reasons.
11. **Plan Preview — no secondary drive** — disconnect/disable D: and E:; confirm warning "只有 C: 可用" is shown and `viable=False`.
12. **One-click Stable Mode** — after a successful auto-analysis, click "🛡 一鍵穩定模式". Confirm confirmation dialog shows the plan preview. Accept; confirm log fills with all apply steps.
13. **One-click without prior analysis** — click "🛡 一鍵穩定模式" before analysing; confirm it prompts to analyse first.
14. **BSOD Risk Analyzer** — click "🔍 分析藍畫面風險". Confirm score and level appear next to button, report fills with factors and recommendations.
15. **Rollback after one-click** — confirm "↩ Rollback 還原" restores settings after one-click stable mode.

---

## git commit message

```
feat: v2 – Auto IO Plan, One-click Stable Mode, BSOD Risk Analyzer

stability.py:
- scan_drives() / _scan_single_drive(): scan C/D/E for type, space, SMART, SSD/HDD
- _check_smart_full(): extended SMART query including MediaType (SSD detection)
- _dir_size_gb(): fast directory-size estimator with file-count limit
- build_auto_io_plan(): score-based optimal IO layout generator
- format_io_plan(): human-readable plan preview text
- apply_io_plan(): apply the auto plan (TEMP, CrashDump, Pagefile)
- analyze_bsod_risk(): 8-factor BSOD risk scorer (0–100, Low/Medium/High)
- format_bsod_report(): formatted risk report with factors and recommendations

gui.py (System Stability tab):
- "🚀 自動分析最佳 IO 配置" button + Plan Preview text panel
- "🛡 一鍵穩定模式" button: analyse → confirm → backup → apply → log → reboot
- "🔍 分析藍畫面風險" button + score label + analysis report panel
- New event kinds: stability_plan_ready, stability_oneclick_ready, stability_bsod_ready
- All new operations run in worker threads; all exceptions caught; GUI never crashes
- Non-admin mode: analysis runs fully; system writes are skipped with logged warning
```
