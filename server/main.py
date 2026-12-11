import socket
import threading
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import (
    encode, decode, JOIN, MSG, LEAVE, USERS,
    PRIVATE, NICK, QUIT, ERROR
)
from users import add_user, remove_user, all_users, is_taken, rename_user
from broadcast import broadcast, send_to_one

HOST = "0.0.0.0"
PORT = 5555

clients = []
lock = threading.Lock()


def handle_client(conn, addr):
    name = None
    buffer = b""

    try:
        while True:
            data = conn.recv(1024)
            if not data:
                return
            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                if not line.strip():
                    continue
                msg = decode(line)
                mtype = msg["type"]

                # --- JOIN ---
                if mtype == JOIN:
                    requested = msg["user"]
                    if is_taken(requested):
                        conn.send(encode({"type": ERROR, "text": "Name taken"}))
                        conn.close()
                        return
                    name = requested
                    add_user(name, conn)
                    with lock:
                        clients.append(conn)
                    print(f"[+] {name} joined from {addr}")
                    broadcast(encode({"type": JOIN, "user": name}), conn, clients)
                    conn.send(encode({"type": USERS, "list": all_users()}))

                # --- USERS (client requested list) ---
                elif mtype == USERS and name:
                    conn.send(encode({"type": USERS, "list": all_users()}))

                # --- PUBLIC MSG ---
                elif mtype == MSG and name:
                    print(f"[{name}] {msg['text']}")
                    broadcast(
                        encode({"type": MSG, "user": name, "text": msg["text"]}),
                        conn, clients
                    )

                # --- PRIVATE MSG (/msg) ---
                elif mtype == PRIVATE and name:
                    target = msg["to"]
                    if target in all_users():
                        send_to_one(target, encode({
                            "type": PRIVATE, "from": name, "text": msg["text"]
                        }))
                        conn.send(encode({
                            "type": PRIVATE, "from": name,
                            "text": f"(to {target}) {msg['text']}"
                        }))
                    else:
                        conn.send(encode({"type": ERROR, "text": f"User '{target}' not online"}))

                # --- NICK (/nick) ---
                elif mtype == NICK and name:
                    new_name = msg["new"]
                    if is_taken(new_name):
                        conn.send(encode({"type": ERROR, "text": "Name taken"}))
                    elif rename_user(name, new_name, conn):
                        broadcast(encode({"type": NICK, "old": name, "new": new_name}), conn, clients)
                        name = new_name
                        conn.send(encode({"type": USERS, "list": all_users()}))

                # --- QUIT (/quit) ---
                elif mtype == QUIT and name:
                    conn.close()
                    return

    except Exception as e:
        print(f"[!] Error with {name or addr}: {e}")

    finally:
        if name:
            remove_user(name)
        with lock:
            if conn in clients:
                clients.remove(conn)
        try:
            conn.close()
        except:
            pass
        if name:
            print(f"[-] {name} left")
            broadcast(encode({"type": LEAVE, "user": name}), None, clients)


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"NetTalk server listening on port {PORT}")
    while True:
        conn, addr = server.accept()
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()