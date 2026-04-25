import os
from dataclasses import dataclass


@dataclass
class Category:
    name: str
    paths: list
    risk: str
    description: str


USERPROFILE = os.environ.get("USERPROFILE", fr"C:\Users\{os.environ.get('USERNAME', 'User')}")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", fr"{USERPROFILE}\AppData\Local")
APPDATA = os.environ.get("APPDATA", fr"{USERPROFILE}\AppData\Roaming")


def get_categories():
    return {
        "system_temp": Category(
            "System Temp",
            [
                fr"{LOCALAPPDATA}\Temp",
                r"C:\Windows\Temp",
            ],
            "safe",
            "User temp and Windows temp. Safe daily cleanup.",
        ),

        "windows_update": Category(
            "Windows Update Cache",
            [
                r"C:\Windows\SoftwareDistribution\Download",
            ],
            "safe",
            "Windows update download cache. Windows may re-download updates if needed.",
        ),

        "app_cache": Category(
            "App Cache",
            [
                fr"{USERPROFILE}\.cache",
                fr"{LOCALAPPDATA}\pip\Cache",
                fr"{LOCALAPPDATA}\npm-cache",
                fr"{LOCALAPPDATA}\NuGet\Cache",
                fr"{LOCALAPPDATA}\Microsoft\Windows\INetCache",
            ],
            "normal",
            "Application cache files. Usually safe, apps may rebuild them.",
        ),

        "dev_cache": Category(
            "Dev Cache",
            [
                fr"{USERPROFILE}\.cursor",
                fr"{USERPROFILE}\.cargo\registry\cache",
                fr"{USERPROFILE}\.cargo\registry\src",
                fr"{USERPROFILE}\.rustup\downloads",
                fr"{USERPROFILE}\.rustup\tmp",
                fr"{USERPROFILE}\AppData\Local\JetBrains",
            ],
            "normal",
            "Developer tool caches. Safe but may cause tools to re-download packages.",
        ),

        "gpu_shader_cache": Category(
            "GPU / Shader Cache",
            [
                fr"{LOCALAPPDATA}\NVIDIA\DXCache",
                fr"{LOCALAPPDATA}\NVIDIA\GLCache",
                fr"{LOCALAPPDATA}\D3DSCache",
                fr"{LOCALAPPDATA}\AMD\DxCache",
                fr"{LOCALAPPDATA}\AMD\GLCache",
            ],
            "normal",
            "GPU shader caches. Games or GPU apps may rebuild them.",
        ),

        "crash_dumps": Category(
            "Crash Dumps",
            [
                fr"{LOCALAPPDATA}\CrashDumps",
                r"C:\Windows\Minidump",
                r"C:\Windows\LiveKernelReports",
            ],
            "normal",
            "Crash dump files. Useful only for debugging BSOD or app crashes.",
        ),

        "browser_cache": Category(
            "Browser Cache",
            [
                fr"{LOCALAPPDATA}\Google\Chrome\User Data\Default\Cache",
                fr"{LOCALAPPDATA}\Google\Chrome\User Data\Default\Code Cache",
                fr"{LOCALAPPDATA}\Google\Chrome\User Data\Default\GPUCache",

                fr"{LOCALAPPDATA}\Microsoft\Edge\User Data\Default\Cache",
                fr"{LOCALAPPDATA}\Microsoft\Edge\User Data\Default\Code Cache",
                fr"{LOCALAPPDATA}\Microsoft\Edge\User Data\Default\GPUCache",

                fr"{LOCALAPPDATA}\BraveSoftware\Brave-Browser\User Data\Default\Cache",
                fr"{LOCALAPPDATA}\BraveSoftware\Brave-Browser\User Data\Default\Code Cache",
                fr"{LOCALAPPDATA}\BraveSoftware\Brave-Browser\User Data\Default\GPUCache",

                fr"{APPDATA}\Opera Software\Opera Stable\Cache",
                fr"{APPDATA}\Opera Software\Opera Stable\Code Cache",
                fr"{APPDATA}\Opera Software\Opera Stable\GPUCache",
            ],
            "normal",
            "Browser cache only. Does not delete passwords, cookies, or sessions.",
        ),

        "browser_cookies": Category(
            "Browser Cookies",
            [
                fr"{LOCALAPPDATA}\Google\Chrome\User Data\Default\Network\Cookies",
                fr"{LOCALAPPDATA}\Microsoft\Edge\User Data\Default\Network\Cookies",
                fr"{LOCALAPPDATA}\BraveSoftware\Brave-Browser\User Data\Default\Network\Cookies",
                fr"{APPDATA}\Opera Software\Opera Stable\Network\Cookies",
            ],
            "danger",
            "Cookies may log you out of websites. Passwords are not deleted.",
        ),

        "browser_sessions": Category(
            "Browser Sessions",
            [
                fr"{LOCALAPPDATA}\Google\Chrome\User Data\Default\Sessions",
                fr"{LOCALAPPDATA}\Microsoft\Edge\User Data\Default\Sessions",
                fr"{LOCALAPPDATA}\BraveSoftware\Brave-Browser\User Data\Default\Sessions",
                fr"{APPDATA}\Opera Software\Opera Stable\Sessions",
            ],
            "danger",
            "Browser sessions may close tabs and log out websites.",
        ),
    }


def default_selection(mode):
    if mode == "safe":
        return {
            "system_temp": True,
            "windows_update": True,
            "app_cache": False,
            "dev_cache": False,
            "gpu_shader_cache": False,
            "crash_dumps": False,
            "browser_cache": False,
            "browser_cookies": False,
            "browser_sessions": False,
        }

    if mode == "normal":
        return {
            "system_temp": True,
            "windows_update": True,
            "app_cache": True,
            "dev_cache": False,
            "gpu_shader_cache": True,
            "crash_dumps": True,
            "browser_cache": True,
            "browser_cookies": False,
            "browser_sessions": False,
        }

    return {
        "system_temp": True,
        "windows_update": True,
        "app_cache": True,
        "dev_cache": True,
        "gpu_shader_cache": True,
        "crash_dumps": True,
        "browser_cache": True,
        "browser_cookies": True,
        "browser_sessions": True,
    }


def mode_description(mode):
    return {
        "safe": "Safe cleanup: Temp / Windows Update cache only. Does not log out.",
        "normal": "Standard cleanup: recommended daily use. Keeps cookies and sessions.",
        "aggressive": "Aggressive cleanup: includes dev cache, cookies, and sessions. May log out websites.",
    }[mode]