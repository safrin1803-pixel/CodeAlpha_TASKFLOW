// Activity Timeline Page
import { api } from "../api.js";
import { avatarHtml, escapeHtml, timeAgo } from "../ui.js";

export async function renderActivity(container, ctx) {
  let projectFilter = "";

  const load = async () => {
    container.innerHTML = `<div class="spinner"></div>`;
    const [logs, projects] = await Promise.all([
      api.get(`/api/activity/${projectFilter ? `?project=${projectFilter}` : ""}`),
      api.get("/api/projects/"),
    ]);

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Activity Timeline</h1>
          <p class="page-subtitle">Complete chronological audit history across your workspaces and projects.</p>
        </div>
        <select id="actProjFilter" class="form-control" style="width:auto; min-width:200px">
          <option value="">All Projects</option>
          ${projects.map((p) => `<option value="${p.id}" ${String(projectFilter) === String(p.id) ? "selected" : ""}>${escapeHtml(p.key)} — ${escapeHtml(p.name)}</option>`).join("")}
        </select>
      </div>

      <div class="card">
        <div class="timeline">
          ${logs.length ? logs.map((a) => `
            <div class="timeline-item">
              ${avatarHtml(a.actor, "avatar-sm")}
              <div style="flex:1; min-width:0">
                <div class="text-sm fw-600">${escapeHtml(a.description)}</div>
                <div class="text-xs text-muted mt-2">
                  ${a.project_name ? `<a href="/projects/${a.project}/board/" data-link>${escapeHtml(a.project_name)}</a> · ` : ""}
                  ${a.workspace_name ? `${escapeHtml(a.workspace_name)} · ` : ""}
                  ${timeAgo(a.created_at)}
                </div>
              </div>
              <span class="badge badge-neutral">${escapeHtml(a.action.replace(".", " "))}</span>
            </div>`).join("") : `<div class="empty-state"><p>No activity entries match your filter.</p></div>`}
        </div>
      </div>
    `;
    document.getElementById("actProjFilter").onchange = (e) => { projectFilter = e.target.value; load(); };
  };

  try { await load(); } catch (err) { container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`; }
}
