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
<img width="1917" height="992" alt="image" src="https://github.com/user-attachments/assets/0de589cf-f8a3-4bd2-8b22-fc4193876540" />
<img width="1917" height="1017" alt="image" src="https://github.com/user-attachments/assets/19e9f7ca-2781-4992-b4c1-6e1f8da354e6" />
<img width="1916" height="1025" alt="image" src="https://github.com/user-attachments/assets/10104f44-4d6d-494f-95a1-e7ada29a16de" />
<img width="1912" height="1016" alt="image" src="https://github.com/user-attachments/assets/2fd7163d-1f90-43e5-8228-2965aa1b75ef" />
<img width="1917" height="1022" alt="image" src="https://github.com/user-attachments/assets/87c4361f-49ab-4cd1-858c-e006d1b48075" />
<img width="1917" height="1017" alt="image" src="https://github.com/user-attachments/assets/9ad59eda-4dac-447c-b334-41ecfe398680" />
<img width="1912" height="1007" alt="image" src="https://github.com/user-attachments/assets/40878a0e-3766-4efa-ab9a-b2f573abfdd1" />
<img width="1902" height="1020" alt="image" src="https://github.com/user-attachments/assets/e6bbb0eb-1099-4222-974b-8658567ccc23" />
<img width="1911" height="1020" alt="image" src="https://github.com/user-attachments/assets/4334a7f6-1b7b-43af-9e41-f022bf5de263" />
<img width="1911" height="982" alt="image" src="https://github.com/user-attachments/assets/f78ea5ac-5fdb-441a-8fc8-292c6ae2ac9c" />
<img width="1912" height="967" alt="image" src="https://github.com/user-attachments/assets/739faaa6-603b-4037-ac47-b586408a9726" />
<img width="1917" height="987" alt="image" src="https://github.com/user-attachments/assets/e74a1597-76c2-4882-9004-8e6020a215b5" />
<img width="1917" height="1015" alt="image" src="https://github.com/user-attachments/assets/c204f3b8-ce11-45a5-b8e8-a98eab183a6c" />
<img width="1917" height="977" alt="image" src="https://github.com/user-attachments/assets/a0176260-6a02-4605-91d6-447b9224c299" />
<img width="1917" height="971" alt="image" src="https://github.com/user-attachments/assets/74c6152e-2c52-4449-a5b9-7b2cc0b7faeb" />
<img width="1917" height="992" alt="image" src="https://github.com/user-attachments/assets/126fc63a-0867-4020-a39c-d01e33768f5c" />
<img width="1801" height="1015" alt="image" src="https://github.com/user-attachments/assets/c877c7c1-c7e5-4d91-b6c2-345149ae0b9a" />
<img width="1917" height="987" alt="image" src="https://github.com/user-attachments/assets/00b08779-a2a7-438a-94c9-26224f1ea162" />
<img width="1917" height="977" alt="image" src="https://github.com/user-attachments/assets/b99a83b8-3296-42de-9230-b9e9c04ce438" />
<img width="1911" height="937" alt="image" src="https://github.com/user-attachments/assets/2e5bea46-dded-4db8-b373-81d3765d8f47" />
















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
