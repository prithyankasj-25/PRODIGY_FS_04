from datetime import datetime

from extensions import db
from models import Message, ReadStatus, RoomMember, User


def get_unread_count(user, room):
    """Number of messages in `room` the user hasn't seen yet."""
    rs = ReadStatus.query.filter_by(user_id=user.id, room_id=room.id).first()
    baseline = rs.last_read_at if rs else max(room.created_at, user.created_at)
    return (
        Message.query.filter(
            Message.room_id == room.id,
            Message.timestamp > baseline,
            Message.sender_id != user.id,
        ).count()
    )


def get_other_member(room, user_id):
    """For a private (1-to-1) room, return the other participant's User row."""
    member = (
        RoomMember.query.filter(RoomMember.room_id == room.id, RoomMember.user_id != user_id)
        .first()
    )
    return User.query.get(member.user_id) if member else None


def update_read_status(user_id, room_id):
    rs = ReadStatus.query.filter_by(user_id=user_id, room_id=room_id).first()
    now = datetime.utcnow()
    if not rs:
        rs = ReadStatus(user_id=user_id, room_id=room_id, last_read_at=now)
        db.session.add(rs)
    else:
        rs.last_read_at = now
    db.session.commit()
