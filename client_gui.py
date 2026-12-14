"""NetTalk Tkinter client: groups, profile photos, colour emoji, styled dialogs, admin panel.
Needs Pillow:  pip install pillow
Network thread -> queue.Queue -> Tk after() polling (widgets are only touched in the Tk thread)."""
import socket, threading, queue, time, re, os, io, base64, traceback, json, urllib.request
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import filedialog
from tkinter import font as tkfont
from PIL import Image, ImageDraw, ImageOps, ImageSequence, ImageTk

THEMES = {
    "Forest": dict(BG="#031a10", PANEL="#06281a", CARD="#0b3a26", FIELD="#10492f", TAB="#18603f", FG="#f2fff8", MUTED="#8ad1aa",
                   GREEN="#12d977", GREEN2="#0bb25f", RED="#ff4d5e", RED2="#e63346", INDIGO="#00b8d9", INDIGO2="#0096b3",
                   AMBER="#ffb020", AMBER2="#e8960c", GREY="#175238", GREY2="#216e4b", IN="#0d4430", OUT="#0f9d57", SYSBG="#082f20"),
    "Midnight": dict(BG="#060b22", PANEL="#0b1438", CARD="#122050", FIELD="#1a2c68", TAB="#2a3f94", FG="#f0f4ff", MUTED="#93a2d6",
                     GREEN="#1fe08a", GREEN2="#12b86c", RED="#ff4d5e", RED2="#e63346", INDIGO="#7f6bff", INDIGO2="#6350f0",
                     AMBER="#ffb020", AMBER2="#e8960c", GREY="#22327a", GREY2="#314396", IN="#17275e", OUT="#18a05f", SYSBG="#0e1944"),
    "Plum": dict(BG="#13052b", PANEL="#1d0b40", CARD="#2b1260", FIELD="#391a7c", TAB="#5430ad", FG="#f8f2ff", MUTED="#b3a2de",
                 GREEN="#b55cff", GREEN2="#9a3df0", RED="#ff4d5e", RED2="#e63346", INDIGO="#ff4fa8", INDIGO2="#e0328f",
                 AMBER="#ffb020", AMBER2="#e8960c", GREY="#3b2a78", GREY2="#503a9c", IN="#2f1a66", OUT="#8c2fe6", SYSBG="#210e4a"),
    "Charcoal": dict(BG="#0a0c0b", PANEL="#121513", CARD="#1b1f1d", FIELD="#262c29", TAB="#38403c", FG="#f3f7f5", MUTED="#93a39b",
                     GREEN="#17e07c", GREEN2="#0fb862", RED="#ff4d5e", RED2="#e63346", INDIGO="#3d8bff", INDIGO2="#2a6fe0",
                     AMBER="#ffb020", AMBER2="#e8960c", GREY="#2b3330", GREY2="#3c4743", IN="#232a27", OUT="#119a58", SYSBG="#181c1a"),
}
THEME_FILE = os.path.join(os.path.expanduser("~"), ".nettalk_theme")


def apply_theme(name, save=True):
    """Colours live in module globals; widgets read them when they are created."""
    globals().update(THEMES[name])
    globals()["THEME"] = name
    if save:
        try:
            open(THEME_FILE, "w").write(name)
        except OSError:
            pass


def saved_theme():
    try:
        n = open(THEME_FILE).read().strip()
        return n if n in THEMES else "Forest"
    except OSError:
        return "Forest"


def shade(c, f):
    r, g, b = (int(c[k:k + 2], 16) for k in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


SERVER_FILE = os.path.join(os.path.expanduser("~"), ".nettalk_server")


def load_server():
    try:
        h, p = open(SERVER_FILE).read().strip().split(":")
        return h, p
    except (OSError, ValueError):
        return "127.0.0.1", "5000"


def save_server(host, port):
    try:
        open(SERVER_FILE, "w").write(f"{host}:{port}")
    except OSError:
        pass


def lighten(c, f):
    r, g, b = (int(c[k:k + 2], 16) for k in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(min(255, int(v * f)) for v in (r, g, b))


_grad_cache = {}


def grad_pill(w, h, c1, c2, r=None, horizontal=False, store=None):
    """Rounded rectangle filled with a smooth colour gradient (as a Tk image)."""
    w, h = max(2, int(w)), max(2, int(h))
    r = h // 2 if r is None else r
    key = (w, h, c1, c2, r, horizontal)
    if store is None and key in _grad_cache:
        return _grad_cache[key]
    S = 3
    g = Image.linear_gradient("L")
    if horizontal:
        g = g.rotate(90)
    col = ImageOps.colorize(g.resize((w * S, h * S)), black=c1, white=c2).convert("RGBA")
    mask = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=r * S, fill=255)
    col.putalpha(mask)
    img = ImageTk.PhotoImage(col.resize((w, h), Image.LANCZOS))
    if store is not None:
        store.append(img)
    else:
        _grad_cache[key] = img
    return img


class AccentBar(tk.Canvas):
    """Thin colourful gradient line used as a decoration."""
    def __init__(self, parent, h=4, bg=None, w=None):
        super().__init__(parent, height=h, bg=bg or PANEL, highlightthickness=0, **({"width": w} if w else {}))
        self.h = h
        self.bind("<Configure>", lambda e: self.draw())

    def draw(self):
        w = self.winfo_width()
        if w < 4:
            return
        self.delete("all")
        self.img = grad_pill(w, self.h, GREEN, INDIGO, 0, True)
        self.create_image(0, 0, anchor="nw", image=self.img)


apply_theme(saved_theme(), save=False)
NAME_COLORS = ["#38bdf8", "#f472b6", "#fbbf24", "#a3e635", "#c4b5fd", "#fb923c", "#2dd4bf"]
FONT = "Segoe UI"
EMOJI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "emoji")
AVAILABLE = {f[:-4] for f in os.listdir(EMOJI_DIR)} if os.path.isdir(EMOJI_DIR) else set()

EMOJI_CATS = [
    ("😀", "Smileys", "😀 😃 😄 😁 😆 😅 😂 🤣 😊 😇 🙂 🙃 😉 😌 😍 🥰 😘 😗 😋 😛 😜 🤪 😝 🤗 🤭 🤔 😐 😶 😏 😒 🙄 😬 😔 😴 😷 😎 🤓 😕 😮 😳 🥺 😢 😭 😱 😤 😡"),
    ("👋", "Gestures", "👋 🤚 ✋ 👌 🤌 ✌ 🤞 🤟 🤘 🤙 👈 👉 👆 👇 👍 👎 ✊ 👊 👏 🙌 🤝 🙏 💪 👀"),
    ("❤", "Symbols", "❤ 🧡 💛 💚 💙 💜 🖤 🤍 💔 💕 💖 💗 💯 ✨ ⭐ 🔥 ⚡ 💥 ✅ ❌ ❗ ❓ 🎉"),
    ("🐶", "Animals", "🐶 🐱 🐭 🐹 🐰 🦊 🐻 🐼 🐨 🐯 🦁 🐮 🐷 🐸 🐵 🐔 🐧 🐦 🦉 🦄 🐝 🐢 🐙 🐬"),
    ("🍔", "Food", "🍎 🍌 🍉 🍇 🍓 🍒 🍕 🍔 🍟 🌭 🍿 🍩 🍪 🎂 🍫 ☕ 🍵 🥤 🍺 🍷 🥗 🍜 🍣 🍦"),
    ("💡", "Objects", "💻 📱 ⌚ 📷 💡 🔑 🔒 📚 ✏ 📌 🎧 🎮 ⚽ 🏆 🚗 ✈ 🏠 ⏰ 🎁 🔔 📞 🔋 🕹 📡"),
]


REACTS = ["👍", "❤", "😂", "😮", "😢", "🙏"]
META_RE = re.compile(r"^⟪(\{.*?\})⟫", re.S)
EMOJI_URL = "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/72x72/{}.png"


def pack(meta, body):
    """A message = optional hidden header (reply / forwarded / picture) + text."""
    if not meta:
        return body
    return "⟪" + json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "⟫" + body


def unpack(text):
    m = META_RE.match(text)
    if m:
        try:
            return json.loads(m.group(1)), text[m.end():]
        except ValueError:
            pass
    return {}, text


def snippet(text, n=60):
    return re.sub(r"[⟪⟫\s]+", " ", text).strip()[:n]


def make_media(path):
    """Picture or GIF file -> base64. Small GIFs stay animated, everything else becomes a JPEG."""
    raw = open(path, "rb").read()
    img = Image.open(io.BytesIO(raw))
    if img.format == "GIF" and len(raw) <= 150_000:
        return base64.b64encode(raw).decode()
    img = img.convert("RGB")
    img.thumbnail((480, 480))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return b64 if len(b64) <= 240_000 else None


def missing_emoji():
    return sorted({emoji_name(e) for c in EMOJI_CATS for e in c[2].split()} - AVAILABLE)


def download_emoji(names, done):
    """Fetch missing colour emoji in the background, so client_gui.py works on its own."""
    def fetch(n):
        try:
            with urllib.request.urlopen(EMOJI_URL.format(n), timeout=20) as r:
                data = r.read()
            with open(os.path.join(EMOJI_DIR, n + ".png"), "wb") as f:
                f.write(data)
        except Exception:
            pass

    def work():
        try:
            os.makedirs(EMOJI_DIR, exist_ok=True)
            with ThreadPoolExecutor(8) as pool:
                list(pool.map(fetch, names))
        finally:
            done()
    threading.Thread(target=work, daemon=True).start()


def color_for(name):
    return NAME_COLORS[sum(map(ord, name or "?")) % len(NAME_COLORS)]


def emoji_name(ch):
    return "-".join(f"{ord(c):x}" for c in ch if ord(c) != 0xFE0F)


_emoji_cache = {}


def emoji_img(ch, size):
    key = (ch, size)
    path = os.path.join(EMOJI_DIR, emoji_name(ch) + ".png")
    if not os.path.exists(path):
        return None         
    if key not in _emoji_cache:
        im = Image.open(path).convert("RGBA")
        _emoji_cache[key] = ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))
    return _emoji_cache[key]


def emoji_btn(parent, ch, size, command, bg, w, h, fallback=None):
    """Button showing a colour emoji picture (or plain text if the emoji folder is missing)."""
    img = emoji_img(ch, size)
    if img:
        return tk.Button(parent, image=img, command=command, bg=bg, activebackground=TAB, relief="flat",
                         width=w, height=h)
    return tk.Button(parent, text=fallback or ch, command=command, bg=bg, fg=FG, activebackground=TAB, relief="flat",
                     font=("Segoe UI Emoji", 13), width=max(2, w // 14))


def tokenize(text):
    out, buf = [], ""
    for ch in text:
        if ord(ch) == 0xFE0F:
            continue
        if emoji_name(ch) in AVAILABLE:
            if buf:
                out.append(("t", buf))
                buf = ""
            out.append(("e", ch))
        else:
            buf += ch
    if buf:
        out.append(("t", buf))
    return out


def make_photo_b64(path):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).resize((128, 128), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def circle(img, size):
    big = img.convert("RGBA").resize((size * 3, size * 3), Image.LANCZOS)
    mask = Image.new("L", big.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big.size[0] - 1, big.size[1] - 1), fill=255)
    big.putalpha(mask)
    return big.resize((size, size), Image.LANCZOS)


def rrect(cv, x0, y0, x1, y1, r, **kw):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


class RoundButton(tk.Canvas):
    """Rounded, coloured button with hover effect."""
    def __init__(self, parent, text, command=None, bg=None, hover=None, fg="white", w=140, h=40,
                 pbg=None, size=10):
        bg, hover, pbg = bg or GREEN, hover or GREEN2, pbg or CARD
        super().__init__(parent, width=w, height=h, bg=pbg, highlightthickness=0, cursor="hand2")
        self.command, self.bg, self.hover, self.fg, self.text, self.size = command, bg, hover, fg, text, size
        self.cur = bg
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self.paint(self.hover))
        self.bind("<Leave>", lambda e: self.paint(self.bg))
        self.bind("<Button-1>", lambda e: self.command and self.command())

    def draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("all")
        self.img = grad_pill(w, h, lighten(self.cur, 1.2), shade(self.cur, 0.84))
        self.create_image(0, 0, anchor="nw", image=self.img)
        self.create_text(w / 2, h / 2, text=self.text, fill=self.fg, font=(FONT, self.size, "bold"))

    def paint(self, color):
        self.cur = color
        self.draw()

    def set_text(self, text):
        self.text = text
        self.draw()


class Scrolled(tk.Frame):
    """Vertically scrolling area: put widgets in .inner"""
    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0)
        sb = tk.Scrollbar(self, command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.cv, bg=bg)
        win = self.cv.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(win, width=e.width))


class Dialog(tk.Toplevel):
    """Styled modal pop-up: title, text, optional fields, coloured buttons."""
    def __init__(self, app, title, subtitle="", width=440):
        super().__init__(app)
        self.app, self.result = app, None
        app.dialog = self
        self.withdraw()
        self.title(title)
        self.configure(bg=GREEN) 
        self.transient(app)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        AccentBar(self, 5, CARD).pack(fill="x", padx=2, pady=(2, 0))
        card = tk.Frame(self, bg=CARD, padx=26, pady=22)
        card.pack(padx=2, pady=(0, 2))
        head = tk.Frame(card, bg=CARD, width=width)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=CARD, fg=FG, font=(FONT, 16, "bold")).pack(side="left")
        x = tk.Label(head, text="\u2715", bg=GREY, fg=FG, font=(FONT, 10, "bold"), width=3, pady=3, cursor="hand2")
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: self.close())
        if subtitle:
            tk.Label(card, text=subtitle, bg=CARD, fg=MUTED, font=(FONT, 9), wraplength=width,
                     justify="left").pack(anchor="w", pady=(4, 0))
        self.body = tk.Frame(card, bg=CARD)
        self.body.pack(fill="x", pady=14)
        self.btns = tk.Frame(card, bg=CARD)
        self.btns.pack(fill="x")
        self.primary = None

    def add_buttons(self, primary, kind="green", cancel="Cancel", extra=None):
        colors = {"green": (GREEN, GREEN2), "red": (RED, RED2), "indigo": (INDIGO, INDIGO2)}[kind]
        if cancel:
            RoundButton(self.btns, cancel, self.close, GREY, GREY2, w=170, h=46, size=11).pack(side="left", expand=True, fill="x", padx=(0, 8))
        self.primary = RoundButton(self.btns, primary, self.fire, colors[0], colors[1], w=170, h=46, size=11)
        self.primary.pack(side="left", expand=True, fill="x", padx=(8 if cancel else 0, 0))
        self.bind("<Return>", lambda e: self.fire())

    def fire(self):  # primary button pressed
        self.close(self.on_ok() if hasattr(self, "on_ok") else True)

    def run(self):
        self.update_idletasks()
        a = self.app
        self.geometry(f"+{a.winfo_rootx() + (a.winfo_width() - self.winfo_reqwidth()) // 2}"
                      f"+{a.winfo_rooty() + max(40, (a.winfo_height() - self.winfo_reqheight()) // 3)}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.wait_window()
        self.app.dialog = None
        return self.result

    def close(self, result=None):
        self.result = result
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class Net:
    def __init__(self, q):
        self.q, self.sock, self.running = q, None, False

    def connect(self, host, port, nick, password, mode="LOGIN"):
        self.nick, self.host, self.port = nick, host, port
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.settimeout(None)
        self.sock.sendall(f"{mode} {nick} {password}\n".encode())
        self.f = self.sock.makefile("r", encoding="utf-8")
        reply = self.f.readline().strip()
        if reply != "OK":
            self.sock.close()
            raise ConnectionError(reply[4:] if reply.startswith("ERR ") else "Connection refused")
        self.running = True
        threading.Thread(target=self._recv, daemon=True).start()
        threading.Thread(target=self._heartbeat, daemon=True).start()

    def _recv(self):
        try:
            for line in self.f:
                self.q.put(line.rstrip("\n"))
        except (OSError, ValueError):
            pass
        self.running = False
        self.q.put("DISCONNECTED")

    def _heartbeat(self):
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        while self.running:
            u.sendto(f"HB {self.nick}".encode(), (self.host, self.port + 1))
            time.sleep(2)

    def send(self, text):
        if self.running:
            self.sock.sendall((text + "\n").encode())

    def close(self):
        self.running = False
        try:
            self.sock.close()
        except OSError:
            pass


# ------------------------------------------------------------------ application
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.option_add("*highlightThickness", 0)
        self.option_add("*Button.borderWidth", 0)
        self.title("NetTalk")
        self.configure(bg=BG)
        self.q = queue.Queue()
        self.net = Net(self.q)
        self.users, self.groups, self.convs, self.cur = {}, {}, {}, "g:General"
        self.psrc, self.pimg, self.pwant = {}, {}, {}     
        self.is_admin, self.dialog, self.windows, self.y = False, None, {}, 0
        self.f_body = tkfont.Font(family=FONT, size=11)
        self.f_small = tkfont.Font(family=FONT, size=9)
        self.reply, self.menu, self.menu_t, self.anim, self.bn, self.keep = None, None, 0, [], 0, []
        self.bios, self.pending_profile, self.media = {}, None, {}
        self.bind("<Button-1>", lambda e: self.menu is not None and time.time() - self.menu_t > 0.3 and self.close_menu(), add="+")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<MouseWheel>", lambda e: self.wheel(-int(e.delta / 120)))
        self.bind_all("<Button-4>", lambda e: self.wheel(-1))
        self.bind_all("<Button-5>", lambda e: self.wheel(1))
        self.login_frame()
        miss = missing_emoji()
        self.emoji_loading = bool(miss)
        if miss:   # colour emoji are downloaded once, in the background
            download_emoji(miss, lambda: self.q.put("EMOJI_READY"))

    def theme_dots(self, parent, bg):
        fr = tk.Frame(parent, bg=bg)
        for name, t in THEMES.items():
            c = tk.Canvas(fr, width=24, height=24, bg=bg, highlightthickness=0, cursor="hand2")
            c.create_oval(2, 2, 22, 22, fill=t["CARD"], outline=t["GREEN"], width=3 if name == THEME else 1)
            c.create_oval(8, 8, 16, 16, fill=t["GREEN"], outline="")
            c.bind("<Button-1>", lambda e, n=name: self.set_theme(n))
            c.pack(side="left", padx=2)
        return fr

    def set_theme(self, name):
        apply_theme(name)
        self.configure(bg=BG)
        self.rebuild()

    def rebuild(self):
        """Re-create the current screen (new colours, or colour emoji that finished downloading)."""
        for key in list(self.windows):
            try:
                self.windows.pop(key).destroy()
            except tk.TclError:
                pass
        self.close_menu()
        if hasattr(self, "bar"):
            self.f.destroy()
            self.chat_frame()
            self.render_side()
            self.redraw()
        else:
            saved, mode = {k: e.get() for k, e in self.entries.items()}, self.mode
            self.f.destroy()
            self.login_frame()
            for k, v in saved.items():
                self.entries[k].delete(0, "end")
                self.entries[k].insert(0, v)
            self.set_mode(mode)
            self.draw_av(saved["Username"])

    def room_key(self, room):
        if room.startswith("@"):
            others = [n for n in room[1:].split("|") if n != self.net.nick]
            return "d:" + (others[0] if others else self.net.nick)
        return "g:" + room

    def wheel(self, units):
        try:
            w = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except (KeyError, tk.TclError):
            return
        while w is not None:
            if isinstance(w, Scrolled):
                w.cv.yview_scroll(units, "units")
                return
            if w is getattr(self, "cv", None):
                w.yview_scroll(units, "units")
                return
            w = w.master

    def notice(self, title, message, kind="red"):
        d = Dialog(self, title, message)
        d.add_buttons("OK", kind, cancel=None)
        return d.run()

    def confirm(self, title, message, primary="Delete", kind="red"):
        d = Dialog(self, title, message)
        d.add_buttons(primary, kind)
        return bool(d.run())

    def ask_text(self, title, subtitle, initial="", primary="Save", multiline=True, password=False, kind="green"):
        d = Dialog(self, title, subtitle)
        if multiline:
            box = tk.Text(d.body, height=4, width=44, bg=FIELD, fg=FG, insertbackground=FG, relief="flat",
                          font=(FONT, 11), padx=12, pady=10, wrap="word")
            box.insert("1.0", initial)
            box.pack(fill="x")
            d.get = lambda: box.get("1.0", "end").strip()
        else:
            box = tk.Entry(d.body, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 12),
                           show="\u2022" if password else "", width=34)
            box.insert(0, initial)
            box.pack(fill="x", ipady=9)
            d.get = lambda: box.get().strip()
        d.on_ok = d.get
        d.text = box
        d.add_buttons(primary, kind)
        box.focus_set()
        if multiline:
            d.unbind("<Return>")
        return d.run()

    def photo_image(self, key, size):
        if (key, size) not in self.pimg:
            src = self.psrc.get(key)
            if src is None:
                return None
            self.pimg[(key, size)] = ImageTk.PhotoImage(circle(src, size))
        return self.pimg[(key, size)]

    def disc(self, color, size):
        key = ("disc", color, size)
        if key not in self.pimg:
            big = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
            ImageDraw.Draw(big).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=color)
            self.pimg[key] = ImageTk.PhotoImage(big.resize((size, size), Image.LANCZOS))
        return self.pimg[key]

    def draw_avatar(self, cv, cx, cy, size, kind, name):
        img = self.photo_image(f"{kind}:{name}", size)
        if img:
            cv.create_image(cx, cy, image=img)
            return
        cv.create_image(cx, cy, image=self.disc(color_for(name), size))
        pic = self.users.get(name, {}).get("avatar", "") if kind == "u" else ""
        if pic and emoji_name(pic) in AVAILABLE:
            cv.create_image(cx, cy, image=emoji_img(pic, int(size * 0.58)))
        else:
            cv.create_text(cx, cy, text=(name or "?")[0].upper(), fill="white",
                           font=(FONT, max(8, int(size * 0.4)), "bold"))

    def avatar(self, parent, kind, name, size=40, bg=None):
        bg = bg or PANEL
        c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0)
        self.draw_avatar(c, size / 2, size / 2, size, kind, name)
        return c

    # ---------- login / register ----------
    def login_frame(self):
        self.geometry("1020x660")
        self.mode = "LOGIN"
        self.f = tk.Frame(self, bg=BG)
        self.f.pack(fill="both", expand=True)
        left = tk.Frame(self.f, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(54, 20), pady=40)
        tk.Label(left, text="NetTalk", bg=BG, fg=GREEN, font=(FONT, 22, "bold")).pack(anchor="w")
        AccentBar(left, 5, BG, 96).pack(anchor="w", pady=(4, 0))
        tk.Label(left, text="REAL-TIME COMMUNICATION", bg=BG, fg="#38bdf8", font=(FONT, 9, "bold")).pack(anchor="w", pady=(34, 6))
        tk.Label(left, text="Where messages\nmove in real-time.", bg=BG, fg=FG, justify="left",
                 font=(FONT, 30, "bold")).pack(anchor="w")
        tk.Label(left, text="Chat with your people in real time: groups, private messages, photos, GIFs "
                            "and colour emoji, all in one place.",
                 bg=BG, fg=MUTED, font=(FONT, 10), wraplength=430, justify="left").pack(anchor="w", pady=14)
        grid = tk.Frame(left, bg=BG)
        grid.pack(anchor="w", pady=8)
        feats = (("Group chats", "Create groups and add people", GREEN), ("Private messages", "Reply, edit, delete and react", INDIGO),
                 ("Photos and GIFs", "Share pictures instantly", "#f472b6"), ("Colour emoji", "Say it with emoji", AMBER))
        for i, (t, s, col) in enumerate(feats):
            card = tk.Frame(grid, bg=CARD, padx=16, pady=12)
            card.grid(row=i // 2, column=i % 2, padx=6, pady=6, sticky="nsew")
            tk.Frame(card, bg=col, height=3, width=34).pack(anchor="w", pady=(0, 8))
            tk.Label(card, text=t, bg=CARD, fg=FG, font=(FONT, 11, "bold")).pack(anchor="w")
            tk.Label(card, text=s, bg=CARD, fg=MUTED, font=(FONT, 9), wraplength=190, justify="left").pack(anchor="w")

        trow = tk.Frame(left, bg=BG)
        trow.pack(anchor="w", pady=(18, 0))
        tk.Label(trow, text="THEME", bg=BG, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left", padx=(6, 10))
        self.theme_dots(trow, BG).pack(side="left")

        outer = tk.Frame(self.f, bg=CARD)
        outer.pack(side="right", fill="y", padx=(0, 54), pady=40)
        AccentBar(outer, 6, CARD).pack(fill="x")
        right = tk.Frame(outer, bg=CARD, padx=34, pady=26)
        right.pack(fill="both", expand=True)
        tk.Label(right, text="Welcome back.", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
        self.head = tk.Label(right, text="Sign in to NetTalk", bg=CARD, fg=FG, font=(FONT, 20, "bold"))
        self.head.pack(anchor="w")
        tk.Label(right, text="Connect with your people in real-time.", bg=CARD, fg=MUTED,
                 font=(FONT, 9)).pack(anchor="w", pady=(2, 12))
        self.av = tk.Frame(right, bg=CARD)
        self.av.pack(pady=(0, 10))
        self.draw_av("")
        seg = tk.Frame(right, bg=FIELD)
        seg.pack(fill="x", pady=(0, 12))
        self.tabs = {}
        for mode, text in (("LOGIN", "Login"), ("REGISTER", "Register")):
            t = tk.Label(seg, text=text, cursor="hand2", font=(FONT, 10, "bold"), pady=8, width=16)
            t.pack(side="left", expand=True, fill="x", padx=3, pady=3)
            t.bind("<Button-1>", lambda e, m=mode: self.set_mode(m))
            self.tabs[mode] = t
        self.entries = {}
        for label, default, hide in (("Username", "", ""), ("Password", "", "\u2022")):
            tk.Label(right, text=label, bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(6, 2))
            e = tk.Entry(right, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 11), show=hide)
            e.insert(0, default)
            e.pack(fill="x", ipady=8)
            self.entries[label] = e
        saved = load_server()
        row = tk.Frame(right, bg=CARD)
        row.pack(fill="x", pady=(6, 0))
        for label, default, wide in (("Server IP", saved[0], 3), ("Port", saved[1], 1)):
            col = tk.Frame(row, bg=CARD)
            col.pack(side="left", fill="x", expand=True, padx=(0, 8) if label == "Server IP" else 0)
            tk.Label(col, text=label, bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, 2))
            e = tk.Entry(col, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 11), width=8 * wide)
            e.insert(0, default)
            e.pack(fill="x", ipady=6)
            self.entries[label] = e
        self.entries["Username"].bind("<KeyRelease>", lambda e: self.draw_av(self.entries["Username"].get()))
        self.entries["Username"].focus()
        self.btn = RoundButton(right, "Log in", self.connect, GREEN, GREEN2, w=300, h=48, size=11)
        self.btn.pack(fill="x", pady=(20, 4))
        row.pack_forget()       # server details stay hidden unless asked for
        link = tk.Label(right, text="Connection settings", bg=CARD, fg=MUTED, font=(FONT, 9, "underline"), cursor="hand2")
        link.pack(pady=(8, 0))

        def toggle(e=None):
            if row.winfo_ismapped():
                row.pack_forget()
            else:
                row.pack(fill="x", pady=(6, 0), before=self.btn)
        link.bind("<Button-1>", toggle)
        self.set_mode("LOGIN")
        self.bind("<Return>", lambda e: self.connect())

    def set_mode(self, mode):
        self.mode = mode
        for m, t in self.tabs.items():
            t.config(bg=TAB if m == mode else FIELD, fg=FG if m == mode else MUTED)
        self.btn.set_text("Log in" if mode == "LOGIN" else "Create account")
        self.head.config(text="Sign in to NetTalk" if mode == "LOGIN" else "Create your account")

    def draw_av(self, name):
        for w in self.av.winfo_children():
            w.destroy()
        self.avatar(self.av, "u", name.strip() or "?", 64, CARD).pack()

    def connect(self):
        try:
            self.net.connect(self.entries["Server IP"].get().strip(), int(self.entries["Port"].get()),
                             self.entries["Username"].get().strip(), self.entries["Password"].get(), self.mode)
        except (OSError, ValueError, ConnectionError) as e:
            self.notice("Login failed" if self.mode == "LOGIN" else "Registration failed", str(e))
            return
        save_server(self.entries["Server IP"].get().strip(), self.entries["Port"].get().strip())
        self.f.destroy()
        self.unbind("<Return>")
        self.chat_frame()

    # ---------- chat window ----------
    def chat_frame(self):
        first = not hasattr(self, "bar")
        if first:
            self.geometry("1180x740")
        self.title(f"NetTalk - {self.net.nick}")
        self.ensure("g:General")
        self.f = tk.Frame(self, bg=BG)
        self.f.pack(fill="both", expand=True)
        side = tk.Frame(self.f, bg=PANEL, width=350)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        AccentBar(side, 4, PANEL).pack(fill="x")
        me = tk.Frame(side, bg=PANEL)
        me.pack(fill="x", padx=16, pady=(16, 10))
        self.me_av = tk.Frame(me, bg=PANEL, cursor="hand2")
        self.me_av.pack(side="left")
        box = tk.Frame(me, bg=PANEL)
        box.pack(side="left", padx=12)
        tk.Label(box, text=self.net.nick, bg=PANEL, fg=FG, font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(box, text="Click picture to edit", bg=PANEL, fg=MUTED, font=(FONT, 8)).pack(anchor="w")
        self.theme_dots(me, PANEL).pack(side="right")
        self.search = tk.Entry(side, bg=FIELD, fg=MUTED, insertbackground=FG, relief="flat", font=(FONT, 10))
        self.search.insert(0, "Search people and groups...")
        self.search.pack(fill="x", padx=16, ipady=8)
        self.search.bind("<FocusIn>", lambda e: self.ph(False))
        self.search.bind("<FocusOut>", lambda e: self.ph(True))
        self.search.bind("<KeyRelease>", lambda e: self.render_side())
        RoundButton(side, "+ New group", self.new_group, INDIGO, INDIGO2, w=300, h=44, pbg=PANEL, size=10).pack(fill="x", padx=16, pady=(12, 6))
        self.admin_btn = RoundButton(side, "Admin Login", self.admin_login, GREY, GREY2, w=300, h=44, pbg=PANEL, size=10)
        self.admin_btn.pack(fill="x", padx=16, pady=(0, 8))
        self.side = Scrolled(side, PANEL)
        self.side.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))

        main = tk.Frame(self.f, bg=BG)
        main.pack(side="right", fill="both", expand=True)
        AccentBar(main, 4, PANEL).pack(fill="x")
        self.head = tk.Frame(main, bg=PANEL)
        self.head.pack(fill="x")
        self.bar = bar = tk.Frame(main, bg=PANEL)
        bar.pack(side="bottom", fill="x")
        self.reply_bar = tk.Frame(main, bg=FIELD)
        RoundButton(bar, "Attach", self.attach, INDIGO, INDIGO2, w=96, h=44, pbg=PANEL, size=10).pack(side="left", padx=(14, 0), pady=12)
        emoji_btn(bar, "😊", 26, lambda: self.emoji_picker(self.add_emoji), FIELD, 48, 44, "\u263a").pack(side="left", padx=(8, 8), pady=12)
        self.entry = tk.Entry(bar, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 11))
        self.entry.pack(side="left", fill="x", expand=True, pady=12, ipady=11)
        self.entry.bind("<Return>", lambda e: self.send())
        self.entry.focus()
        RoundButton(bar, "Send", self.send, GREEN, GREEN2, w=120, h=44, pbg=PANEL, size=11).pack(side="right", padx=14)

        self.cv = tk.Canvas(main, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(main, command=self.cv.yview)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.redraw())
        self.render_header()
        if first:
            if not AVAILABLE and self.emoji_loading:
                self.ensure("g:General")["history"].append(dict(kind="sys", text="Downloading colour emoji..."))
            self.net.send(f"/profile {self.net.nick}")
            self.after(100, self.poll)
            self.after(100, self.animate)

    def ph(self, leave):
        t = "Search people and groups..."
        if leave and not self.search.get().strip():
            self.search.delete(0, "end")
            self.search.insert(0, t)
            self.search.config(fg=MUTED)
        elif not leave and self.search.get() == t:
            self.search.delete(0, "end")
            self.search.config(fg=FG)

    def search_text(self):
        t = self.search.get().strip()
        return "" if t == "Search people and groups..." else t.lower()

    # ---------- conversations ----------
    def ensure(self, key):
        if key not in self.convs:
            self.convs[key] = {"history": [], "unread": 0}
        return self.convs[key]

    def select(self, key):
        kind, name = key.split(":", 1)
        if kind == "g" and not self.groups.get(name, {}).get("joined", True):
            self.net.send(f"/join {name}")
        self.cur = key
        self.ensure(key)["unread"] = 0
        self.render_header()
        self.render_side()
        self.redraw()
        self.entry.focus()

    def render_header(self):
        for w in self.head.winfo_children():
            w.destroy()
        kind, name = self.cur.split(":", 1)
        hav = self.avatar(self.head, "u" if kind == "d" else "g", name, 44, PANEL)
        hav.pack(side="left", padx=14, pady=10)
        if kind == "d":
            hav.bind("<Button-1>", lambda e: self.view_profile(name))
        hb = tk.Frame(self.head, bg=PANEL)
        hb.pack(side="left")
        tk.Label(hb, text=name, bg=PANEL, fg=FG, font=(FONT, 13, "bold")).pack(anchor="w")
        if kind == "g":
            n = self.groups.get(name, {}).get("count", 0)
            sub = f"Group \u00b7 {n} member{'s' if n != 1 else ''}"
        else:
            sub = "online" if name in self.users else "offline"
        tk.Label(hb, text=sub, bg=PANEL, fg=GREEN if sub == "online" else MUTED, font=(FONT, 9)).pack(anchor="w")
        if kind == "g" and name != "General":
            RoundButton(self.head, "Leave group", lambda: self.leave_group(name), RED, RED2, w=120, h=36,
                        pbg=PANEL, size=9).pack(side="right", padx=16)
            RoundButton(self.head, "Add people", lambda: self.add_people(name), INDIGO, INDIGO2, w=120, h=36,
                        pbg=PANEL, size=9).pack(side="right")
        else:
            tk.Label(self.head, text="Right-click your message to edit or delete", bg=PANEL, fg=MUTED,
                     font=(FONT, 8)).pack(side="right", padx=16)

    def row(self, kind, name, title, subtitle, sub_color, badge, key):
        active = key == self.cur
        bg = CARD if active else PANEL
        row = tk.Frame(self.side.inner, bg=bg, cursor="hand2")
        row.pack(fill="x", padx=(0, 6), pady=1)
        av = self.avatar(row, kind, name, 44, bg)
        av.pack(side="left", padx=12, pady=7)
        txt = tk.Frame(row, bg=bg)
        txt.pack(side="left")
        tk.Label(txt, text=title, bg=bg, fg=FG, font=(FONT, 11, "bold")).pack(anchor="w")
        tk.Label(txt, text=subtitle, bg=bg, fg=sub_color, font=(FONT, 8)).pack(anchor="w")
        widgets = [row, av, txt] + txt.winfo_children()
        if badge:
            b = tk.Label(row, text=str(badge), bg=GREEN, fg="white", font=(FONT, 8, "bold"), padx=7, pady=1)
            b.pack(side="right", padx=14)
            widgets.append(b)
        for w in widgets:
            w.bind("<Button-1>", lambda e, k=key: self.select(k))

    def render_side(self):
        for w in self.side.inner.winfo_children():
            w.destroy()
        q = self.search_text()
        tk.Label(self.side.inner, text="GROUPS", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", padx=16, pady=(6, 2))
        for name in sorted(self.groups, key=lambda n: (n != "General", n.lower())):
            if q in name.lower():
                g = self.groups[name]
                sub = f"{g['count']} member{'s' if g['count'] != 1 else ''}" + ("" if g["joined"] else " \u00b7 click to join")
                self.row("g", name, name, sub, MUTED if g["joined"] else AMBER,
                         self.convs.get(f"g:{name}", {}).get("unread", 0), f"g:{name}")
        tk.Label(self.side.inner, text="PEOPLE", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", padx=16, pady=(10, 2))
        for n, info in self.users.items():
            if q in n.lower():
                muted = "m" in info["flags"]
                status = ("muted" if muted else "online") + (" \u00b7 admin" if "a" in info["flags"] else "")
                self.row("u", n, n + (" (You)" if n == self.net.nick else ""), status, AMBER if muted else GREEN,
                         self.convs.get(f"d:{n}", {}).get("unread", 0), f"d:{n}" if n != self.net.nick else self.cur)
        self.draw_me()
        self.refresh_panel()

    def draw_me(self):
        for w in self.me_av.winfo_children():
            w.destroy()
        a = self.avatar(self.me_av, "u", self.net.nick, 48, PANEL)
        a.pack()
        a.bind("<Button-1>", lambda e: self.profile())

    def open_window(self, key, title, size, build):
        w = self.windows.get(key)
        if w is not None:
            try:
                if w.winfo_exists():
                    w.deiconify()
                    w.lift()
                    w.focus_force()
                    return w
            except tk.TclError:
                pass
        w = tk.Toplevel(self)
        self.windows[key] = w
        w.title(title)
        w.configure(bg=PANEL)
        w.geometry(f"{size}+{self.winfo_rootx() + 520}+{self.winfo_rooty() + 120}")

        def closed():
            self.windows.pop(key, None)
            w.destroy()
        w.protocol("WM_DELETE_WINDOW", closed)
        build(w)
        return w

    # ---------- emoji picker ----------
    def emoji_picker(self, on_pick, close_after=False):
        old = self.windows.pop("emoji", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass

        def build(top):
            tabs = tk.Frame(top, bg=PANEL)
            tabs.pack(fill="x", padx=10, pady=(12, 4))
            title = tk.Label(top, bg=PANEL, fg=MUTED, font=(FONT, 9, "bold"))
            title.pack(anchor="w", padx=14)
            grid = tk.Frame(top, bg=PANEL)
            grid.pack(padx=10, pady=(4, 12))

            def pick(e):
                on_pick(e)
                if close_after:
                    top.destroy()
                    self.windows.pop("emoji", None)

            def show(i):
                for w in grid.winfo_children():
                    w.destroy()
                title.config(text=EMOJI_CATS[i][1].upper())
                items = [e for e in EMOJI_CATS[i][2].split() if emoji_name(e) in AVAILABLE or not AVAILABLE]
                for k, e in enumerate(items):
                    emoji_btn(grid, e, 30, lambda e=e: pick(e), PANEL, 40, 40).grid(row=k // 8, column=k % 8, padx=2, pady=2)
                for j, b in enumerate(tabs.winfo_children()):
                    b.config(bg=TAB if j == i else PANEL)
            for i, cat in enumerate(EMOJI_CATS):
                emoji_btn(tabs, cat[0], 26, lambda i=i: show(i), PANEL, 44, 38).pack(side="left", padx=2)
            show(0)
        self.open_window("emoji", "Choose your profile emoji" if close_after else "Emoji", "430x420", build)

    def add_emoji(self, e):
        self.entry.insert("insert", e)
        self.entry.focus()

    # ---------- profile / groups ----------
    def pick_photo(self):
        path = filedialog.askopenfilename(parent=self, title="Choose a picture",
                                          filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp")])
        if not path:
            return None
        try:
            return make_photo_b64(path)
        except Exception as e:
            self.notice("Could not open picture", str(e))
            return None

    def profile(self):
        d = Dialog(self, "Edit profile", "Change your picture and tell people about you.")
        self.avatar(d.body, "u", self.net.nick, 100, CARD).pack(pady=(0, 10))

        def upload():
            b64 = self.pick_photo()
            if b64:
                self.net.send(f"/setphoto {b64}")
                d.close()

        def emoji():
            d.close()
            self.emoji_picker(lambda e: self.net.send(f"/avatar {e}"), True)

        def remove():
            self.net.send("/setphoto")
            d.close()
        RoundButton(d.body, "Upload photo or GIF", upload, GREEN, GREEN2, w=360, h=44, size=10).pack(fill="x", pady=3)
        RoundButton(d.body, "Choose emoji picture", emoji, INDIGO, INDIGO2, w=360, h=44, size=10).pack(fill="x", pady=3)
        RoundButton(d.body, "Remove photo", remove, GREY, GREY2, w=360, h=44, size=10).pack(fill="x", pady=3)
        tk.Label(d.body, text="About", bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(10, 2))
        about = tk.Entry(d.body, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 11), width=38)
        about.insert(0, self.bios.get(self.net.nick, ""))
        about.pack(fill="x", ipady=8)
        d.on_ok = lambda: about.get().strip()[:120]
        d.add_buttons("Save", "green")
        res = d.run()
        if res is not None:
            self.bios[self.net.nick] = res
            self.net.send(f"/setbio {res}")

    def view_profile(self, nick):
        if nick == self.net.nick:
            self.profile()
        else:
            self.pending_profile = nick
            self.net.send(f"/profile {nick}")

    def show_profile(self, nick):
        d = Dialog(self, nick, "Profile")
        self.avatar(d.body, "u", nick, 110, CARD).pack(pady=(0, 8))
        online = nick in self.users
        tk.Label(d.body, text="online" if online else "offline", bg=CARD, fg=GREEN if online else MUTED,
                 font=(FONT, 10, "bold")).pack()
        tk.Label(d.body, text="About", bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(12, 2))
        tk.Label(d.body, text=self.bios.get(nick) or "No about text yet.", bg=CARD, fg=FG, font=(FONT, 11),
                 wraplength=360, justify="left").pack(anchor="w")
        d.add_buttons("Message", "green", cancel="Close")
        if d.run():
            self.select(f"d:{nick}")

    def new_group(self):
        d = Dialog(self, "Create group", "Name your group and add a picture. Anyone can join it.")
        photo = {"b64": None}
        tk.Label(d.body, text="Group name", bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w")
        name = tk.Entry(d.body, bg=FIELD, fg=FG, insertbackground=FG, relief="flat", font=(FONT, 12), width=34)
        name.pack(fill="x", ipady=9, pady=(2, 10))
        status = tk.Label(d.body, text="No picture chosen", bg=CARD, fg=MUTED, font=(FONT, 9))

        def choose():
            b64 = self.pick_photo()
            if b64:
                photo["b64"] = b64
                status.config(text="Picture ready", fg=GREEN)
        RoundButton(d.body, "Choose group picture", choose, INDIGO, INDIGO2, w=360, h=44, size=10).pack(fill="x")
        status.pack(anchor="w", pady=(6, 0))
        tk.Label(d.body, text="Add people", bg=CARD, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w", pady=(10, 2))
        chosen = self.people_picker(d.body)

        def ok():
            n = name.get().strip()
            if not re.fullmatch(r"\w{1,20}", n):
                status.config(text="Name: 1-20 letters, digits or _", fg=RED)
                return None
            return n
        d.on_ok = ok
        d.add_buttons("Create group")
        name.focus_set()
        n = d.run()
        if n:
            self.net.send(f"/creategroup {n}")
            if photo["b64"]:
                self.net.send(f"/setgroupphoto {n} {photo['b64']}")
            for p in chosen:
                self.net.send(f"/invite {n} {p}")
            self.pending_open = f"g:{n}"

    def people_picker(self, parent):
        chosen = set()
        sc = Scrolled(parent, CARD)
        sc.pack(fill="x")
        sc.cv.configure(height=150, width=380)
        names = [n for n in self.users if n != self.net.nick]
        if not names:
            tk.Label(sc.inner, text="No one else is online yet", bg=CARD, fg=MUTED, font=(FONT, 10)).pack(pady=14)
        for n in names:
            row = tk.Frame(sc.inner, bg=CARD, cursor="hand2")
            row.pack(fill="x", pady=2)
            av = self.avatar(row, "u", n, 32, CARD)
            av.pack(side="left", padx=8, pady=3)
            lb = tk.Label(row, text=n, bg=CARD, fg=FG, font=(FONT, 11, "bold"))
            lb.pack(side="left")
            mark = tk.Label(row, text="\u25cb", bg=CARD, fg=MUTED, font=(FONT, 14))
            mark.pack(side="right", padx=12)

            def toggle(e, n=n, mark=mark):
                if n in chosen:
                    chosen.discard(n)
                    mark.config(text="\u25cb", fg=MUTED)
                else:
                    chosen.add(n)
                    mark.config(text="\u25cf", fg=GREEN)
            for w in (row, av, lb, mark):
                w.bind("<Button-1>", toggle)
        return chosen

    def add_people(self, group):
        d = Dialog(self, "Add people", f"Choose who to add to {group}.")
        chosen = self.people_picker(d.body)
        d.add_buttons("Add")
        if d.run():
            for p in chosen:
                self.net.send(f"/invite {group} {p}")

    def leave_group(self, name):
        if self.confirm("Leave group?", f"You will stop receiving messages from {name}.", "Leave group"):
            self.net.send(f"/leave {name}")
            self.select("g:General")

    # ---------- admin ----------
    def admin_login(self):
        pw = self.ask_text("Admin login", "Enter the admin password to manage users.", "",
                           "Log in", multiline=False, password=True)
        if pw:
            self.net.send(f"/admin {pw}")

    def open_panel(self):
        def build(top):
            tk.Label(top, text="Admin Panel", bg=PANEL, fg=FG, font=(FONT, 17, "bold")).pack(anchor="w", padx=22, pady=(18, 0))
            tk.Label(top, text="Manage the people who are online", bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=22)
            self.panel_list = Scrolled(top, PANEL)
            self.panel_list.pack(fill="both", expand=True, padx=14, pady=14)
            self.refresh_panel()
        self.open_window("admin", "Admin Panel", "600x500", build)

    def refresh_panel(self):
        w = self.windows.get("admin")
        try:
            if w is None or not w.winfo_exists():
                return
        except tk.TclError:
            return
        inner = self.panel_list.inner
        for c in inner.winfo_children():
            c.destroy()
        others = [n for n in self.users if n != self.net.nick]
        if not others:
            tk.Label(inner, text="No other users online", bg=PANEL, fg=MUTED, font=(FONT, 10)).pack(pady=24)
        for n in others:
            info = self.users[n]
            muted = "m" in info["flags"]
            row = tk.Frame(inner, bg=CARD, padx=12, pady=10)
            row.pack(fill="x", pady=4, padx=4)
            self.avatar(row, "u", n, 40, CARD).pack(side="left")
            tk.Label(row, text=n + ("  (muted)" if muted else ""), bg=CARD, fg=FG, font=(FONT, 11, "bold")).pack(side="left", padx=10)
            RoundButton(row, "Ban IP", lambda n=n: self.admin_action("ban", n), RED, RED2, w=88, h=34, size=9).pack(side="right", padx=3)
            RoundButton(row, "Kick", lambda n=n: self.admin_action("kick", n), INDIGO, INDIGO2, w=88, h=34, size=9).pack(side="right", padx=3)
            RoundButton(row, "Unmute" if muted else "Mute", lambda n=n, m=muted: self.admin_action("unmute" if m else "mute", n),
                        GREEN if muted else AMBER, GREEN2 if muted else AMBER2, w=88, h=34, size=9).pack(side="right", padx=3)

    def admin_action(self, cmd, name):
        if cmd in ("kick", "ban"):
            what = "remove them from the chat" if cmd == "kick" else "block their IP address"
            if not self.confirm(f"{cmd.title()} {name}?", f"This will {what}.", cmd.title()):
                return
        self.net.send(f"/{cmd} {name}")

    def find(self, key, mid):
        for m in self.ensure(key)["history"]:
            if m.get("id") == mid:
                return m
        return None

    def close_menu(self):
        if self.menu is not None:
            try:
                self.menu.destroy()
            except tk.TclError:
                pass
            self.menu = None

    def msg_menu(self, event, m):
        if m.get("deleted"):
            return
        self.close_menu()
        group = self.cur.startswith("g:")
        mine = m["sender"] == self.net.nick
        meta, body = unpack(m["text"])
        top = self.menu = tk.Toplevel(self)
        top.overrideredirect(True)
        top.configure(bg=TAB)
        card = tk.Frame(top, bg=CARD, padx=8, pady=8)
        card.pack(padx=1, pady=1)
        self.menu_t = time.time()

        def run(fn):
            self.close_menu()
            fn()
        if m.get("id") is not None:  
            bar = tk.Frame(card, bg=CARD)
            bar.pack(fill="x", pady=(0, 6))
            for e in REACTS:
                emoji_btn(bar, e, 26, lambda e=e: run(lambda: self.net.send(f"/react {m['id']} {e}")),
                          CARD, 38, 36).pack(side="left", padx=1)
        items = [("Reply", lambda: self.start_reply(m), FG)]
        if group and not mine:
            items.append(("Reply privately", lambda: self.reply_private(m), FG))
            items.append((f"Message {m['sender']}", lambda: self.select(f"d:{m['sender']}"), FG))
        items.append(("Copy", lambda: self.copy_msg(m), FG))
        items.append(("Forward", lambda: self.forward(m), FG))
        if mine and m.get("id") is not None and not meta.get("img"):
            items.append(("Edit", lambda: self.edit_msg(m), FG))
        if m.get("id") is not None and (mine or self.is_admin):
            items.append(("Delete", lambda: self.delete_msg(m), RED))
        for label, fn, col in items:
            row = tk.Label(card, text=label, bg=CARD, fg=col, anchor="w", font=(FONT, 11), padx=14, pady=7,
                           width=22, cursor="hand2")
            row.pack(fill="x")
            row.bind("<Enter>", lambda e, r=row: r.config(bg=FIELD))
            row.bind("<Leave>", lambda e, r=row: r.config(bg=CARD))
            row.bind("<Button-1>", lambda e, fn=fn: run(fn))
        top.update_idletasks()
        x = max(0, min(event.x_root, self.winfo_screenwidth() - top.winfo_reqwidth() - 10))
        y = max(0, min(event.y_root, self.winfo_screenheight() - top.winfo_reqheight() - 10))
        top.geometry(f"+{x}+{y}")
        top.bind("<Escape>", lambda e: self.close_menu())

    def toast(self, text):
        t = tk.Label(self.f, text=text, bg=GREEN, fg="white", font=(FONT, 10, "bold"), padx=18, pady=8)
        t.place(relx=0.62, rely=0.86, anchor="center")
        self.after(1500, t.destroy)

    def start_reply(self, m):
        meta, body = unpack(m["text"])
        self.reply = {"i": m.get("id"), "n": m["sender"], "t": "Photo" if meta.get("img") else snippet(body)}
        self.show_reply()
        self.entry.focus()

    def reply_private(self, m):
        self.select(f"d:{m['sender']}")
        self.start_reply(m)

    def clear_reply(self):
        self.reply = None
        self.show_reply()

    def show_reply(self):
        for w in self.reply_bar.winfo_children():
            w.destroy()
        if not self.reply:
            self.reply_bar.pack_forget()
            return
        tk.Frame(self.reply_bar, bg=GREEN, width=4).pack(side="left", fill="y")
        box = tk.Frame(self.reply_bar, bg=FIELD)
        box.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        tk.Label(box, text=self.reply["n"], bg=FIELD, fg=GREEN, font=(FONT, 10, "bold")).pack(anchor="w")
        tk.Label(box, text=self.reply["t"], bg=FIELD, fg=MUTED, font=(FONT, 10)).pack(anchor="w")
        x = tk.Label(self.reply_bar, text="\u2715", bg=FIELD, fg=FG, font=(FONT, 13, "bold"), cursor="hand2", padx=14)
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: self.clear_reply())
        self.reply_bar.pack(side="bottom", fill="x", after=self.bar)

    def copy_msg(self, m):
        meta, body = unpack(m["text"])
        self.clipboard_clear()
        self.clipboard_append(body if body else "[picture]")
        self.toast("Copied")

    def forward(self, m):
        meta, body = unpack(m["text"])
        d = Dialog(self, "Forward message", "Choose where to send it.")
        sc = Scrolled(d.body, CARD)
        sc.pack(fill="x")
        sc.cv.configure(height=260, width=380)

        def go(key):
            fm = {"f": 1}
            if meta.get("img"):
                fm["img"] = meta["img"]
            self.send_to(key, pack(fm, body))
            d.close()
            self.toast("Forwarded")
        targets = [(f"g:{n}", n, "g") for n, g in self.groups.items() if g["joined"]]
        targets += [(f"d:{n}", n, "u") for n in self.users if n != self.net.nick]
        for key, name, kind in targets:
            row = tk.Frame(sc.inner, bg=CARD, cursor="hand2")
            row.pack(fill="x", pady=2)
            av = self.avatar(row, kind, name, 36, CARD)
            av.pack(side="left", padx=8, pady=4)
            lb = tk.Label(row, text=name, bg=CARD, fg=FG, font=(FONT, 11, "bold"))
            lb.pack(side="left")
            for w in (row, av, lb):
                w.bind("<Button-1>", lambda e, k=key: go(k))
        d.add_buttons("Close", "indigo", cancel=None)
        d.run()

    def edit_msg(self, m):
        meta, body = unpack(m["text"])
        new = self.ask_text("Edit message", "Your edited message will be updated for everyone.", body, "Save edit")
        if new and new != body:
            self.net.send(f"/edit {m['id']} {pack(meta, new)}")

    def delete_msg(self, m):
        if self.confirm("Delete message?", "This message will be removed for everyone in this conversation.", "Delete"):
            self.net.send(f"/delete {m['id']}")

    def attach(self):
        path = filedialog.askopenfilename(parent=self, title="Send a picture or GIF",
                                          filetypes=[("Pictures and GIFs", "*.png *.jpg *.jpeg *.gif *.bmp *.webp")])
        if not path:
            return
        try:
            b64 = make_media(path)
        except Exception as e:
            self.notice("Could not open the file", str(e))
            return
        if not b64:
            self.notice("File too large", "Please choose a smaller picture.")
            return
        meta = {"img": b64}
        if self.reply:
            meta["r"] = self.reply
        self.send_to(self.cur, pack(meta, ""))
        self.clear_reply()

    # ---------- pictures and GIFs ----------
    def frames(self, b64):
        key = (len(b64), b64[:48], b64[-48:])
        if key not in self.media:
            im = Image.open(io.BytesIO(base64.b64decode(b64)))
            frames, durs = [], []
            for i, fr in enumerate(ImageSequence.Iterator(im)):
                if i >= 40:
                    break
                f = fr.convert("RGBA")
                f.thumbnail((260, 260))
                frames.append(ImageTk.PhotoImage(f))
                durs.append(max(40, fr.info.get("duration", 100)))
            self.media[key] = (frames, durs)
        return self.media[key]

    def animate(self):
        now = time.time()
        for a in self.anim:
            if now >= a[4]:
                a[3] = (a[3] + 1) % len(a[1])
                self.cv.itemconfigure(a[0], image=a[1][a[3]])
                a[4] = now + a[2][a[3]] / 1000
        self.after(40, self.animate)

    def redraw(self):
        cv = self.cv
        cv.delete("all")
        self.anim, self.keep = [], []
        W = max(cv.winfo_width(), 400)
        self.y = 16
        for m in self.ensure(self.cur)["history"]:
            self.draw(m, W)
        cv.configure(scrollregion=(0, 0, W, self.y + 8))
        cv.yview_moveto(1.0)

    def layout(self, text, maxw):
        """Wrap text and colour emoji into lines; returns ops, width, height."""
        sp, lh, es = self.f_body.measure(" "), 24, 22
        atoms = []
        for kind, val in tokenize(text):
            if kind == "e":
                atoms.append(("e", val, es + 3))
            else:
                for part in re.split(r"(\s+)", val):
                    if part:
                        atoms.append(("s" if part.isspace() else "w", part, self.f_body.measure(part)))
        ops, x, y, wmax = [], 0, 0, 0
        for kind, val, w in atoms:
            if kind == "s":
                if x:
                    x += sp
                continue
            if x and x + w > maxw:
                y, x = y + lh, 0
            if kind == "w" and w > maxw:
                for ch in val:
                    cw = self.f_body.measure(ch)
                    if x + cw > maxw:
                        y, x = y + lh, 0
                    ops.append(("t", x, y, ch))
                    x += cw
                wmax = max(wmax, x)
                continue
            ops.append((kind, x, y, val))
            x += w
            wmax = max(wmax, x)
        return ops, max(wmax, 10), y + lh

    def size(self, item):
        x0, y0, x1, y1 = self.cv.bbox(item)
        return x1 - x0, y1 - y0

    def draw(self, m, W):
        cv, y = self.cv, self.y
        if m["kind"] == "sys":
            t = cv.create_text(W / 2, y + 10, text=m["text"], fill=MUTED, font=(FONT, 8), width=W * 0.7)
            x0, y0, x1, y1 = cv.bbox(t)
            cv.tag_lower(rrect(cv, x0 - 12, y0 - 4, x1 + 12, y1 + 4, 10, fill=SYSBG, outline=""), t)
            self.y = y1 + 14
            return
        mine, pad, maxw = m["mine"], 12, int(W * 0.5)
        deleted = m.get("deleted")
        group = self.cur.startswith("g:")
        meta, body = ({}, "This message was deleted") if deleted else unpack(m["text"])
        self.bn += 1
        mtag, blocks = f"mm{self.bn}", []

        def block():
            self.bn += 1
            return f"blk{self.bn}"

        def textblock(txt, **kw):
            tag = block()
            i = cv.create_text(0, 0, text=txt, anchor="nw", tags=tag, **kw)
            w, h = self.size(i)
            blocks.append((tag, w, h))

        if not mine and group:
            textblock(m["sender"], fill=color_for(m["sender"]), font=(FONT, 10, "bold"))
        if meta.get("f") and not deleted:
            textblock("\u21aa Forwarded", fill=MUTED, font=(FONT, 9, "italic"))
        r = meta.get("r")
        if r and not deleted:
            tag = block()
            qn = cv.create_text(10, 4, text=r.get("n", ""), anchor="nw", fill=color_for(r.get("n", "")),
                                font=(FONT, 9, "bold"), tags=tag)
            cv.create_text(10, 22, text=r.get("t", ""), anchor="nw", fill="#c3cbe8", font=(FONT, 9),
                           tags=tag, width=int(maxw * 0.85))
            x0_, y0_, x1_, y1_ = cv.bbox(tag)
            qw, qh = x1_ + 10, y1_ + 5
            bg = rrect(cv, 0, 0, qw, qh, 6, fill=shade(OUT, 0.62) if mine else shade(IN, 0.72), outline="", tags=tag)
            cv.tag_lower(bg, qn)
            cv.create_rectangle(0, 0, 4, qh, fill=GREEN if mine else color_for(r.get("n", "")), outline="", tags=tag)
            blocks.append((tag, qw, qh))
        if meta.get("img") and not deleted:
            frames, durs = self.frames(meta["img"])
            tag = block()
            it = cv.create_image(0, 0, image=frames[0], anchor="nw", tags=tag)
            if len(frames) > 1:
                self.anim.append([it, frames, durs, 0, time.time() + durs[0] / 1000])
            blocks.append((tag, frames[0].width(), frames[0].height()))
        if deleted:
            textblock(body, fill=MUTED, font=(FONT, 11, "italic"))
        elif body:
            ops, tw, th = self.layout(body, maxw)
            tag = block()
            for kind, ox, oy, val in ops:
                if kind == "e":
                    cv.create_image(ox, oy + 1, image=emoji_img(val, 22), anchor="nw", tags=tag)
                else:
                    cv.create_text(ox, oy + 2, text=val, anchor="nw", fill=FG, font=(FONT, 11), tags=tag)
            blocks.append((tag, tw, th))
        chip_tag, chips_w = None, 0
        reacts = {} if deleted else (m.get("reacts") or {})
        if reacts:
            chip_tag, x = block(), 0
            for e, nicks in reacts.items():
                cw = 46 + self.f_small.measure(str(len(nicks))) - 10
                mine_r = self.net.nick in nicks
                rrect(cv, x, 0, x + cw, 26, 13, fill=OUT if mine_r else TAB, outline="", tags=chip_tag)
                im = emoji_img(e, 16)
                if im:
                    cv.create_image(x + 8, 5, image=im, anchor="nw", tags=chip_tag)
                else:
                    cv.create_text(x + 8, 3, text=e, anchor="nw", fill=FG, tags=chip_tag)
                cv.create_text(x + 29, 5, text=str(len(nicks)), anchor="nw", fill=FG, font=(FONT, 9, "bold"), tags=chip_tag)
                x += cw + 4
            chips_w = x
        stamp = m["stamp"] + (" \u00b7 edited" if m.get("edited") and not deleted else "")
        sid = cv.create_text(0, 0, text=stamp, anchor="ne", fill="#dfe7ef" if (mine and not deleted) else MUTED, font=(FONT, 8))
        sw, sh = self.size(sid)
        inner = max([w for _, w, _ in blocks] + [sw + chips_w + (10 if chips_w else 0), 40])
        bw = inner + 2 * pad + 12
        content = sum(h + 4 for _, _, h in blocks)
        row_h = max(sh, 26 if chips_w else 0)
        bh = pad + content + row_h + pad // 2
        x0 = W - bw - 24 if mine else 64
        yy = y + pad
        for tag, w, h in blocks:
            cv.move(tag, x0 + pad, yy)
            yy += h + 4
        if chip_tag:
            cv.move(chip_tag, x0 + pad, yy)
        cv.coords(sid, x0 + bw - pad, yy + (row_h - sh) / 2 + (2 if chips_w else 0))
        if mine and not deleted:
            rect = cv.create_image(x0, y, anchor="nw", image=grad_pill(bw, bh, lighten(OUT, 1.3), shade(OUT, 0.8), 14, True, self.keep))
        else:
            rect = rrect(cv, x0, y, x0 + bw, y + bh, 14, fill=IN, outline="")
        cv.tag_lower(rect)
        cid = None
        if not deleted:
            cid = cv.create_text(x0 + bw - pad + 2, y + pad - 2, text="\u25be", anchor="ne", fill=MUTED, font=(FONT, 11))
            for tag, _, _ in blocks:
                for it in cv.find_withtag(tag):
                    cv.addtag_withtag(mtag, it)
            if chip_tag:
                for it in cv.find_withtag(chip_tag):
                    cv.addtag_withtag(mtag, it)
            for it in (rect, sid, cid):
                cv.addtag_withtag(mtag, it)
            for seq in ("<Button-3>", "<Button-2>"):
                cv.tag_bind(mtag, seq, lambda e, mm=m: self.msg_menu(e, mm))
            cv.tag_bind(cid, "<Button-1>", lambda e, mm=m: self.msg_menu(e, mm))
        if not mine:
            before = set(cv.find_all())
            self.draw_avatar(cv, 34, y + 18, 36, "u", m["sender"])
            atag = f"av{self.bn}"
            for it in set(cv.find_all()) - before:
                cv.addtag_withtag(atag, it)
            cv.tag_bind(atag, "<Button-1>", lambda e, n=m["sender"]: self.view_profile(n))
        self.y = y + bh + 8

    # ---------- events ----------
    def send_to(self, key, text):
        kind, name = key.split(":", 1)
        self.net.send(f"/g {name} {text}" if kind == "g" else f"/msg {name} {text}")

    def send(self):
        text = self.entry.get().strip()
        if not text:
            return
        if text.startswith("/"):
            try:
                self.net.send(text)
            except OSError:
                pass
        else:
            self.send_to(self.cur, pack({"r": self.reply} if self.reply else {}, text))
            self.clear_reply()
        self.entry.delete(0, "end")

    def add_msg(self, key, m):
        c = self.ensure(key)
        c["history"].append(m)
        if key != self.cur and not m.get("mine") and m["kind"] != "sys":
            c["unread"] += 1
        return key == self.cur

    def handle(self, line):
        kind, _, body = line.partition(" ")
        stamp = time.strftime("%H:%M")
        redraw = side = False
        if kind == "MSG":
            mid, room, rest = body.split(" ", 2)
            nick, _, text = rest.partition(": ")
            redraw = self.add_msg(f"g:{room}", dict(kind="msg", id=int(mid), sender=nick, text=text, stamp=stamp,
                                                    mine=nick == self.net.nick))
            side = True
        elif kind == "EDIT":
            mid, room, rest = body.split(" ", 2)
            m = self.find(self.room_key(room), int(mid))
            if m:
                m["text"], m["edited"] = rest.partition(": ")[2], True
                redraw = self.room_key(room) == self.cur
        elif kind == "DEL":
            mid, room = body.split(" ")
            m = self.find(self.room_key(room), int(mid))
            if m:
                m["deleted"] = True
                redraw = self.room_key(room) == self.cur
        elif kind == "PM":
            mt = re.match(r"(\d+) (from|to) (\w+): (.*)", body, re.S)
            if mt:
                mid, way, other, text = mt.groups()
                redraw = self.add_msg(f"d:{other}", dict(kind="msg", id=int(mid), sender=other if way == "from" else self.net.nick,
                                                         text=text, stamp=stamp, mine=way == "to"))
                if way == "to" and f"d:{other}" != self.cur:
                    self.cur = f"d:{other}"
                    self.render_header()
                    redraw = True
                side = True
        elif kind == "NOTE":
            room, _, text = body.partition(" ")
            redraw = self.add_msg(f"g:{room}", dict(kind="sys", text=text))
        elif kind == "SYS":
            redraw = self.add_msg(self.cur, dict(kind="sys", text=body))
        elif kind == "ADMIN":
            self.is_admin = True
            self.admin_btn.bg, self.admin_btn.hover, self.admin_btn.command = GREEN, GREEN2, self.open_panel
            self.admin_btn.cur = GREEN
            self.admin_btn.set_text("Admin Panel")
            self.open_panel()
        elif kind == "USERS":
            users = {}
            for item in body.split(","):
                if item:
                    p = (item.split(":") + ["", "", ""])[:4]
                    users[p[0]] = {"avatar": p[1], "flags": p[2], "phash": p[3]}
                    if p[3] and self.pwant.get(f"u:{p[0]}") != p[3]:
                        self.pwant[f"u:{p[0]}"] = p[3]
                        self.net.send(f"/getphoto u {p[0]}")
                    elif not p[3] and f"u:{p[0]}" in self.psrc:
                        self.psrc.pop(f"u:{p[0]}", None)
                        self.pimg = {k: v for k, v in self.pimg.items() if k[0] != f"u:{p[0]}"}
            self.users = users
            side = True
            self.render_header()
        elif kind == "GROUPS":
            groups = {}
            for item in body.split(","):
                if item:
                    p = (item.split(":") + ["", "", "", "", ""])[:5]
                    groups[p[0]] = {"owner": p[1], "count": int(p[2] or 0), "joined": p[3] == "1", "phash": p[4]}
                    if p[4] and self.pwant.get(f"g:{p[0]}") != p[4]:
                        self.pwant[f"g:{p[0]}"] = p[4]
                        self.net.send(f"/getphoto g {p[0]}")
                    if p[3] == "1":
                        self.ensure(f"g:{p[0]}")
            self.groups = groups
            wanted = getattr(self, "pending_open", None)
            if wanted and groups.get(wanted[2:], {}).get("joined"):
                self.pending_open = None
                self.select(wanted)
            elif self.cur.startswith("g:") and not groups.get(self.cur[2:], {"joined": True})["joined"]:
                self.select("g:General")
            self.render_header()
            side = True
        elif kind == "PHOTO":
            k, name, b64 = body.split(" ", 2)
            key = f"{k}:{name}"
            self.psrc[key] = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
            self.pimg = {kk: v for kk, v in self.pimg.items() if kk[0] != key}
            side = redraw = True
            self.render_header()
        elif kind == "REACT":
            mid, room, rest = body.split(" ", 2)
            m = self.find(self.room_key(room), int(mid))
            if m:
                reacts = {}
                for item in rest.split("|"):
                    if item:
                        e, _, ns = item.partition(":")
                        reacts[e] = [n for n in ns.split(",") if n]
                m["reacts"] = reacts
                redraw = self.room_key(room) == self.cur
        elif kind == "PROFILE":
            nick, _, bio = body.partition(" ")
            self.bios[nick] = bio
            if self.pending_profile == nick:
                self.pending_profile = None
                self.show_profile(nick)
        elif kind == "EMOJI_READY":
            AVAILABLE.clear()
            AVAILABLE.update(f[:-4] for f in os.listdir(EMOJI_DIR) if f.endswith(".png"))
            _emoji_cache.clear()
            old = self.windows.pop("emoji", None)
            if old is not None:
                try:
                    old.destroy()
                except tk.TclError:
                    pass
            if AVAILABLE:
                self.add_msg("g:General", dict(kind="sys", text="Colour emoji ready"))
            self.rebuild()
        elif line == "DISCONNECTED":
            self.add_msg(self.cur, dict(kind="sys", text="Disconnected from server"))
            redraw = True
        return side, redraw

    def poll(self):  
        side = redraw = False
        while not self.q.empty():
            try:
                s, r = self.handle(self.q.get())
                side, redraw = side or s, redraw or r
            except Exception:
                traceback.print_exc()  
        try:
            if side:
                self.render_side()
            if redraw:
                self.redraw()
        except Exception:
            traceback.print_exc()
        self.after(100, self.poll)

    def on_close(self):
        self.net.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()