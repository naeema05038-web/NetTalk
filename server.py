"""NetTalk server: TCP chat (thread per client), UDP heartbeat, SQLite accounts,
group chats, profile photos, edit/delete, admin commands."""
import socket, threading, time, re, os, sqlite3, hashlib, hmac, base64
from contextlib import closing

HOST, PORT = "0.0.0.0", 5000
UDP_PORT = PORT + 1
ADMIN_PASSWORD = "admin123"
HB_TIMEOUT = 6                 # seconds without heartbeat -> client dropped
RATE_MAX, RATE_WINDOW = 5, 3   # max 5 messages per 3 seconds
MAX_PHOTO = 60000              # max size of a base64 photo
ADMIN_CMDS = ("/kick", "/ban", "/mute", "/unmute")

lock = threading.Lock()        # protects clients, rooms, messages
log_lock = threading.Lock()
clients = {}                   # nick -> dict(sock, ip, admin, muted, hb, times, avatar, phash)
rooms = {"General": {"owner": "system", "members": set(), "photo": "", "phash": ""}}
messages = {}                  # id -> {"nick", "text", "room"} (for edit / delete)
msg_counter = 0
banned_ips = set()

DB = "users.db"
db_lock = threading.Lock()


# ---------------------------------------------------------------- database
def db_run(sql, args=()):
    with db_lock, closing(sqlite3.connect(DB)) as db:
        cur = db.execute(sql, args)
        db.commit()
        return cur.fetchone()


def init_db():
    db_run("CREATE TABLE IF NOT EXISTS users (nick TEXT PRIMARY KEY, salt BLOB, pw BLOB, created TEXT)")
    for col in ("avatar", "photo", "bio"):
        try:
            db_run(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass  # column already exists


def hash_pw(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)


def register(nick, password):
    if len(password) < 4:
        return "password must be at least 4 characters"
    salt = os.urandom(16)
    try:
        db_run("INSERT INTO users (nick, salt, pw, created) VALUES (?,?,?,?)",
               (nick, salt, hash_pw(password, salt), time.strftime("%Y-%m-%d %H:%M:%S")))
    except sqlite3.IntegrityError:
        return "nickname already registered"
    return None


def check_login(nick, password):
    row = db_run("SELECT salt, pw FROM users WHERE nick=?", (nick,))
    if not row or not hmac.compare_digest(row[1], hash_pw(password, row[0])):
        return "wrong nickname or password"
    return None


def photo_hash(b64):
    return hashlib.md5(b64.encode()).hexdigest()[:8] if b64 else ""


# ---------------------------------------------------------------- logging / sending
def log(text):
    line = f"[{time.strftime('%H:%M:%S')}] {text}"
    print(line)
    with log_lock, open("chat.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def send(sock, line):
    try:
        sock.sendall((line + "\n").encode("utf-8"))
    except OSError:
        pass


def broadcast(line):
    with lock:
        socks = [c["sock"] for c in clients.values()]
    for s in socks:
        send(s, line)


def room_names(room):
    """Who receives a room's messages. A room named @a|b is a private chat between a and b."""
    if room.startswith("@"):
        return room[1:].split("|")
    r = rooms.get(room)
    return list(r["members"]) if r else []


def in_room(nick, room):
    with lock:
        return nick in room_names(room)


def new_message(nick, text, room):
    global msg_counter
    with lock:
        msg_counter += 1
        mid = msg_counter
        messages[mid] = {"nick": nick, "text": text if len(text) < 5000 else "[media]", "room": room}
        if len(messages) > 800:
            messages.pop(min(messages))
    return mid


def room_send(room, line):
    with lock:
        socks = [clients[n]["sock"] for n in room_names(room) if n in clients]
    for s in socks:
        send(s, line)


def push_users():
    with lock:
        items = [f"{n}:{c['avatar']}:{'a' if c['admin'] else ''}{'m' if c['muted'] else ''}:{c['phash']}"
                 for n, c in clients.items()]
    broadcast("USERS " + ",".join(items))


def push_groups():
    with lock:
        out = []
        for nick, c in clients.items():
            items = [f"{name}:{r['owner']}:{len(r['members'])}:{1 if nick in r['members'] else 0}:{r['phash']}"
                     for name, r in rooms.items()]
            out.append((c["sock"], "GROUPS " + ",".join(items)))
    for sock, line in out:
        send(sock, line)


def drop(nick, reason, sock=None):
    """Remove a client once. If sock is given, only drop if it is still that connection."""
    with lock:
        c = clients.get(nick)
        if not c or (sock is not None and c["sock"] is not sock):
            return
        del clients[nick]
        for r in rooms.values():
            r["members"].discard(nick)
    try:
        c["sock"].shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    c["sock"].close()
    log(f"{reason} {nick}")
    room_send("General", f"NOTE General {nick} left the chat")
    push_users()
    push_groups()


# ---------------------------------------------------------------- chat logic
def post(nick, c, room, text):
    me = c["sock"]
    if len(text) > 260_000:
        send(me, "SYS That file is too large")
        return
    with lock:
        r = rooms.get(room)
        ok = bool(r) and nick in r["members"]
    if not ok:
        send(me, "SYS Join the group first")
        return
    if c["muted"]:
        send(me, "SYS You are muted")
        return
    now = time.time()
    c["times"] = [t for t in c["times"] if now - t < RATE_WINDOW]
    if len(c["times"]) >= RATE_MAX:
        send(me, "SYS Slow down (rate limit)")
        return
    c["times"].append(now)
    mid = new_message(nick, text, room)
    log(f"MSG [{room}] {nick}: {text[:80]}")
    room_send(room, f"MSG {mid} {room} {nick}: {text}")


def valid_photo(b64):
    if not b64 or len(b64) > MAX_PHOTO:
        return False
    try:
        base64.b64decode(b64, validate=True)
        return True
    except ValueError:
        return False


def command(nick, c, line):
    parts = line.split(None, 2)
    cmd = parts[0].lower()
    me = c["sock"]
    if cmd == "/users":
        with lock:
            names = ", ".join(clients)
        send(me, "SYS Online: " + names)
    elif cmd == "/g" and len(parts) == 3:
        post(nick, c, parts[1], parts[2])
    elif cmd == "/msg" and len(parts) == 3:
        with lock:
            t = clients.get(parts[1])
        if not t:
            send(me, "SYS That user is not online")
            return
        if len(parts[2]) > 260_000:
            send(me, "SYS That file is too large")
            return
        mid = new_message(nick, parts[2], "@" + "|".join(sorted([nick, parts[1]])))
        send(t["sock"], f"PM {mid} from {nick}: {parts[2]}")
        send(me, f"PM {mid} to {parts[1]}: {parts[2]}")
        log(f"PM {nick} -> {parts[1]}")
    elif cmd == "/creategroup" and len(parts) >= 2:
        name = parts[1]
        if not re.fullmatch(r"\w{1,20}", name):
            send(me, "SYS Group name: 1-20 letters, digits or _")
            return
        with lock:
            if name in rooms:
                taken = True
            else:
                taken = False
                rooms[name] = {"owner": nick, "members": {nick}, "photo": "", "phash": ""}
        if taken:
            send(me, "SYS That group already exists")
            return
        log(f"GROUP {nick} created {name}")
        room_send(name, f"NOTE {name} {nick} created the group")
        push_groups()
    elif cmd == "/invite" and len(parts) == 3:
        name, target = parts[1], parts[2]
        with lock:
            r = rooms.get(name)
            ok = bool(r) and nick in r["members"] and target in clients
            if ok:
                r["members"].add(target)
        if not ok:
            send(me, "SYS Could not add that person")
            return
        log(f"INVITE {nick} added {target} to {name}")
        room_send(name, f"NOTE {name} {nick} added {target}")
        push_groups()
    elif cmd == "/join" and len(parts) >= 2:
        with lock:
            r = rooms.get(parts[1])
            if r:
                r["members"].add(nick)
        if not r:
            send(me, "SYS No such group")
            return
        log(f"JOINGROUP {nick} {parts[1]}")
        room_send(parts[1], f"NOTE {parts[1]} {nick} joined the group")
        push_groups()
    elif cmd == "/leave" and len(parts) >= 2:
        name = parts[1]
        if name == "General":
            send(me, "SYS You cannot leave General")
            return
        room_send(name, f"NOTE {name} {nick} left the group")
        with lock:
            if name in rooms:
                rooms[name]["members"].discard(nick)
        log(f"LEAVEGROUP {nick} {name}")
        push_groups()
    elif cmd == "/setgroupphoto" and len(parts) == 3:
        with lock:
            r = rooms.get(parts[1])
        if not r or (r["owner"] != nick and not c["admin"]) or not valid_photo(parts[2]):
            send(me, "SYS Could not set the group photo")
            return
        r["photo"], r["phash"] = parts[2], photo_hash(parts[2])
        push_groups()
    elif cmd == "/setphoto":
        b64 = parts[1] if len(parts) >= 2 else ""
        if b64 and not valid_photo(b64):
            send(me, "SYS Photo is too large or invalid")
            return
        db_run("UPDATE users SET photo=? WHERE nick=?", (b64, nick))
        c["phash"] = photo_hash(b64)
        log(f"PHOTO {nick}")
        push_users()
    elif cmd == "/getphoto" and len(parts) == 3:
        kind, name = parts[1], parts[2]
        if kind == "u":
            row = db_run("SELECT photo FROM users WHERE nick=?", (name,))
            b64 = row[0] if row and row[0] else ""
        else:
            with lock:
                b64 = rooms.get(name, {}).get("photo", "")
        if b64:
            send(me, f"PHOTO {kind} {name} {b64}")
    elif cmd == "/avatar" and len(parts) >= 2:
        pic = line.split(None, 1)[1].strip().replace(",", "").replace(":", "")[:8]
        c["avatar"] = pic
        db_run("UPDATE users SET avatar=? WHERE nick=?", (pic, nick))
        log(f"AVATAR {nick}")
        push_users()
    elif cmd == "/setbio":
        bio = line.split(None, 1)[1].strip()[:120] if len(parts) >= 2 else ""
        db_run("UPDATE users SET bio=? WHERE nick=?", (bio, nick))
        log(f"BIO {nick}")
    elif cmd == "/profile" and len(parts) >= 2:
        row = db_run("SELECT bio FROM users WHERE nick=?", (parts[1],))
        send(me, f"PROFILE {parts[1]} {row[0] if row and row[0] else ''}")
    elif cmd == "/react" and len(parts) == 3 and parts[1].isdigit():
        m = messages.get(int(parts[1]))
        if not m:
            return
        if not in_room(nick, m["room"]):
            return
        emoji = parts[2].strip()[:8]
        users = m.setdefault("reacts", {}).setdefault(emoji, [])
        if nick in users:
            users.remove(nick)
        else:
            users.append(nick)
        if not users:
            del m["reacts"][emoji]
        state = "|".join(f"{e}:{','.join(u)}" for e, u in m["reacts"].items())
        room_send(m["room"], f"REACT {parts[1]} {m['room']} {state}")
    elif cmd == "/edit" and len(parts) == 3 and parts[1].isdigit():
        mid = int(parts[1])
        m = messages.get(mid)
        if not m or m["nick"] != nick:
            send(me, "SYS You can only edit your own messages")
            return
        m["text"] = parts[2]
        log(f"EDIT {nick} #{mid}")
        room_send(m["room"], f"EDIT {mid} {m['room']} {nick}: {parts[2]}")
    elif cmd == "/delete" and len(parts) >= 2 and parts[1].isdigit():
        mid = int(parts[1])
        m = messages.get(mid)
        if not m or (m["nick"] != nick and (not c["admin"] or m["room"].startswith("@"))):
            send(me, "SYS You cannot delete that message")
            return
        del messages[mid]
        log(f"DELETE {nick} #{mid}")
        room_send(m["room"], f"DEL {mid} {m['room']}")
    elif cmd == "/admin" and len(parts) >= 2:
        if parts[1] == ADMIN_PASSWORD:
            c["admin"] = True
            send(me, "SYS You are now admin")
            send(me, "ADMIN ON")
            push_users()
            log(f"ADMIN login {nick}")
        else:
            send(me, "SYS Wrong admin password")
    elif cmd in ADMIN_CMDS:
        if not c["admin"]:
            send(me, "SYS Admin only")
            return
        if len(parts) < 2:
            send(me, f"SYS Usage: {cmd} <user>")
            return
        target = parts[1]
        with lock:
            t = clients.get(target)
        if not t:
            send(me, "SYS No such user")
            return
        if cmd in ("/kick", "/ban"):
            if cmd == "/ban":
                banned_ips.add(t["ip"])
            log(f"ADMIN {nick} {cmd[1:]}ed {target}")
            send(t["sock"], "SYS You were removed by an admin")
            drop(target, "KICK")
        elif cmd == "/mute":
            t["muted"] = True
            send(t["sock"], "SYS You have been muted")
            log(f"ADMIN {nick} muted {target}")
            push_users()
        else:
            t["muted"] = False
            send(t["sock"], "SYS You have been unmuted")
            log(f"ADMIN {nick} unmuted {target}")
            push_users()
    else:
        send(me, "SYS Unknown command")


def process(nick, line):
    with lock:
        c = clients.get(nick)
    if not c:
        return
    if line.startswith("/"):
        command(nick, c, line)
    else:
        post(nick, c, "General", line)   # plain text goes to the General group


def handle(sock, addr):
    f = sock.makefile("r", encoding="utf-8")
    nick = None
    try:
        first = f.readline().strip()
        parts = first.split(" ", 2)
        if len(parts) != 3 or parts[0] not in ("LOGIN", "REGISTER"):
            send(sock, "ERR bad handshake")
            return
        mode, name, password = parts
        if addr[0] in banned_ips:
            send(sock, "ERR you are banned")
            return
        if not re.fullmatch(r"\w{1,16}", name):
            send(sock, "ERR nickname must be 1-16 letters, digits or _")
            return
        err = register(name, password) if mode == "REGISTER" else check_login(name, password)
        if err:
            time.sleep(1)  # slows down password guessing
            send(sock, "ERR " + err)
            log(f"AUTH FAIL {name} ({addr[0]})")
            return
        row = db_run("SELECT avatar, photo FROM users WHERE nick=?", (name,)) or ("", "")
        with lock:
            taken = name in clients
            if not taken:
                clients[name] = {"sock": sock, "ip": addr[0], "admin": False, "muted": False,
                                 "hb": time.time() + 3, "times": [], "avatar": row[0] or "",
                                 "phash": photo_hash(row[1])}
                rooms["General"]["members"].add(name)
        if taken:
            send(sock, "ERR already logged in")
            return
        nick = name
        send(sock, "OK")
        log(f"JOIN {nick} ({addr[0]}:{addr[1]})")
        room_send("General", f"NOTE General {nick} joined the chat")
        push_users()
        push_groups()
        for line in f:
            line = line.strip()
            if line:
                process(nick, line)
    except (OSError, ValueError):
        pass
    finally:
        if nick:
            drop(nick, "LEAVE", sock)
        else:
            sock.close()


def udp_listener():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((HOST, UDP_PORT))
    while True:
        data, _ = s.recvfrom(256)
        parts = data.decode(errors="ignore").split()
        if len(parts) == 2 and parts[0] == "HB":
            with lock:
                c = clients.get(parts[1])
            if c:
                c["hb"] = time.time()


def monitor():
    while True:
        time.sleep(1)
        now = time.time()
        with lock:
            dead = [n for n, c in clients.items() if now - c["hb"] > HB_TIMEOUT]
        for n in dead:
            drop(n, "TIMEOUT")


def main():
    init_db()
    threading.Thread(target=udp_listener, daemon=True).start()
    threading.Thread(target=monitor, daemon=True).start()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    log(f"Server listening on {HOST}:{PORT} (UDP heartbeat on {UDP_PORT})")
    while True:
        sock, addr = srv.accept()
        threading.Thread(target=handle, args=(sock, addr), daemon=True).start()


if __name__ == "__main__":
    main()