// Main Dashboard — KPIs, Project Health Monitor, Smart Priority Insights, Upcoming Deadlines, Activity
import { api } from "../api.js";
import { avatarHtml, escapeHtml, priorityBadge, shortDate, statusBadge, timeAgo, toast } from "../ui.js";

export async function renderDashboard(container, ctx) {
  container.innerHTML = `<div class="spinner"></div>`;
  try {
    const data = await api.get("/api/dashboard/");
    const m = data.metrics;
    ctx.setNotifCount(m.unread_notifications);

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Welcome back, ${escapeHtml(ctx.user.first_name || ctx.user.display_name)}</h1>
          <p class="page-subtitle">Overview of your workspaces, open deadlines, and recent project activity.</p>
        </div>
        <div class="flex gap-2">
          <button class="btn btn-secondary" id="dashNewProjectBtn" type="button">+ New Project</button>
          <button class="btn btn-primary" id="dashNewTaskBtn" type="button">+ New Task</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card">
          <span class="kpi-label">Total Tasks</span>
          <span class="kpi-value">${m.total_tasks}</span>
          <span class="kpi-meta">${m.projects_count} active project(s) · ${m.workspaces_count} workspace(s)</span>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Completed</span>
          <span class="kpi-value text-success">${m.completed_tasks}</span>
          <div class="progress mt-2"><div class="progress-fill success" style="width:${m.completion_percentage}%"></div></div>
          <span class="kpi-meta">${m.completion_percentage}% completion rate</span>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Pending Work</span>
          <span class="kpi-value">${m.pending_tasks}</span>
          <span class="kpi-meta">${m.my_open_tasks} assigned to you</span>
        </div>
        <div class="kpi-card" style="${m.overdue_tasks > 0 ? "border-color:rgba(239,68,68,.45)" : ""}">
          <span class="kpi-label">Overdue Tasks</span>
          <span class="kpi-value ${m.overdue_tasks > 0 ? "text-danger" : ""}">${m.overdue_tasks}</span>
          <span class="kpi-meta">${m.overdue_tasks > 0 ? "Needs immediate attention" : "All deadlines on track!"}</span>
        </div>
      </section>

      ${data.smart_alerts.length ? `
      <div class="smart-box mb-4">
        <div class="flex items-center justify-between mb-2" style="flex-wrap:wrap; gap:8px">
          <div class="flex items-center gap-2">
            <span class="badge badge-brand">Priority Suggestions</span>
            <span class="fw-700 text-sm">${data.smart_alerts.length} task(s) recommended for priority escalation</span>
          </div>
          <a href="/analytics/" data-link class="text-xs fw-600">View analytics →</a>
        </div>
        <div class="flex-col gap-2">
          ${data.smart_alerts.map((a) => `
            <div class="flex items-center justify-between gap-3" style="background:var(--bg-surface); padding:9px 12px; border-radius:9px; border:1px solid var(--border-color); flex-wrap:wrap">
              <div style="min-width:0; flex:1">
                <span class="task-code">${escapeHtml(a.task_code)}</span>
                <span class="fw-600 text-sm" style="margin-left:6px">${escapeHtml(a.title)}</span>
                <div class="text-xs text-muted">${escapeHtml(a.reasons.join(" · "))}</div>
              </div>
              <div class="flex items-center gap-2">
                ${priorityBadge(a.current_priority)} <span class="text-xs text-muted">→</span> ${priorityBadge(a.suggested_priority)}
                <button class="btn btn-primary btn-sm" data-apply-smart="${a.task_id}" type="button">Apply</button>
              </div>
            </div>
          `).join("")}
        </div>
      </div>` : ""}

      <div class="grid-dash mb-4">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Project Health Monitor</h2>
              <p class="card-subtitle">Completion rate, pending work, and deadline health</p>
            </div>
            <a href="/workspaces/" data-link class="btn btn-ghost btn-sm">All projects →</a>
          </div>
          ${data.project_health.length ? `
          <div class="table-wrap">
            <table class="table">
              <thead>
                <tr><th>Project</th><th>Progress</th><th>Done / Total</th><th>Overdue</th><th>Health</th></tr>
              </thead>
              <tbody>
                ${data.project_health.map((p) => {
                  const hBadge = p.deadline_status === "overdue"
                    ? '<span class="badge badge-danger">Overdue</span>'
                    : p.deadline_status === "at_risk"
                    ? '<span class="badge badge-warning">At Risk</span>'
                    : '<span class="badge badge-success">On Track</span>';
                  return `
                  <tr style="cursor:pointer" data-open-board="/projects/${p.id}/board/">
                    <td>
                      <div class="flex items-center gap-2">
                        <span class="proj-dot" style="background:${escapeHtml(p.color)}"></span>
                        <div>
                          <div class="fw-600">${escapeHtml(p.name)}</div>
                          <div class="text-xs text-muted">${escapeHtml(p.key)}${p.deadline ? ` · Due ${shortDate(p.deadline)}` : ""}</div>
                        </div>
                      </div>
                    </td>
                    <td style="min-width:120px">
                      <div class="flex items-center gap-2">
                        <div class="progress"><div class="progress-fill ${p.completion_percentage === 100 ? "success" : ""}" style="width:${p.completion_percentage}%"></div></div>
                        <span class="text-xs fw-600">${p.completion_percentage}%</span>
                      </div>
                    </td>
                    <td class="text-sm fw-600">${p.completed_tasks} / ${p.total_tasks}</td>
                    <td>${p.overdue_tasks > 0 ? `<span class="badge badge-danger">${p.overdue_tasks}</span>` : '<span class="text-muted text-sm">0</span>'}</td>
                    <td>${hBadge}</td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table>
          </div>` : `<div class="empty-state"><h3>No projects yet</h3><p>Create your first project to start tracking progress.</p></div>`}
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Upcoming Deadlines</h2>
              <p class="card-subtitle">Next 7 days</p>
            </div>
            <a href="/calendar/" data-link class="btn btn-ghost btn-sm">Calendar →</a>
          </div>
          <div class="flex-col gap-2">
            ${data.upcoming_deadlines.length ? data.upcoming_deadlines.map((t) => `
              <div class="flex items-center justify-between gap-2" style="padding:10px; border:1px solid var(--border-color); border-radius:10px; cursor:pointer" data-open-task="${t.id}">
                <div style="min-width:0; flex:1">
                  <div class="flex items-center gap-2">
                    <span class="task-code">${escapeHtml(t.task_code)}</span>
                    ${priorityBadge(t.priority)}
                  </div>
                  <div class="fw-600 text-sm mt-2" style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis">${escapeHtml(t.title)}</div>
                </div>
                <div style="text-align:right">
                  <div class="text-xs fw-600">${shortDate(t.due_date)}</div>
                  <div class="mt-2">${avatarHtml(t.assignee_detail, "avatar-sm")}</div>
                </div>
              </div>
            `).join("") : `<div class="empty-state"><p>No deadlines in the next 7 days.</p></div>`}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Recent Activity</h2>
            <p class="card-subtitle">Live updates across all accessible projects</p>
          </div>
          <a href="/activity/" data-link class="btn btn-ghost btn-sm">Full timeline →</a>
        </div>
        <div class="timeline">
          ${data.recent_activity.length ? data.recent_activity.map((a) => `
            <div class="timeline-item">
              ${avatarHtml(a.actor, "avatar-sm")}
              <div style="flex:1; min-width:0">
                <div class="text-sm">${escapeHtml(a.description)}</div>
                <div class="text-xs text-muted mt-2">${a.project_name ? `${escapeHtml(a.project_name)} · ` : ""}${timeAgo(a.created_at)}</div>
              </div>
              ${a.project ? statusBadge(a.action.includes("completed") ? "completed" : "in_progress").replace("In Progress", escapeHtml(a.action.split(".")[1] || "update")) : ""}
            </div>
          `).join("") : `<div class="empty-state"><p>No recent activity yet.</p></div>`}
        </div>
      </div>
    `;

    document.getElementById("dashNewProjectBtn")?.addEventListener("click", () => ctx.openNewProjectModal());
    document.getElementById("dashNewTaskBtn")?.addEventListener("click", () => ctx.openNewTaskModal());
    container.querySelectorAll("[data-open-board]").forEach((el) => {
      el.addEventListener("click", () => ctx.navigate(el.dataset.openBoard));
    });
    container.querySelectorAll("[data-open-task]").forEach((el) => {
      el.addEventListener("click", () => ctx.openTaskDrawer(Number(el.dataset.openTask)));
    });
    container.querySelectorAll("[data-apply-smart]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api.post(`/api/tasks/${btn.dataset.applySmart}/smart-priority/`);
          toast("Smart priority applied!", "success");
          renderDashboard(container, ctx);
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
