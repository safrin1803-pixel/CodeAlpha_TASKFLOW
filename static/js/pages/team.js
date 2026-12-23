// Team Members & Team Workload View
import { api } from "../api.js";
import { avatarHtml, escapeHtml, roleBadge, timeAgo } from "../ui.js";

export async function renderTeam(container, ctx) {
  container.innerHTML = `<div class="spinner"></div>`;
  try {
    const [members, projects] = await Promise.all([
      api.get("/api/team/"),
      api.get("/api/projects/"),
    ]);

    const paint = (list) => {
      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1 class="page-title">Team Members & Workload</h1>
            <p class="page-subtitle">Monitor active assignments, completion balance, and overdue risk per teammate.</p>
          </div>
          <select id="teamProjFilter" class="form-control" style="width:auto; min-width:200px">
            <option value="">All Projects</option>
            ${projects.map((p) => `<option value="${p.id}">${escapeHtml(p.key)} — ${escapeHtml(p.name)}</option>`).join("")}
          </select>
        </div>

        <div class="grid-3 mb-4">
          ${list.map((m) => {
            const pct = m.assigned ? Math.round((m.completed / m.assigned) * 100) : 0;
            return `
            <div class="card">
              <div class="flex items-center gap-3 mb-3">
                ${avatarHtml(m, "avatar-lg")}
                <div style="min-width:0; flex:1">
                  <div class="fw-700" style="font-size:15px">${escapeHtml(m.display_name)}</div>
                  <div class="text-xs text-muted">${escapeHtml(m.job_title || m.email)}</div>
                  <div class="flex gap-1 mt-2" style="flex-wrap:wrap">${m.roles.map((r) => roleBadge(r)).join("")}</div>
                </div>
              </div>
              <div class="grid-2" style="gap:8px; text-align:center; margin-bottom:12px">
                <div style="padding:8px; background:var(--bg-surface-2); border-radius:9px">
                  <div class="fw-700" style="font-size:18px">${m.assigned}</div><div class="text-xs text-muted">Assigned</div>
                </div>
                <div style="padding:8px; background:var(--success-bg); border-radius:9px">
                  <div class="fw-700 text-success" style="font-size:18px">${m.completed}</div><div class="text-xs text-muted">Completed</div>
                </div>
                <div style="padding:8px; background:var(--info-bg); border-radius:9px">
                  <div class="fw-700" style="font-size:18px; color:var(--info)">${m.pending}</div><div class="text-xs text-muted">Pending</div>
                </div>
                <div style="padding:8px; background:${m.overdue > 0 ? "var(--danger-bg)" : "var(--bg-surface-2)"}; border-radius:9px">
                  <div class="fw-700 ${m.overdue > 0 ? "text-danger" : ""}" style="font-size:18px">${m.overdue}</div><div class="text-xs text-muted">Overdue</div>
                </div>
              </div>
              <div class="flex justify-between text-xs mb-2">
                <span class="text-muted">Completion</span><span class="fw-700">${pct}%</span>
              </div>
              <div class="progress mb-2"><div class="progress-fill ${pct >= 75 ? "success" : ""}" style="width:${pct}%"></div></div>
              <div class="text-xs text-muted">Last active: ${m.last_seen_at ? timeAgo(m.last_seen_at) : "Recently"}</div>
            </div>`;
          }).join("")}
        </div>
      `;

      document.getElementById("teamProjFilter").addEventListener("change", async (e) => {
        const pid = e.target.value;
        const filtered = await api.get(pid ? `/api/team/?project=${pid}` : "/api/team/");
        paint(filtered);
        document.getElementById("teamProjFilter").value = pid;
      });
    };

    paint(members);
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
