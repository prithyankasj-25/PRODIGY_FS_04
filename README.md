# ChatSpace — Realtime Chat Application

A full-featured realtime chat app: accounts, public rooms, 1-to-1 private
messaging, file/image sharing, typing indicators, presence, unread badges,
and dark/light mode — built with Flask, Flask-SocketIO, and vanilla JS.

## Features

- User registration & login with secure password hashing (Werkzeug)
- Session management via Flask-Login
- Public rooms: General, Technology, Random — plus user-created rooms
- Private 1-to-1 messaging between any two users
- Real-time messaging over WebSockets (Flask-SocketIO + eventlet)
- Online/offline presence indicators
- Join / leave notifications
- Live typing indicator
- Chat history persisted in SQLite
- Unread-message badges (updated live via Socket.IO)
- Image and file sharing (10 MB limit)
- Responsive, Apple-inspired UI (Bootstrap 5 only)
- Dark / light mode toggle (saved to the browser)

## Tech Stack

- Python 3.11+
- Flask, Flask-SocketIO (eventlet), Flask-SQLAlchemy, Flask-Login
- SQLite (file-based, zero setup)
- Bootstrap 5 (via CDN)
- Vanilla JavaScript
- Socket.IO client 4.7.5 (compatible with Flask-SocketIO 5.x)

## Setup

1. Create and activate a virtual environment:

   ```bash
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the app:

   ```bash
   python app.py
   ```

4. Open your browser at `http://localhost:5000`, register two different
   accounts (e.g. in a second tab or incognito window), and start chatting.

The SQLite database (`chat.db`) and the `general` / `technology` / `random`
rooms are created automatically on first run.

## Project Structure

```
chatspace/
│
├── app.py               # App factory, all HTTP routes
├── sockets.py            # All Flask-SocketIO event handlers
├── models.py              # User, Room, RoomMember, Message, ReadStatus
├── helpers.py              # Shared query helpers (unread counts, etc.)
├── config.py                # App configuration
├── extensions.py              # Shared db / socketio / login_manager instances
├── requirements.txt
├── README.md
├── .gitignore
│
├── static/
│   ├── css/style.css      # Light + dark theme design system
│   ├── js/
│   │   ├── theme.js        # Dark/light toggle
│   │   ├── dashboard.js      # Live presence + unread badges on dashboard
│   │   └── chat.js            # Messaging, typing, uploads, emoji picker
│   └── uploads/             # Uploaded images/files land here
│
└── templates/
    ├── base.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    └── chat_room.html       # Shared UI for both public and private chats
```

## How private messaging works

Every conversation — public or private — is stored as a row in the `rooms`
table. A DM between two users gets a deterministic name (`dm-<id1>-<id2>`)
and two `room_members` rows, so all the same Socket.IO join/leave/typing/
message logic works for both room types.

## Notes

- Passwords are hashed with Werkzeug's `generate_password_hash` — never
  stored in plain text.
- Unread badges update live over Socket.IO while the dashboard is open, and
  are also recalculated from the database on every page load.
- No external JS frameworks are used — only Bootstrap 5 CSS/JS and vanilla
  JavaScript, per the project requirements.
