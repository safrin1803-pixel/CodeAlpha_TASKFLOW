// Settings Page (Appearance, Notifications, Password Change, Session Management, Admin Reports)
import { api } from "../api.js";
import { escapeHtml, toast } from "../ui.js";

export async function renderSettings(container, ctx) {
  const [user, sessionsRes] = await Promise.all([
    api.get("/api/auth/me/"),
    api.get("/api/auth/sessions/"),
  ]);
  const profile = user.profile || {};
  let adminReport = null;
  if (user.is_staff || user.is_superuser) {
    try { adminReport = await api.get("/api/admin-reports/"); } catch {}
  }

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Settings</h1>
        <p class="page-subtitle">Configure appearance, notification preferences, security, and active sessions.</p>
      </div>
    </div>

    <div class="grid-2 mb-4">
      <div class="card">
        <h2 class="card-title mb-3">Appearance & Notifications</h2>
        <form id="prefForm">
          <div class="form-group">
            <label class="form-label">Theme Preference</label>
            <select name="theme_preference" class="form-control">
              <option value="light" ${profile.theme_preference === "light" ? "selected" : ""}>Light Theme</option>
              <option value="dark" ${profile.theme_preference === "dark" ? "selected" : ""}>Dark Theme</option>
              <option value="system" ${profile.theme_preference === "system" ? "selected" : ""}>Match System</option>
            </select>
          </div>
          <label class="flex items-center gap-2 text-sm mb-2" style="cursor:pointer">
            <input name="email_notifications" type="checkbox" ${profile.email_notifications ? "checked" : ""}> Email notifications for assignments & mentions
          </label>
          <label class="flex items-center gap-2 text-sm mb-2" style="cursor:pointer">
            <input name="push_notifications" type="checkbox" ${profile.push_notifications ? "checked" : ""}> Real-time in-app notification popups
          </label>
          <label class="flex items-center gap-2 text-sm mb-4" style="cursor:pointer">
            <input name="weekly_digest" type="checkbox" ${profile.weekly_digest ? "checked" : ""}> Weekly productivity summary digest
          </label>
          <button class="btn btn-primary btn-sm" type="submit">Save Preferences</button>
        </form>
      </div>

      <div class="card">
        <h2 class="card-title mb-3">Change Password</h2>
        <form id="pwForm">
          <div class="form-group"><label class="form-label">Current Password</label><input name="current_password" type="password" class="form-control" required></div>
          <div class="form-group"><label class="form-label">New Password</label><input name="new_password" type="password" class="form-control" required minlength="8"></div>
          <div class="form-group"><label class="form-label">Confirm New Password</label><input name="new_password_confirm" type="password" class="form-control" required minlength="8"></div>
          <button class="btn btn-primary btn-sm" type="submit">Update Password</button>
        </form>
      </div>
    </div>

    <div class="card mb-4">
      <div class="card-header">
        <div>
          <h2 class="card-title">Active Sessions (${sessionsRes.count})</h2>
          <p class="card-subtitle">Manage devices currently signed into your account</p>
        </div>
        <button id="revokeSessionsBtn" class="btn btn-danger-outline btn-sm" type="button">Sign Out Other Devices</button>
      </div>
      <div class="flex-col gap-2">
        ${sessionsRes.sessions.map((s) => `
          <div class="flex items-center justify-between text-sm" style="padding:10px 12px; border:1px solid var(--border-color); border-radius:9px">
            <span>Session <code>${escapeHtml(s.session_key_preview)}</code> ${s.is_current ? '<span class="badge badge-success">Current</span>' : ""}</span>
            <span class="text-xs text-muted">Expires ${new Date(s.expires_at).toLocaleDateString()}</span>
          </div>`).join("")}
      </div>
    </div>

    ${adminReport ? `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Platform Administration Report</h2>
            <p class="card-subtitle">System-wide metrics visible to administrators only</p>
          </div>
          <a href="/admin/" target="_blank" rel="noopener" class="btn btn-secondary btn-sm">Open Django Admin ↗</a>
        </div>
        <div class="kpi-grid" style="margin-bottom:0">
          <div class="kpi-card"><span class="kpi-label">Users</span><span class="kpi-value">${adminReport.total_users}</span></div>
          <div class="kpi-card"><span class="kpi-label">Workspaces</span><span class="kpi-value">${adminReport.total_workspaces}</span></div>
          <div class="kpi-card"><span class="kpi-label">Projects (Private)</span><span class="kpi-value">${adminReport.total_projects} (${adminReport.private_projects})</span></div>
          <div class="kpi-card"><span class="kpi-label">Tasks (Overdue)</span><span class="kpi-value">${adminReport.total_tasks} (${adminReport.overdue_tasks})</span></div>
        </div>
      </div>` : ""}
  `;

  document.getElementById("prefForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const theme = f.theme_preference.value;
    try {
      await api.patch("/api/auth/me/", {
        theme_preference: theme,
        email_notifications: f.email_notifications.checked,
        push_notifications: f.push_notifications.checked,
        weekly_digest: f.weekly_digest.checked,
      });
      ctx.applyTheme(theme);
      toast("Preferences saved!", "success");
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("pwForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      const res = await api.post("/api/auth/password/change/", {
        current_password: f.current_password.value,
        new_password: f.new_password.value,
        new_password_confirm: f.new_password_confirm.value,
      });
      toast(res.message, "success");
      f.reset();
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("revokeSessionsBtn").addEventListener("click", async () => {
    try {
      const res = await api.del("/api/auth/sessions/");
      toast(res.message, "success");
      renderSettings(container, ctx);
    } catch (err) { toast(err.message, "error"); }
  });
}
