const chatWindow = document.querySelector("#chatWindow");
const chatForm = document.querySelector("#chatForm");
const chatInput = document.querySelector("#chatInput");
const quizDialog = document.querySelector("#quizDialog");
const quizBody = document.querySelector("#quizBody");
const selectionNoteBtn = document.querySelector("#selectionNoteBtn");
let selectedTutorText = "";

const roadmapWrapper = document.querySelector("#roadmapWrapper");

if (chatWindow || roadmapWrapper) {
    if (chatWindow) {
        hydrateExistingMessages();
        // setupSelectionNotes unified into setupTextSelectionNote();
        setupHeaderScrollHide();
    }
    startInitialLesson();
}

function hydrateExistingMessages() {
    chatWindow?.querySelectorAll(".message").forEach((node) => {
        const role = [...node.classList].find((item) => ["assistant", "user", "system"].includes(item));
        node.innerHTML = renderMessageContent({ role, content: node.textContent || "" });
    });
    renderMathInElementSafe(chatWindow);
}

async function startInitialLesson() {
    setupRoadmapListeners();
    setupRoadmapArrows();
    setupQaChips();
    const isRoadmap = Boolean(document.querySelector("#roadmapWrapper"));
    const hasRoadmapCards = Boolean(document.querySelector(".roadmap-node-card"));
    const hasAssistant = Boolean(chatWindow?.querySelector(".message.assistant"));

    if (isRoadmap && hasRoadmapCards) {
        return;
    }

    if (hasAssistant && !isRoadmap) return;
    if (!isRoadmap) {
        chatWindow?.insertAdjacentHTML(
            "beforeend",
            '<article class="message system" id="lessonLoading">Preparing your customized lesson...</article>'
        );
    }
    try {
        const response = await fetch("/api/lesson/start", { method: "POST" });
        const data = await response.json();
        document.querySelector("#lessonLoading")?.remove();
        if (data.messages && data.messages.length > 0) {
            document.querySelector("#roadmapEmptyGuide")?.remove();
            renderMessages(data.messages);
        }
        if (data.roadmap_data) {
            renderRoadmap(data.roadmap_data, data.current_roadmap_step, data.completed_milestones);
        }
    } catch (err) {
        console.error("Failed to start initial lesson:", err);
    }
    setupQaChips();
}

function scrollToResponseStart(targetRole = "assistant") {
    if (!chatWindow) return;
    const targetMessages = chatWindow.querySelectorAll(`.message.${targetRole}`);
    if (targetMessages.length > 0) {
        const latest = targetMessages[targetMessages.length - 1];
        // Calculate offset so top of response starts right at top of view
        const containerRect = chatWindow.getBoundingClientRect();
        const targetRect = latest.getBoundingClientRect();
        const relativeTop = targetRect.top - containerRect.top + chatWindow.scrollTop;
        chatWindow.scrollTo({
            top: Math.max(relativeTop - 8, 0),
            behavior: "smooth"
        });
        latest.scrollIntoView({ behavior: "smooth", block: "start" });
    }
}

function renderMessages(messages, scrollToResponse = true) {
    if (!chatWindow) return;
    chatWindow.innerHTML = messages
        .map((message) => `<article class="message ${message.role}">${renderMessageContent(message)}</article>`)
        .join("");
    
    lucide.createIcons();
    renderMathInElementSafe(chatWindow);

    if (scrollToResponse) {
        // Place user right at the starting point of the generated response
        setTimeout(() => {
            scrollToResponseStart("assistant");
        }, 60);
    }
}

function renderMessageContent(message) {
    if (message.role === "assistant") {
        return `
            ${formatTutorText(message.content)}
            <div class="message-meta-actions">
                <button type="button" class="msg-action-btn msg-save-note-btn" title="Save this lesson explanation to Quick Notes">
                    <i data-lucide="bookmark-plus"></i>
                    <span>Save to Notes</span>
                </button>
            </div>
        `;
    }
    return escapeHtml(message.content);
}

function formatMathSymbols(expr) {
    if (!expr) return "";
    let s = expr.trim();
    return s
        // Common reaction arrows
        .replace(/\\xrightarrow\[(.*?)\]\{(.*?)\}/g, " ──[$1]($2)──→ ")
        .replace(/\\xrightarrow\{(.*?)\}/g, " ──($1)──→ ")
        .replace(/\\rightarrow|\\to/g, " → ")
        .replace(/\\leftarrow/g, " ← ")
        .replace(/\\leftrightarrow/g, " ↔ ")
        .replace(/\\Rightarrow/g, " ⇒ ")
        .replace(/\\Leftarrow/g, " ⇐ ")
        // Operators & comparisons
        .replace(/\\cdot|\\times/g, " × ")
        .replace(/\\pm/g, " ± ")
        .replace(/\\mp/g, " ∓ ")
        .replace(/\\approx/g, " ≈ ")
        .replace(/\\neq/g, " ≠ ")
        .replace(/\\leq|\\le/g, " ≤ ")
        .replace(/\\geq|\\ge/g, " ≥ ")
        .replace(/\\infty/g, "∞")
        .replace(/\\degree|\\circ/g, "°")
        // Greek letters
        .replace(/\\Delta/g, "Δ")
        .replace(/\\theta/g, "θ")
        .replace(/\\alpha/g, "α")
        .replace(/\\beta/g, "β")
        .replace(/\\gamma/g, "γ")
        .replace(/\\lambda/g, "λ")
        .replace(/\\pi/g, "π")
        .replace(/\\mu/g, "μ")
        .replace(/\\sigma/g, "σ")
        // Fractions: \frac{a}{b}
        .replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '<span class="math-frac"><sup>$1</sup>&frasl;<sub>$2</sub></span>')
        // Superscripts: ^{x} or ^x
        .replace(/\^\{([^}]+)\}/g, "<sup>$1</sup>")
        .replace(/\^([0-9a-zA-Z+-]+)/g, "<sup>$1</sup>")
        // Subscripts: _{x} or _x
        .replace(/_\{([^}]+)\}/g, "<sub>$1</sub>")
        .replace(/_([0-9a-zA-Z]+)/g, "<sub>$1</sub>")
        // Text wrappers
        .replace(/\\(?:text|mathrm|mathbf)\{([^}]+)\}/g, "$1")
        // Clean remaining backslashes
        .replace(/\\([a-zA-Z]+)/g, "$1");
}

function formatMathFallback(html) {
    if (!html) return html;
    
    // First, handle $$ ... $$ (display math blocks) - avoid re-wrapping if already inside .math-block
    let processed = html.replace(/(?:<div class="math-rendered math-block">)?\$\$([\s\S]+?)\$\$(?:<\/div>)?/g, (match, formula) => {
        return `<div class="math-rendered math-block">${formatMathSymbols(formula)}</div>`;
    });

    // Handle \[ ... \] (display math)
    processed = processed.replace(/(?:<div class="math-rendered math-block">)?\\\[([\s\S]+?)\\\](?:<\/div>)?/g, (match, formula) => {
        return `<div class="math-rendered math-block">${formatMathSymbols(formula)}</div>`;
    });

    // Handle \( ... \) (inline math)
    processed = processed.replace(/\\\(([\s\S]+?)\\\)/g, (match, formula) => {
        return `<span class="math-rendered math-inline">${formatMathSymbols(formula)}</span>`;
    });
    
    // Handle $ ... $ (inline math) - ignore standalone currency ($10, $20.50)
    processed = processed.replace(/(^|[^\\])\$([^\$\n\r]+?)\$/g, (match, prefix, formula) => {
        if (/^\d+(?:,\d{3})*(?:\.\d+)?$/.test(formula.trim())) {
            return match;
        }
        return `${prefix}<span class="math-rendered math-inline">${formatMathSymbols(formula)}</span>`;
    });

    return processed;
}

function renderMathInElementSafe(container) {
    if (!container) return;
    if (window.renderMathInElement && typeof window.renderMathInElement === "function") {
        try {
            window.renderMathInElement(container, {
                delimiters: [
                    { left: "$$", right: "$$", display: true },
                    { left: "$", right: "$", display: false },
                    { left: "\\(", right: "\\)", display: false },
                    { left: "\\[", right: "\\]", display: true }
                ],
                throwOnError: false
            });
            return;
        } catch (e) {
            console.warn("KaTeX render error, using fallback formatter:", e);
        }
    }
    // Fallback: apply formatMathFallback to elements
    const targets = container.querySelectorAll(".tutor-content, .message, .quiz-question, .mcq-opt-text");
    if (targets.length > 0) {
        targets.forEach((el) => {
            if (!el.dataset.mathProcessed) {
                el.innerHTML = formatMathFallback(el.innerHTML);
                el.dataset.mathProcessed = "true";
            }
        });
    } else {
        container.innerHTML = formatMathFallback(container.innerHTML);
    }
}

function cleanHtmlEntities(str) {
    if (!str) return "";
    return String(str)
        .replace(/&#x20;/gi, " ")
        .replace(/&#32;/g, " ")
        .replace(/&nbsp;/gi, " ")
        .replace(/&#x22;/gi, '"')
        .replace(/&#x27;/gi, "'")
        .replace(/&quot;/gi, '"')
        .replace(/&apos;/gi, "'")
        .replace(/&#039;/g, "'")
        .replace(/&#39;/g, "'");
}

function escapeHtml(value) {
    if (!value) return "";
    let str = cleanHtmlEntities(value);
    // Escape only & that is NOT part of an existing valid HTML entity
    return str
        .replace(/&(?!([a-zA-Z0-9]+|#\d+|#x[0-9a-fA-F]+);)/g, "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function inlineFormat(value) {
    if (!value) return "";
    let text = escapeHtml(value)
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/\*\*\*([^*]+)\*\*\*/g, "<strong><em>$1</em></strong>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/(^|[^\*])\*([^*]+)\*([^\*]|$)/g, "$1<em>$2</em>$3")
        .replace(/(^|[^_])_([^_]+)_([^_]|$)/g, "$1<em>$2</em>$3");

    if (!window.renderMathInElement) {
        text = formatMathFallback(text);
    }
    return text;
}

