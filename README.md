## NetTalk — Multi-Client TCP Chat System with Admin Controls

## Project Description

**NetTalk** is a full-featured, real-time communication platform built with Python. It demonstrates core Computer Networks concepts through a working WhatsApp-style chat application. 

The system includes:
- Multi-threaded TCP server
- Tkinter desktop client
- SQLite-backed user authentication
- UDP heartbeat liveness detection
- Comprehensive admin moderation

---
## 📸 Screenshots

### Main Chat Interface
![NetTalk Chat Interface](screenshots/chat.png)

### Login & Registration
<img width="1266" height="827" alt="image" src="https://github.com/user-attachments/assets/2dd08534-a6f5-45c5-8973-3fca475f0dcc" />


## Features (35+)

### Accounts & Access
- Login & Register with SQLite persistence
- Passwords hashed with PBKDF2-SHA256
- Hidden connection settings (revealed via small link)
- 4 color themes: Forest, Midnight, Plum, Charcoal

### Chats & Groups
- Scrolling sidebar with search
- Unread message badges
- Group creation, invitation, and leaving
- Private one-on-one chats (DMs)

### Messages & Media
- Color emoji picker (categorized, downloadable PNG assets)
- Reply to messages
- Emoji reactions
- Right-click context menu (Edit, Delete, Copy, Forward)
- Photo and animated GIF sharing (Base64 over TCP)

### Profiles & Admin
- Profile photo upload or emoji avatar
- About/bio text
- View other profiles
- Admin login and admin panel
- Kick, mute, ban IP
- Flood protection (rate limiting)

### Network Layer
- Multi-threaded TCP server (one thread per client)
- UDP heartbeat every 2 seconds
- SQLite user accounts (`users.db`)
- Timestamped event log (`chat.log`)
- Load test script (50 concurrent clients)
- Packet capture ready (Wireshark)

---

## Project Structure

```text
NetTalk/
├── server.py          # TCP server, UDP heartbeat, SQLite auth, admin
├── client_gui.py      # WhatsApp-style Tkinter desktop client
├── client.py          # Terminal client (testing)
├── load_test.py       # N-client concurrent load test
├── get_emoji.py       # Downloads color emoji PNGs
├── emoji/             # Color emoji pictures
├── users.db           # SQLite database (auto-created)
└── chat.log           # Event log (auto-created)
```
##How to Run
#Prerequisites
pip install pillow

- python server.py          # 1. Start the server
- python client_gui.py      # 2. Launch GUI client
- python client.py          # 3. (Optional) Terminal client
- python load_test.py 50    # 4. (Optional) Load test

```## 🔌 Application Protocol
Every TCP message is one UTF-8 line ending in a newline.

|Message | Direction | Meaning |
|---|---|---|
| `LOGIN / REGISTER nick pw` | C → S | Authentication handshake |
| `OK / ERR text` | S → C | Handshake result |
| `/g room text` | C → S | Group message (rate limited) |
| `MSG id room nick: text` | S → C | Group message delivery |
| `«json»` prefix | Inside message | Reply, forwarded, image, GIF metadata |
| `/edit id text`, `/delete id` | C → S | Edit/delete own message |
| `EDIT / DEL id room...` | S → C | Broadcast update |
| `/react id emoji`, `REACT...` | Both | Emoji reactions |
| `/msg user text` | C → S | Private message |
| `PM id from/to nick: text` | S → C | Private delivery |
| `/creategroup`, `/invite`, `/join`, `/leave` | C → S | Group management |
| `USERS ...`, `GROUPS ...` | S → C | People/group list updates |
| `/setphoto`, `/setbio`, `/profile`, `PHOTO` | Both | Profile media and bio |
| `/admin pw`, `/kick`, `/ban`, `/mute` | C → S | Admin moderation |
| `HB nick` | C → S (UDP 5001) | Heartbeat every 2s |

```
##
🧠 Computer Networks Concepts Demonstrated
Client-Server Architecture

- TCP sockets (bind, listen, accept, connect)

- Multi-threading with threading.Lock

- TCP vs UDP (chat on TCP, heartbeat on UDP)

- Ports & IP addressing

- Password hashing (TLS as future work)

- Wireshark packet analysis (3-way handshake + UDP heartbeat)

- Load & failure testing

  ```
##
🧪 Testing & Verification
- Wireshark: Filter tcp.port == 5000 for SYN/SYN-ACK/ACK; udp.port == 5001 for heartbeat.

- Load Test: python load_test.py 50 — verify 50 concurrent connections.

- Failure Test: Kill a client mid-chat; server logs TIMEOUT after heartbeat stops.

- Admin Test: Login as admin and test kick/mute/ban.

``` ## 📄 License:Created for educational purposes as part of a Computer Networks course.
