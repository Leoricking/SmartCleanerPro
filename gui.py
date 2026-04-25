import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox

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
        self.root.geometry("1180x760")
        self.root.minsize(980, 640)

        self.categories = get_categories()
        self.mode = tk.StringVar(value="normal")
        self.category_vars = {}

        self.files = []
        self.ui_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker_thread = None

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
        self.root.columnconfigure(0, weight=0)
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
        self.right.rowconfigure(5, weight=1)

        self._build_left_panel()
        self._build_right_panel()

    def _build_left_panel(self):
        mode_frame = ttk.LabelFrame(self.left, text="Cleaning Mode")
        mode_frame.pack(fill="x", pady=(0, 14))

        ttk.Radiobutton(mode_frame, text="🟢 Safe", variable=self.mode, value="safe", command=self._apply_mode).pack(anchor="w", padx=12, pady=(10, 4))
        ttk.Radiobutton(mode_frame, text="🟡 Normal", variable=self.mode, value="normal", command=self._apply_mode).pack(anchor="w", padx=12, pady=4)
        ttk.Radiobutton(mode_frame, text="🔴 Aggressive", variable=self.mode, value="aggressive", command=self._apply_mode).pack(anchor="w", padx=12, pady=(4, 10))

        self.mode_desc = ttk.Label(self.left, text="", wraplength=260, style="PanelMuted.TLabel")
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
            wraplength=260,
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
            height=7,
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

        notebook = ttk.Notebook(self.right)
        notebook.grid(row=5, column=0, sticky="nsew")
        notebook.columnconfigure(0, weight=1)
        notebook.rowconfigure(0, weight=1)

        self.results_frame = ttk.Frame(notebook)
        self.log_frame = ttk.Frame(notebook)

        notebook.add(self.results_frame, text="Analyze Results / Top Files")
        notebook.add(self.log_frame, text="Log")

        self._build_results_table()
        self._build_log_panel()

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
