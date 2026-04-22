import tkinter as tk
from tkinter import ttk, messagebox
import threading
from cleaner import build_paths, scan, clean, stop, reset_stop


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Cleaner Pro")
        self.root.geometry("900x600")
        self.root.minsize(700, 500)

        self.root.rowconfigure(5, weight=1)
        self.root.columnconfigure(0, weight=1)

        self.mode = tk.StringVar(value="normal")

        self.total_files = 0   # 🔥 新增（用來算進度）
        self.current = 0

        # ===== Mode =====
        frame_mode = ttk.LabelFrame(root, text="Mode")
        frame_mode.grid(row=0, column=0, sticky="ew", padx=10, pady=5)

        ttk.Radiobutton(frame_mode, text="Safe", variable=self.mode, value="safe", command=self.update_mode_info).grid(row=0, column=0, padx=10)
        ttk.Radiobutton(frame_mode, text="Normal", variable=self.mode, value="normal", command=self.update_mode_info).grid(row=0, column=1, padx=10)
        ttk.Radiobutton(frame_mode, text="Aggressive", variable=self.mode, value="aggressive", command=self.update_mode_info).grid(row=0, column=2, padx=10)

        self.mode_info = tk.Label(root, text="", fg="gray")
        self.mode_info.grid(row=1, column=0, sticky="w", padx=15)

        # ===== Browser =====
        frame_browser = ttk.LabelFrame(root, text="Browser")
        frame_browser.grid(row=2, column=0, sticky="ew", padx=10, pady=5)

        self.b_cache = tk.BooleanVar(value=True)
        self.b_cookie = tk.BooleanVar(value=False)
        self.b_session = tk.BooleanVar(value=False)

        ttk.Checkbutton(frame_browser, text="Cache", variable=self.b_cache, command=self.update_paths).grid(row=0, column=0, padx=10)
        ttk.Checkbutton(frame_browser, text="Cookies (logout)", variable=self.b_cookie, command=self.update_paths).grid(row=0, column=1, padx=10)
        ttk.Checkbutton(frame_browser, text="Session (force logout)", variable=self.b_session, command=self.update_paths).grid(row=0, column=2, padx=10)

        # ===== Paths =====
        frame_paths = ttk.LabelFrame(root, text="Will Clean Paths")
        frame_paths.grid(row=3, column=0, sticky="nsew", padx=10, pady=5)

        frame_paths.rowconfigure(0, weight=1)
        frame_paths.columnconfigure(0, weight=1)

        self.text = tk.Text(frame_paths, height=5)
        self.text.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(frame_paths, command=self.text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.text.config(yscrollcommand=scrollbar.set)

        # ===== Status =====
        self.label = tk.Label(root, text="Ready")
        self.label.grid(row=4, column=0, pady=5)

        self.progress = ttk.Progressbar(root, maximum=100)
        self.progress.grid(row=5, column=0, sticky="ew", padx=20, pady=5)

        # ===== List =====
        frame_list = ttk.LabelFrame(root, text="Details")
        frame_list.grid(row=6, column=0, sticky="nsew", padx=10, pady=5)

        root.rowconfigure(6, weight=3)

        frame_list.rowconfigure(0, weight=1)
        frame_list.columnconfigure(0, weight=1)

        self.listbox = tk.Listbox(frame_list)
        self.listbox.grid(row=0, column=0, sticky="nsew")

        scrollbar2 = ttk.Scrollbar(frame_list, command=self.listbox.yview)
        scrollbar2.grid(row=0, column=1, sticky="ns")
        self.listbox.config(yscrollcommand=scrollbar2.set)

        # ===== Buttons =====
        btn_frame = tk.Frame(root)
        btn_frame.grid(row=7, column=0, pady=10)

        ttk.Button(btn_frame, text="Scan", command=self.start_scan).grid(row=0, column=0, padx=5)
        ttk.Button(btn_frame, text="Clean", command=self.start_clean).grid(row=0, column=1, padx=5)
        ttk.Button(btn_frame, text="Stop", command=stop).grid(row=0, column=2, padx=5)

        self.update_mode_info()

    def update_mode_info(self):
        mode = self.mode.get()

        if mode == "safe":
            text = "🟢 Safe：清 Temp / Cache，不會登出"
        elif mode == "normal":
            text = "🟡 Normal：清殘留 + Update"
        else:
            text = "🔴 Aggressive：包含 Dev / Cookies / Session"

        self.mode_info.config(text=text)
        self.update_paths()

    def update_paths(self):
        self.paths = build_paths(
            self.mode.get(),
            self.b_cache.get(),
            self.b_cookie.get(),
            self.b_session.get()
        )

        self.text.delete(1.0, tk.END)
        for p in self.paths:
            self.text.insert(tk.END, p + "\n")

    # ===== Scan =====
    def start_scan(self):
        threading.Thread(target=self.run_scan).start()

    def run_scan(self):
        self.listbox.delete(0, tk.END)
        self.progress["value"] = 0
        self.label.config(text="Scanning...")

        self.current = 0

        def cb(path, size):
            self.current += 1
            self.listbox.insert(tk.END, f"{round(size/1024/1024,2)} MB | {path}")

        total_size, count = scan(self.paths, cb)

        self.total_files = count
        self.progress["value"] = 100  # scan 完成直接 100%

        self.label.config(text=f"Scan Done | {round(total_size/1024/1024,2)} MB | {count} files")

    # ===== Clean =====
    def start_clean(self):
        confirm = messagebox.askyesno("Confirm", "確定清理？")
        if not confirm:
            return

        threading.Thread(target=self.run_clean).start()

    def run_clean(self):
        reset_stop()
        self.listbox.delete(0, tk.END)
        self.progress["value"] = 0
        self.label.config(text="Cleaning...")

        self.current = 0

        def cb(path, size):
            self.current += 1

            if self.total_files > 0:
                percent = (self.current / self.total_files) * 100
                self.progress["value"] = percent

            self.listbox.insert(tk.END, f"DEL | {round(size/1024/1024,2)} MB | {path}")

        result = clean(self.paths, cb)

        if "stopped" in result:
            self.label.config(text="Stopped")
        else:
            self.progress["value"] = 100
            self.label.config(
                text=f"Done | {result['mb']} MB | {result['removed']} files | Failed {result['failed']}"
            )


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()