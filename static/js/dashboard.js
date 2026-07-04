document.addEventListener("DOMContentLoaded", function () {
    const socket = io();

    socket.on("presence", function (data) {
        const dots = document.querySelectorAll(`[data-user-dot="${data.user_id}"]`);
        dots.forEach(function (dot) {
            dot.classList.toggle("online", data.online);
            dot.classList.toggle("offline", !data.online);
        });
        const statusEl = document.getElementById("otherUserStatus");
        if (statusEl && data.user_id) {
            statusEl.textContent = data.online ? "Online" : "Offline";
        }
    });

    socket.on("room_activity", function (data) {
        const badge = document.querySelector(`[data-room-badge="${data.room}"]`);
        if (!badge) return;
        const current = parseInt(badge.textContent || "0", 10) || 0;
        badge.textContent = current + 1;
        badge.classList.remove("d-none");
    });
});
