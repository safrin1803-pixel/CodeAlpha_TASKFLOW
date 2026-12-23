// Shared UI utilities (XSS-safe escaping, toasts, modals, avatars, formatting)
export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatMentions(text) {
  return escapeHtml(text).replace(
    /@([a-zA-Z0-9._-]{2,50})/g,
    '<span class="mention-chip">@$1</span>'
  );
}

export function timeAgo(iso) {
  if (!iso) return "";
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (diff < 10) return "just now";
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatDate(dateStr) {
  if (!dateStr) return "No date";
  const d = new Date(dateStr + (dateStr.length === 10 ? "T00:00:00" : ""));
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function shortDate(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr + (dateStr.length === 10 ? "T00:00:00" : ""));
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let val = bytes;
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024;
    i++;
  }
  return `${val.toFixed(val < 10 && i > 0 ? 1 : 0)} ${units[i]}`;
}

export function avatarHtml(user, sizeClass = "") {
  if (!user) return `<span class="avatar ${sizeClass}" style="background:#94a3b8" title="Unassigned">?</span>`;
  const color = escapeHtml(user.avatar_color || "#4F46E5");
  const title = escapeHtml(user.display_name || user.username || "");
  if (user.avatar_url) {
    return `<img class="avatar ${sizeClass}" src="${escapeHtml(user.avatar_url)}" alt="${title}" title="${title}">`;
  }
  return `<span class="avatar ${sizeClass}" style="background:${color}" title="${title}">${escapeHtml(user.initials || "TF")}</span>`;
}

export function priorityBadge(prio) {
  const labels = { low: "Low", medium: "Medium", high: "High", critical: "Critical" };
  return `<span class="badge prio-${escapeHtml(prio)}">${labels[prio] || escapeHtml(prio)}</span>`;
}

export function statusBadge(status) {
  const map = {
    backlog: ["Backlog", "badge-neutral"],
    todo: ["To Do", "badge-info"],
    in_progress: ["In Progress", "badge-warning"],
    in_review: ["In Review", "badge-brand"],
    completed: ["Completed", "badge-success"],
  };
  const [label, cls] = map[status] || [status, "badge-neutral"];
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

export function roleBadge(role) {
  const map = {
    owner: ["Owner", "badge-brand"],
    admin: ["Admin", "badge-danger"],
    manager: ["Manager", "badge-info"],
    member: ["Member", "badge-neutral"],
  };
  const [label, cls] = map[role] || [role, "badge-neutral"];
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

export function toast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateX(20px)";
    el.style.transition = "all 200ms ease";
    setTimeout(() => el.remove(), 220);
  }, 3600);
}

export function openModal({ title, bodyHtml, footerHtml = "", large = false, onMount = null }) {
  const root = document.getElementById("modalRoot");
  root.innerHTML = `
    <div class="modal-backdrop" id="activeModalBackdrop">
      <div class="modal ${large ? "modal-lg" : ""}" role="dialog" aria-modal="true">
        <div class="modal-header">
          <h3>${escapeHtml(title)}</h3>
          <button type="button" class="btn btn-ghost btn-icon" id="closeModalBtn" aria-label="Close">✕</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ""}
      </div>
    </div>`;
  const close = () => { root.innerHTML = ""; };
  document.getElementById("closeModalBtn").addEventListener("click", close);
  document.getElementById("activeModalBackdrop").addEventListener("click", (e) => {
    if (e.target.id === "activeModalBackdrop") close();
  });
  if (onMount) onMount(root, close);
  return close;
}

export function closeModal() {
  const root = document.getElementById("modalRoot");
  if (root) root.innerHTML = "";
}

export function confirmDialog({ title, message, confirmText = "Confirm", danger = true }) {
  return new Promise((resolve) => {
    openModal({
      title,
      bodyHtml: `<p class="text-muted">${escapeHtml(message)}</p>`,
      footerHtml: `
        <button class="btn btn-secondary" id="cfmCancel" type="button">Cancel</button>
        <button class="btn ${danger ? "btn-danger" : "btn-primary"}" id="cfmOk" type="button">${escapeHtml(confirmText)}</button>`,
      onMount: (root, close) => {
        document.getElementById("cfmCancel").addEventListener("click", () => { close(); resolve(false); });
        document.getElementById("cfmOk").addEventListener("click", () => { close(); resolve(true); });
      },
    });
  });
}
