import subprocess

def repair_system(log):
    cmds = [
        "sc.exe config wuauserv start= auto",
        "sc.exe config bits start= delayed-auto",
        "sc.exe config cryptSvc start= auto",
        "sc.exe config TrustedInstaller start= demand",

        "net stop wuauserv",
        "net stop bits",
        "net stop cryptSvc",

        "rd /s /q C:\\Windows\\SoftwareDistribution",
        "rd /s /q C:\\Windows\\System32\\catroot2",

        "net start cryptSvc",
        "net start bits",
        "net start wuauserv",

        "dism /online /cleanup-image /restorehealth",
    ]

    for c in cmds:
        log(f"> {c}")
        subprocess.run(c, shell=True)