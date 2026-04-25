import subprocess

def check_health():
    try:
        r = subprocess.run("sc query wuauserv", shell=True, capture_output=True, text=True)
        if "RUNNING" in r.stdout:
            return "🟢 Windows Update OK"
        return "🔴 Windows Update Issue"
    except:
        return "❗ Unknown"