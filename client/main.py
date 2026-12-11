import socket
import threading
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from protocol import encode, decode, JOIN, MSG, LEAVE, USERS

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
                msg = decode(line)
                handle_message(msg)
        except Exception as e:
            print(f"\n[!] Connection error: {e}")
            break


def handle_message(msg):
    t = msg.get("type")
    if t == MSG:
        print(f"\n[{msg['user']}] {msg['text']}")
    elif t == JOIN:
        print(f"\n*** {msg['user']} joined ***")
    elif t == LEAVE:
        print(f"\n*** {msg['user']} left ***")
    elif t == USERS:
        print(f"\n*** Online: {', '.join(msg['list'])} ***")
    elif t == "error":
        print(f"\n[!] {msg['text']}")


def main():
    name = input("Enter your name: ").strip()

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((HOST, PORT))
    print(f"Connected to NetTalk server as {name}")

    # Send JOIN
    client.send(encode({"type": JOIN, "user": name}))

    # Start receive thread
    threading.Thread(target=receive_loop, args=(client,), daemon=True).start()

    # Input loop
    try:
        while True:
            text = input()
            if not text.strip():
                continue
            client.send(encode({"type": MSG, "user": name, "text": text}))
    except (KeyboardInterrupt, EOFError):
        print("\nLeaving NetTalk...")
        client.close()


if __name__ == "__main__":
    main()