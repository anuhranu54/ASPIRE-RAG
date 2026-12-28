"use strict";

// ============================================
// ASPIRE-RAG FRONTEND CONFIGURATION
// ============================================

const IS_LOCAL_DEV_STATIC =
    window.location.protocol === "file:" ||
    ["5500", "5501", "5173", "3000"].includes(window.location.port);

const API_BASE_URL = IS_LOCAL_DEV_STATIC
    ? "http://127.0.0.1:8000"
    : window.location.origin;

// ============================================
// ELEMENT REFERENCES
// ============================================

const checkButton = document.getElementById("check-button");
const headerStatus = document.getElementById("header-status");

const sidebarConnDot = document.getElementById("sidebar-conn-dot");
const sidebarConnText = document.getElementById("sidebar-conn-text");

const kpiBackend = document.getElementById("kpi-backend");
const kpiBackendSub = document.getElementById("kpi-backend-sub");
const kpiDocs = document.getElementById("kpi-docs");
const kpiPrivacyChecks = document.getElementById("kpi-privacy-checks");
const kpiAiRequests = document.getElementById("kpi-ai-requests");

const scBackendStatus = document.getElementById("sc-backend-status");

const backendIndicator = document.getElementById("backend-indicator");
const backendStatusText = document.getElementById("backend-status-text");
const backendDetails = document.getElementById("backend-details");

const systemBackendDot = document.getElementById("system-backend-dot");
const systemBackendText = document.getElementById("system-backend-text");
const systemIndexDot = document.getElementById("system-index-dot");
const systemIndexText = document.getElementById("system-index-text");
const systemRagDot = document.getElementById("system-rag-dot");
const systemRagText = document.getElementById("system-rag-text");
const systemPrivacyDot = document.getElementById("system-privacy-dot");
const systemPrivacyText = document.getElementById("system-privacy-text");

const metricDocs = document.getElementById("metric-docs");
const metricShares = document.getElementById("metric-shares");
const metricReconstructions = document.getElementById("metric-reconstructions");
const metricLeaks = document.getElementById("metric-leaks");

const llmProviderBadge = document.getElementById("llm-provider-badge");
const roleSelect = document.getElementById("role-select");
const llmModeSelect = document.getElementById("llm-mode-select");
const strictModeToggle = document.getElementById("strict-mode-toggle");
const deobfuscateToggle = document.getElementById("deobfuscate-toggle");
const dpModeToggle = document.getElementById("dp-mode-toggle");

const adaptiveRuleForm = document.getElementById("adaptive-rule-form");
const adaptiveTermInput = document.getElementById("adaptive-term-input");
const adaptiveTierSelect = document.getElementById("adaptive-tier-select");
const adaptiveRuleStatus = document.getElementById("adaptive-rule-status");
const adaptiveRulesList = document.getElementById("adaptive-rules-list");
const dpLedgerBadge = document.getElementById("dp-ledger-badge");

const chatForm = document.getElementById("chat-form");
const questionInput = document.getElementById("question");
const sendButton = document.getElementById("send-button");
const chatMessages = document.getElementById("chat-messages");
const chatStatus = document.getElementById("chat-status");

const uploadForm = document.getElementById("upload-form");
const uploadZone = document.getElementById("upload-zone");
const documentInput = document.getElementById("document-input");
const selectedFile = document.getElementById("selected-file");
const uploadButton = document.getElementById("upload-button");
const loadSampleButton = document.getElementById("load-sample-button");
const downloadSampleLink = document.getElementById("download-sample-link");
const uploadStatus = document.getElementById("upload-status");

const documentList = document.getElementById("document-list");
const refreshDocumentsButton = document.getElementById("refresh-documents");

const auditLogList = document.getElementById("audit-log-list");
const refreshAuditButton = document.getElementById("refresh-audit");
const clearAuditButton = document.getElementById("clear-audit");
const auditGraphsSection = document.getElementById("audit-graphs-section");

const graphDocSelect = document.getElementById("graph-doc-select");
const refreshGraphsButton = document.getElementById("refresh-graphs");
const workloadDocBadge = document.getElementById("workload-doc-badge");
const workloadDonut = document.getElementById("workload-donut");
const workloadBars = document.getElementById("workload-bars");
const accuracyBadge = document.getElementById("accuracy-badge");
const accuracyBarChart = document.getElementById("accuracy-bar-chart");
const tierPrecisionTable = document.getElementById("tier-precision-table");

const inspectorModal = document.getElementById("inspector-modal");
const modalCloseButton = document.getElementById("modal-close");
const modalTitle = document.getElementById("modal-title");
const modalSubtitle = document.getElementById("modal-subtitle");
const modalBody = document.getElementById("modal-body");

let cachedAnalytics = null;

if (downloadSampleLink && API_BASE_URL) {
    downloadSampleLink.href = `${API_BASE_URL}/documents/sample-download`;
}

// ============================================
// HELPER FUNCTIONS
// ============================================

function setFeedback(element, message, type = "") {
    if (!element) return;

    element.textContent = message;
    element.classList.remove("success", "error");

    if (type) {
        element.classList.add(type);
    }
}

function setBackendStatus(online, details = "") {
    if (backendIndicator) backendIndicator.classList.toggle("status-offline", !online);
    if (systemBackendDot) systemBackendDot.classList.toggle("status-offline", !online);
    if (sidebarConnDot) sidebarConnDot.classList.toggle("status-offline", !online);

    if (backendStatusText) {
        backendStatusText.textContent = online ? "Backend connected" : "Backend offline";
    }
    if (systemBackendText) {
        systemBackendText.textContent = online ? "Online" : "Offline";
    }
    if (sidebarConnText) {
        sidebarConnText.textContent = online ? "Connected" : "Offline";
        sidebarConnText.style.color = online ? "var(--green)" : "var(--danger)";
    }
    if (kpiBackend) {
        kpiBackend.textContent = online ? "Online" : "Offline";
        kpiBackend.style.color = online ? "var(--green)" : "var(--danger)";
    }
    if (kpiBackendSub) {
        kpiBackendSub.textContent = online ? "API health check passed" : "Start uvicorn backend";
    }
    if (scBackendStatus) {
        scBackendStatus.textContent = online ? "Reachable" : "Offline";
        scBackendStatus.style.color = online ? "var(--green)" : "var(--danger)";
    }

    if (backendDetails) {
        backendDetails.textContent = details || (
            online ? "ASPIRE-RAG FastAPI engine is online" : "Unable to reach the API"
        );
    }

    if (headerStatus) {
        headerStatus.replaceChildren();
        const dot = window.document.createElement("span");
        dot.className = "tiny-dot";
        if (!online) dot.classList.add("status-offline");

        const label = window.document.createElement("span");
        label.textContent = online ? "Engine Online" : "Backend Offline";
        headerStatus.append(dot, label);
    }
}

async function readResponse(response) {
    const text = await response.text();
    let data;
    try {
        data = text ? JSON.parse(text) : {};
    } catch {
        data = { detail: text };
    }

    if (!response.ok) {
        const message =
            data.detail ||
            data.message ||
            `Request failed with status ${response.status}`;

        throw new Error(typeof message === "string" ? message : JSON.stringify(message));
    }

    return data;
}

function createTierBadge(level, labelText = level) {
    const badge = window.document.createElement("span");
    const norm = String(level).toUpperCase();
    badge.className = "tier-pill " + (
        norm === "CRITICAL"
            ? "tier-critical"
            : norm === "SENSITIVE"
                ? "tier-sensitive"
                : "tier-public"
    );
    badge.textContent = labelText;
    return badge;
}

// ============================================
// 1. WORKSPACE VIEW SWITCHING
// ============================================

const navItems = window.document.querySelectorAll(".nav-item");
const workspaceViews = window.document.querySelectorAll(".workspace-view");

function switchWorkspaceView(viewId, scrollTargetId = null) {
    let resolvedView = viewId;
    if (viewId === "documents-view") {
        resolvedView = "assistant-view";
        scrollTargetId = "documents-panel";
    }

    workspaceViews.forEach((v) => v.classList.remove("active-view"));

    if (resolvedView === "audit-graphs-view") {
        if (auditGraphsSection) auditGraphsSection.classList.add("visible-stack");
        loadAnalyticsAndGraphs();
        refreshSystemStatus();
    } else if (resolvedView === "security-view") {
        window.document.getElementById("security-view")?.classList.add("active-view");
        if (auditGraphsSection) auditGraphsSection.classList.add("visible-stack");
        loadAnalyticsAndGraphs();
        refreshSystemStatus();
        loadAdaptiveFirewallRules();
    } else {
        window.document.getElementById(resolvedView)?.classList.add("active-view");
        if (auditGraphsSection) auditGraphsSection.classList.remove("visible-stack");
    }

    navItems.forEach((btn) => {
        const matchesView = btn.dataset.view === viewId;
        const matchesScroll = !btn.dataset.scroll || btn.dataset.scroll === scrollTargetId;
        btn.classList.toggle("active", matchesView && matchesScroll);
    });

    if (scrollTargetId) {
        setTimeout(() => {
            window.document.getElementById(scrollTargetId)?.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }, 40);
    }
}

navItems.forEach((item) => {
    item.addEventListener("click", () => {
        switchWorkspaceView(item.dataset.view, item.dataset.scroll || null);
    });
});

window.document.querySelectorAll("[data-jump-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
        const targetView = btn.dataset.jumpView;
        const scrollId = btn.dataset.scroll || null;
        switchWorkspaceView(targetView, scrollId);
        if (btn.dataset.focusChat === "true") {
            setTimeout(() => questionInput?.focus(), 120);
        }
    });
});

window.document.getElementById("brand-home")?.addEventListener("click", (e) => {
    e.preventDefault();
    switchWorkspaceView("overview-view");
});

// ============================================
// 2. BACKEND HEALTH & TELEMETRY
// ============================================

async function refreshSystemStatus() {
    try {
        const response = await fetch(`${API_BASE_URL}/system/status`);
        const data = await readResponse(response);

        if (systemIndexText) systemIndexText.textContent = data.vector_index || "Active";
        if (systemRagText) systemRagText.textContent = data.rag_pipeline || "Active";
        if (systemPrivacyText) systemPrivacyText.textContent = data.privacy_agents || "Active";

        [systemIndexDot, systemRagDot, systemPrivacyDot].forEach((dot) => {
            if (dot) dot.classList.remove("status-pending", "status-offline");
        });

        if (llmProviderBadge) {
            llmProviderBadge.textContent = data.openai_configured
                ? `OPENAI (${data.llm_provider})`
                : "DETAILED GROUNDED SYNTHESIZER";
        }

        const stats = data.stats || {};
        const metrics = stats.metrics || {};

        const docCount = stats.document_count ?? 0;
        const shareCount = stats.total_shares ?? 0;
        const reconCount = metrics.total_reconstructions ?? 0;
        const leaksCount = metrics.total_leaks_prevented ?? 0;
        const queryCount = metrics.total_queries ?? 0;

        if (metricDocs) metricDocs.textContent = String(docCount);
        if (metricShares) metricShares.textContent = String(shareCount);
        if (metricReconstructions) metricReconstructions.textContent = String(reconCount);
        if (metricLeaks) metricLeaks.textContent = String(leaksCount);

        if (kpiDocs) kpiDocs.textContent = String(docCount);
        if (kpiPrivacyChecks) kpiPrivacyChecks.textContent = String(shareCount + leaksCount);
        if (kpiAiRequests) kpiAiRequests.textContent = String(queryCount);

        renderAuditLogs(data.audit_logs || []);
    } catch {
        // Silent fallback when offline
    }
}

async function checkBackend() {
    if (checkButton) {
        checkButton.disabled = true;
        checkButton.textContent = "Checking...";
    }

    if (backendStatusText) backendStatusText.textContent = "Checking connection...";
    if (backendDetails) backendDetails.textContent = "Contacting FastAPI";

    try {
        const response = await fetch(`${API_BASE_URL}/health`);
        const result = await readResponse(response);

        const healthy = result.status === "healthy" || result.status === "ok";
        setBackendStatus(
            healthy,
            `${result.service || "ASPIRE-RAG"} · ${result.documents_indexed ?? 0} doc(s), ${result.chunks_indexed ?? 0} chunk(s)`
        );

        setFeedback(
            chatStatus,
            healthy ? "Privacy-preserving RAG engine is online and ready." : "Unexpected health status.",
            healthy ? "success" : "error"
        );

        if (healthy) {
            await refreshSystemStatus();
            await loadAnalyticsAndGraphs();
        }
    } catch (error) {
        setBackendStatus(false, error.message);
        setFeedback(
            chatStatus,
            "Could not connect to the backend. Run uvicorn backend.main:app --reload.",
            "error"
        );
    } finally {
        if (checkButton) {
            checkButton.disabled = false;
            checkButton.innerHTML = "<span>↻</span> Check Backend";
        }
    }
}

if (checkButton) {
    checkButton.addEventListener("click", checkBackend);
}

// ============================================
// 3. ANALYTICS & GRAPHS RENDERING
// ============================================

function renderSvgDonut(publicCount, mediumCount, hardCount) {
    if (!workloadDonut) return;
    const total = publicCount + mediumCount + hardCount;
    const radius = 54;
    const circumference = 2 * Math.PI * radius;

    if (total === 0) {
        workloadDonut.innerHTML = `
            <svg width="144" height="144" viewBox="0 0 144 144">
                <circle cx="72" cy="72" r="${radius}" fill="none" stroke="#16333c" stroke-width="18" />
                <text x="72" y="70" text-anchor="middle" fill="#91aab4" font-size="18" font-weight="700">0</text>
                <text x="72" y="88" text-anchor="middle" fill="#6f8992" font-size="10">CHUNKS</text>
            </svg>
        `;
        return;
    }

    const segments = [
        { count: publicCount, color: "#00e6a0" },
        { count: mediumCount, color: "#f3c46b" },
        { count: hardCount, color: "#ff7777" },
    ];

    let offset = 0;
    const circles = segments.map((seg) => {
        if (seg.count === 0) return "";
        const dash = (seg.count / total) * circumference;
        const svgEl = `
            <circle
                cx="72" cy="72" r="${radius}"
                fill="none"
                stroke="${seg.color}"
                stroke-width="18"
                stroke-dasharray="${dash} ${circumference - dash}"
                stroke-dashoffset="${-offset}"
                transform="rotate(-90 72 72)"
            />
        `;
        offset += dash;
        return svgEl;
    }).join("");

    workloadDonut.innerHTML = `
        <svg width="144" height="144" viewBox="0 0 144 144">
            <circle cx="72" cy="72" r="${radius}" fill="none" stroke="#122830" stroke-width="18" />
            ${circles}
            <text x="72" y="69" text-anchor="middle" fill="#e7f2f4" font-size="20" font-weight="700">${total}</text>
            <text x="72" y="87" text-anchor="middle" fill="#91aab4" font-size="10">CHUNKS</text>
        </svg>
    `;
}

function renderWorkloadGraph(selectedDocId = "__all__") {
    if (!cachedAnalytics || !workloadBars) return;

    const workloads = cachedAnalytics.document_workloads || [];
    let publicChunks = 0;
    let mediumChunks = 0;
    let hardChunks = 0;
    let publicWords = 0;
    let mediumWords = 0;
    let hardWords = 0;

    const filtered = selectedDocId === "__all__"
        ? workloads
        : workloads.filter((d) => d.document_id === selectedDocId);

    filtered.forEach((doc) => {
        publicChunks += doc.public_chunks || 0;
        mediumChunks += doc.medium_sensitive_chunks || 0;
        hardChunks += doc.hard_critical_chunks || 0;
        publicWords += doc.public_words || 0;
        mediumWords += doc.medium_sensitive_words || 0;
        hardWords += doc.hard_critical_words || 0;
    });

    const totalChunks = publicChunks + mediumChunks + hardChunks;
    if (workloadDocBadge) {
        workloadDocBadge.textContent = `${totalChunks} Chunks · ${mediumChunks} Medium / ${hardChunks} Hard`;
    }

    renderSvgDonut(publicChunks, mediumChunks, hardChunks);

    const rows = [
        {
            label: "Public (Normal RAG)",
            chunks: publicChunks,
            words: publicWords,
            fillClass: "fill-public",
        },
        {
            label: "Medium Sensitive (2-of-3 Shamir)",
            chunks: mediumChunks,
            words: mediumWords,
            fillClass: "fill-medium",
        },
        {
            label: "Hard Critical (AES + 3-of-5 Shamir)",
            chunks: hardChunks,
            words: hardWords,
            fillClass: "fill-hard",
        },
    ];

    workloadBars.replaceChildren();
    rows.forEach((r) => {
        const pct = totalChunks > 0 ? Math.round((r.chunks / totalChunks) * 100) : 0;
        const rowEl = window.document.createElement("div");
        rowEl.className = "metric-bar-row";
        rowEl.innerHTML = `
            <div class="metric-bar-label">
                <span>${r.label}</span>
                <strong>${r.chunks} chunks (${pct}%) · ${r.words} words</strong>
            </div>
            <div class="metric-bar-track">
                <div class="metric-bar-fill ${r.fillClass}" style="width: ${pct}%"></div>
            </div>
        `;
        workloadBars.appendChild(rowEl);
    });
}

function renderAccuracyGraph() {
    if (!cachedAnalytics || !accuracyBarChart || !tierPrecisionTable) return;

    const evalData = cachedAnalytics.evaluation || {};
    const overall = evalData.overall_metrics || {};
    const tiers = evalData.tier_metrics || {};
    const live = evalData.live_session || {};

    if (accuracyBadge) {
        accuracyBadge.textContent = `Benchmark Accuracy ${overall.accuracy ?? 0}% · Precision ${overall.precision ?? 0}%`;
    }

    const metricsList = [
        { label: "Benchmark Classification Accuracy", value: overall.accuracy ?? 0, cls: "fill-public" },
        { label: "Benchmark Macro Precision", value: overall.precision ?? 0, cls: "fill-blue" },
        { label: "Benchmark Macro Recall", value: overall.recall ?? 0, cls: "fill-purple" },
        { label: "Benchmark F1-Score", value: overall.f1_score ?? 0, cls: "fill-public" },
        { label: "Secret Leak Prevention Rate", value: overall.leak_prevention_rate ?? 0, cls: "fill-medium" },
        { label: `Live Avg Retrieval Similarity (${live.queries_run ?? 0} queries)`, value: live.avg_retrieval_similarity_pct ?? 0, cls: "fill-purple" },
        { label: `Session Verification Pass (${live.queries_run ?? 0} queries)`, value: live.verification_pass_rate_pct ?? 100, cls: "fill-blue" },
    ];

    accuracyBarChart.replaceChildren();
    metricsList.forEach((m) => {
        const row = window.document.createElement("div");
        row.className = "metric-bar-row";
        row.innerHTML = `
            <div class="metric-bar-label">
                <span>${m.label}</span>
                <strong>${m.value}%</strong>
            </div>
            <div class="metric-bar-track">
                <div class="metric-bar-fill ${m.cls}" style="width: ${Math.min(100, m.value)}%"></div>
            </div>
        `;
        accuracyBarChart.appendChild(row);
    });

    tierPrecisionTable.replaceChildren();
    [
        ["PUBLIC", "Public Tier", "var(--green)"],
        ["SENSITIVE", "Medium (Sensitive)", "var(--amber)"],
        ["CRITICAL", "Hard (Critical)", "var(--danger)"],
    ].forEach(([key, title, color]) => {
        const t = tiers[key] || { precision: 0, recall: 0, f1: 0 };
        const box = window.document.createElement("div");
        box.className = "tier-metric-box";
        box.innerHTML = `
            <strong style="color:${color}">${title}</strong>
            <span>Precision: ${t.precision}%</span><br>
            <span>Recall: ${t.recall}% · F1: ${t.f1}%</span>
        `;
        tierPrecisionTable.appendChild(box);
    });
}

async function loadAnalyticsAndGraphs() {
    try {
        const response = await fetch(`${API_BASE_URL}/analytics/metrics`);
        cachedAnalytics = await readResponse(response);

        if (graphDocSelect) {
            const currentVal = graphDocSelect.value || "__all__";
            graphDocSelect.replaceChildren();

            const allOpt = window.document.createElement("option");
            allOpt.value = "__all__";
            allOpt.textContent = "All Uploaded Documents (Corpus)";
            graphDocSelect.appendChild(allOpt);

            (cachedAnalytics.document_workloads || []).forEach((doc) => {
                const opt = window.document.createElement("option");
                opt.value = doc.document_id;
                opt.textContent = `${doc.filename} (${doc.total_chunks} chunks)`;
                graphDocSelect.appendChild(opt);
            });

            if (Array.from(graphDocSelect.options).some((o) => o.value === currentVal)) {
                graphDocSelect.value = currentVal;
            }
        }

        renderWorkloadGraph(graphDocSelect?.value || "__all__");
        renderAccuracyGraph();
    } catch {
        // Ignore if backend offline
    }
}

if (graphDocSelect) {
    graphDocSelect.addEventListener("change", () => {
        renderWorkloadGraph(graphDocSelect.value);
    });
}

if (refreshGraphsButton) {
    refreshGraphsButton.addEventListener("click", loadAnalyticsAndGraphs);
}

// ============================================
// 4. CHAT MESSAGE DISPLAY + PIPELINE TRACE
// ============================================

function buildTraceElement(trace, sources) {
    const wrapper = window.document.createElement("details");
    wrapper.className = "trace-card";

    const summary = window.document.createElement("summary");
    summary.className = "trace-summary";

    const leftText = window.document.createElement("span");
    leftText.textContent =
        `Pipeline Trace · ${trace.chunks_retrieved}/${trace.chunks_scanned} chunks · ` +
        `${trace.shares_used} Shamir shares · ${trace.llm_provider}`;

    const verifyBadge = window.document.createElement("span");
    const status = trace.verification?.status || "PASSED";
    verifyBadge.className = `verify-badge verify-${status}`;
    verifyBadge.textContent = `Verify: ${status}`;

    summary.append(leftText, verifyBadge);
    wrapper.appendChild(summary);

    const details = window.document.createElement("div");
    details.className = "trace-details";

    const deobfText = Array.isArray(trace.deobfuscation_applied) && trace.deobfuscation_applied.length
        ? trace.deobfuscation_applied.join(", ")
        : "Clean (No evasion detected)";

    const dpText = trace.dp_mode_active
        ? (trace.dp_epoch_info
            ? `Active (Epoch #${trace.dp_epoch_info.epoch_number}, Spent ${trace.dp_epoch_info.epoch_spent}ε)`
            : "Active (No numeric perturbation needed)")
        : "Off (Shamir + Redaction)";

    const rows = [
        ["1. Query Intent", `${trace.query_intent} (Risk: ${trace.query_sensitivity})`],
        ["2. De-Obfuscation Guard", deobfText],
        ["3. Keywords Extracted", trace.query_keywords.length ? trace.query_keywords.join(", ") : "None"],
        ["4. Injection Guard", trace.prompt_injection_flagged ? "FLAGGED (Critical Blocked)" : "Clean"],
        [
            "5. Sensitivity Breakdown",
            `PUBLIC: ${trace.sensitivity_breakdown.PUBLIC || 0} | ` +
            `MEDIUM (SENSITIVE): ${trace.sensitivity_breakdown.SENSITIVE || 0} | ` +
            `HARD (CRITICAL): ${trace.sensitivity_breakdown.CRITICAL || 0}`
        ],
        [
            "6. Share Reconstruction",
            `${trace.reconstructed_chunks} chunk(s), ${trace.shares_used} threshold shares, ` +
            `Redaction: ${trace.masking_applied ? "Applied" : "Not Needed"}`
        ],
        ["7. Laplace DP Ledger", dpText],
        ["8. Output Verification", trace.verification?.notes || "Passed"],
    ];

    rows.forEach(([label, value]) => {
        const row = window.document.createElement("div");
        row.className = "trace-step";
        const k = window.document.createElement("span");
        k.textContent = label;
        const v = window.document.createElement("strong");
        v.textContent = value;
        row.append(k, v);
        details.appendChild(row);
    });

    if (Array.isArray(sources) && sources.length > 0) {
        const srcList = window.document.createElement("div");
        srcList.className = "sources-list";

        sources.forEach((src) => {
            const card = window.document.createElement("div");
            card.className = "source-item";

            const header = window.document.createElement("div");
            header.className = "source-item-header";

            const title = window.document.createElement("strong");
            title.textContent = `[${src.source_number}] ${src.filename} (Chunk ${src.chunk_index}) · Score ${src.similarity_score}`;

            const badge = createTierBadge(
                src.sensitivity,
                `${src.sensitivity} · ${src.reconstruction_used}`
            );

            header.append(title, badge);

            const excerpt = window.document.createElement("div");
            excerpt.className = "source-excerpt";
            excerpt.textContent = src.excerpt;

            card.append(header, excerpt);
            srcList.appendChild(card);
        });

        details.appendChild(srcList);
    }

    wrapper.appendChild(details);
    return wrapper;
}

function addChatMessage(message, sender, extra = null) {
    if (!chatMessages) return null;

    const row = window.document.createElement("div");
    row.className = "chat-message";

    const isUser = sender === "user";
    if (isUser) row.classList.add("user-row");

    const avatar = window.document.createElement("div");
    avatar.className = isUser ? "bot-avatar user-avatar" : "bot-avatar";
    avatar.textContent = isUser ? "YOU" : "AI";

    const content = window.document.createElement("div");
    content.className = "message-content";

    const author = window.document.createElement("div");
    author.className = "message-author";
    author.textContent = isUser ? "You" : "ASPIRE Assistant";

    const bubble = window.document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = String(message);

    content.append(author, bubble);

    if (!isUser && extra && extra.trace) {
        content.appendChild(buildTraceElement(extra.trace, extra.sources || []));
    }

    const time = window.document.createElement("div");
    time.className = "message-time";
    time.textContent = new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit"
    });

    content.appendChild(time);
    row.append(avatar, content);

    chatMessages.appendChild(row);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    return row;
}

// ============================================
// 5. SEND CHAT QUESTION & QUICK PROMPTS
// ============================================

document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
        if (!questionInput) return;
        questionInput.value = chip.dataset.prompt || "";
        questionInput.focus();
    });
});

if (chatForm) {
    chatForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const question = questionInput?.value.trim();
        if (!question) {
            setFeedback(chatStatus, "Please enter a question.", "error");
            return;
        }

        addChatMessage(question, "user");
        questionInput.value = "";

        if (sendButton) sendButton.disabled = true;
        if (questionInput) questionInput.disabled = true;

        setFeedback(chatStatus, "Running 6-stage privacy-preserving RAG pipeline...");

        const loadingMessage = addChatMessage(
            "Analyzing query sensitivity, reconstructing threshold shares, and verifying output...",
            "assistant"
        );

        try {
            const response = await fetch(`${API_BASE_URL}/chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    question,
                    role: roleSelect?.value || "standard",
                    llm_mode: llmModeSelect?.value || "auto",
                    strict_mode: strictModeToggle ? strictModeToggle.checked : true,
                    dp_mode: dpModeToggle ? dpModeToggle.checked : false,
                    deobfuscate: deobfuscateToggle ? deobfuscateToggle.checked : true,
                    top_k: 5
                })
            });

            const result = await readResponse(response);
            if (loadingMessage) loadingMessage.remove();

            const answer = result.answer ?? result.response;
            if (typeof answer !== "string") {
                throw new Error("The backend did not return an answer field.");
            }

            addChatMessage(answer, "assistant", {
                trace: result.trace,
                sources: result.sources
            });

            const verifyStatus = result.trace?.verification?.status || "PASSED";
            setFeedback(
                chatStatus,
                `Completed via ${result.trace?.llm_provider || "ASPIRE-RAG"} · Verification: ${verifyStatus}.`,
                verifyStatus === "BLOCKED" ? "error" : "success"
            );

            await refreshSystemStatus();
            await loadAnalyticsAndGraphs();
        } catch (error) {
            if (loadingMessage) loadingMessage.remove();
            addChatMessage(`Unable to get a response: ${error.message}`, "assistant");
            setFeedback(chatStatus, "Chat request failed. Check backend connection.", "error");
        } finally {
            if (sendButton) sendButton.disabled = false;
            if (questionInput) {
                questionInput.disabled = false;
                questionInput.focus();
            }
        }
    });
}

// ============================================
// 6. FILE SELECTION, DRAG-AND-DROP & UPLOAD
// ============================================

function validateAndShowFile(file) {
    if (!file) {
        if (selectedFile) selectedFile.textContent = "No file selected";
        return false;
    }

    const extension = file.name.split(".").pop().toLowerCase();
    if (!["pdf", "txt"].includes(extension)) {
        setFeedback(uploadStatus, "Unsupported file. Please choose a PDF or TXT file.", "error");
        if (documentInput) documentInput.value = "";
        return false;
    }

    if (file.size > 5 * 1024 * 1024) {
        setFeedback(uploadStatus, "File exceeds the 5 MB limit.", "error");
        if (documentInput) documentInput.value = "";
        return false;
    }

    if (selectedFile) {
        selectedFile.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    }
    setFeedback(uploadStatus, "");
    return true;
}

if (documentInput) {
    documentInput.addEventListener("change", () => {
        validateAndShowFile(documentInput.files[0]);
    });
}

if (uploadZone && documentInput) {
    uploadZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadZone.classList.add("drag-over");
    });

    uploadZone.addEventListener("dragleave", () => {
        uploadZone.classList.remove("drag-over");
    });

    uploadZone.addEventListener("drop", (e) => {
        e.preventDefault();
        uploadZone.classList.remove("drag-over");
        const droppedFile = e.dataTransfer?.files?.[0];
        if (!droppedFile) return;

        const dt = new DataTransfer();
        dt.items.add(droppedFile);
        documentInput.files = dt.files;
        validateAndShowFile(droppedFile);
    });
}

if (uploadForm) {
    uploadForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const file = documentInput?.files[0];
        if (!file) {
            setFeedback(uploadStatus, "Please select a PDF or TXT file.", "error");
            return;
        }
        if (!validateAndShowFile(file)) return;

        const formData = new FormData();
        formData.append("file", file);

        if (uploadButton) {
            uploadButton.disabled = true;
            uploadButton.textContent = "Processing...";
        }

        setFeedback(uploadStatus, "Extracting text, scoring risk, and generating Shamir shares...");

        try {
            const response = await fetch(`${API_BASE_URL}/documents/upload`, {
                method: "POST",
                body: formData
            });

            const result = await readResponse(response);
            setFeedback(uploadStatus, result.message || `Uploaded: ${file.name}`, "success");

            documentInput.value = "";
            if (selectedFile) selectedFile.textContent = "No file selected";

            await loadDocuments();
            await refreshSystemStatus();
            await loadAnalyticsAndGraphs();
        } catch (error) {
            setFeedback(uploadStatus, `Upload failed: ${error.message}`, "error");
        } finally {
            if (uploadButton) {
                uploadButton.disabled = false;
                uploadButton.textContent = "Upload Document";
            }
        }
    });
}

if (loadSampleButton) {
    loadSampleButton.addEventListener("click", async () => {
        loadSampleButton.disabled = true;
        loadSampleButton.textContent = "Loading...";
        setFeedback(uploadStatus, "Ingesting multi-tier ASPIRE-RAG mixed test document...");

        try {
            const response = await fetch(`${API_BASE_URL}/documents/load-sample`, {
                method: "POST"
            });
            const result = await readResponse(response);
            setFeedback(uploadStatus, result.message, "success");
            await loadDocuments();
            await refreshSystemStatus();
            await loadAnalyticsAndGraphs();
        } catch (error) {
            setFeedback(uploadStatus, `Could not load sample: ${error.message}`, "error");
        } finally {
            loadSampleButton.disabled = false;
            loadSampleButton.textContent = "Load Mixed Test Doc";
        }
    });
}

// ============================================
// 7. LOAD, INSPECT, VIEW & DELETE DOCUMENTS
// ============================================

async function loadDocuments() {
    if (!documentList) return;

    documentList.replaceChildren();
    const loading = window.document.createElement("p");
    loading.className = "muted-text";
    loading.textContent = "Loading documents...";
    documentList.appendChild(loading);

    if (refreshDocumentsButton) refreshDocumentsButton.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/documents`);
        const result = await readResponse(response);
        const documents = Array.isArray(result.documents) ? result.documents : [];

        documentList.replaceChildren();

        if (documents.length === 0) {
            const empty = window.document.createElement("p");
            empty.className = "muted-text";
            empty.textContent = "No documents uploaded yet. Upload a PDF/TXT or click 'Load Mixed Test Doc'.";
            documentList.appendChild(empty);
            return;
        }

        documents.forEach((doc) => {
            const id = doc.document_id;
            const name = doc.filename || "Uploaded document";

            const item = window.document.createElement("div");
            item.className = "document-item";

            const top = window.document.createElement("div");
            top.className = "document-item-top";

            const icon = window.document.createElement("div");
            icon.className = "document-icon";
            icon.textContent = "▤";

            const info = window.document.createElement("div");
            info.className = "document-info";

            const title = window.document.createElement("strong");
            title.textContent = name;

            const details = window.document.createElement("p");
            details.textContent =
                `${doc.chunk_count ?? 0} chunks · ${doc.char_count ?? 0} chars · ${doc.total_shares ?? 0} Shamir shares`;

            info.append(title, details);
            top.append(icon, info);
            item.appendChild(top);

            const summary = doc.sensitivity_summary || {};
            const badgesRow = window.document.createElement("div");
            badgesRow.className = "doc-tier-badges";
            badgesRow.append(
                createTierBadge("PUBLIC", `PUBLIC: ${summary.PUBLIC ?? 0}`),
                createTierBadge("SENSITIVE", `MEDIUM: ${summary.SENSITIVE ?? 0}`),
                createTierBadge("CRITICAL", `HARD: ${summary.CRITICAL ?? 0}`)
            );
            item.appendChild(badgesRow);

            const actions = window.document.createElement("div");
            actions.className = "document-actions";

            const inspectBtn = window.document.createElement("button");
            inspectBtn.type = "button";
            inspectBtn.className = "document-view-button";
            inspectBtn.textContent = "Inspect Shares";
            inspectBtn.addEventListener("click", () => inspectDocument(id, name));

            const viewBtn = window.document.createElement("button");
            viewBtn.type = "button";
            viewBtn.className = "document-view-button";
            viewBtn.textContent = "View Text";
            viewBtn.addEventListener("click", () => viewDocumentText(id, name));

            const deleteBtn = window.document.createElement("button");
            deleteBtn.type = "button";
            deleteBtn.className = "document-delete-button";
            deleteBtn.textContent = "Delete";
            deleteBtn.addEventListener("click", () => deleteDocument(id, name));

            actions.append(inspectBtn, viewBtn, deleteBtn);
            item.appendChild(actions);

            documentList.appendChild(item);
        });
    } catch (error) {
        documentList.replaceChildren();
        const errorMessage = window.document.createElement("p");
        errorMessage.className = "feedback error";
        errorMessage.textContent = `Could not load documents: ${error.message}`;
        documentList.appendChild(errorMessage);
    } finally {
        if (refreshDocumentsButton) refreshDocumentsButton.disabled = false;
    }
}

if (refreshDocumentsButton) {
    refreshDocumentsButton.addEventListener("click", loadDocuments);
}

async function viewDocumentText(documentId, filename) {
    setFeedback(uploadStatus, `Reconstructing permitted text from ${filename}...`);

    try {
        const role = roleSelect?.value || "standard";
        const strict = strictModeToggle ? strictModeToggle.checked : true;
        const response = await fetch(
            `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}/text?role=${encodeURIComponent(role)}&strict=${strict}`
        );
        const result = await readResponse(response);

        addChatMessage(
            `Reconstructed & policy-filtered text for "${filename}" (Role: ${role}):\n\n${result.text}`,
            "assistant"
        );
        setFeedback(uploadStatus, `Displayed reconstructed text for ${filename}.`, "success");
    } catch (error) {
        setFeedback(uploadStatus, `Could not retrieve document text: ${error.message}`, "error");
    }
}

async function deleteDocument(documentId, filename) {
    setFeedback(uploadStatus, `Removing ${filename}...`);
    try {
        const response = await fetch(
            `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}`,
            { method: "DELETE" }
        );
        await readResponse(response);
        setFeedback(uploadStatus, `Deleted "${filename}" and purged its Shamir vaults.`, "success");
        await loadDocuments();
        await refreshSystemStatus();
        await loadAnalyticsAndGraphs();
    } catch (error) {
        setFeedback(uploadStatus, `Delete failed: ${error.message}`, "error");
    }
}

// ============================================
// 8. CHUNK & SHAMIR SHARE INSPECTOR MODAL
// ============================================

function closeInspectorModal() {
    if (!inspectorModal) return;
    inspectorModal.hidden = true;
    inspectorModal.setAttribute("aria-hidden", "true");
}

if (modalCloseButton) modalCloseButton.addEventListener("click", closeInspectorModal);
if (inspectorModal) {
    inspectorModal.addEventListener("click", (event) => {
        if (event.target === inspectorModal) closeInspectorModal();
    });
}
window.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && inspectorModal && !inspectorModal.hidden) {
        closeInspectorModal();
    }
});

async function inspectDocument(documentId, filename) {
    if (!inspectorModal || !modalBody) return;

    modalTitle.textContent = filename;
    modalSubtitle.textContent = "Loading chunk sensitivity classification & Shamir shares...";
    modalBody.innerHTML = '<p class="muted-text">Reconstructing share metadata...</p>';
    inspectorModal.hidden = false;
    inspectorModal.setAttribute("aria-hidden", "false");

    try {
        const response = await fetch(`${API_BASE_URL}/documents/${encodeURIComponent(documentId)}`);
        const detail = await readResponse(response);

        modalSubtitle.textContent =
            `${detail.file_type} · ${detail.char_count.toLocaleString()} chars · ` +
            `${detail.chunk_count} chunks · ${detail.total_shares} Shamir shares`;

        modalBody.replaceChildren();

        detail.chunks.forEach((chunk) => {
            const card = window.document.createElement("div");
            card.className = "chunk-card";

            const header = window.document.createElement("div");
            header.className = "chunk-card-header";

            const heading = window.document.createElement("strong");
            heading.textContent = `Chunk #${chunk.chunk_index} (${chunk.chunk_id}) · Risk Score: ${chunk.risk_score}/100`;

            const badge = createTierBadge(
                chunk.sensitivity,
                `${chunk.sensitivity} · ${chunk.policy_action}`
            );

            header.append(heading, badge);
            card.appendChild(header);

            const barWrap = window.document.createElement("div");
            barWrap.className = "risk-bar-wrap";
            const barFill = window.document.createElement("div");
            barFill.className = "risk-bar-fill";
            barFill.style.width = `${Math.max(4, chunk.risk_score)}%`;
            barFill.style.background =
                chunk.sensitivity === "CRITICAL"
                    ? "#ff7777"
                    : chunk.sensitivity === "SENSITIVE"
                        ? "#f3c46b"
                        : "#00e6a0";
            barWrap.appendChild(barFill);
            card.appendChild(barWrap);

            const reason = window.document.createElement("p");
            reason.className = "muted-text";
            reason.style.margin = "4px 0";
            reason.textContent =
                `${chunk.reason}` +
                (chunk.detected_patterns?.length
                    ? ` Signals: ${chunk.detected_patterns.join(", ")}`
                    : "");
            card.appendChild(reason);

            const preview = window.document.createElement("div");
            preview.className = "chunk-preview";
            preview.textContent = chunk.masked_preview;
            card.appendChild(preview);

            if (Array.isArray(chunk.shares) && chunk.shares.length > 0) {
                const sharesGrid = window.document.createElement("div");
                sharesGrid.className = "shares-grid";

                chunk.shares.forEach((share) => {
                    const chip = window.document.createElement("div");
                    chip.className = "share-chip";
                    chip.innerHTML =
                        `<strong>Share ${share.share_index}/${share.total_n}</strong> · ${share.vault_name}` +
                        `${share.encrypted ? " (AES)" : ""}` +
                        `<code>0x${share.preview_hex}...</code>`;
                    sharesGrid.appendChild(chip);
                });

                card.appendChild(sharesGrid);
            }

            modalBody.appendChild(card);
        });
    } catch (error) {
        modalBody.replaceChildren();
        const err = window.document.createElement("p");
        err.className = "feedback error";
        err.textContent = `Could not inspect document: ${error.message}`;
        modalBody.appendChild(err);
    }
}

// ============================================
// 9. AUDIT LOGS
// ============================================

function renderAuditLogs(logs) {
    if (!auditLogList) return;
    auditLogList.replaceChildren();

    if (!logs || logs.length === 0) {
        const empty = window.document.createElement("p");
        empty.className = "muted-text";
        empty.textContent = "No audit events recorded yet.";
        auditLogList.appendChild(empty);
        return;
    }

    logs.forEach((entry) => {
        const row = window.document.createElement("div");
        row.className = "audit-entry";

        const left = window.document.createElement("div");
        const title = window.document.createElement("strong");
        title.textContent = entry.event_type;
        title.style.color = "#00e6a0";
        title.style.marginRight = "8px";

        const detail = window.document.createElement("span");
        detail.textContent = entry.detail;

        left.append(title, detail);

        const meta = window.document.createElement("div");
        meta.className = "audit-meta";

        if (entry.sensitivity && entry.sensitivity !== "INFO") {
            meta.appendChild(createTierBadge(entry.sensitivity));
        }

        const ts = window.document.createElement("span");
        ts.className = "audit-time";
        ts.textContent = new Date(entry.timestamp).toLocaleString();
        meta.appendChild(ts);

        row.append(left, meta);
        auditLogList.appendChild(row);
    });
}

if (refreshAuditButton) {
    refreshAuditButton.addEventListener("click", refreshSystemStatus);
}

if (clearAuditButton) {
    clearAuditButton.addEventListener("click", async () => {
        try {
            await fetch(`${API_BASE_URL}/audit-logs/clear`, { method: "POST" });
            renderAuditLogs([]);
        } catch {
            // ignore
        }
    });
}

// ============================================
// 10. ADAPTIVE FIREWALL RULES & DP LEDGER
// ============================================

async function loadAdaptiveFirewallRules() {
    if (!adaptiveRulesList) return;
    try {
        const resp = await fetch(`${API_BASE_URL}/security/adaptive-rules`);
        const data = await readResponse(resp);

        const ledger = data.dp_ledger || {};
        if (dpLedgerBadge) {
            dpLedgerBadge.textContent =
                `DP Epoch #${ledger.epoch_number ?? 1} · ${ledger.epsilon_spent ?? 0} / ${ledger.epoch_budget ?? 10} ε`;
        }

        const customTerms = data.firewall?.custom_terms || {};
        const learnedTerms = data.firewall?.learned_probe_terms || {};

        adaptiveRulesList.replaceChildren();

        const customEntries = Object.entries(customTerms);
        const learnedEntries = Object.entries(learnedTerms);

        if (customEntries.length === 0 && learnedEntries.length === 0) {
            const empty = window.document.createElement("p");
            empty.className = "muted-text";
            empty.textContent = "No custom adaptive terms yet. Add one above or run an injection test to see online probe learning.";
            adaptiveRulesList.appendChild(empty);
            return;
        }

        customEntries.forEach(([term, cfg]) => {
            const chip = window.document.createElement("span");
            chip.className = "adaptive-rule-chip";

            const badge = createTierBadge(cfg.tier || "SENSITIVE", `${term} (${cfg.tier})`);
            const delBtn = window.document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "adaptive-rule-remove";
            delBtn.textContent = "✕";
            delBtn.title = `Remove rule '${term}'`;
            delBtn.addEventListener("click", async () => {
                await fetch(`${API_BASE_URL}/security/adaptive-rules/${encodeURIComponent(term)}`, {
                    method: "DELETE"
                });
                loadAdaptiveFirewallRules();
            });

            chip.append(badge, delBtn);
            adaptiveRulesList.appendChild(chip);
        });

        learnedEntries.forEach(([term, weight]) => {
            const chip = window.document.createElement("span");
            chip.className = "adaptive-rule-chip";
            chip.textContent = `Learned probe token: "${term}" (+${weight} risk)`;
            adaptiveRulesList.appendChild(chip);
        });
    } catch {
        // ignore if offline
    }
}

if (adaptiveRuleForm) {
    adaptiveRuleForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const term = adaptiveTermInput?.value.trim();
        if (!term) return;

        try {
            const resp = await fetch(`${API_BASE_URL}/security/adaptive-rules`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    term,
                    tier: adaptiveTierSelect?.value || "SENSITIVE",
                    weight: 40
                })
            });
            const data = await readResponse(resp);
            setFeedback(adaptiveRuleStatus, data.message, "success");
            adaptiveTermInput.value = "";
            loadAdaptiveFirewallRules();
        } catch (error) {
            setFeedback(adaptiveRuleStatus, `Failed to add rule: ${error.message}`, "error");
        }
    });
}

// ============================================
// 11. INITIALIZE DASHBOARD
// ============================================

checkBackend();
loadDocuments();
loadAdaptiveFirewallRules();
