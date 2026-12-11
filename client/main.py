import socket
import threading
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import (
    encode, decode, JOIN, MSG, LEAVE, USERS,
    PRIVATE, NICK, QUIT, ERROR
)

HOST = "127.0.0.1"
PORT = 5555


def receive_loop(client):
    buffer = b""
    while True:
        try:
            data = client.recv(1024)
            if not data:
                print("\n[!] Disconnected from server")
                break
            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                if not line.strip():
                    continue
                handle_message(decode(line))
        except Exception as e:
            print(f"\n[!] Connection error: {e}")
            break


def handle_message(msg):
    t = msg.get("type")
    if t == MSG:
        print(f"\n[{msg['user']}] {msg['text']}")
    elif t == PRIVATE:
        if "from" in msg:
            print(f"\n[PM from {msg['from']}] {msg['text']}")
    elif t == JOIN:
        print(f"\n*** {msg['user']} joined ***")
    elif t == LEAVE:
        print(f"\n*** {msg['user']} left ***")
    elif t == NICK:
        print(f"\n*** {msg['old']} is now {msg['new']} ***")
    elif t == USERS:
        print(f"\n*** Online: {', '.join(msg['list'])} ***")
    elif t == ERROR:
        print(f"\n[!] {msg['text']}")


def main():
    name = input("Enter your name: ").strip()

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((HOST, PORT))
    print(f"Connected to NetTalk server as {name}")
    client.send(encode({"type": JOIN, "user": name}))

    threading.Thread(target=receive_loop, args=(client,), daemon=True).start()

    print("\nCommands: /nick <name> | /users | /msg <user> <text> | /quit\n")

    try:
        while True:
            text = input()
            if not text.strip():
                continue

            if text.startswith("/"):
                parts = text.split(" ", 2)
                cmd = parts[0].lower()

                if cmd == "/nick" and len(parts) >= 2:
                    client.send(encode({"type": NICK, "new": parts[1]}))
                elif cmd == "/users":
                    client.send(encode({"type": USERS}))
                elif cmd == "/msg" and len(parts) >= 3:
                    client.send(encode({
                        "type": PRIVATE, "to": parts[1], "text": parts[2]
                    }))
                elif cmd == "/quit":
                    client.send(encode({"type": QUIT}))
                    client.close()
                    break
                else:
                    print("[!] Usage: /nick <name> | /users | /msg <user> <text> | /quit")
            else:
                client.send(encode({"type": MSG, "user": name, "text": text}))
    except (KeyboardInterrupt, EOFError):
        print("\nLeaving NetTalk...")
        client.close()


if __name__ == "__main__":
    main()