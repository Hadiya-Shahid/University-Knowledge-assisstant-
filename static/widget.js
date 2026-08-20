(function() {
    // 1. Read configuration or fall back to defaults
    const config = window.DUKE_CHATBOT_CONFIG || {};
    const apiHost = config.apiHost || "http://localhost:8000";
    
    // 2. Create the host element for Shadow DOM (isolates stylesheet from parent webpage)
    const widgetHost = document.createElement("div");
    widgetHost.id = "duke-chatbot-widget-container";
    document.body.appendChild(widgetHost);
    
    const shadowRoot = widgetHost.attachShadow({ mode: "open" });
    
    // 3. Inject CSS styles into the Shadow DOM
    const style = document.createElement("style");
    style.textContent = `
        :host {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            color: #E2E8F0;
        }
        
        /* Floating Trigger Button */
        .chat-trigger {
            position: fixed;
            bottom: 30px;
            right: 30px;
            width: 60px;
            height: 60px;
            border-radius: 50%;
            background: linear-gradient(135deg, #003087, #00539B);
            box-shadow: 0 8px 24px rgba(0, 48, 135, 0.4);
            cursor: pointer;
            z-index: 99999;
            display: flex;
            align-items: center;
            justify-content: center;
            border: 2px solid rgba(255, 255, 255, 0.1);
            transition: all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
            animation: pulse 2s infinite;
        }
        
        .chat-trigger:hover {
            transform: scale(1.08) rotate(5deg);
            box-shadow: 0 10px 30px rgba(0, 48, 135, 0.6);
        }
        
        .chat-trigger svg {
            width: 28px;
            height: 28px;
            fill: none;
            stroke: white;
            stroke-width: 2.2;
        }

        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 rgba(0, 48, 135, 0.5); }
            70% { box-shadow: 0 0 0 15px rgba(0, 48, 135, 0); }
            100% { box-shadow: 0 0 0 0 rgba(0, 48, 135, 0); }
        }
        
        /* Chat Panel Container */
        .chat-panel {
            position: fixed;
            bottom: 105px;
            right: 30px;
            width: 380px;
            height: 520px;
            max-height: calc(100vh - 140px);
            max-width: calc(100vw - 60px);
            background: rgba(11, 15, 25, 0.96);
            backdrop-filter: blur(20px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 16px;
            box-shadow: 0 12px 40px rgba(0, 0, 0, 0.6);
            display: flex;
            flex-direction: column;
            overflow: hidden;
            z-index: 99998;
            opacity: 0;
            transform: translateY(30px) scale(0.95);
            pointer-events: none;
            transition: all 0.3s cubic-bezier(0.165, 0.84, 0.44, 1);
        }
        
        .chat-panel.active {
            opacity: 1;
            transform: translateY(0) scale(1);
            pointer-events: all;
        }
        
        /* Header Block */
        .chat-header {
            background: linear-gradient(135deg, #001A4E, #003087);
            padding: 1.1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }
        
        .header-info {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .avatar {
            width: 36px;
            height: 36px;
            border-radius: 8px;
            background: rgba(255, 255, 255, 0.1);
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 1.2rem;
            color: white;
            border: 1px solid rgba(255, 255, 255, 0.15);
        }
        
        .title-group h4 {
            margin: 0;
            font-size: 0.95rem;
            font-weight: 600;
            color: white;
        }
        
        .title-group p {
            margin: 2px 0 0 0;
            font-size: 0.72rem;
            color: #94A3B8;
        }
        
        .close-btn {
            background: transparent;
            border: none;
            color: #94A3B8;
            cursor: pointer;
            padding: 4px;
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }
        
        .close-btn:hover {
            color: white;
            background: rgba(255, 255, 255, 0.08);
        }
        
        .close-btn svg {
            width: 20px;
            height: 20px;
            fill: none;
            stroke: currentColor;
            stroke-width: 2;
        }
        
        /* Message Area */
        .chat-body {
            flex: 1;
            overflow-y: auto;
            padding: 1.25rem;
            display: flex;
            flex-direction: column;
            gap: 1rem;
        }
        
        .msg {
            max-width: 85%;
            padding: 0.75rem 1rem;
            border-radius: 12px;
            font-size: 0.88rem;
            line-height: 1.45;
            animation: slideIn 0.25s ease;
        }
        
        @keyframes slideIn {
            from { opacity: 0; transform: translateY(5px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .msg.bot {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.04);
            color: #E2E8F0;
            border-bottom-left-radius: 2px;
            align-self: flex-start;
        }
        
        .msg.user {
            background: linear-gradient(135deg, #003087, rgba(0, 48, 135, 0.7));
            border: 1px solid rgba(255, 255, 255, 0.1);
            color: white;
            border-bottom-right-radius: 2px;
            align-self: flex-end;
        }

        .msg p {
            margin: 0 0 6px 0;
        }
        .msg p:last-child {
            margin: 0;
        }
        .msg ul, .msg ol {
            margin: 0 0 6px 1.2rem;
            padding: 0;
        }
        .msg li {
            margin-bottom: 2px;
        }
        .msg a {
            color: #60A5FA;
            text-decoration: underline;
            font-weight: 500;
        }
        .msg a:hover {
            color: #93C5FD;
        }
        
        .sources-box {
            margin-top: 6px;
            border-top: 1px solid rgba(255, 255, 255, 0.08);
            padding-top: 4px;
            font-size: 0.72rem;
        }
        .sources-lbl {
            color: #94A3B8;
            font-weight: 600;
            margin-bottom: 3px;
        }
        .sources-tags {
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
        }
        .sources-tags a {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 3px;
            padding: 1px 4px;
            color: #93C5FD;
            text-decoration: none;
            display: inline-block;
            transition: all 0.15s;
        }
        .sources-tags a:hover {
            background: rgba(96, 165, 250, 0.1);
            color: white;
        }

        .msg.err {
            background: rgba(239, 68, 68, 0.08);
            border: 1px solid rgba(239, 68, 68, 0.2);
            color: #FCA5A5;
            align-self: center;
            font-size: 0.78rem;
            max-width: 95%;
            text-align: center;
        }
        
        /* Footer Input Block */
        .chat-footer {
            padding: 0.75rem 1rem 1.1rem 1rem;
            border-top: 1px solid rgba(255, 255, 255, 0.05);
            background: rgba(0, 0, 0, 0.1);
        }
        
        .input-bar {
            display: flex;
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 10px;
            padding: 4px 6px;
            align-items: center;
            transition: border-color 0.2s;
        }
        
        .input-bar:focus-within {
            border-color: #00539B;
            box-shadow: 0 0 8px rgba(0, 83, 155, 0.3);
        }
        
        .text-input {
            flex: 1;
            background: transparent;
            border: none;
            color: white;
            outline: none;
            padding: 8px 6px;
            font-size: 0.85rem;
            font-family: inherit;
            resize: none;
            height: 34px;
            max-height: 80px;
            line-height: 1.4;
        }
        
        .text-input::placeholder {
            color: #64748B;
        }
        
        .send-btn {
            width: 32px;
            height: 32px;
            border-radius: 6px;
            background: #003087;
            color: white;
            border: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: background 0.2s;
        }
        
        .send-btn:hover {
            background: #00539B;
        }
        
        .send-btn svg {
            width: 14px;
            height: 14px;
            fill: none;
            stroke: currentColor;
            stroke-width: 2.2;
        }
        
        /* Typing indicator inside widget */
        .typing {
            display: flex;
            gap: 4px;
            padding: 6px 10px;
            align-items: center;
            justify-content: center;
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.04);
            border-radius: 12px;
            border-bottom-left-radius: 2px;
            align-self: flex-start;
        }
        
        .dot {
            width: 5px;
            height: 5px;
            background: #64748B;
            border-radius: 50%;
            animation: wave 1.4s infinite ease-in-out both;
        }
        
        .dot:nth-child(1) { animation-delay: -0.32s; }
        .dot:nth-child(2) { animation-delay: -0.16s; }
        
        @keyframes wave {
            0%, 80%, 100% { transform: scale(0.3); }
            40% { transform: scale(1); }
        }
    `;
    shadowRoot.appendChild(style);
    
    // 4. Create widget HTML structure
    const widgetMarkup = document.createElement("div");
    widgetMarkup.innerHTML = `
        <div class="chat-trigger" id="widget-trigger-btn">
            <svg viewBox="0 0 24 24">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
            </svg>
        </div>
        
        <div class="chat-panel" id="widget-chat-panel">
            <div class="chat-header">
                <div class="header-info">
                    <div class="avatar">D</div>
                    <div class="title-group">
                        <h4>Duke Official Assistant</h4>
                        <p>RAG AI Knowledge Base</p>
                    </div>
                </div>
                <button class="close-btn" id="widget-close-btn">
                    <svg viewBox="0 0 24 24">
                        <line x1="18" y1="6" x2="6" y2="18"></line>
                        <line x1="6" y1="6" x2="18" y2="18"></line>
                    </svg>
                </button>
            </div>
            <div class="chat-body" id="widget-chat-body">
                <div class="msg bot">
                    <p>Hello! I am the official Duke University Virtual Assistant.</p>
                    <p>Ask me anything regarding academic programs, admissions, or campus services at Duke.</p>
                </div>
            </div>
            <div class="chat-footer">
                <div class="input-bar">
                    <textarea class="text-input" id="widget-text-input" placeholder="Ask a question about Duke..."></textarea>
                    <button class="send-btn" id="widget-send-btn">
                        <svg viewBox="0 0 24 24">
                            <line x1="22" y1="2" x2="11" y2="13"></line>
                            <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
                        </svg>
                    </button>
                </div>
            </div>
        </div>
    `;
    shadowRoot.appendChild(widgetMarkup);
    
    // 5. Gather elements from Shadow DOM
    const triggerBtn = shadowRoot.getElementById("widget-trigger-btn");
    const chatPanel = shadowRoot.getElementById("widget-chat-panel");
    const closeBtn = shadowRoot.getElementById("widget-close-btn");
    const chatBody = shadowRoot.getElementById("widget-chat-body");
    const textInput = shadowRoot.getElementById("widget-text-input");
    const sendBtn = shadowRoot.getElementById("widget-send-btn");
    
    // 6. Hook up UI events
    triggerBtn.addEventListener("click", () => {
        chatPanel.classList.add("active");
        triggerBtn.style.display = "none";
        setTimeout(() => textInput.focus(), 150);
    });
    
    closeBtn.addEventListener("click", () => {
        chatPanel.classList.remove("active");
        setTimeout(() => triggerBtn.style.display = "flex", 300);
    });
    
    sendBtn.addEventListener("click", sendMessage);
    
    textInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    // 7. Core Functions
    async function sendMessage() {
        const query = textInput.value.trim();
        if (!query) return;
        
        textInput.value = "";
        
        // Append user msg
        appendMessage(query, "user");
        
        // Append typing indicator
        const typingEl = document.createElement("div");
        typingEl.className = "typing";
        typingEl.innerHTML = '<div class="dot"></div><div class="dot"></div><div class="dot"></div>';
        chatBody.appendChild(typingEl);
        chatBody.scrollTop = chatBody.scrollHeight;
        
        try {
            const response = await fetch(`${apiHost}/api/query`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ query: query })
            });
            
            typingEl.remove();
            
            if (response.ok) {
                const data = await response.json();
                appendMessage(data.answer, "bot", data.sources);
            } else {
                const err = await response.json();
                appendError(`Error: ${err.detail || "Unable to retrieve response."}`);
            }
        } catch (err) {
            typingEl.remove();
            appendError("Connection error. Ensure chatbot API backend is online.");
            console.error("Widget fetch failure:", err);
        }
    }
    
    function appendMessage(text, sender, sources = []) {
        const msgEl = document.createElement("div");
        msgEl.className = `msg ${sender}`;
        
        // Format markdown hyperlinks and items
        let formattedText = formatMarkdown(text);
        msgEl.innerHTML = `<div>${formattedText}</div>`;
        
        // Add sources if available
        if (sources && sources.length > 0) {
            const sourcesBox = document.createElement("div");
            sourcesBox.className = "sources-box";
            sourcesBox.innerHTML = '<div class="sources-lbl">Sources:</div>';
            
            const tagsDiv = document.createElement("div");
            tagsDiv.className = "sources-tags";
            
            sources.forEach(src => {
                const link = document.createElement("a");
                link.href = src.url;
                link.target = "_blank";
                link.innerText = src.title;
                tagsDiv.appendChild(link);
            });
            
            sourcesBox.appendChild(tagsDiv);
            msgEl.appendChild(sourcesBox);
        }
        
        chatBody.appendChild(msgEl);
        chatBody.scrollTop = chatBody.scrollHeight;
    }
    
    function appendError(text) {
        const msgEl = document.createElement("div");
        msgEl.className = "msg err";
        msgEl.innerText = text;
        chatBody.appendChild(msgEl);
        chatBody.scrollTop = chatBody.scrollHeight;
    }
    
    function formatMarkdown(text) {
        // Treat model output as text first; only the markdown patterns below
        // are intentionally converted into HTML.
        const escapeHtml = (value) => value.replace(/[&<>"']/g, (char) => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            "\"": "&quot;",
            "'": "&#039;"
        }[char]));

        // Parse bold text **bold**
        let html = escapeHtml(text).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

        // Parse markdown links [Title](URL)
        html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s\)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
        
        // Parse bullet lines
        html = html.replace(/^\s*[\*\-]\s+(.+)$/gm, '<li>$1</li>');
        html = html.replace(/(<li>.*?<\/li>)(?:\s*(<li>.*?<\/li>))*/g, (match) => `<ul>${match}</ul>`); // wrap list elements cleanly
        
        // Split paragraphs
        const paragraphs = html.split('\n\n');
        html = paragraphs.map(p => {
            if (p.trim().startsWith('<ul>') || p.trim().startsWith('<li>')) return p;
            return `<p>${p.trim().replace(/\n/g, '<br>')}</p>`;
        }).join('');
        
        return html;
    }
})();
