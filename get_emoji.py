"""Downloads the colour emoji pictures into the emoji folder (needs internet). Run: python get_emoji.py"""
import os, urllib.request
from concurrent.futures import ThreadPoolExecutor
from client_gui import EMOJI_CATS, EMOJI_DIR, emoji_name

URL = "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/72x72/{}.png"
os.makedirs(EMOJI_DIR, exist_ok=True)
names = sorted({emoji_name(e) for cat in EMOJI_CATS for e in cat[2].split()})


def fetch(name):
    path = os.path.join(EMOJI_DIR, name + ".png")
    if os.path.exists(path):
        return True
    try:
        with urllib.request.urlopen(URL.format(name), timeout=20) as r, open(path, "wb") as f:
            f.write(r.read())
        return True
    except Exception as e:
        print("failed:", name, e)
        return False


with ThreadPoolExecutor(8) as pool:
    ok = sum(pool.map(fetch, names))
print(f"Done: {ok} of {len(names)} emoji in {EMOJI_DIR}")