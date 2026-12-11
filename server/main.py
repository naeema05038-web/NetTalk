import socket
import threading
import sys
import os

# Make imports work from parent folder
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import encode, decode, JOIN, MSG, LEAVE, USERS
from users import add_user, remove_user, all_users, is_taken
from broadcast import broadcast

HOST = "0.0.0.0"
PORT = 5555

clients = []          # list of sockets
lock = threading.Lock()


def handle_client(conn, addr):
    """Handles one client in its own thread."""
    name = None
    buffer = b""

    try:
        # --- First message must be JOIN ---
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

                if msg["type"] == JOIN:
                    name = msg["user"]
                    if is_taken(name):
                        conn.send(encode({"type": "error", "text": "Name taken"}))
                        conn.close()
                        return
                    add_user(name, conn)
                    with lock:
                        clients.append(conn)
                    print(f"[+] {name} joined from {addr}")
                    broadcast(encode({"type": JOIN, "user": name}), conn, clients)
                    # send user list to the new client
                    conn.send(encode({"type": USERS, "list": all_users()}))

                elif msg["type"] == MSG and name:
                    print(f"[{name}] {msg['text']}")
                    broadcast(encode({"type": MSG, "user": name, "text": msg["text"]}), conn, clients)

    except Exception as e:
        print(f"[!] Error with {name or addr}: {e}")

    finally:
        # --- Clean disconnect ---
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