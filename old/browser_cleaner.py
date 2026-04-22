import os
import shutil

def clean_browser(cache=False, cookies=False):
    user = os.environ.get("USERNAME")

    chrome = fr"C:\Users\{user}\AppData\Local\Google\Chrome\User Data\Default"

    removed = 0

    try:
        if cache:
            cache_path = os.path.join(chrome, "Cache")
            if os.path.exists(cache_path):
                shutil.rmtree(cache_path)
                removed += 1

        if cookies:
            cookie_path = os.path.join(chrome, "Cookies")
            if os.path.exists(cookie_path):
                os.remove(cookie_path)
                removed += 1

    except:
        pass

    return removed