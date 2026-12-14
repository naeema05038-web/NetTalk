# NetTalk — Multi-Client TCP Chat System with Admin Controls

## Project Description

**NetTalk** is a full-featured, real-time communication platform built with Python. It demonstrates core Computer Networks concepts through a working WhatsApp-style chat application. 

The system includes:
- Multi-threaded TCP server
- Tkinter desktop client
- SQLite-backed user authentication
- UDP heartbeat liveness detection
- Comprehensive admin moderation

---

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
