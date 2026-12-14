"""NetTalk terminal client (backup / testing). Usage: python client.py [host] [port]"""
import socket, sys, threading, time, os, getpass

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
mode = "REGISTER" if input("(l)ogin or (r)egister? ").strip().lower().startswith("r") else "LOGIN"
nick = input("Nickname: ").strip()
password = getpass.getpass("Password: ")

sock = socket.create_connection((host, port))
sock.sendall(f"{mode} {nick} {password}\n".encode())
f = sock.makefile("r", encoding="utf-8")
reply = f.readline().strip()
if reply != "OK":
    print(reply)
    sys.exit(1)


def heartbeat():
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        u.sendto(f"HB {nick}".encode(), (host, port + 1))
        time.sleep(2)


def receive():
    for line in f:
        print(line.strip())
    print("Disconnected")
    os._exit(0)


threading.Thread(target=heartbeat, daemon=True).start()
threading.Thread(target=receive, daemon=True).start()
for line in sys.stdin:
    sock.sendall(line.encode())