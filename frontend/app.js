/* ═══════════════════════════════════════════════════════════════
   app.js — AI File Converter Frontend Logic
   ═══════════════════════════════════════════════════════════════ */

const API_BASE = "https://vikesh99-ai-file-converter.hf.space";

// ── DOM refs ──────────────────────────────────────────────────────────────────
const chatWindow    = document.getElementById("chatWindow");
const fileInput     = document.getElementById("fileInput");
const uploadZone    = document.getElementById("uploadZone");
const uploadIdle    = document.getElementById("uploadIdle");
const uploadSelected= document.getElementById("uploadSelected");
const fileName      = document.getElementById("fileName");
const fileMeta      = document.getElementById("fileMeta");
const fileIcon      = document.getElementById("fileIcon");
const fileRemove    = document.getElementById("fileRemove");
const commandInput  = document.getElementById("commandInput");
const sendBtn       = document.getElementById("sendBtn");
const ollamaDot     = document.getElementById("ollamaDot");
const ollamaStatus  = document.getElementById("ollamaStatus");
const libreofficeDot= document.getElementById("libreofficeDot");
const libreofficeStatus = document.getElementById("libreofficeStatus");

// ── State ─────────────────────────────────────────────────────────────────────
let selectedFile = null;
let isConverting = false;

// ── Timestamp helper ──────────────────────────────────────────────────────────
function now() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

// Set welcome message timestamp
document.getElementById("welcomeTime").textContent = now();

// ── File icon map ─────────────────────────────────────────────────────────────
const FILE_ICONS = {
  pdf: "📕", docx: "📘", doc: "📘",
  pptx: "📙", ppt: "📙",
  xlsx: "📗", xls: "📗",
  txt: "📄", rtf: "📄", odt: "📄",
  csv: "📊",
};

function getFileIcon(filename) {
  const ext = filename.split(".").pop().toLowerCase();
  return FILE_ICONS[ext] || "📁";
}

function formatBytes(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

// ── File selection ────────────────────────────────────────────────────────────
function selectFile(file) {
  if (!file) return;
  selectedFile = file;

  fileIcon.textContent = getFileIcon(file.name);
  fileName.textContent = file.name;
  fileMeta.textContent = `${formatBytes(file.size)} · ${file.type || "unknown type"}`;

  uploadIdle.classList.add("hidden");
  uploadSelected.classList.remove("hidden");
}

function clearFile() {
  selectedFile = null;
  fileInput.value = "";
  uploadIdle.classList.remove("hidden");
  uploadSelected.classList.add("hidden");
}

// ── Upload zone events ────────────────────────────────────────────────────────
uploadZone.addEventListener("click", (e) => {
  if (e.target === fileRemove || fileRemove.contains(e.target)) return;
  fileInput.click();
});

uploadZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") fileInput.click();
});

fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) selectFile(fileInput.files[0]);
});

fileRemove.addEventListener("click", (e) => {
  e.stopPropagation();
  clearFile();
});

// Drag & Drop
uploadZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadZone.classList.add("dragover");
});
uploadZone.addEventListener("dragleave", () => {
  uploadZone.classList.remove("dragover");
});
uploadZone.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadZone.classList.remove("dragover");
  const file = e.dataTransfer.files[0];
  if (file) selectFile(file);
});

// ── Chat message builders ─────────────────────────────────────────────────────
function addMessage(role, contentEl) {
  const msg = document.createElement("div");
  msg.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "👤" : "🤖";

  const body = document.createElement("div");
  body.className = "message-body";

  body.appendChild(contentEl);

  const time = document.createElement("span");
  time.className = "message-time";
  time.textContent = now();
  body.appendChild(time);

  msg.appendChild(avatar);
  msg.appendChild(body);
  chatWindow.appendChild(msg);
  chatWindow.scrollTop = chatWindow.scrollHeight;
  return msg;
}

function makeBubble(text, extraClass = "") {
  const bubble = document.createElement("div");
  bubble.className = `message-bubble ${extraClass}`.trim();
  bubble.textContent = text;
  return bubble;
}

function addUserMessage(text) {
  addMessage("user", makeBubble(text));
}

function addLoadingMessage() {
  const loadingEl = document.createElement("div");
  loadingEl.className = "loading-bubble";
  loadingEl.innerHTML = `
    <div class="spinner"></div>
    <span class="loading-text">Converting your file…</span>
  `;
  const msg = addMessage("system", loadingEl);
  return msg;
}

function addSuccessMessage(downloadUrl, downloadName, inputName, targetFmt) {
  const el = document.createElement("div");
  el.className = "success-bubble";
  el.innerHTML = `
    <p class="success-text">
      ✅ <strong>${inputName}</strong> has been converted to <strong>.${targetFmt.toUpperCase()}</strong> successfully!
    </p>
  `;
  const btn = document.createElement("a");
  btn.href = downloadUrl;
  btn.download = downloadName;
  btn.className = "download-btn";
  btn.innerHTML = `⬇️ Download ${downloadName}`;
  el.appendChild(btn);
  addMessage("system", el);
}

function addErrorMessage(detail) {
  const el = document.createElement("div");
  el.className = "error-bubble";
  el.innerHTML = `<p class="error-label">⚠️ Conversion Failed</p><p>${detail}</p>`;
  addMessage("system", el);
}

// ── Convert ───────────────────────────────────────────────────────────────────
async function convertFile(file, command) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("command", command);

  const response = await fetch(`${API_BASE}/convert/`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    let detail = "Unknown error";
    try { detail = (await response.json()).detail; } catch (_) {}
    throw new Error(detail);
  }

  // Get filename from Content-Disposition header if available
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const downloadName = match ? match[1] : "converted_file";

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  return { url, downloadName };
}

// ── Send handler ──────────────────────────────────────────────────────────────
async function handleSend() {
  if (isConverting) return;

  const command = commandInput.value.trim();

  if (!selectedFile) {
    addErrorMessage("Please upload a file first.");
    return;
  }
  if (!command) {
    addErrorMessage("Please type a command, e.g. \"convert to pdf\".");
    return;
  }

  // Show user message
  addUserMessage(`📎 ${selectedFile.name}\n💬 ${command}`);
  commandInput.value = "";

  // Lock UI
  isConverting = true;
  sendBtn.disabled = true;

  // Show loading
  const loadingMsg = addLoadingMessage();

  try {
    const { url, downloadName } = await convertFile(selectedFile, command);

    // Remove loading bubble
    loadingMsg.remove();

    // Detect target format from download name
    const targetFmt = downloadName.split(".").pop();
    addSuccessMessage(url, downloadName, selectedFile.name, targetFmt);

    // Clear file after successful conversion
    clearFile();

  } catch (err) {
    loadingMsg.remove();
    addErrorMessage(err.message || "Something went wrong. Please try again.");
  } finally {
    isConverting = false;
    sendBtn.disabled = false;
  }
}

// ── Event bindings ────────────────────────────────────────────────────────────
sendBtn.addEventListener("click", handleSend);

commandInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    handleSend();
  }
});

// ── Health check on load ──────────────────────────────────────────────────────
async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(4000) });
    if (!res.ok) throw new Error();
    const data = await res.json();

    // Ollama
    if (data.ollama) {
      ollamaDot.className = "status-dot ok";
      ollamaStatus.textContent = "Online";
    } else {
      ollamaDot.className = "status-dot error";
      ollamaStatus.textContent = "Offline";
    }

    // LibreOffice
    if (data.libreoffice) {
      libreofficeDot.className = "status-dot ok";
      libreofficeStatus.textContent = "Found";
    } else {
      libreofficeDot.className = "status-dot error";
      libreofficeStatus.textContent = "Not found";
    }

  } catch (_) {
    ollamaDot.className = "status-dot error";
    ollamaStatus.textContent = "Server down";
    libreofficeDot.className = "status-dot error";
    libreofficeStatus.textContent = "Server down";
  }
}

// Run health check on load and every 30 seconds
checkHealth();
setInterval(checkHealth, 30_000);
