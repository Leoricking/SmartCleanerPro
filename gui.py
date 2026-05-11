import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import stability as _stability

from cleaner import (
    FileItem,
    bytes_to_mb,
    clean_files,
    empty_recycle_bin,
    remove_empty_dirs,
    run_windows_component_cleanup,
    scan_targets,
)
from config import default_selection, get_categories, mode_description


class SmartCleanerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Smart Cleaner Pro")
        self.root.geometry("1280x820")
        self.root.minsize(1100, 720)

        self.categories = get_categories()
        self.mode = tk.StringVar(value="normal")
        self.category_vars = {}

        self.files = []
        self.ui_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker_thread = None

        # ── System Stability state ──────────────────────────
        self.stability_backup = None
        self.stability_drive         = tk.StringVar(value="D")
        self.stability_pagefile_mode = tk.StringVar(value="recommended")
        self.stability_dump_type     = tk.IntVar(value=3)
        self.stability_c_min = tk.StringVar(value="2048")
        self.stability_c_max = tk.StringVar(value="4096")
        self.stability_d_min = tk.StringVar(value="16384")
        self.stability_d_max = tk.StringVar(value="32768")

        # v2 Auto IO Plan state
        self._auto_io_plan   = None
        self._auto_io_drives = None

        self._setup_style()
        self._build_ui()
        self._apply_mode()
        self._process_queue()

    # =========================
    # UI STYLE ONLY
    # =========================

    def _setup_style(self):
        try:
            self.root.tk.call("tk", "scaling", 1.25)
        except Exception:
            pass

        self.colors = {
            "bg": "#111827",
            "panel": "#1f2937",
            "panel2": "#172033",
            "input": "#0f172a",
            "line": "#374151",
            "text": "#f3f4f6",
            "muted": "#aab3c2",
            "accent": "#22c55e",
            "primary": "#16a34a",
            "button": "#334155",
            "button_hover": "#475569",
            "danger": "#b91c1c",
            "danger_hover": "#dc2626",
        }

        self.root.configure(bg=self.colors["bg"])

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        base_font = ("Segoe UI", 10)
        body_font = ("Segoe UI", 11)
        mono_font = ("Consolas", 11)

        style.configure(".", background=self.colors["bg"], foreground=self.colors["text"], font=base_font)
        style.configure("TFrame", background=self.colors["bg"])
        style.configure("Panel.TFrame", background=self.colors["panel"])
        style.configure("Card.TFrame", background=self.colors["panel2"])

        style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["text"], font=base_font)
        style.configure("Title.TLabel", background=self.colors["bg"], foreground="#ffffff", font=("Segoe UI", 18, "bold"))
        style.configure("Subtitle.TLabel", background=self.colors["bg"], foreground=self.colors["muted"], font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background=self.colors["panel"], foreground=self.colors["text"], font=body_font)
        style.configure("PanelMuted.TLabel", background=self.colors["panel"], foreground=self.colors["muted"], font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=self.colors["panel2"], foreground=self.colors["text"], font=body_font)

        style.configure(
            "TLabelframe",
            background=self.colors["panel"],
            foreground=self.colors["text"],
            bordercolor=self.colors["line"],
            lightcolor=self.colors["line"],
            darkcolor=self.colors["line"],
        )
        style.configure(
            "TLabelframe.Label",
            background=self.colors["panel"],
            foreground="#ffffff",
            font=("Segoe UI", 11, "bold"),
        )

        style.configure("TButton", background=self.colors["button"], foreground="#ffffff", borderwidth=0, padding=(12, 8), font=("Segoe UI", 10, "bold"))
        style.map("TButton", background=[("active", self.colors["button_hover"]), ("disabled", "#253044")], foreground=[("disabled", "#7b8493")])

        style.configure("Primary.TButton", background=self.colors["primary"], foreground="#ffffff", borderwidth=0, padding=(12, 8), font=("Segoe UI", 10, "bold"))
        style.map("Primary.TButton", background=[("active", "#22c55e"), ("disabled", "#253044")], foreground=[("disabled", "#7b8493")])

        style.configure("Danger.TButton", background=self.colors["danger"], foreground="#ffffff", borderwidth=0, padding=(12, 8), font=("Segoe UI", 10, "bold"))
        style.map("Danger.TButton", background=[("active", self.colors["danger_hover"]), ("disabled", "#253044")], foreground=[("disabled", "#7b8493")])

        style.configure("TCheckbutton", background=self.colors["panel"], foreground=self.colors["text"], font=body_font, padding=(4, 5))
        style.map("TCheckbutton", background=[("active", self.colors["panel"])], foreground=[("disabled", "#7b8493")])

        style.configure("TRadiobutton", background=self.colors["panel"], foreground=self.colors["text"], font=body_font, padding=(4, 5))
        style.map("TRadiobutton", background=[("active", self.colors["panel"])], foreground=[("disabled", "#7b8493")])

        style.configure("TProgressbar", background=self.colors["accent"], troughcolor="#0b1220", bordercolor="#0b1220", lightcolor=self.colors["accent"], darkcolor=self.colors["accent"], thickness=18)

        style.configure("Treeview", background=self.colors["input"], foreground=self.colors["text"], fieldbackground=self.colors["input"], rowheight=34, bordercolor=self.colors["line"], borderwidth=0, font=("Segoe UI", 11))
        style.map("Treeview", background=[("selected", "#2563eb")], foreground=[("selected", "#ffffff")])
        style.configure("Treeview.Heading", background="#1e293b", foreground="#ffffff", font=("Segoe UI", 11, "bold"), relief="flat")

        style.configure("TNotebook", background=self.colors["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", background="#1e293b", foreground=self.colors["muted"], padding=(14, 9), font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#334155"), ("active", "#475569")], foreground=[("selected", "#ffffff"), ("active", "#ffffff")])

        self.text_font = mono_font

    # =========================
    # UI LAYOUT — FUNCTIONAL STRUCTURE PRESERVED
    # =========================

    def _build_ui(self):
        self.root.columnconfigure(0, weight=0, minsize=240)
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(1, weight=1)

        self.header = ttk.Frame(self.root, padding=(16, 14, 16, 8))
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.header.columnconfigure(0, weight=1)

        ttk.Label(self.header, text="Smart Cleaner Pro", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            self.header,
            text="Safe system cleanup, cache cleanup, Windows component cleanup, and detailed cleanup reports.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))

        self.left = ttk.Frame(self.root, style="Panel.TFrame", padding=14)
        self.left.grid(row=1, column=0, sticky="ns", padx=(16, 10), pady=(8, 16))

        self.right = ttk.Frame(self.root, padding=(10, 8, 16, 16))
        self.right.grid(row=1, column=1, sticky="nsew")
        self.right.columnconfigure(0, weight=1)
        self.right.rowconfigure(0, weight=0)   # status card
        self.right.rowconfigure(1, weight=0)   # progress bar
        self.right.rowconfigure(2, weight=0)   # paths preview
        self.right.rowconfigure(3, weight=0)   # button bar
        self.right.rowconfigure(5, weight=1)   # notebook — takes all remaining space

        self._build_left_panel()
        self._build_right_panel()

    def _build_left_panel(self):
        mode_frame = ttk.LabelFrame(self.left, text="Cleaning Mode")
        mode_frame.pack(fill="x", pady=(0, 14))

        ttk.Radiobutton(mode_frame, text="🟢 Safe", variable=self.mode, value="safe", command=self._apply_mode).pack(anchor="w", padx=12, pady=(10, 4))
        ttk.Radiobutton(mode_frame, text="🟡 Normal", variable=self.mode, value="normal", command=self._apply_mode).pack(anchor="w", padx=12, pady=4)
        ttk.Radiobutton(mode_frame, text="🔴 Aggressive", variable=self.mode, value="aggressive", command=self._apply_mode).pack(anchor="w", padx=12, pady=(4, 10))

        self.mode_desc = ttk.Label(self.left, text="", wraplength=220, style="PanelMuted.TLabel")
        self.mode_desc.pack(fill="x", pady=(0, 14))

        category_frame = ttk.LabelFrame(self.left, text="Clean Categories")
        category_frame.pack(fill="both", expand=True)

        for key, category in self.categories.items():
            var = tk.BooleanVar(value=False)
            self.category_vars[key] = var

            label = category.name
            if category.risk == "danger":
                label = "⚠ " + label
            elif category.risk == "normal":
                label = "◉ " + label
            else:
                label = "✓ " + label

            cb = ttk.Checkbutton(category_frame, text=label, variable=var, command=self._refresh_paths_preview)
            cb.pack(anchor="w", padx=12, pady=5)

        warning = "⚠ Cookies / Sessions may log out websites.\nPasswords are not deleted by this tool."
        self.warning_label = tk.Label(
            self.left,
            text=warning,
            wraplength=220,
            justify="left",
            bg=self.colors["panel"],
            fg="#fca5a5",
            font=("Segoe UI", 10),
        )
        self.warning_label.pack(fill="x", pady=(14, 0))

    def _build_right_panel(self):
        status_card = ttk.Frame(self.right, style="Card.TFrame", padding=14)
        status_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        status_card.columnconfigure(0, weight=1)

        self.status_label = ttk.Label(status_card, text="Ready", style="Card.TLabel", font=("Segoe UI", 12, "bold"))
        self.status_label.grid(row=0, column=0, sticky="w")

        self.stats_label = ttk.Label(status_card, text="", style="Card.TLabel", foreground=self.colors["muted"], font=("Segoe UI", 11))
        self.stats_label.grid(row=1, column=0, sticky="w", pady=(5, 0))

        self.progress = ttk.Progressbar(self.right, maximum=100)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        paths_frame = ttk.LabelFrame(self.right, text="Will Clean Paths")
        paths_frame.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        paths_frame.columnconfigure(0, weight=1)

        self.paths_text = tk.Text(
            paths_frame,
            height=5,
            wrap="none",
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            selectbackground="#2563eb",
            relief="flat",
            padx=12,
            pady=10,
            font=self.text_font,
        )
        self.paths_text.grid(row=0, column=0, sticky="ew")

        paths_scroll_y = ttk.Scrollbar(paths_frame, command=self.paths_text.yview)
        paths_scroll_y.grid(row=0, column=1, sticky="ns")
        paths_scroll_x = ttk.Scrollbar(paths_frame, command=self.paths_text.xview, orient="horizontal")
        paths_scroll_x.grid(row=1, column=0, sticky="ew")
        self.paths_text.configure(yscrollcommand=paths_scroll_y.set, xscrollcommand=paths_scroll_x.set)

        button_frame = ttk.Frame(self.right)
        button_frame.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        self.analyze_btn = ttk.Button(button_frame, text="🔍 Analyze", command=self.analyze)
        self.analyze_btn.pack(side="left", padx=(0, 6))

        self.quick_btn = ttk.Button(button_frame, text="⚡ Quick Clean", style="Primary.TButton", command=self.quick_clean)
        self.quick_btn.pack(side="left", padx=6)

        self.clean_btn = ttk.Button(button_frame, text="🧹 Clean Selected", command=self.clean_selected)
        self.clean_btn.pack(side="left", padx=6)

        self.stop_btn = ttk.Button(button_frame, text="⛔ Stop", style="Danger.TButton", command=self.stop)
        self.stop_btn.pack(side="left", padx=6)

        self.dism_btn = ttk.Button(button_frame, text="🛠 Windows Component Cleanup", command=self.run_dism)
        self.dism_btn.pack(side="left", padx=6)

        self.recycle_btn = ttk.Button(button_frame, text="🗑 Empty Recycle Bin", command=self.run_empty_recycle_bin)
        self.recycle_btn.pack(side="left", padx=6)

        self.notebook = ttk.Notebook(self.right)
        self.notebook.grid(row=5, column=0, sticky="nsew")
        self.notebook.columnconfigure(0, weight=1)
        self.notebook.rowconfigure(0, weight=1)

        self.results_frame   = ttk.Frame(self.notebook)
        self.log_frame       = ttk.Frame(self.notebook)
        self.stability_frame = ttk.Frame(self.notebook)

        self.notebook.add(self.results_frame,   text="Analyze Results / Top Files")
        self.notebook.add(self.log_frame,        text="Log")
        self.notebook.add(self.stability_frame,  text="System Stability")

        self._build_results_table()
        self._build_log_panel()
        self._build_stability_tab()

    def _build_results_table(self):
        self.results_frame.columnconfigure(0, weight=1)
        self.results_frame.rowconfigure(0, weight=1)

        columns = ("size", "category", "path")
        self.tree = ttk.Treeview(self.results_frame, columns=columns, show="headings")

        self.tree.heading("size", text="MB")
        self.tree.heading("category", text="Category")
        self.tree.heading("path", text="Path")

        self.tree.column("size", width=100, anchor="e", stretch=False)
        self.tree.column("category", width=180, stretch=False)
        self.tree.column("path", width=820, stretch=True)

        self.tree.tag_configure("safe", foreground="#86efac")
        self.tree.tag_configure("normal", foreground="#fde68a")
        self.tree.tag_configure("danger", foreground="#fca5a5")
        self.tree.tag_configure("hover", background="#1d4ed8", foreground="#ffffff")

        self._hovered_row = None
        self.tree.bind("<Motion>", self._on_tree_motion)
        self.tree.bind("<Leave>", self._on_tree_leave)

        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll_y = ttk.Scrollbar(self.results_frame, command=self.tree.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(self.results_frame, command=self.tree.xview, orient="horizontal")
        scroll_x.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    def _build_log_panel(self):
        self.log_frame.columnconfigure(0, weight=1)
        self.log_frame.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            self.log_frame,
            wrap="none",
            bg=self.colors["input"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            selectbackground="#2563eb",
            relief="flat",
            padx=12,
            pady=10,
            font=self.text_font,
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        log_scroll_y = ttk.Scrollbar(self.log_frame, command=self.log_text.yview)
        log_scroll_y.grid(row=0, column=1, sticky="ns")
        log_scroll_x = ttk.Scrollbar(self.log_frame, command=self.log_text.xview, orient="horizontal")
        log_scroll_x.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(yscrollcommand=log_scroll_y.set, xscrollcommand=log_scroll_x.set)

    # =========================
    # SYSTEM STABILITY TAB
    # =========================

    def _build_stability_tab(self):
        """Build System Stability as inner tabs so controls never cover each other.

        v3 UI fix:
        - Remove the tall single scroll canvas that made Auto IO / BSOD panels easy to hide.
        - Split the page into three stable sub-tabs: IO Settings, Auto/BSOD Analysis, Operation Log.
        - Keep Apply/Rollback always visible inside IO Settings.
        - Keep all existing widget names / callbacks intact so backend behavior is unchanged.
        """
        C = self.colors
        sf = self.stability_frame
        sf.columnconfigure(0, weight=1)
        sf.rowconfigure(0, weight=1)

        # ── Inner notebook: prevents System Stability controls from being covered by log/canvas ──
        self.stability_inner_notebook = ttk.Notebook(sf)
        self.stability_inner_notebook.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        io_tab = ttk.Frame(self.stability_inner_notebook)
        analysis_tab = ttk.Frame(self.stability_inner_notebook)
        log_tab = ttk.Frame(self.stability_inner_notebook)

        self.stability_inner_notebook.add(io_tab, text="IO 設定 / 套用")
        self.stability_inner_notebook.add(analysis_tab, text="自動 IO / 藍畫面分析")
        self.stability_inner_notebook.add(log_tab, text="操作記錄")

        # =====================================================================
        # Tab 1: IO Settings / Apply
        # =====================================================================
        io_tab.columnconfigure(0, weight=1)
        io_tab.rowconfigure(0, weight=0)  # drive
        io_tab.rowconfigure(1, weight=1)  # current settings expands
        io_tab.rowconfigure(2, weight=0)  # config
        io_tab.rowconfigure(3, weight=0)  # action fixed

        # ── Drive Selection ───────────────────────────────────
        drive_lf = ttk.LabelFrame(io_tab, text="IO 分流磁碟")
        drive_lf.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 6))
        drive_lf.columnconfigure(0, weight=1)

        dr = ttk.Frame(drive_lf, style="Panel.TFrame")
        dr.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        ttk.Label(dr, text="選擇目標磁碟：", style="Panel.TLabel").pack(side="left", padx=(0, 10))
        ttk.Radiobutton(dr, text="D:", variable=self.stability_drive, value="D").pack(side="left", padx=4)
        ttk.Radiobutton(dr, text="E:", variable=self.stability_drive, value="E").pack(side="left", padx=4)
        ttk.Button(dr, text="磁碟安全檢查", command=self._stability_check_drive).pack(side="left", padx=(16, 0))
        ttk.Button(dr, text="跳到藍畫面分析", command=lambda: self.stability_inner_notebook.select(analysis_tab)).pack(side="left", padx=(12, 0))

        self.stability_check_status = ttk.Label(
            drive_lf, text="尚未檢查", style="PanelMuted.TLabel", wraplength=1000,
        )
        self.stability_check_status.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 6))

        # ── Current Settings ──────────────────────────────────
        settings_lf = ttk.LabelFrame(io_tab, text="目前系統設定")
        settings_lf.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 6))
        settings_lf.columnconfigure(0, weight=1)
        settings_lf.rowconfigure(1, weight=1)

        refresh_row = ttk.Frame(settings_lf, style="Panel.TFrame")
        refresh_row.grid(row=0, column=0, columnspan=2, sticky="e", padx=8, pady=(4, 0))
        ttk.Button(refresh_row, text="↻ 重新整理", command=self._refresh_stability_settings).pack(side="right")

        self.stability_settings_text = tk.Text(
            settings_lf, height=8, wrap="none",
            bg=C["input"], fg=C["text"], insertbackground=C["text"],
            selectbackground="#2563eb", relief="flat",
            padx=12, pady=8, font=self.text_font, state="disabled",
        )
        self.stability_settings_text.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        ss_sy = ttk.Scrollbar(settings_lf, command=self.stability_settings_text.yview)
        ss_sy.grid(row=1, column=1, sticky="ns", pady=(0, 8))
        ss_sx = ttk.Scrollbar(settings_lf, command=self.stability_settings_text.xview, orient="horizontal")
        ss_sx.grid(row=2, column=0, sticky="ew", padx=8)
        self.stability_settings_text.configure(yscrollcommand=ss_sy.set, xscrollcommand=ss_sx.set)

        # ── Configuration ─────────────────────────────────────
        cfg_lf = ttk.LabelFrame(io_tab, text="設定選項")
        cfg_lf.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 6))
        cfg_lf.columnconfigure(0, weight=1)

        dump_row = ttk.Frame(cfg_lf, style="Panel.TFrame")
        dump_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        ttk.Label(dump_row, text="Crash Dump 類型：", style="Panel.TLabel").pack(side="left", padx=(0, 10))
        ttk.Radiobutton(dump_row, text="Small Memory Dump（建議）",
                        variable=self.stability_dump_type, value=3).pack(side="left", padx=4)
        ttk.Radiobutton(dump_row, text="Kernel Dump",
                        variable=self.stability_dump_type, value=2).pack(side="left", padx=4)

        pf_row = ttk.Frame(cfg_lf, style="Panel.TFrame")
        pf_row.grid(row=1, column=0, sticky="ew", padx=12, pady=4)
        ttk.Label(pf_row, text="Pagefile 設定：", style="Panel.TLabel").pack(side="left", padx=(0, 10))
        ttk.Radiobutton(pf_row, text="不修改",
                        variable=self.stability_pagefile_mode, value="skip",
                        command=self._toggle_custom_pagefile).pack(side="left", padx=4)
        ttk.Radiobutton(pf_row, text="建議配置（C: 2–4 GB, D/E: 16–32 GB）",
                        variable=self.stability_pagefile_mode, value="recommended",
                        command=self._toggle_custom_pagefile).pack(side="left", padx=4)
        ttk.Radiobutton(pf_row, text="自訂大小",
                        variable=self.stability_pagefile_mode, value="custom",
                        command=self._toggle_custom_pagefile).pack(side="left", padx=4)

        self.custom_pf_frame = ttk.Frame(cfg_lf, style="Panel.TFrame")
        self.custom_pf_frame.grid(row=2, column=0, sticky="ew", padx=28, pady=(0, 8))

        def _entry(parent, var):
            return tk.Entry(parent, textvariable=var, width=7,
                            bg=C["input"], fg=C["text"],
                            insertbackground=C["text"], relief="flat",
                            font=("Segoe UI", 10))

        ttk.Label(self.custom_pf_frame, text="C: 最小(MB):", style="PanelMuted.TLabel").pack(side="left")
        _entry(self.custom_pf_frame, self.stability_c_min).pack(side="left", padx=(4, 10))
        ttk.Label(self.custom_pf_frame, text="最大(MB):", style="PanelMuted.TLabel").pack(side="left")
        _entry(self.custom_pf_frame, self.stability_c_max).pack(side="left", padx=(4, 20))
        ttk.Label(self.custom_pf_frame, text="D/E: 最小(MB):", style="PanelMuted.TLabel").pack(side="left")
        _entry(self.custom_pf_frame, self.stability_d_min).pack(side="left", padx=(4, 10))
        ttk.Label(self.custom_pf_frame, text="最大(MB):", style="PanelMuted.TLabel").pack(side="left")
        _entry(self.custom_pf_frame, self.stability_d_max).pack(side="left", padx=(4, 0))
        self._toggle_custom_pagefile()

        # ── Fixed Action Bar ──────────────────────────────────
        action_bar = ttk.Frame(io_tab, padding=(4, 4, 4, 4))
        action_bar.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 4))
        action_bar.columnconfigure(3, weight=1)

        self.stability_apply_btn = ttk.Button(
            action_bar, text="⚡ 套用設定", style="Primary.TButton",
            command=self._apply_stability,
        )
        self.stability_apply_btn.grid(row=0, column=0, padx=(0, 8))

        self.stability_rollback_btn = ttk.Button(
            action_bar, text="↩ Rollback 還原",
            command=self._rollback_stability, state="disabled",
        )
        self.stability_rollback_btn.grid(row=0, column=1, padx=(0, 8))

        ttk.Button(
            action_bar, text="查看操作記錄",
            command=lambda: self.stability_inner_notebook.select(log_tab),
        ).grid(row=0, column=2, padx=(0, 8))

        self.stability_status_lbl = ttk.Label(action_bar, text="")
        self.stability_status_lbl.grid(row=0, column=3, sticky="w")

        # =====================================================================
        # Tab 2: Auto IO + BSOD Analysis
        # =====================================================================
        analysis_tab.columnconfigure(0, weight=1)
        analysis_tab.rowconfigure(0, weight=0)
        analysis_tab.rowconfigure(1, weight=1)
        analysis_tab.rowconfigure(2, weight=0)
        analysis_tab.rowconfigure(3, weight=1)

        # ── Auto IO Plan ─────────────────────────────────────
        auto_lf = ttk.LabelFrame(analysis_tab, text="🚀 自動 IO 最佳化")
        auto_lf.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 6))
        auto_lf.columnconfigure(0, weight=1)

        auto_btn_row = ttk.Frame(auto_lf, style="Panel.TFrame")
        auto_btn_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        self.auto_analyze_btn = ttk.Button(
            auto_btn_row, text="🚀 自動分析最佳 IO 配置",
            command=self._run_auto_io_analysis,
        )
        self.auto_analyze_btn.pack(side="left", padx=(0, 8))
        self.oneclick_btn = ttk.Button(
            auto_btn_row, text="🛡 一鍵穩定模式",
            style="Primary.TButton",
            command=self._run_one_click_stable,
        )
        self.oneclick_btn.pack(side="left")
        ttk.Button(auto_btn_row, text="回 IO 套用頁", command=lambda: self.stability_inner_notebook.select(io_tab)).pack(side="left", padx=(12, 0))

        self.auto_status_lbl = ttk.Label(
            auto_lf, text="尚未分析", style="PanelMuted.TLabel", wraplength=1000,
        )
        self.auto_status_lbl.grid(row=1, column=0, sticky="w", padx=12, pady=(0, 4))

        plan_wrap = ttk.LabelFrame(analysis_tab, text="Plan Preview")
        plan_wrap.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 6))
        plan_wrap.columnconfigure(0, weight=1)
        plan_wrap.rowconfigure(0, weight=1)
        self.plan_text = tk.Text(
            plan_wrap, height=6, wrap="word",
            bg=C["input"], fg=C["text"], insertbackground=C["text"],
            selectbackground="#2563eb", relief="flat",
            padx=12, pady=8, font=self.text_font, state="disabled",
        )
        self.plan_text.grid(row=0, column=0, sticky="nsew")
        pt_sy = ttk.Scrollbar(plan_wrap, command=self.plan_text.yview)
        pt_sy.grid(row=0, column=1, sticky="ns")
        self.plan_text.configure(yscrollcommand=pt_sy.set)

        # ── BSOD / Filter Risk Analyzer ──────────────────────
        bsod_lf = ttk.LabelFrame(analysis_tab, text="🛑 藍畫面 / Kernel Filter 風險分析")
        bsod_lf.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 6))
        bsod_lf.columnconfigure(0, weight=1)

        bsod_btn_row = ttk.Frame(bsod_lf, style="Panel.TFrame")
        bsod_btn_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        self.bsod_analyze_btn = ttk.Button(
            bsod_btn_row, text="🔍 分析藍畫面 / Filter 風險",
            command=self._run_bsod_analysis,
        )
        self.bsod_analyze_btn.pack(side="left")
        self.bsod_score_lbl = tk.Label(
            bsod_btn_row, text="", font=("Segoe UI", 11, "bold"),
            bg=C["panel"], fg=C["text"],
        )
        self.bsod_score_lbl.pack(side="left", padx=(16, 0))

        bsod_wrap = ttk.LabelFrame(analysis_tab, text="分析報告")
        bsod_wrap.grid(row=3, column=0, sticky="nsew", padx=4, pady=(0, 4))
        bsod_wrap.columnconfigure(0, weight=1)
        bsod_wrap.rowconfigure(0, weight=1)
        self.bsod_text = tk.Text(
            bsod_wrap, height=8, wrap="word",
            bg=C["input"], fg=C["text"], insertbackground=C["text"],
            selectbackground="#2563eb", relief="flat",
            padx=12, pady=8, font=self.text_font, state="disabled",
        )
        self.bsod_text.grid(row=0, column=0, sticky="nsew")
        bt_sy = ttk.Scrollbar(bsod_wrap, command=self.bsod_text.yview)
        bt_sy.grid(row=0, column=1, sticky="ns")
        self.bsod_text.configure(yscrollcommand=bt_sy.set)

        # =====================================================================
        # Tab 3: Operation Log
        # =====================================================================
        log_tab.columnconfigure(0, weight=1)
        log_tab.rowconfigure(0, weight=1)

        log_lf = ttk.LabelFrame(log_tab, text="操作記錄")
        log_lf.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        log_lf.columnconfigure(0, weight=1)
        log_lf.rowconfigure(0, weight=1)

        self.stability_log = tk.Text(
            log_lf, height=12, wrap="none",
            bg=C["input"], fg=C["text"], insertbackground=C["text"],
            selectbackground="#2563eb", relief="flat",
            padx=12, pady=10, font=self.text_font,
        )
        self.stability_log.grid(row=0, column=0, sticky="nsew")
        sl_sy = ttk.Scrollbar(log_lf, command=self.stability_log.yview)
        sl_sy.grid(row=0, column=1, sticky="ns")
        sl_sx = ttk.Scrollbar(log_lf, command=self.stability_log.xview, orient="horizontal")
        sl_sx.grid(row=1, column=0, sticky="ew")
        self.stability_log.configure(yscrollcommand=sl_sy.set, xscrollcommand=sl_sx.set)

        # Populate current settings on startup
        self._refresh_stability_settings()

    def _toggle_custom_pagefile(self):
        if self.stability_pagefile_mode.get() == "custom":
            self.custom_pf_frame.grid()
        else:
            self.custom_pf_frame.grid_remove()

    def _refresh_stability_settings(self):
        try:
            settings = _stability.get_current_settings()
            text = _stability.format_settings_display(settings)
            self.stability_settings_text.configure(state="normal")
            self.stability_settings_text.delete("1.0", tk.END)
            self.stability_settings_text.insert(tk.END, text)
            self.stability_settings_text.configure(state="disabled")
        except Exception:
            pass

    def _stability_check_drive(self):
        drive = self.stability_drive.get()
        self.stability_check_status.configure(text=f"檢查磁碟 {drive}: 中...", foreground=self.colors["muted"])
        self.root.update_idletasks()

        def worker():
            ok, msg, _ = _stability.check_drive(drive)
            self.ui_queue.put({"kind": "stability_check", "ok": ok, "msg": msg})

        threading.Thread(target=worker, daemon=True).start()

    def _apply_stability(self):
        drive = self.stability_drive.get()
        pagefile_mode = self.stability_pagefile_mode.get()
        dump_type = self.stability_dump_type.get()

        def _int(var, default):
            try:
                return int(var.get())
            except Exception:
                return default

        c_min = _int(self.stability_c_min, 2048)
        c_max = _int(self.stability_c_max, 4096)
        d_min = _int(self.stability_d_min, 16384)
        d_max = _int(self.stability_d_max, 32768)

        if not _stability.is_admin():
            if not messagebox.askyesno(
                "非管理員模式",
                "目前非以系統管理員執行。\n\n"
                "以下設定將略過（需要管理員）：\n"
                "• 系統 TEMP/TMP\n• Crash Dump\n• Pagefile\n\n"
                "僅會套用：使用者 TEMP/TMP 和資料夾建立。\n\n"
                "繼續？（建議請以系統管理員執行）",
            ):
                return

        dump_name = "Small Memory Dump" if dump_type == 3 else "Kernel Dump"
        if not messagebox.askyesno(
            "確認套用",
            f"即將套用 System Stability 設定：\n\n"
            f"  目標磁碟  : {drive}:\n"
            f"  Crash Dump: {dump_name}\n"
            f"  Pagefile  : {pagefile_mode}\n\n"
            "套用前將自動備份現有設定（供 Rollback 還原用）。\n"
            "部分設定需重新開機後才完整生效。\n\n繼續？",
        ):
            return

        self.stability_backup = _stability.get_backup()
        self.stability_rollback_btn.configure(state="normal")
        self.stability_apply_btn.configure(state="disabled")
        self.stability_status_lbl.configure(text="套用中...")

        def worker():
            ok, logs = _stability.apply_io_diversion(
                drive, pagefile_mode, dump_type, c_min, c_max, d_min, d_max,
            )
            self.ui_queue.put({"kind": "stability_done", "ok": ok, "logs": logs, "reboot": True})

        threading.Thread(target=worker, daemon=True).start()

    def _rollback_stability(self):
        if not self.stability_backup:
            messagebox.showwarning("Rollback", "沒有可用的備份設定。請先執行「套用設定」。")
            return
        if not messagebox.askyesno(
            "確認 Rollback",
            "將還原以下設定至套用前的狀態：\n"
            "• 使用者 TEMP/TMP\n• 系統 TEMP/TMP\n• Crash Dump\n• Pagefile\n\n繼續？",
        ):
            return

        self.stability_apply_btn.configure(state="disabled")
        self.stability_status_lbl.configure(text="Rollback 中...")

        backup = self.stability_backup

        def worker():
            ok, logs = _stability.rollback(backup)
            self.ui_queue.put({"kind": "stability_done", "ok": ok, "logs": logs, "reboot": False})

        threading.Thread(target=worker, daemon=True).start()

    def _stability_log(self, text: str):
        self.stability_log.insert(tk.END, text + "\n")
        self.stability_log.see(tk.END)

    # ── v2 Auto IO Plan methods ────────────────────────────────────────────────

    def _run_auto_io_analysis(self):
        self.auto_analyze_btn.configure(state="disabled")
        self.oneclick_btn.configure(state="disabled")
        self.auto_status_lbl.configure(
            text="掃描磁碟中...", foreground=self.colors["muted"])

        def worker():
            try:
                drives = _stability.scan_drives()
                plan   = _stability.build_auto_io_plan(drives)
                self.ui_queue.put({
                    "kind": "stability_plan_ready", "plan": plan, "drives": drives,
                })
            except Exception as exc:
                self.ui_queue.put({
                    "kind": "stability_plan_ready",
                    "plan": {"viable": False, "warnings": [f"掃描失敗: {exc}"],
                              "reasons": {}, "pagefile_drives": []},
                    "drives": [],
                })

        threading.Thread(target=worker, daemon=True).start()

    def _run_one_click_stable(self):
        plan = self._auto_io_plan

        if plan is None:
            if not messagebox.askyesno(
                "一鍵穩定模式",
                "尚未執行自動分析。\n\n立即執行自動分析並套用建議配置？",
            ):
                return
        elif not plan.get("viable"):
            messagebox.showwarning(
                "一鍵穩定模式",
                "自動分析結果不可用，無法執行一鍵穩定模式。\n\n" +
                "\n".join(plan.get("warnings", [])),
            )
            return

        preview = _stability.format_io_plan(plan) if plan else "（將先執行自動分析再套用）"
        if not messagebox.askyesno(
            "🛡 確認一鍵穩定模式",
            f"即將執行一鍵穩定模式：\n\n"
            f"{preview[:600]}\n\n"
            "步驟：\n"
            "1. 建立備份（供 Rollback 使用）\n"
            "2. 建立磁碟資料夾\n"
            "3. 套用 TEMP / CrashDump / Pagefile\n"
            "4. 寫入 Log\n"
            "5. 提示重開機\n\n"
            "繼續？",
        ):
            return

        if not _stability.is_admin():
            if not messagebox.askyesno(
                "非管理員模式",
                "目前非管理員執行，系統 TEMP / Pagefile / CrashDump 將略過。\n繼續？",
            ):
                return

        self.stability_backup = _stability.get_backup()
        self.stability_rollback_btn.configure(state="normal")
        self.auto_analyze_btn.configure(state="disabled")
        self.oneclick_btn.configure(state="disabled")
        self.stability_apply_btn.configure(state="disabled")
        self.stability_status_lbl.configure(text="一鍵穩定模式執行中...")

        current_plan = plan

        def worker():
            nonlocal current_plan
            try:
                logs: list = []
                if current_plan is None:
                    drives = _stability.scan_drives()
                    current_plan = _stability.build_auto_io_plan(drives)
                    logs.append("=== 自動分析磁碟 ===")
                    for d in drives:
                        logs.append(
                            f"  {d['letter']}: exists={d['exists']} "
                            f"usable={d['usable']} free={d['free_gb']} GB"
                        )
                ok, apply_logs = _stability.apply_io_plan(current_plan, dump_type=3)
                logs.extend(apply_logs)
                self.ui_queue.put({
                    "kind": "stability_oneclick_ready", "ok": ok, "logs": logs,
                })
            except Exception as exc:
                self.ui_queue.put({
                    "kind": "stability_oneclick_ready", "ok": False,
                    "logs": [f"一鍵穩定模式異常: {exc}"],
                })

        threading.Thread(target=worker, daemon=True).start()

    # ── v2 BSOD Risk Analyzer methods ─────────────────────────────────────────

    def _run_bsod_analysis(self):
        self.bsod_analyze_btn.configure(state="disabled")
        self.bsod_score_lbl.configure(text="分析中...", fg=self.colors["muted"])

        def worker():
            try:
                result = _stability.analyze_bsod_risk()
                self.ui_queue.put({"kind": "stability_bsod_ready", "result": result})
            except Exception as exc:
                self.ui_queue.put({
                    "kind": "stability_bsod_ready",
                    "result": {"score": 0, "level": "Unknown",
                                "factors": [], "recommendations": [f"分析失敗: {exc}"]},
                })

        threading.Thread(target=worker, daemon=True).start()

    def _set_plan_text(self, text: str):
        try:
            self.plan_text.configure(state="normal")
            self.plan_text.delete("1.0", tk.END)
            self.plan_text.insert(tk.END, text)
            self.plan_text.configure(state="disabled")
        except Exception:
            pass

    def _set_bsod_text(self, text: str):
        try:
            self.bsod_text.configure(state="normal")
            self.bsod_text.delete("1.0", tk.END)
            self.bsod_text.insert(tk.END, text)
            self.bsod_text.configure(state="disabled")
        except Exception:
            pass

    def _on_tree_motion(self, event):
        row = self.tree.identify_row(event.y)
        if row == self._hovered_row:
            return
        if self._hovered_row and self.tree.exists(self._hovered_row):
            tags = tuple(t for t in self.tree.item(self._hovered_row, "tags") if t != "hover")
            self.tree.item(self._hovered_row, tags=tags)
        self._hovered_row = row
        if row:
            tags = self.tree.item(row, "tags")
            if "hover" not in tags:
                self.tree.item(row, tags=tuple(tags) + ("hover",))

    def _on_tree_leave(self, _event):
        if self._hovered_row and self.tree.exists(self._hovered_row):
            tags = tuple(t for t in self.tree.item(self._hovered_row, "tags") if t != "hover")
            self.tree.item(self._hovered_row, tags=tags)
        self._hovered_row = None

    # =========================
    # Original logic preserved
    # =========================

    def _apply_mode(self):
        selected = default_selection(self.mode.get())

        for key, var in self.category_vars.items():
            var.set(selected.get(key, False))

        self.mode_desc.configure(text=mode_description(self.mode.get()))
        self._refresh_paths_preview()

    def _selected_category_paths(self):
        selected = {}

        for key, var in self.category_vars.items():
            if var.get():
                category = self.categories[key]
                selected[key] = (category.name, category.paths)

        return selected

    def _selected_all_paths(self):
        paths = []

        for _, path_list in self._selected_category_paths().values():
            paths.extend(path_list)

        return paths

    def _refresh_paths_preview(self):
        self.paths_text.delete("1.0", tk.END)

        for key, var in self.category_vars.items():
            if not var.get():
                continue

            category = self.categories[key]
            self.paths_text.insert(tk.END, f"[{category.name}] {category.description}\n")

            for path in category.paths:
                self.paths_text.insert(tk.END, f"  {path}\n")

            self.paths_text.insert(tk.END, "\n")

    def _set_busy(self, busy: bool):
        state = "disabled" if busy else "normal"

        for button in [
            self.analyze_btn,
            self.quick_btn,
            self.clean_btn,
            self.dism_btn,
            self.recycle_btn,
        ]:
            button.configure(state=state)

        self.stop_btn.configure(state="normal" if busy else "disabled")

    def _clear_results(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

    def _log(self, text: str):
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)

    def _process_queue(self):
        try:
            while True:
                event = self.ui_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass

        self.root.after(80, self._process_queue)

    def _risk_tag_for_item(self, item: FileItem):
        try:
            category = self.categories.get(item.category_key)
            if category:
                return category.risk
        except Exception:
            pass
        return "normal"

    def _handle_event(self, event):
        kind = event.get("kind")

        if kind == "status":
            self.status_label.configure(text=event["text"])

        elif kind == "progress":
            self.progress["value"] = event["value"]

        elif kind == "scan_file":
            item = event["item"]
            self.tree.insert(
                "",
                "end",
                values=(
                    f"{bytes_to_mb(item.size):.2f}",
                    item.category_name,
                    item.path,
                ),
                tags=(self._risk_tag_for_item(item),),
            )

        elif kind == "clean_file":
            item = event["item"]
            self._log(f"DEL | {bytes_to_mb(item.size):.2f} MB | {item.path}")

        elif kind == "stats":
            stats = event["stats"]
            self.stats_label.configure(text=" | ".join([f"{k}: {v:.2f} MB" for k, v in stats.items()]))

        elif kind == "done":
            self._set_busy(False)
            self.progress["value"] = 100
            self.status_label.configure(text=event["text"])
            if event.get("message"):
                messagebox.showinfo("Smart Cleaner Pro", event["message"])

        elif kind == "error":
            self._set_busy(False)
            self.status_label.configure(text="Error")
            messagebox.showerror("Smart Cleaner Pro", event["message"])

        elif kind == "stability_check":
            ok  = event.get("ok", False)
            msg = event.get("msg", "")
            color = self.colors["accent"] if (ok and not msg.startswith("⚠")) else (
                "#fde68a" if ok else "#fca5a5"
            )
            self.stability_check_status.configure(text=msg, foreground=color)

        elif kind == "stability_done":
            self.stability_apply_btn.configure(state="normal")
            ok    = event.get("ok", True)
            logs  = event.get("logs", [])
            needs_reboot = event.get("reboot", False)
            for line in logs:
                self._stability_log(line)
            self._refresh_stability_settings()
            if ok:
                self.stability_status_lbl.configure(text="✓ 完成（部分設定需重開機）" if needs_reboot else "✓ Rollback 完成")
                if needs_reboot and messagebox.askyesno(
                    "重新開機",
                    "部分設定需要重新開機才完整生效。\n\n立即重新開機？\n（選「否」可稍後手動重開）",
                ):
                    subprocess.run(
                        ["shutdown", "/r", "/t", "30", "/c",
                         "SmartCleanerPro: System Stability 設定完成，30 秒後重新開機"],
                        check=False,
                    )
                    messagebox.showinfo(
                        "重新開機",
                        "已排程 30 秒後重新開機。\n如需取消，請執行：shutdown /a",
                    )
            else:
                self.stability_status_lbl.configure(text="⚠ 部分設定失敗，請檢查操作記錄")

        elif kind == "stability_plan_ready":
            self.auto_analyze_btn.configure(state="normal")
            self.oneclick_btn.configure(state="normal")
            plan   = event.get("plan", {})
            drives = event.get("drives", [])
            self._auto_io_plan   = plan
            self._auto_io_drives = drives
            self._set_plan_text(_stability.format_io_plan(plan))
            if plan.get("viable"):
                self.auto_status_lbl.configure(
                    text="✓ 分析完成，可套用一鍵穩定模式",
                    foreground=self.colors["accent"],
                )
            else:
                self.auto_status_lbl.configure(
                    text="⚠ 無法建立最佳配置，請查看 Plan Preview",
                    foreground="#fde68a",
                )

        elif kind == "stability_oneclick_ready":
            self.auto_analyze_btn.configure(state="normal")
            self.oneclick_btn.configure(state="normal")
            self.stability_apply_btn.configure(state="normal")
            ok   = event.get("ok", False)
            logs = event.get("logs", [])
            for line in logs:
                self._stability_log(line)
            self._refresh_stability_settings()
            if ok:
                self.stability_status_lbl.configure(text="✓ 一鍵穩定模式套用完成")
                if messagebox.askyesno(
                    "重新開機",
                    "一鍵穩定模式套用完成。\n部分設定需重新開機才完整生效。\n\n立即重新開機？",
                ):
                    subprocess.run(
                        ["shutdown", "/r", "/t", "30", "/c",
                         "SmartCleanerPro: 一鍵穩定模式完成，30 秒後重新開機"],
                        check=False,
                    )
                    messagebox.showinfo(
                        "重新開機",
                        "已排程 30 秒後重新開機。\n如需取消，請執行：shutdown /a",
                    )
            else:
                self.stability_status_lbl.configure(text="⚠ 一鍵穩定模式執行失敗，請檢查記錄")

        elif kind == "stability_bsod_ready":
            self.bsod_analyze_btn.configure(state="normal")
            result = event.get("result", {})
            score  = result.get("score", 0)
            level  = result.get("level", "Unknown")
            color  = {"Low": self.colors["accent"],
                      "Medium": "#fde68a", "High": "#fca5a5"}.get(level, self.colors["text"])
            self.bsod_score_lbl.configure(
                text=f"風險分數: {score}/100  [{level}]", fg=color,
            )
            self._set_bsod_text(_stability.format_bsod_report(result))

    def analyze(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        self.stop_event.clear()
        self.files = []
        self._clear_results()
        self.log_text.delete("1.0", tk.END)
        self.progress["value"] = 0
        self.status_label.configure(text="Analyzing...")
        self.stats_label.configure(text="")
        self._set_busy(True)

        self.worker_thread = threading.Thread(target=self._analyze_worker, daemon=True)
        self.worker_thread.start()

    def _analyze_worker(self):
        try:
            def cb(path, size, count):
                if count % 50 == 0:
                    self.ui_queue.put({"kind": "status", "text": f"Analyzing... {count} files"})

            result = scan_targets(
                self._selected_category_paths(),
                progress_callback=cb,
                stop_flag=self.stop_event.is_set,
            )

            self.files = result.files

            for item in self.files[:500]:
                self.ui_queue.put({"kind": "scan_file", "item": item})

            total_mb = bytes_to_mb(result.total_size)

            text = f"Analyze Done | {total_mb:.2f} MB | {len(result.files)} files | Failed {result.failed_count}"
            self.ui_queue.put({"kind": "progress", "value": 100})
            self.ui_queue.put({"kind": "done", "text": text})

        except Exception as exc:
            self.ui_queue.put({"kind": "error", "message": str(exc)})

    def quick_clean(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        if not messagebox.askyesno("Confirm", "Quick Clean will analyze selected paths and clean found files.\n\nContinue?"):
            return

        self.stop_event.clear()
        self.files = []
        self._clear_results()
        self.log_text.delete("1.0", tk.END)
        self.progress["value"] = 0
        self.status_label.configure(text="Quick Clean preparing...")
        self.stats_label.configure(text="")
        self._set_busy(True)

        self.worker_thread = threading.Thread(target=self._quick_clean_worker, daemon=True)
        self.worker_thread.start()

    def _quick_clean_worker(self):
        try:
            self.ui_queue.put({"kind": "status", "text": "Analyzing before clean..."})

            result = scan_targets(
                self._selected_category_paths(),
                stop_flag=self.stop_event.is_set,
            )

            self.files = result.files

            if not self.files:
                self.ui_queue.put({"kind": "done", "text": "Nothing to clean", "message": "No cleanable files found."})
                return

            self._clean_worker_internal()

        except Exception as exc:
            self.ui_queue.put({"kind": "error", "message": str(exc)})

    def clean_selected(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        if not self.files:
            messagebox.showwarning("Smart Cleaner Pro", "Please run Analyze first or use Quick Clean.")
            return

        if not messagebox.askyesno("Confirm", f"Clean {len(self.files)} files?\n\nThis cannot be undone."):
            return

        self.stop_event.clear()
        self.progress["value"] = 0
        self.status_label.configure(text="Cleaning...")
        self.log_text.delete("1.0", tk.END)
        self._set_busy(True)

        self.worker_thread = threading.Thread(target=self._clean_worker_internal, daemon=True)
        self.worker_thread.start()

    def _clean_worker_internal(self):
        total = len(self.files)

        def cb(item: FileItem, index: int, total_count: int, freed_mb: float, stats):
            percent = (index / total_count) * 100 if total_count else 100
            self.ui_queue.put({"kind": "progress", "value": percent})
            self.ui_queue.put({"kind": "clean_file", "item": item})
            self.ui_queue.put({"kind": "status", "text": f"Cleaning... {index}/{total_count} | {freed_mb:.2f} MB"})
            self.ui_queue.put({"kind": "stats", "stats": stats})

        result = clean_files(self.files, progress_callback=cb, stop_flag=self.stop_event.is_set)

        remove_empty_dirs(self._selected_all_paths())

        if result.get("stopped"):
            self.ui_queue.put({"kind": "done", "text": f"Stopped | Freed {result['freed_mb']} MB | Removed {result['removed']} files"})
            return

        message = (
            f"Removed: {result['removed']} files\n"
            f"Failed: {result['failed']} files\n"
            f"Freed: {result['freed_mb']} MB\n\n"
            "Category stats:\n"
        )

        for key, value in result.get("stats", {}).items():
            message += f"- {key}: {value} MB\n"

        self.ui_queue.put({"kind": "done", "text": f"Done | {result['freed_mb']} MB | {result['removed']} files | Failed {result['failed']}", "message": message})

    def stop(self):
        self.stop_event.set()
        self.status_label.configure(text="Stopping...")

    def run_dism(self):
        if not messagebox.askyesno("Windows Component Cleanup", "Run DISM component cleanup?\n\nThis is safe but may take several minutes."):
            return

        self._set_busy(True)
        self.status_label.configure(text="Running DISM cleanup...")
        self.worker_thread = threading.Thread(target=self._dism_worker, daemon=True)
        self.worker_thread.start()

    def _dism_worker(self):
        ok, output = run_windows_component_cleanup()
        if ok:
            self.ui_queue.put({"kind": "done", "text": "DISM cleanup completed", "message": output or "Windows Component Cleanup completed."})
        else:
            self.ui_queue.put({"kind": "error", "message": output or "DISM cleanup failed. Try running as Administrator."})

    def run_empty_recycle_bin(self):
        if not messagebox.askyesno("Empty Recycle Bin", "Empty Recycle Bin?\n\nThis cannot be undone."):
            return

        self._set_busy(True)
        self.status_label.configure(text="Emptying Recycle Bin...")
        self.worker_thread = threading.Thread(target=self._recycle_worker, daemon=True)
        self.worker_thread.start()

    def _recycle_worker(self):
        ok, output = empty_recycle_bin()
        if ok:
            self.ui_queue.put({"kind": "done", "text": "Recycle Bin emptied", "message": output or "Recycle Bin emptied."})
        else:
            self.ui_queue.put({"kind": "error", "message": output or "Failed to empty Recycle Bin."})


if __name__ == "__main__":
    root = tk.Tk()
    app = SmartCleanerApp(root)
    root.mainloop()
