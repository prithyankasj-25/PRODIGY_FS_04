import os
import uuid

from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename

from config import Config
from extensions import db, socketio, login_manager
from models import User, Room, RoomMember, Message
from helpers import get_unread_count, get_other_member, update_read_status


def allowed_file(filename, allowed_extensions):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in allowed_extensions
    )


def seed_default_rooms(app):
    for name in app.config["DEFAULT_ROOMS"]:
        if not Room.query.filter_by(name=name).first():
            db.session.add(Room(name=name, is_private=False, created_by=None))
    db.session.commit()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Please log in to continue."
    socketio.init_app(app, async_mode="threading", cors_allowed_origins="*")

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # ---------- Auth routes ----------

    @app.route("/")
    def home():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")

            if not username or not password:
                return render_template("register.html", error="Username and password are required.")
            if not (3 <= len(username) <= 20):
                return render_template("register.html", error="Username must be 3-20 characters.")
            if not username.replace("_", "").isalnum():
                return render_template("register.html", error="Username can only contain letters, numbers, and underscores.")
            if len(password) < 6:
                return render_template("register.html", error="Password must be at least 6 characters.")
            if password != confirm:
                return render_template("register.html", error="Passwords do not match.")
            if User.query.filter_by(username=username).first():
                return render_template("register.html", error="That username is already taken.")

            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            login_user(user)
            return redirect(url_for("dashboard"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = User.query.filter_by(username=username).first()

            if user and user.check_password(password):
                login_user(user)
                next_page = request.args.get("next")
                return redirect(next_page or url_for("dashboard"))

            return render_template("login.html", error="Invalid username or password.")

        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("login"))

    # ---------- Dashboard ----------

    @app.route("/dashboard")
    @login_required
    def dashboard():
        public_rooms = Room.query.filter_by(is_private=False).order_by(Room.name).all()
        rooms_data = [
            {"room": r, "unread": get_unread_count(current_user, r)} for r in public_rooms
        ]

        my_private_rooms = (
            db.session.query(Room)
            .join(RoomMember, Room.id == RoomMember.room_id)
            .filter(Room.is_private.is_(True), RoomMember.user_id == current_user.id)
            .all()
        )
        private_data = []
        for r in my_private_rooms:
            other = get_other_member(r, current_user.id)
            if other:
                private_data.append(
                    {"room": r, "other_user": other, "unread": get_unread_count(current_user, r)}
                )
        private_data.sort(key=lambda d: d["other_user"].username.lower())

        other_users = User.query.filter(User.id != current_user.id).order_by(User.username).all()

        return render_template(
            "dashboard.html",
            rooms=rooms_data,
            private_chats=private_data,
            users=other_users,
        )

    @app.route("/room/create", methods=["POST"])
    @login_required
    def create_room():
        raw_name = request.form.get("room_name", "").strip()
        if not raw_name:
            flash("Room name cannot be empty.", "error")
            return redirect(url_for("dashboard"))

        name = "-".join(raw_name.lower().split())[:30]
        if not name.replace("-", "").isalnum():
            flash("Room names can only contain letters, numbers, and spaces.", "error")
            return redirect(url_for("dashboard"))

        if Room.query.filter_by(name=name).first():
            flash("A room with that name already exists.", "error")
            return redirect(url_for("dashboard"))

        room = Room(name=name, is_private=False, created_by=current_user.id)
        db.session.add(room)
        db.session.commit()
        return redirect(url_for("view_room", room_name=name))

    # ---------- Chat rooms ----------

    @app.route("/room/<room_name>")
    @login_required
    def view_room(room_name):
        room = Room.query.filter_by(name=room_name).first_or_404()
        other_user = None

        if room.is_private:
            is_member = RoomMember.query.filter_by(room_id=room.id, user_id=current_user.id).first()
            if not is_member:
                flash("You do not have access to that conversation.", "error")
                return redirect(url_for("dashboard"))
            other_user = get_other_member(room, current_user.id)

        history = (
            Message.query.filter_by(room_id=room.id)
            .order_by(Message.timestamp.asc())
            .limit(150)
            .all()
        )
        history_data = []
        for m in history:
            sender = User.query.get(m.sender_id)
            history_data.append(
                {
                    "username": sender.username if sender else "Unknown",
                    "user_id": m.sender_id,
                    "text": m.content,
                    "msg_type": m.msg_type,
                    "file_url": m.file_url,
                    "timestamp": m.timestamp.strftime("%H:%M"),
                }
            )

        update_read_status(current_user.id, room.id)

        return render_template(
            "chat_room.html",
            room=room,
            other_user=other_user,
            history=history_data,
        )

    @app.route("/private/<username>")
    @login_required
    def start_private(username):
        target = User.query.filter_by(username=username).first_or_404()
        if target.id == current_user.id:
            flash("You cannot message yourself.", "error")
            return redirect(url_for("dashboard"))

        a, b = sorted([current_user.id, target.id])
        room_name = f"dm-{a}-{b}"
        room = Room.query.filter_by(name=room_name).first()

        if not room:
            room = Room(name=room_name, is_private=True, created_by=current_user.id)
            db.session.add(room)
            db.session.commit()
            db.session.add(RoomMember(room_id=room.id, user_id=a))
            db.session.add(RoomMember(room_id=room.id, user_id=b))
            db.session.commit()

        return redirect(url_for("view_room", room_name=room_name))

    # ---------- File / image upload ----------

    @app.route("/upload", methods=["POST"])
    @login_required
    def upload_file():
        if "file" not in request.files:
            return jsonify({"error": "No file part in the request."}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No file selected."}), 400

        if not allowed_file(file.filename, app.config["ALLOWED_EXTENSIONS"]):
            return jsonify({"error": "That file type is not allowed."}), 400

        filename = secure_filename(file.filename)
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
        file.save(filepath)

        file_url = url_for("static", filename=f"uploads/{unique_name}")
        ext = filename.rsplit(".", 1)[1].lower()
        msg_type = "image" if ext in {"png", "jpg", "jpeg", "gif", "webp"} else "file"

        return jsonify({"file_url": file_url, "filename": filename, "msg_type": msg_type})

    @app.errorhandler(413)
    def file_too_large(e):
        return jsonify({"error": "File is too large. Maximum size is 10 MB."}), 413

    with app.app_context():
        db.create_all()
        seed_default_rooms(app)

    import sockets  # noqa: F401  (registers Socket.IO event handlers)

    return app


app = create_app()

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)