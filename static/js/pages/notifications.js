// Notifications Center & Pending Project Invitations
import { api } from "../api.js";
import { avatarHtml, escapeHtml, roleBadge, timeAgo, toast } from "../ui.js";

export async function renderNotifications(container, ctx) {
  let unreadOnly = false;

  const load = async () => {
    container.innerHTML = `<div class="spinner"></div>`;
    const [notifRes, invites] = await Promise.all([
      api.get(`/api/notifications/${unreadOnly ? "?unread=1" : ""}`),
      api.get("/api/invitations/"),
    ]);
    ctx.setNotifCount(notifRes.unread_count);

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Notifications</h1>
          <p class="page-subtitle">${notifRes.unread_count} unread alert(s) · Mentions, assignments, deadlines & project updates</p>
        </div>
        <div class="flex gap-2">
          <button id="toggleUnreadBtn" class="btn btn-secondary btn-sm" type="button">${unreadOnly ? "Show All" : "Unread Only"}</button>
          <button id="markAllReadBtn" class="btn btn-primary btn-sm" type="button">Mark All Read</button>
        </div>
      </div>

      ${invites.length ? `
        <div class="card mb-4" style="border-color:var(--brand-200)">
          <h2 class="card-title mb-3">Pending Project Invitations (${invites.length})</h2>
          <div class="flex-col gap-2">
            ${invites.map((inv) => `
              <div class="flex items-center justify-between gap-3" style="padding:12px; background:var(--bg-surface-2); border-radius:10px; flex-wrap:wrap">
                <div>
                  <div class="fw-700">${escapeHtml(inv.project_name)} <span class="task-code">${escapeHtml(inv.project_key)}</span> ${roleBadge(inv.role)}</div>
                  <div class="text-xs text-muted mt-2">Invited by ${escapeHtml(inv.inviter.display_name)} · ${escapeHtml(inv.message || "Join our team board!")}</div>
                </div>
                <div class="flex gap-2">
                  <button class="btn btn-secondary btn-sm" data-inv-act="decline" data-inv-id="${inv.id}" type="button">Decline</button>
                  <button class="btn btn-primary btn-sm" data-inv-act="accept" data-inv-id="${inv.id}" type="button">Accept</button>
                </div>
              </div>`).join("")}
          </div>
        </div>` : ""}

      <div class="card" style="padding:0; overflow:hidden">
        ${notifRes.results.length ? notifRes.results.map((n) => `
          <div class="notif-item ${n.is_read ? "" : "unread"}" data-notif-id="${n.id}" data-action-url="${escapeHtml(n.action_url)}">
            ${avatarHtml(n.actor, "avatar-sm")}
            <div style="flex:1; min-width:0">
              <div class="flex items-center justify-between gap-2">
                <span class="fw-700 text-sm">${escapeHtml(n.title)}</span>
                <span class="text-xs text-muted">${timeAgo(n.created_at)}</span>
              </div>
              <p class="text-sm text-muted mt-2">${escapeHtml(n.message)}</p>
              <div class="flex items-center gap-2 mt-2">
                <span class="badge badge-neutral">${escapeHtml(n.notification_type.replace("_", " "))}</span>
                ${!n.is_read ? `<span class="badge badge-brand">Unread</span>` : ""}
              </div>
            </div>
          </div>`).join("") : `<div class="empty-state"><h3>You're all caught up!</h3><p>No ${unreadOnly ? "unread " : ""}notifications right now.</p></div>`}
      </div>
    `;

    document.getElementById("toggleUnreadBtn").onclick = () => { unreadOnly = !unreadOnly; load(); };
    document.getElementById("markAllReadBtn").onclick = async () => {
      await api.post("/api/notifications/mark-all-read/");
      ctx.setNotifCount(0);
      toast("All notifications marked as read.", "success");
      load();
    };
    container.querySelectorAll("[data-inv-act]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api.post(`/api/invitations/${btn.dataset.invId}/respond/`, { action: btn.dataset.invAct });
          toast(res.message, "success");
          await ctx.refreshSidebar();
          load();
        } catch (err) { toast(err.message, "error"); }
      });
    });
    container.querySelectorAll("[data-notif-id]").forEach((row) => {
      row.addEventListener("click", async () => {
        try {
          await api.post(`/api/notifications/${row.dataset.notifId}/read/`);
          const url = row.dataset.actionUrl;
          if (url && url !== "/notifications/") ctx.navigate(url);
          else load();
        } catch {}
      });
    });
  };

  try { await load(); } catch (err) { container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`; }
}
