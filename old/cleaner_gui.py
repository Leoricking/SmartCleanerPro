import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
import shutil

data = []
selected_items = {}

# ===== 掃描 =====
def get_size(path):
    total = 0
    try:
        for entry in os.scandir(path):
            if entry.is_file():
                total += entry.stat().st_size
            elif entry.is_dir():
                total += get_size(entry.path)
    except:
        pass
    return total

def scan_folder(path):
    global data
    data = []

    update_status(f"掃描中：{path}")

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = []
        for entry in os.scandir(path):
            if entry.is_dir():
                futures.append((entry.name, entry.path, executor.submit(get_size, entry.path)))

        for name, full, future in futures:
            size = future.result()
            data.append((name, full, size))

    data.sort(key=lambda x: x[2], reverse=True)
    update_ui()

# ===== 建議 =====
def smart_select(name, size):
    mb = size / (1024*1024)
    name_lower = name.lower()

    if "cache" in name_lower or "temp" in name_lower:
        return True
    if mb > 2000:
        return True
    return False

# ===== UI =====
def update_ui():
    tree.delete(*tree.get_children())
    selected_items.clear()

    for name, path, size in data[:30]:
        mb = round(size / (1024*1024), 2)

        checked = tk.BooleanVar(value=smart_select(name, size))
        selected_items[path] = checked

        tree.insert("", "end", values=(name, mb, path))

    update_status("完成")

# ===== 點擊切換勾選 =====
def toggle_select(event):
    item = tree.identify_row(event.y)
    if not item:
        return

    path = tree.item(item, "values")[2]
    selected_items[path].set(not selected_items[path].get())

    highlight_selected()

def highlight_selected():
    for item in tree.get_children():
        path = tree.item(item, "values")[2]
        if selected_items[path].get():
            tree.item(item, tags=("checked",))
        else:
            tree.item(item, tags=())

    tree.tag_configure("checked", background="#d0ffd0")

# ===== 刪除 =====
def delete_selected():
    targets = [p for p, v in selected_items.items() if v.get()]

    if not targets:
        messagebox.showinfo("提示", "沒有選擇項目")
        return

    if not messagebox.askyesno("確認", f"刪除 {len(targets)} 個資料夾？"):
        return

    deleted = 0

    for path in targets:
        try:
            shutil.rmtree(path)
            deleted += 1
        except:
            pass

    messagebox.showinfo("完成", f"已刪除 {deleted} 個資料夾")

# ===== 選資料夾 =====
def choose_folder():
    path = filedialog.askdirectory()
    if path:
        threading.Thread(target=scan_folder, args=(path,)).start()

# ===== UI =====
def update_status(text):
    status_label.config(text=text)
    root.update_idletasks()

# ===== GUI =====
root = tk.Tk()
root.title("Smart Cleaner Pro")
root.geometry("900x600")

tk.Button(root, text="📂 選擇資料夾", command=choose_folder).pack(pady=5)

tree = ttk.Treeview(root, columns=("name","size","path"), show="headings")
tree.heading("name", text="資料夾")
tree.heading("size", text="MB")
tree.heading("path", text="路徑")
tree.pack(fill="both", expand=True)

tree.bind("<Button-1>", toggle_select)

tk.Button(root, text="🧹 清除勾選項", command=delete_selected, bg="red", fg="white").pack(pady=10)

status_label = tk.Label(root, text="準備就緒")
status_label.pack()

root.mainloop()