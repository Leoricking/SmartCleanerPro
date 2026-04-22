import os

USER = os.path.expanduser("~")

def get_paths(mode, browser):
    groups = {
        "temp": [],
        "cache": [],
        "dev": [],
        "browser": []
    }

    # 🟢 Safe
    if mode in ["safe", "normal", "aggressive"]:
        groups["temp"] += [
            f"{USER}\\AppData\\Local\\Temp",
            "C:\\Windows\\Temp",
        ]

    # 🟡 Normal
    if mode in ["normal", "aggressive"]:
        groups["cache"] += [
            "C:\\Windows\\SoftwareDistribution\\Download",
            f"{USER}\\.cache",
            f"{USER}\\.cursor",
        ]

    # 🔴 Aggressive
    if mode == "aggressive":
        groups["dev"] += [
            f"{USER}\\.cargo",
            f"{USER}\\AppData\\Local\\npm-cache",
            f"{USER}\\AppData\\Local\\pip\\Cache",
        ]

    # 🌐 Browser
    if browser["cache"]:
        groups["browser"] += [
            f"{USER}\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Cache",
        ]

    if browser["cookies"]:
        groups["browser"] += [
            f"{USER}\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Network\\Cookies",
        ]

    if browser["session"]:
        groups["browser"] += [
            f"{USER}\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Sessions",
        ]

    return groups