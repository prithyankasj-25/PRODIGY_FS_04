from datetime import datetime

from flask import request
from flask_login import current_user
from flask_socketio import join_room, leave_room, emit

from extensions import socketio, db
from models import Room, RoomMember, Message, User
from helpers import update_read_status

# sid -> {"user_id": int, "room": str or None}
connected_sids = {}
# user_id -> set of sids (a user may have multiple tabs open)
user_sids = {}


def _set_online(user_id, online):
    user = User.query.get(user_id)
    if user and user.is_online != online:
        user.is_online = online
        db.session.commit()


@socketio.on("connect")
def handle_connect():
    if not current_user.is_authenticated:
        return False  # reject unauthenticated socket connections

    connected_sids[request.sid] = {"user_id": current_user.id, "room": None}
    user_sids.setdefault(current_user.id, set()).add(request.sid)

    join_room(f"user_{current_user.id}")  # personal room for direct notifications
    join_room("lobby")  # broadcast room for public-room activity + presence

    was_offline = not current_user.is_online
    _set_online(current_user.id, True)
    if was_offline:
        emit(
            "presence",
            {"user_id": current_user.id, "username": current_user.username, "online": True},
            room="lobby",
        )


@socketio.on("disconnect")
def handle_disconnect():
    info = connected_sids.pop(request.sid, None)
    if not info:
        return

    user_id = info["user_id"]
    active_room = info["room"]

    sids = user_sids.get(user_id)
    if sids:
        sids.discard(request.sid)
        if not sids:
            user_sids.pop(user_id, None)
            _set_online(user_id, False)
            user = User.query.get(user_id)
            if user:
                emit(
                    "presence",
                    {"user_id": user_id, "username": user.username, "online": False},
                    room="lobby",
                )

    if active_room:
        user = User.query.get(user_id)
        if user:
            emit(
                "status",
                {"msg": f"{user.username} left the chat", "timestamp": datetime.now().strftime("%H:%M")},
                room=active_room,
            )


@socketio.on("join")
def handle_join(data):
    if not current_user.is_authenticated:
        return
    room_name = (data or {}).get("room")
    room = Room.query.filter_by(name=room_name).first()
    if not room:
        return

    if room.is_private:
        is_member = RoomMember.query.filter_by(room_id=room.id, user_id=current_user.id).first()
        if not is_member:
            return  # not authorized for this private room

    join_room(room_name)
    if request.sid in connected_sids:
        connected_sids[request.sid]["room"] = room_name

    emit(
        "status",
        {"msg": f"{current_user.username} joined the chat", "timestamp": datetime.now().strftime("%H:%M")},
        room=room_name,
    )
    update_read_status(current_user.id, room.id)


@socketio.on("leave")
def handle_leave(data):
    if not current_user.is_authenticated:
        return
    room_name = (data or {}).get("room")
    if not room_name:
        return
    leave_room(room_name)
    if request.sid in connected_sids:
        connected_sids[request.sid]["room"] = None
    emit(
        "status",
        {"msg": f"{current_user.username} left the chat", "timestamp": datetime.now().strftime("%H:%M")},
        room=room_name,
    )


@socketio.on("message")
def handle_message(data):
    if not current_user.is_authenticated:
        return
    room_name = (data or {}).get("room")
    text = ((data or {}).get("text") or "").strip()
    msg_type = (data or {}).get("msg_type", "text")
    file_url = (data or {}).get("file_url")

    if not text and not file_url:
        return

    room = Room.query.filter_by(name=room_name).first()
    if not room:
        return

    if room.is_private:
        is_member = RoomMember.query.filter_by(room_id=room.id, user_id=current_user.id).first()
        if not is_member:
            return

    if len(text) > 2000:
        text = text[:2000]

    msg = Message(
        room_id=room.id,
        sender_id=current_user.id,
        content=text,
        msg_type=msg_type,
        file_url=file_url,
        timestamp=datetime.utcnow(),
    )
    db.session.add(msg)
    db.session.commit()
    update_read_status(current_user.id, room.id)

    payload = {
        "username": current_user.username,
        "user_id": current_user.id,
        "text": text,
        "msg_type": msg_type,
        "file_url": file_url,
        "timestamp": msg.timestamp.strftime("%H:%M"),
        "room": room_name,
    }
    emit("message", payload, room=room_name)

    # live unread-badge notifications
    if room.is_private:
        members = RoomMember.query.filter_by(room_id=room.id).all()
        for member in members:
            if member.user_id != current_user.id:
                emit(
                    "room_activity",
                    {"room": room_name, "is_private": True},
                    room=f"user_{member.user_id}",
                )
    else:
        emit(
            "room_activity",
            {"room": room_name, "is_private": False},
            room="lobby",
            include_self=False,
        )


@socketio.on("typing")
def handle_typing(data):
    if not current_user.is_authenticated:
        return
    room_name = (data or {}).get("room")
    if not room_name:
        return
    emit(
        "typing",
        {"username": current_user.username, "is_typing": bool((data or {}).get("is_typing"))},
        room=room_name,
        include_self=False,
    )
