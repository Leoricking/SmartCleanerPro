import os
import shutil

USER = os.environ.get("USERNAME")
STOP_FLAG = False

def stop():
    global STOP_FLAG
    STOP_FLAG = True

def reset_stop():
    global STOP_FLAG
    STOP_FLAG = False


# ===== 分類路徑 =====
SAFE = [
    f"C:/Users/{USER}/AppData/Local/Temp",
    "C:/Windows/Temp",
]

CACHE = [
    f"C:/Users/{USER}/.cache",
    f"C:/Users/{USER}/AppData/Local/npm-cache",
    f"C:/Users/{USER}/AppData/Local/pip/Cache",
]

DEV = [
    f"C:/Users/{USER}/.cursor",
    f"C:/Users/{USER}/.cargo",
]

UPDATE = [
    "C:/Windows/SoftwareDistribution/Download"
]

# ===== Browser =====
CHROME = f"C:/Users/{USER}/AppData/Local/Google/Chrome/User Data/Default"
EDGE = f"C:/Users/{USER}/AppData/Local/Microsoft/Edge/User Data/Default"

def browser_paths(cache, cookies, session):
    p = []

    if cache:
        p += [f"{CHROME}/Cache", f"{EDGE}/Cache"]

    if cookies:
        p += [f"{CHROME}/Network/Cookies", f"{EDGE}/Network/Cookies"]

    if session:
        p += [
            f"{CHROME}/Session Storage",
            f"{EDGE}/Session Storage",
            f"{CHROME}/Local Storage",
            f"{EDGE}/Local Storage"
        ]

    return p


def build_paths(mode, b_cache, b_cookie, b_session):
    p = []

    if mode == "safe":
        p += SAFE
    elif mode == "normal":
        p += SAFE + CACHE
    elif mode == "aggressive":
        p += SAFE + CACHE + DEV + UPDATE

    p += browser_paths(b_cache, b_cookie, b_session)

    return p


# ===== Scan =====
def scan(paths, callback=None):
    total = 0
    count = 0

    for base in paths:
        if not os.path.exists(base):
            continue

        for root, dirs, files in os.walk(base):
            for f in files:
                try:
                    path = os.path.join(root, f)
                    size = os.path.getsize(path)

                    total += size
                    count += 1

                    if callback:
                        callback(path, size)

                except:
                    pass

    return total, count


# ===== Clean =====
def clean(paths, callback=None):
    global STOP_FLAG

    removed = 0
    size_total = 0
    failed = 0

    for base in paths:
        if not os.path.exists(base):
            continue

        for root, dirs, files in os.walk(base, topdown=False):

            if STOP_FLAG:
                return {"stopped": True}

            for f in files:
                path = os.path.join(root, f)
                try:
                    size = os.path.getsize(path)
                    os.remove(path)

                    removed += 1
                    size_total += size

                    if callback:
                        callback(path, size)

                except:
                    failed += 1

            for d in dirs:
                try:
                    shutil.rmtree(os.path.join(root, d), ignore_errors=True)
                except:
                    pass

    return {
        "removed": removed,
        "mb": round(size_total / (1024*1024), 2),
        "failed": failed
    }