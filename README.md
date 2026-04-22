# Smart Cleaner Pro

A Windows system cleaner with GUI.

## Features

- 🟢 Safe / Normal / Aggressive modes
- 🧹 Clean Temp / Cache / Dev files
- 🌐 Browser cleanup (Cache / Cookies / Session)
- 📊 Real-time progress bar
- 📂 File list preview
- 🛑 Stop cleaning anytime

---

## Run

```bash
python gui.py
```

Build EXE
```
pyinstaller --onefile --noconsole gui.py
```
Output:
```
dist/gui.exe
```

Rust Scanner (Optional)

Used for faster deep scan.
```
cd scanner
cargo build --release
```
Output:
```
scanner/target/release/scanner.exe
```

Modes
🟢 Safe
Temp
No logout
🟡 Normal
Cache + Update
No logout
🔴 Aggressive
Dev + Browser data
May logout
Warning

Aggressive mode may:

Log out browser sessions
Remove stored login states