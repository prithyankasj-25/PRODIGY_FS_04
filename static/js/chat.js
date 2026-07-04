document.addEventListener("DOMContentLoaded", function () {
    const configEl = document.getElementById("chatConfig");
    const roomName = configEl.getAttribute("data-room");
    const username = configEl.getAttribute("data-username");
    const currentUserId = parseInt(configEl.getAttribute("data-user-id"), 10);
    const otherUserIdRaw = configEl.getAttribute("data-other-user-id");
    const otherUserId = otherUserIdRaw ? parseInt(otherUserIdRaw, 10) : null;
    const history = JSON.parse(configEl.getAttribute("data-history") || "[]");

    const socket = io();

    const chatMessages = document.getElementById("chatMessages");
    const messageForm = document.getElementById("messageForm");
    const messageInput = document.getElementById("messageInput");
    const typingIndicator = document.getElementById("typingIndicator");
    const emojiBtn = document.getElementById("emojiBtn");
    const emojiPicker = document.getElementById("emojiPicker");
    const attachBtn = document.getElementById("attachBtn");
    const fileInput = document.getElementById("fileInput");
    const uploadStatus = document.getElementById("uploadStatus");
    const otherUserDot = document.getElementById("otherUserDot");
    const otherUserStatus = document.getElementById("otherUserStatus");

    let typingTimeout = null;
    let isTyping = false;

    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str || "";
        return div.innerHTML;
    }

    function renderBubbleContent(data) {
        if (data.msg_type === "image" && data.file_url) {
            const caption = data.text && data.text !== data.file_url ? `<div>${escapeHtml(data.text)}</div>` : "";
            return `${caption}<img class="chat-image" src="${data.file_url}" alt="shared image">`;
        }
        if (data.msg_type === "file" && data.file_url) {
            return `<a class="file-attachment" href="${data.file_url}" target="_blank" rel="noopener">📎 ${escapeHtml(data.text)}</a>`;
        }
        return escapeHtml(data.text);
    }

    function appendMessage(data) {
        const isOwn = data.user_id === currentUserId;
        const row = document.createElement("div");
        row.className = "message-row " + (isOwn ? "own" : "other");

        const senderLabel = !isOwn ? `<div class="message-sender">${escapeHtml(data.username)}</div>` : "";

        row.innerHTML = `
            ${senderLabel}
            <div class="message-bubble">${renderBubbleContent(data)}</div>
            <div class="message-time">${data.timestamp}</div>
        `;
        chatMessages.appendChild(row);
        scrollToBottom();
    }

    function appendStatus(msg, timestamp) {
        const div = document.createElement("div");
        div.className = "status-message";
        div.textContent = `${msg} · ${timestamp}`;
        chatMessages.appendChild(div);
        scrollToBottom();
    }

    // Render existing history on page load
    history.forEach(appendMessage);
    scrollToBottom();

    socket.on("connect", function () {
        socket.emit("join", { room: roomName });
    });

    socket.on("message", function (data) {
        if (data.room !== roomName) return;
        appendMessage(data);
    });

    socket.on("status", function (data) {
        appendStatus(data.msg, data.timestamp);
    });

    socket.on("typing", function (data) {
        typingIndicator.textContent = data.is_typing ? `${data.username} is typing...` : "";
    });

    if (otherUserId) {
        socket.on("presence", function (data) {
            if (data.user_id !== otherUserId) return;
            if (otherUserDot) {
                otherUserDot.classList.toggle("online", data.online);
                otherUserDot.classList.toggle("offline", !data.online);
            }
            if (otherUserStatus) {
                otherUserStatus.textContent = data.online ? "Online" : "Offline";
            }
        });
    }

    messageForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const text = messageInput.value.trim();
        if (!text) return;

        socket.emit("message", { room: roomName, text: text, msg_type: "text" });
        messageInput.value = "";
        stopTyping();
        emojiPicker.classList.remove("show");
    });

    function stopTyping() {
        if (isTyping) {
            isTyping = false;
            socket.emit("typing", { room: roomName, is_typing: false });
        }
        clearTimeout(typingTimeout);
    }

    messageInput.addEventListener("input", function () {
        if (!isTyping) {
            isTyping = true;
            socket.emit("typing", { room: roomName, is_typing: true });
        }
        clearTimeout(typingTimeout);
        typingTimeout = setTimeout(stopTyping, 1500);
    });

    emojiBtn.addEventListener("click", function () {
        emojiPicker.classList.toggle("show");
    });

    emojiPicker.addEventListener("click", function (e) {
        if (e.target.tagName === "SPAN") {
            messageInput.value += e.target.textContent;
            messageInput.focus();
        }
    });

    document.addEventListener("click", function (e) {
        if (!emojiPicker.contains(e.target) && e.target !== emojiBtn) {
            emojiPicker.classList.remove("show");
        }
    });

    // ---- File / image upload ----
    attachBtn.addEventListener("click", function () {
        fileInput.click();
    });

    fileInput.addEventListener("change", function () {
        const file = fileInput.files[0];
        if (!file) return;

        if (file.size > 10 * 1024 * 1024) {
            uploadStatus.textContent = "File is too large. Maximum size is 10 MB.";
            fileInput.value = "";
            return;
        }

        const formData = new FormData();
        formData.append("file", file);
        uploadStatus.textContent = `Uploading ${file.name}...`;

        fetch("/upload", { method: "POST", body: formData })
            .then(function (res) {
                return res.json().then(function (data) {
                    if (!res.ok) throw new Error(data.error || "Upload failed.");
                    return data;
                });
            })
            .then(function (data) {
                uploadStatus.textContent = "";
                socket.emit("message", {
                    room: roomName,
                    text: data.filename,
                    msg_type: data.msg_type,
                    file_url: data.file_url,
                });
            })
            .catch(function (err) {
                uploadStatus.textContent = err.message || "Upload failed.";
            })
            .finally(function () {
                fileInput.value = "";
            });
    });

    window.addEventListener("beforeunload", function () {
        socket.emit("leave", { room: roomName });
    });
});
