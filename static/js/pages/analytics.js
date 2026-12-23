// Productivity Analytics Dashboard with interactive pure-ES6 Canvas charts & CSV export
import { api } from "../api.js";
import { drawDonutChart, drawLineTrendChart, drawWorkloadBarChart } from "../charts.js";
import { escapeHtml } from "../ui.js";

export async function renderAnalytics(container, ctx) {
  let days = 14;
  let projectId = "";

  const load = async () => {
    container.innerHTML = `<div class="spinner"></div>`;
    const [data, projects] = await Promise.all([
      api.get(`/api/analytics/?days=${days}${projectId ? `&project=${projectId}` : ""}`),
      api.get("/api/projects/"),
    ]);
    const s = data.summary;

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Productivity Analytics</h1>
          <p class="page-subtitle">Completion trends, member workload distribution, and project delivery health.</p>
        </div>
        <div class="flex gap-2" style="flex-wrap:wrap">
          <select id="anProjFilter" class="form-control" style="width:auto; min-width:170px">
            <option value="">All Projects</option>
            ${projects.map((p) => `<option value="${p.id}" ${String(projectId) === String(p.id) ? "selected" : ""}>${escapeHtml(p.key)} — ${escapeHtml(p.name)}</option>`).join("")}
          </select>
          <select id="anDaysFilter" class="form-control" style="width:auto">
            <option value="7" ${days === 7 ? "selected" : ""}>Last 7 days</option>
            <option value="14" ${days === 14 ? "selected" : ""}>Last 14 days</option>
            <option value="30" ${days === 30 ? "selected" : ""}>Last 30 days</option>
          </select>
          <button id="anExportCsvBtn" class="btn btn-secondary btn-sm" type="button">Export CSV</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><span class="kpi-label">Total Tasks</span><span class="kpi-value">${s.total_tasks}</span></div>
        <div class="kpi-card"><span class="kpi-label">Completed</span><span class="kpi-value text-success">${s.completed_tasks}</span></div>
        <div class="kpi-card"><span class="kpi-label">Completion Rate</span><span class="kpi-value">${s.completion_rate}%</span><div class="progress mt-2"><div class="progress-fill success" style="width:${s.completion_rate}%"></div></div></div>
        <div class="kpi-card"><span class="kpi-label">Overdue Tasks</span><span class="kpi-value ${s.overdue_tasks > 0 ? "text-danger" : ""}">${s.overdue_tasks}</span></div>
      </section>

      <div class="grid-dash mb-4">
        <div class="card">
          <div class="card-header">
            <div><h2 class="card-title">Task Completion Trend</h2><p class="card-subtitle">Created vs completed tasks over the last ${days} days</p></div>
          </div>
          <canvas id="trendChart" class="chart-canvas"></canvas>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#6366f1"></span>Created</span>
            <span><span class="legend-dot" style="background:#10b981"></span>Completed</span>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div><h2 class="card-title">Tasks by Status</h2><p class="card-subtitle">Current Kanban distribution</p></div>
          </div>
          <canvas id="statusDonut" class="chart-canvas"></canvas>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#64748b"></span>Backlog (${data.by_status.backlog})</span>
            <span><span class="legend-dot" style="background:#3b82f6"></span>To Do (${data.by_status.todo})</span>
            <span><span class="legend-dot" style="background:#f59e0b"></span>In Progress (${data.by_status.in_progress})</span>
            <span><span class="legend-dot" style="background:#8b5cf6"></span>In Review (${data.by_status.in_review})</span>
            <span><span class="legend-dot" style="background:#10b981"></span>Completed (${data.by_status.completed})</span>
          </div>
        </div>
      </div>

      <div class="grid-2 mb-4">
        <div class="card">
          <div class="card-header">
            <div><h2 class="card-title">Team Workload Balance</h2><p class="card-subtitle">Completed, pending, and overdue tasks per member</p></div>
          </div>
          <canvas id="workloadChart" class="chart-canvas"></canvas>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#10b981"></span>Completed</span>
            <span><span class="legend-dot" style="background:#6366f1"></span>Open</span>
            <span><span class="legend-dot" style="background:#ef4444"></span>Overdue</span>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div><h2 class="card-title">Priority Breakdown</h2><p class="card-subtitle">Urgency distribution across active & completed work</p></div>
          </div>
          <canvas id="priorityDonut" class="chart-canvas"></canvas>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#dc2626"></span>Critical (${data.by_priority.critical})</span>
            <span><span class="legend-dot" style="background:#f59e0b"></span>High (${data.by_priority.high})</span>
            <span><span class="legend-dot" style="background:#3b82f6"></span>Medium (${data.by_priority.medium})</span>
            <span><span class="legend-dot" style="background:#64748b"></span>Low (${data.by_priority.low})</span>
          </div>
        </div>
      </div>

      <div class="card">
        <h2 class="card-title mb-3">Project Progress Comparison</h2>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Project</th><th>Total</th><th>Completed</th><th>Overdue</th><th>Progress</th></tr></thead>
            <tbody>
              ${data.project_progress.map((p) => `
                <tr style="cursor:pointer" data-open-board="/projects/${p.id}/board/">
                  <td><div class="flex items-center gap-2"><span class="proj-dot" style="background:${escapeHtml(p.color)}"></span><strong>${escapeHtml(p.name)}</strong> <span class="task-code">${escapeHtml(p.key)}</span></div></td>
                  <td>${p.total}</td>
                  <td class="text-success fw-600">${p.completed}</td>
                  <td>${p.overdue > 0 ? `<span class="badge badge-danger">${p.overdue}</span>` : "0"}</td>
                  <td style="min-width:160px"><div class="flex items-center gap-2"><div class="progress"><div class="progress-fill ${p.percentage === 100 ? "success" : ""}" style="width:${p.percentage}%"></div></div><span class="text-xs fw-700">${p.percentage}%</span></div></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    // Render charts
    drawLineTrendChart(document.getElementById("trendChart"), data.completion_trend);
    drawDonutChart(document.getElementById("statusDonut"), [
      { label: "Backlog", value: data.by_status.backlog, color: "#64748b" },
      { label: "To Do", value: data.by_status.todo, color: "#3b82f6" },
      { label: "In Progress", value: data.by_status.in_progress, color: "#f59e0b" },
      { label: "In Review", value: data.by_status.in_review, color: "#8b5cf6" },
      { label: "Completed", value: data.by_status.completed, color: "#10b981" },
    ]);
    drawDonutChart(document.getElementById("priorityDonut"), [
      { label: "Critical", value: data.by_priority.critical, color: "#dc2626" },
      { label: "High", value: data.by_priority.high, color: "#f59e0b" },
      { label: "Medium", value: data.by_priority.medium, color: "#3b82f6" },
      { label: "Low", value: data.by_priority.low, color: "#64748b" },
    ]);
    drawWorkloadBarChart(document.getElementById("workloadChart"), data.team_workload);

    document.getElementById("anProjFilter").onchange = (e) => { projectId = e.target.value; load(); };
    document.getElementById("anDaysFilter").onchange = (e) => { days = Number(e.target.value); load(); };
    document.getElementById("anExportCsvBtn").onclick = () => {
      const rows = [["Project", "Key", "Total", "Completed", "Overdue", "Completion %"], ...data.project_progress.map((p) => [p.name, p.key, p.total, p.completed, p.overdue, p.percentage])];
      const csv = rows.map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
      const blob = new Blob([csv], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "taskflow-analytics-report.csv";
      a.click();
    };
    container.querySelectorAll("[data-open-board]").forEach((el) => el.addEventListener("click", () => ctx.navigate(el.dataset.openBoard)));
  };

  try { await load(); } catch (err) { container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`; }
}
