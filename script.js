// ==================================================
// ASPIRE-RAG FRONTEND
// Connected to FastAPI Backend
// ==================================================

const API_BASE = "http://127.0.0.1:8000";

const state = {
    documents: [],
    queries: 0,
    privacyChecks: 0
};

// ==================================================
// 1. NAVIGATION
// ==================================================

function showView(viewName) {
    const titles = {
        overview: "Overview",
        assistant: "AI Assistant",
        documents: "Documents",
        workflow: "Privacy Workflow",
        security: "Security Center"
    };

    if (!titles[viewName]) return;

    document.querySelectorAll(".page-view").forEach(view => {
        view.classList.add("hidden");
    });

    const selectedView = document.getElementById(`view-${viewName}`);

    if (selectedView) {
        selectedView.classList.remove("hidden");
    }

    document.querySelectorAll(".nav-item").forEach(button => {
        const active = button.dataset.view === viewName;

        button.classList.toggle("active", active);

        if (active) {
            button.setAttribute("aria-current", "page");
        } else {
            button.removeAttribute("aria-current");
        }
    });

    const pageTitle = document.getElementById("page-title");

    if (pageTitle) {
        pageTitle.textContent = titles[viewName];
    }

    window.scrollTo({ top: 0, behavior: "smooth" });

    if (viewName === "documents") {
        loadDocuments();
    }
}

document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => {
        showView(button.dataset.view);
    });
});

document.querySelectorAll("[data-go]").forEach(button => {
    button.addEventListener("click", () => {
        showView(button.dataset.go);
    });
});

// ==================================================
// 2. BACKEND HEALTH CHECK
// ==================================================

async function checkBackend() {
    const sidebarStatus =
        document.getElementById("sidebar-status");

    const sidebarDot =
        document.getElementById("sidebar-status-dot");

    const backendStat =
        document.getElementById("backend-stat");

    const backendDetail =
        document.getElementById("backend-detail");

    const securityBackend =
        document.getElementById("security-backend");

    const footerConnection =
        document.getElementById("footer-connection");

    if (sidebarStatus) {
        sidebarStatus.textContent = "Checking connection...";
    }

    if (backendStat) {
        backendStat.textContent = "Checking...";
    }

    try {
        const response = await fetch(`${API_BASE}/health`, {
            signal: AbortSignal.timeout(5000)
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        if (data.status !== "ok") {
            throw new Error("Unexpected health response");
        }

        if (sidebarStatus) {
            sidebarStatus.textContent = "Connected";
        }

        if (sidebarDot) {
            sidebarDot.className = "status-dot online";
        }

        if (backendStat) {
            backendStat.textContent = "Online";
        }

        if (backendDetail) {
            backendDetail.textContent = "API health check passed";
        }

        if (securityBackend) {
            securityBackend.textContent = "Reachable";
            securityBackend.style.color = "var(--green)";
        }

        if (footerConnection) {
            footerConnection.textContent = "API connected";
        }

    } catch (error) {
        console.error("Backend connection error:", error);

        if (sidebarStatus) {
            sidebarStatus.textContent = "Disconnected";
        }

        if (sidebarDot) {
            sidebarDot.className = "status-dot offline";
        }

        if (backendStat) {
            backendStat.textContent = "Offline";
        }

        if (backendDetail) {
            backendDetail.textContent = "Unable to reach the API";
        }

        if (securityBackend) {
            securityBackend.textContent = "Unreachable";
            securityBackend.style.color = "var(--red)";
        }

        if (footerConnection) {
            footerConnection.textContent = "API disconnected";
        }
    }
}

const refreshButton = document.getElementById("refresh-status");

if (refreshButton) {
    refreshButton.addEventListener("click", checkBackend);
}

// ==================================================
// 3. DASHBOARD COUNTERS
// ==================================================

function updateCounters() {
    const documentCount =
        document.getElementById("document-count");

    const queryCount =
        document.getElementById("query-count");

    const privacyCount =
        document.getElementById("privacy-count");

    const libraryCount =
        document.getElementById("library-count");

    if (documentCount) {
        documentCount.textContent = state.documents.length;
    }

    if (queryCount) {
        queryCount.textContent = state.queries;
    }

    if (privacyCount) {
        privacyCount.textContent = state.privacyChecks;
    }

    if (libraryCount) {
        libraryCount.textContent =
            `${state.documents.length} FILES`;
    }
}

// ==================================================
// 4. DOCUMENT ELEMENTS
// ==================================================

const uploadForm =
    document.getElementById("upload-form");

const documentInput =
    document.getElementById("document-input");

const documentList =
    document.getElementById("document-list");

const uploadStatus =
    document.getElementById("upload-status");

// Update existing HTML text without changing its design.

const helperText = document.querySelector(".helper-text");

if (helperText) {
    helperText.textContent =
        "Uploaded documents are processed by the FastAPI backend. " +
        "In this prototype, documents are stored temporarily in server memory " +
        "and may disappear when the backend restarts.";
}

const libraryHeading = document.querySelector(".library-heading p");

if (libraryHeading) {
    libraryHeading.textContent =
        "Documents uploaded and stored by the backend.";
}

// ==================================================
// 5. CREATE UPLOAD BUTTON
// ==================================================

let uploadButton = null;

if (uploadForm && documentInput) {

    uploadButton = document.createElement("button");

    uploadButton.type = "submit";
    uploadButton.className = "primary-button";
    uploadButton.textContent = "Upload document";
    uploadButton.disabled = true;

    uploadButton.style.marginTop = "12px";

    uploadForm.appendChild(uploadButton);

    documentInput.addEventListener("change", () => {
        const file = documentInput.files[0];

        if (!file) {
            uploadButton.disabled = true;
            return;
        }

        const extension = file.name
            .split(".")
            .pop()
            .toLowerCase();

        if (!["pdf", "txt"].includes(extension)) {
            showUploadStatus(
                "Please select a PDF or TXT file.",
                "error"
            );

            documentInput.value = "";
            uploadButton.disabled = true;
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            showUploadStatus(
                "The file exceeds the 5 MB limit.",
                "error"
            );

            documentInput.value = "";
            uploadButton.disabled = true;
            return;
        }

        showUploadStatus(
            `Selected: ${file.name}. Click Upload document.`,
            ""
        );

        uploadButton.disabled = false;
    });
}

// ==================================================
// 6. UPLOAD STATUS
// ==================================================

function showUploadStatus(message, type = "") {
    if (!uploadStatus) return;

    uploadStatus.textContent = message;

    uploadStatus.className = type
        ? `form-message ${type}`
        : "form-message";
}

// ==================================================
// 7. UPLOAD DOCUMENT TO FASTAPI
// ==================================================

if (uploadForm && documentInput) {

    uploadForm.addEventListener("submit", async event => {

        event.preventDefault();

        const file = documentInput.files[0];

        if (!file) {
            showUploadStatus(
                "Please select a document first.",
                "error"
            );
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            showUploadStatus(
                "The file exceeds the 5 MB limit.",
                "error"
            );
            return;
        }

        const extension = file.name
            .split(".")
            .pop()
            .toLowerCase();

        if (!["pdf", "txt"].includes(extension)) {
            showUploadStatus(
                "Only PDF and TXT files are supported.",
                "error"
            );
            return;
        }

        const formData = new FormData();

        formData.append("file", file);

        uploadButton.disabled = true;
        uploadButton.textContent = "Uploading...";

        showUploadStatus(
            "Uploading document to FastAPI...",
            ""
        );

        try {

            const response = await fetch(
                `${API_BASE}/documents/upload`,
                {
                    method: "POST",
                    body: formData,
                    signal: AbortSignal.timeout(60000)
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : `Upload failed: HTTP ${response.status}`
                );
            }

            showUploadStatus(
                "Document uploaded and processed successfully!",
                "success"
            );

            console.log("Upload response:", data);

            documentInput.value = "";

            await loadDocuments();

            const uploadedDocument = data.document || data;

            const extractedCharacters =
                uploadedDocument.characters_extracted ??
                uploadedDocument.characters ??
                "Not provided";

            showUploadStatus(
                `Successfully uploaded ${file.name}. ` +
                `Extracted characters: ${extractedCharacters}`,
                "success"
            );

        } catch (error) {

            console.error("Document upload error:", error);

            showUploadStatus(
                error.message ||
                "Unable to upload document. Check the backend.",
                "error"
            );

        } finally {

            uploadButton.disabled = false;
            uploadButton.textContent = "Upload document";
        }
    });
}

// ==================================================
// 8. LOAD DOCUMENTS FROM FASTAPI
// ==================================================

async function loadDocuments() {

    if (!documentList) return;

    documentList.innerHTML = `
        <div class="empty-state">
            <strong>Loading documents...</strong>
        </div>
    `;

    try {

        const response = await fetch(
            `${API_BASE}/documents`,
            {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                },
                signal: AbortSignal.timeout(15000)
            }
        );

        if (!response.ok) {
            throw new Error(
                `Unable to load documents: HTTP ${response.status}`
            );
        }

        const data = await response.json();

        // Support common FastAPI list response formats.
        const documents = Array.isArray(data)
            ? data
            : Array.isArray(data.documents)
                ? data.documents
                : Array.isArray(data.files)
                    ? data.files
                    : [];

        state.documents = documents.map(item => ({
            id: item.id ?? item.document_id ?? "",
            name: item.filename ?? item.name ?? "Unnamed document",
            type: (
                item.file_type ??
                item.type ??
                "Document"
            ).toString().toUpperCase(),
            characters:
                item.characters_extracted ??
                item.characters ??
                item.extracted_characters ??
                "Not available",
            size: item.size ?? item.file_size ?? null
        }));

        renderDocuments();
        updateCounters();

        console.log("Documents loaded:", state.documents);

    } catch (error) {

        console.error("Document listing error:", error);

        documentList.innerHTML = `
            <div class="empty-state">
                <strong>Could not load documents</strong>
                <p>Check that FastAPI is running and try again.</p>
            </div>
        `;
    }
}

// ==================================================
// 9. DISPLAY BACKEND DOCUMENTS
// ==================================================

function renderDocuments() {

    if (!documentList) return;

    documentList.replaceChildren();

    if (state.documents.length === 0) {

        const empty = document.createElement("div");

        empty.className = "empty-state";

        const icon = document.createElement("span");
        icon.textContent = "▤";

        const title = document.createElement("strong");
        title.textContent = "No documents uploaded";

        const description = document.createElement("p");
        description.textContent =
            "Upload a PDF or TXT file to begin.";

        empty.append(icon, title, description);

        documentList.appendChild(empty);

        updateCounters();

        return;
    }

    state.documents.forEach(item => {

        const row = document.createElement("div");
        row.className = "document-row";

        const icon = document.createElement("div");
        icon.className = "document-symbol";
        icon.textContent = "▤";

        const info = document.createElement("div");
        info.className = "document-info";

        const name = document.createElement("strong");
        name.textContent = item.name;

        const details = document.createElement("p");

        details.textContent =
            `${item.type} · ${item.characters} extracted characters`;

        info.append(name, details);

        row.append(icon, info);

        documentList.appendChild(row);
    });

    updateCounters();
}

// ==================================================
// 10. CHAT — FASTAPI /chat
// ==================================================

const chatForm = document.getElementById("chat-form");

const questionInput =
    document.getElementById("question-input");

const chatMessages =
    document.getElementById("chat-messages");

const chatStatus =
    document.getElementById("chat-status");

let chatRequestInProgress = false;

if (chatForm && questionInput && chatMessages) {

    chatForm.addEventListener("submit", async event => {

        event.preventDefault();

        if (chatRequestInProgress) return;

        const question = questionInput.value.trim();

        if (!question) {

            if (chatStatus) {
                chatStatus.textContent = "Please enter a question.";
                chatStatus.className = "form-message error";
            }

            return;
        }

        addChatMessage("You", question);

        state.queries++;

        updateCounters();

        questionInput.value = "";

        chatRequestInProgress = true;

        const submitButton = chatForm.querySelector(
            'button[type="submit"], button:not([type])'
        );

        if (submitButton) {
            submitButton.disabled = true;
        }

        if (chatStatus) {
            chatStatus.textContent =
                "Sending question to the backend...";

            chatStatus.className = "form-message";
        }

        try {

            const response = await fetch(
                `${API_BASE}/chat`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },

                    body: JSON.stringify({
                        question: question
                    }),

                    signal: AbortSignal.timeout(30000)
                }
            );

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : `Chat request failed: HTTP ${response.status}`
                );
            }

            if (typeof data.answer !== "string") {
                throw new Error(
                    "Unexpected response from the backend."
                );
            }

            addChatMessage(
                "ASPIRE Assistant",
                data.answer
            );

            if (chatStatus) {

                chatStatus.textContent =
                    data.status === "success"
                        ? "Backend response received. Real AI generation is not connected yet."
                        : `Backend response: ${data.status}`;

                chatStatus.className = "form-message";
            }

        } catch (error) {

            console.error("Chat API error:", error);

            addChatMessage(
                "ASPIRE Assistant",
                "Sorry, I could not get a response from the backend. Check that FastAPI is running and try again."
            );

            if (chatStatus) {

                chatStatus.textContent =
                    error.name === "TimeoutError"
                        ? "The backend request timed out."
                        : error.message;

                chatStatus.className = "form-message error";
            }

        } finally {

            chatRequestInProgress = false;

            if (submitButton) {
                submitButton.disabled = false;
            }

            questionInput.focus();
        }
    });
}

// ==================================================
// 11. DISPLAY CHAT MESSAGES
// ==================================================

function addChatMessage(sender, message) {

    if (!chatMessages) return;

    const wrapper = document.createElement("div");

    wrapper.className = "message";
    wrapper.style.marginBottom = "20px";

    const avatar = document.createElement("div");

    avatar.className = "message-avatar";

    avatar.textContent =
        sender === "You" ? "Y" : "A";

    const body = document.createElement("div");

    body.className = "message-body";

    const title = document.createElement("strong");

    title.textContent = sender;

    const text = document.createElement("p");

    text.textContent = message;

    body.append(title, text);

    wrapper.append(avatar, body);

    chatMessages.appendChild(wrapper);

    wrapper.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}

// ==================================================
// 12. INITIAL SETUP
// ==================================================

renderDocuments();

updateCounters();

checkBackend();

loadDocuments();

console.log("ASPIRE-RAG frontend initialized successfully.");