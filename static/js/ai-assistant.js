/* AI 助手交互逻辑 */
(function () {
    "use strict";

    var toggle = document.getElementById("ai-toggle");
    var panel = document.getElementById("ai-panel");
    var closeBtn = document.getElementById("ai-close");
    var form = document.getElementById("ai-form");
    var input = document.getElementById("ai-input");
    var messages = document.getElementById("ai-messages");
    var suggestions = document.getElementById("ai-suggestions");
    var chips = suggestions ? suggestions.querySelectorAll(".ai-chip") : [];
    var newChatBtn = document.getElementById("ai-new-chat");

    /* 会话 ID */
    var sessionId = null;
    function getSessionId() {
        if (!sessionId) {
            sessionId = "sess_" + Date.now() + "_" + Math.random().toString(36).substr(2, 9);
        }
        return sessionId;
    }

    /* 清空消息区（保留欢迎语） */
    function clearMessages() {
        while (messages.children.length > 1) {
            messages.removeChild(messages.lastChild);
        }
    }

    /* 开始新对话 */
    function newConversation() {
        var sid = getSessionId();
        fetch("/api/ai/clear", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ session_id: sid }),
        }).catch(function(){});
        sessionId = "sess_" + Date.now() + "_" + Math.random().toString(36).substr(2, 9);
        clearMessages();
        if (suggestions) suggestions.style.display = "flex";
    }

    /* 切换聊天窗口 */
    function openPanel() {
        panel.classList.remove("hidden");
        toggle.classList.add("active");
        if (input) input.focus();
    }

    function closePanel() {
        panel.classList.add("hidden");
        toggle.classList.remove("active");
    }

    if (toggle) toggle.addEventListener("click", openPanel);
    if (closeBtn) closeBtn.addEventListener("click", closePanel);
    if (newChatBtn) newChatBtn.addEventListener("click", function(e) {
        e.stopPropagation();
        newConversation();
    });

    /* 移动端下拉关闭手势 */
    var touchStartY = 0;
    var touchMoved = false;
    if (panel) {
        panel.addEventListener("touchstart", function(e) {
            if (e.target.closest("button") || e.target.closest("input") || e.target.closest("a")) return;
            touchStartY = e.touches[0].clientY;
            touchMoved = false;
        }, { passive: true });
        panel.addEventListener("touchmove", function(e) {
            var deltaY = e.touches[0].clientY - touchStartY;
            if (deltaY > 30 && panel.scrollTop <= 0 && !touchMoved) {
                touchMoved = true;
                panel.style.transform = "translateY(" + Math.min(deltaY - 30, 80) + "px)";
                panel.style.transition = "none";
            }
        }, { passive: true });
        panel.addEventListener("touchend", function(e) {
            if (!touchMoved) return;
            panel.style.transform = "";
            panel.style.transition = "opacity .25s ease,transform .25s ease";
            var deltaY = (e.changedTouches ? e.changedTouches[0].clientY : touchStartY) - touchStartY;
            if (panel.scrollTop <= 0 && deltaY > 60) {
                closePanel();
            }
        });
    }

    /* 快捷建议按钮 */
    chips.forEach(function (chip) {
        chip.addEventListener("click", function () {
            var msg = chip.getAttribute("data-msg");
            if (msg) sendChat(msg);
        });
    });

    /* 添加消息气泡 */
    function addMessage(text, isUser) {
        var row = document.createElement("div");
        row.className = "ai-msg " + (isUser ? "ai-msg-user" : "ai-msg-bot");

        var bubble = document.createElement("div");
        bubble.className = "ai-bubble";

        // 简单的 Markdown 渲染：加粗、链接、换行
        var html = escapeHtml(text);
        html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
        html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
        html = html.replace(/\n/g, "<br>");
        bubble.innerHTML = html;

        row.appendChild(bubble);
        messages.appendChild(row);
        messages.scrollTop = messages.scrollHeight;
    }

    function escapeHtml(str) {
        var div = document.createElement("div");
        div.appendChild(document.createTextNode(str));
        return div.innerHTML;
    }

    /* 添加房源卡片 */
    function addListingCards(listings) {
        if (!listings || listings.length === 0) return;
        var row = document.createElement("div");
        row.className = "ai-msg ai-msg-bot ai-listing-cards";

        var container = document.createElement("div");
        container.className = "ai-cards";

        listings.forEach(function (l) {
            var card = document.createElement("a");
            card.className = "ai-card";
            card.href = l.url;
            card.target = "_blank";
            card.innerHTML =
                '<div class="ai-card-title">' + escapeHtml(l.title) + "</div>" +
                '<div class="ai-card-info">' + escapeHtml(l.region) + " · " + escapeHtml(l.layout) + "</div>" +
                '<div class="ai-card-price">&yen;' + l.rent + "/月</div>";
            container.appendChild(card);
        });

        row.appendChild(container);
        messages.appendChild(row);
        messages.scrollTop = messages.scrollHeight;
    }

    /* 添加加载指示器 */
    function addTypingIndicator() {
        var row = document.createElement("div");
        row.className = "ai-msg ai-msg-bot ai-typing";
        row.id = "ai-typing";
        row.innerHTML = '<div class="ai-bubble"><span class="ai-dot"></span><span class="ai-dot"></span><span class="ai-dot"></span></div>';
        messages.appendChild(row);
        messages.scrollTop = messages.scrollHeight;
    }

    function removeTypingIndicator() {
        var el = document.getElementById("ai-typing");
        if (el) el.remove();
    }

    /* 发送消息 */
    function sendChat(message) {
        if (!message || !message.trim()) return;
        message = message.trim();

        addMessage(message, true);

        // 隐藏建议区
        if (suggestions) suggestions.style.display = "none";

        addTypingIndicator();

        fetch("/api/ai/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: message, session_id: getSessionId() }),
        })
        .then(function (resp) { return resp.json(); })
        .then(function (data) {
            removeTypingIndicator();
            if (data.reply) addMessage(data.reply, false);
            if (data.listings && data.listings.length > 0) {
                addListingCards(data.listings);
            }
        })
        .catch(function () {
            removeTypingIndicator();
            addMessage("抱歉，网络异常，请稍后重试。", false);
        });

        if (input) input.value = "";
    }

    /* 表单提交 */
    if (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            sendChat(input.value);
        });
    }

    /* Enter 发送 */
    if (input) {
        input.addEventListener("keydown", function (e) {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendChat(input.value);
            }
        });
    }
})();
