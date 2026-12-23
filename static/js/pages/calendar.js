// Calendar View — Monthly grid displaying tasks and project deadlines
import { api } from "../api.js";
import { escapeHtml, priorityBadge, shortDate } from "../ui.js";

const PRIO_COLOR = {
  low: "#64748b",
  medium: "#3b82f6",
  high: "#d97706",
  critical: "#dc2626",
};

export async function renderCalendar(container, ctx) {
  let viewDate = new Date();
  viewDate.setDate(1);
  let projectFilter = "";

  const loadAndRender = async () => {
    container.innerHTML = `<div class="spinner"></div>`;
    const year = viewDate.getFullYear();
    const month = viewDate.getMonth();
    const monthKey = `${year}-${String(month + 1).padStart(2, "0")}`;
    const [calData, projects] = await Promise.all([
      api.get(`/api/calendar/?month=${monthKey}${projectFilter ? `&project=${projectFilter}` : ""}`),
      api.get("/api/projects/"),
    ]);

    const firstDayIdx = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const todayStr = new Date().toISOString().slice(0, 10);

    const eventsByDate = {};
    (calData.tasks || []).forEach((t) => {
      if (!t.due_date) return;
      (eventsByDate[t.due_date] ||= []).push({ type: "task", data: t });
    });
    (calData.project_deadlines || []).forEach((p) => {
      if (projectFilter && String(p.id) !== String(projectFilter)) return;
      (eventsByDate[p.deadline] ||= []).push({ type: "project", data: p });
    });

    const cells = [];
    for (let i = 0; i < firstDayIdx; i++) {
      cells.push(`<div class="cal-cell other-month"></div>`);
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const dateStr = `${year}-${String(month + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const evts = eventsByDate[dateStr] || [];
      cells.push(`
        <div class="cal-cell ${dateStr === todayStr ? "today" : ""}">
          <span class="cal-day-num">${d}</span>
          ${evts.slice(0, 3).map((ev) => ev.type === "task"
            ? `<div class="cal-event" style="background:${ev.data.status === "completed" ? "#10b981" : (PRIO_COLOR[ev.data.priority] || "#4f46e5")}" data-open-task="${ev.data.id}" title="${escapeHtml(ev.data.task_code + ": " + ev.data.title)}">${escapeHtml(ev.data.task_code)} ${escapeHtml(ev.data.title)}</div>`
            : `<div class="cal-event" style="background:${escapeHtml(ev.data.color || "#7c3aed")}" data-open-proj="/projects/${ev.data.id}/" title="Project Deadline: ${escapeHtml(ev.data.name)}">★ ${escapeHtml(ev.data.key)} Due</div>`
          ).join("")}
          ${evts.length > 3 ? `<span class="text-xs text-muted">+${evts.length - 3} more</span>` : ""}
        </div>`);
    }
    while (cells.length % 7 !== 0) {
      cells.push(`<div class="cal-cell other-month"></div>`);
    }

    const monthTitle = viewDate.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Calendar — ${escapeHtml(monthTitle)}</h1>
          <p class="page-subtitle">Visualize task due dates and project deadlines across your schedule.</p>
        </div>
        <div class="flex items-center gap-2" style="flex-wrap:wrap">
          <select id="calProjFilter" class="form-control" style="width:auto; min-width:170px">
            <option value="">All Projects</option>
            ${projects.map((p) => `<option value="${p.id}" ${String(projectFilter) === String(p.id) ? "selected" : ""}>${escapeHtml(p.key)} — ${escapeHtml(p.name)}</option>`).join("")}
          </select>
          <button class="btn btn-secondary btn-sm" id="calPrevBtn" type="button">← Prev</button>
          <button class="btn btn-secondary btn-sm" id="calTodayBtn" type="button">Today</button>
          <button class="btn btn-secondary btn-sm" id="calNextBtn" type="button">Next →</button>
        </div>
      </div>

      <div class="card mb-4" style="padding:0; overflow:hidden">
        <div class="calendar-grid">
          ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((w) => `<div class="cal-weekday">${w}</div>`).join("")}
          ${cells.join("")}
        </div>
      </div>

      <div class="card">
        <h2 class="card-title mb-3">Agenda This Month (${calData.tasks.length} tasks)</h2>
        ${calData.tasks.length ? `
          <div class="table-wrap"><table class="table">
            <thead><tr><th>Due Date</th><th>Task</th><th>Project</th><th>Priority</th><th>Status</th></tr></thead>
            <tbody>
              ${calData.tasks.map((t) => `
                <tr style="cursor:pointer" data-open-task="${t.id}">
                  <td class="text-sm fw-600 ${t.is_overdue ? "text-danger" : ""}">${shortDate(t.due_date)}${t.is_overdue ? " (Overdue)" : ""}</td>
                  <td><span class="task-code">${escapeHtml(t.task_code)}</span> <span class="fw-600">${escapeHtml(t.title)}</span></td>
                  <td class="text-sm text-muted">${escapeHtml(t.project_name)}</td>
                  <td>${priorityBadge(t.priority)}</td>
                  <td class="text-xs text-muted">${escapeHtml(t.column_name)}</td>
                </tr>`).join("")}
            </tbody>
          </table></div>` : `<div class="empty-state"><p>No task deadlines scheduled for this month.</p></div>`}
      </div>
    `;

    document.getElementById("calPrevBtn").onclick = () => { viewDate.setMonth(viewDate.getMonth() - 1); loadAndRender(); };
    document.getElementById("calNextBtn").onclick = () => { viewDate.setMonth(viewDate.getMonth() + 1); loadAndRender(); };
    document.getElementById("calTodayBtn").onclick = () => { viewDate = new Date(); viewDate.setDate(1); loadAndRender(); };
    document.getElementById("calProjFilter").onchange = (e) => { projectFilter = e.target.value; loadAndRender(); };
    container.querySelectorAll("[data-open-task]").forEach((el) => el.addEventListener("click", () => ctx.openTaskDrawer(Number(el.dataset.openTask))));
    container.querySelectorAll("[data-open-proj]").forEach((el) => el.addEventListener("click", () => ctx.navigate(el.dataset.openProj)));
  };

  try { await loadAndRender(); } catch (err) { container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`; }
}
