// Interactive Drag-and-Drop Kanban Board with Filters, Search, Sort, Presence & Real-Time Sync
import { api } from "../api.js";
import { avatarHtml, escapeHtml, priorityBadge, shortDate, toast } from "../ui.js";

let currentBoardState = null;

export async function renderBoard(container, ctx, projectId, opts = {}) {
  const filters = opts.filters || { q: "", priority: "", assignee: "", label: "", sort: "position", overdue: false };
  container.innerHTML = `<div class="spinner"></div>`;

  const loadBoardData = async () => {
    const params = new URLSearchParams();
    if (filters.q) params.set("q", filters.q);
    if (filters.priority) params.set("priority", filters.priority);
    if (filters.assignee) params.set("assignee", filters.assignee);
    if (filters.label) params.set("label", filters.label);
    if (filters.sort) params.set("sort", filters.sort);
    if (filters.overdue) params.set("overdue", "1");
    return api.get(`/api/projects/${projectId}/board-data/?${params.toString()}`);
  };

  try {
    const data = await loadBoardData();
    currentBoardState = { projectId, data, filters, container, ctx };
    paintBoard(container, ctx, data, filters, async (reloadFilters) => {
      Object.assign(filters, reloadFilters || {});
      try {
        const refreshed = await loadBoardData();
        currentBoardState.data = refreshed;
        renderColumnsOnly(refreshed, ctx, projectId, async () => {
          const d = await loadBoardData();
          currentBoardState.data = d;
          renderColumnsOnly(d, ctx, projectId);
        });
      } catch (err) { toast(err.message, "error"); }
    });

    // Subscribe to real-time updates for this project
    ctx.setActiveBoardProject(projectId, (event, payload) => {
      if (!currentBoardState || currentBoardState.projectId !== Number(projectId)) return;
      if (["task.created", "task.updated", "task.moved", "task.deleted"].includes(event)) {
        loadBoardData().then((refreshed) => {
          currentBoardState.data = refreshed;
          renderColumnsOnly(refreshed, ctx, projectId);
        }).catch(() => {});
      }
      if (event === "comment.created" && ctx.onLiveComment) {
        ctx.onLiveComment(payload);
      }
    }, (onlineMembers) => {
      renderPresenceBar(onlineMembers);
    });

    // Open task drawer automatically if ?task=<id> in URL
    const urlTask = new URLSearchParams(location.search).get("task");
    if (urlTask) {
      ctx.openTaskDrawer(Number(urlTask));
    }
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

function renderPresenceBar(members = []) {
  const el = document.getElementById("boardPresenceBar");
  if (!el) return;
  if (!members.length) { el.innerHTML = ""; return; }
  el.innerHTML = `
    <span class="text-xs text-muted fw-600">${members.length} online</span>
    <div class="avatar-stack">
      ${members.slice(0, 5).map((m) => avatarHtml(m, "avatar-sm")).join("")}
    </div>`;
}

function paintBoard(container, ctx, data, filters, onFilterChange) {
  const p = data.project;
  container.innerHTML = `
    <div class="page-header" style="margin-bottom:14px">
      <div class="flex items-center gap-3">
        <div class="project-key-badge" style="background:${escapeHtml(p.color)}">${escapeHtml(p.key)}</div>
        <div>
          <h1 class="page-title" style="font-size:21px">${escapeHtml(p.name)}</h1>
          <p class="page-subtitle">${escapeHtml(p.workspace_name)} · ${escapeHtml(data.board.name)}${p.deadline ? ` · Due ${shortDate(p.deadline)}` : ""}</p>
        </div>
      </div>
      <div class="flex items-center gap-3" style="flex-wrap:wrap">
        <div id="boardPresenceBar" class="flex items-center gap-2"></div>
        <a href="/projects/${p.id}/" data-link class="btn btn-secondary btn-sm">Overview & Team</a>
        <button class="btn btn-primary btn-sm" id="boardNewTaskBtn" type="button">+ Add Task</button>
      </div>
    </div>

    <div class="board-toolbar">
      <div class="board-filters">
        <input id="bfSearch" type="search" class="form-control" placeholder="Filter by title or ID..." value="${escapeHtml(filters.q)}">
        <select id="bfPriority" class="form-control">
          <option value="">All Priorities</option>
          <option value="critical" ${filters.priority === "critical" ? "selected" : ""}>Critical</option>
          <option value="high" ${filters.priority === "high" ? "selected" : ""}>High</option>
          <option value="medium" ${filters.priority === "medium" ? "selected" : ""}>Medium</option>
          <option value="low" ${filters.priority === "low" ? "selected" : ""}>Low</option>
        </select>
        <select id="bfAssignee" class="form-control">
          <option value="">All Members</option>
          <option value="me" ${filters.assignee === "me" ? "selected" : ""}>Assigned to me</option>
          <option value="unassigned" ${filters.assignee === "unassigned" ? "selected" : ""}>Unassigned</option>
          ${data.members.map((m) => `<option value="${m.id}" ${String(filters.assignee) === String(m.id) ? "selected" : ""}>${escapeHtml(m.display_name)}</option>`).join("")}
        </select>
        <select id="bfLabel" class="form-control">
          <option value="">All Labels</option>
          ${data.labels.map((l) => `<option value="${l.id}" ${String(filters.label) === String(l.id) ? "selected" : ""}>${escapeHtml(l.name)}</option>`).join("")}
        </select>
        <select id="bfSort" class="form-control">
          <option value="position" ${filters.sort === "position" ? "selected" : ""}>Sort: Board Order</option>
          <option value="priority" ${filters.sort === "priority" ? "selected" : ""}>Sort: Priority</option>
          <option value="due_date" ${filters.sort === "due_date" ? "selected" : ""}>Sort: Due Date</option>
          <option value="created" ${filters.sort === "created" ? "selected" : ""}>Sort: Newest</option>
        </select>
        <label class="flex items-center gap-1 text-xs fw-600 text-muted" style="cursor:pointer; margin-left:4px">
          <input id="bfOverdue" type="checkbox" ${filters.overdue ? "checked" : ""}> Overdue only
        </label>
      </div>
      <button id="bfResetBtn" class="btn btn-ghost btn-sm" type="button">Reset</button>
    </div>

    <div id="kanbanWrapper" class="kanban-wrapper"></div>
  `;

  renderColumnsOnly(data, ctx, p.id);

  document.getElementById("boardNewTaskBtn").addEventListener("click", () => {
    ctx.openNewTaskModal({ projectId: p.id, onSaved: () => onFilterChange() });
  });

  let debounce;
  document.getElementById("bfSearch").addEventListener("input", (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => onFilterChange({ q: e.target.value.trim() }), 220);
  });
  document.getElementById("bfPriority").addEventListener("change", (e) => onFilterChange({ priority: e.target.value }));
  document.getElementById("bfAssignee").addEventListener("change", (e) => onFilterChange({ assignee: e.target.value }));
  document.getElementById("bfLabel").addEventListener("change", (e) => onFilterChange({ label: e.target.value }));
  document.getElementById("bfSort").addEventListener("change", (e) => onFilterChange({ sort: e.target.value }));
  document.getElementById("bfOverdue").addEventListener("change", (e) => onFilterChange({ overdue: e.target.checked }));
  document.getElementById("bfResetBtn").addEventListener("click", () => {
    document.getElementById("bfSearch").value = "";
    document.getElementById("bfPriority").value = "";
    document.getElementById("bfAssignee").value = "";
    document.getElementById("bfLabel").value = "";
    document.getElementById("bfSort").value = "position";
    document.getElementById("bfOverdue").checked = false;
    onFilterChange({ q: "", priority: "", assignee: "", label: "", sort: "position", overdue: false });
  });
}

function renderColumnsOnly(data, ctx, projectId) {
  const wrapper = document.getElementById("kanbanWrapper");
  if (!wrapper) return;

  const tasksByCol = {};
  data.columns.forEach((c) => { tasksByCol[c.id] = []; });
  data.tasks.forEach((t) => {
    if (!tasksByCol[t.column]) tasksByCol[t.column] = [];
    tasksByCol[t.column].push(t);
  });

  wrapper.innerHTML = data.columns.map((col) => {
    const colTasks = tasksByCol[col.id] || [];
    return `
      <section class="kanban-col" data-col-id="${col.id}">
        <div class="kanban-col-head">
          <div class="col-title-wrap">
            <span class="col-dot" style="background:${escapeHtml(col.color)}"></span>
            <span>${escapeHtml(col.name)}</span>
          </div>
          <span class="col-count">${colTasks.length}</span>
        </div>
        <div class="kanban-col-body" data-drop-col="${col.id}">
          ${colTasks.map((t) => taskCardHtml(t)).join("")}
        </div>
        <button class="btn btn-sm col-add-btn" data-add-col="${col.id}" type="button">+ Add card</button>
      </section>`;
  }).join("");

  // Click card to open task drawer
  wrapper.querySelectorAll(".task-card").forEach((card) => {
    card.addEventListener("click", () => {
      if (card.dataset.justDragged === "1") return;
      ctx.openTaskDrawer(Number(card.dataset.taskId));
    });
    card.addEventListener("dragstart", (e) => {
      card.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", card.dataset.taskId);
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("dragging");
      card.dataset.justDragged = "1";
      setTimeout(() => { card.dataset.justDragged = "0"; }, 120);
      wrapper.querySelectorAll(".kanban-col").forEach((c) => c.classList.remove("drag-over"));
    });
  });

  // Quick add card per column
  wrapper.querySelectorAll("[data-add-col]").forEach((btn) => {
    btn.addEventListener("click", () => {
      ctx.openNewTaskModal({
        projectId: Number(projectId),
        columnId: Number(btn.dataset.addCol),
        onSaved: () => refreshCurrentBoard(),
      });
    });
  });

  // Drag-and-drop columns with DB persistence
  wrapper.querySelectorAll(".kanban-col-body").forEach((zone) => {
    const colEl = zone.closest(".kanban-col");
    zone.addEventListener("dragover", (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      colEl.classList.add("drag-over");
      const dragging = wrapper.querySelector(".task-card.dragging");
      if (!dragging) return;
      const after = getDragAfterElement(zone, e.clientY);
      if (!after) zone.appendChild(dragging);
      else zone.insertBefore(dragging, after);
    });
    zone.addEventListener("dragleave", (e) => {
      if (!zone.contains(e.relatedTarget)) colEl.classList.remove("drag-over");
    });
    zone.addEventListener("drop", async (e) => {
      e.preventDefault();
      colEl.classList.remove("drag-over");
      const taskId = Number(e.dataTransfer.getData("text/plain"));
      const targetColId = Number(zone.dataset.dropCol);
      if (!taskId || !targetColId) return;

      const cardsInZone = Array.from(zone.querySelectorAll(".task-card"));
      const newPos = cardsInZone.findIndex((c) => Number(c.dataset.taskId) === taskId);

      // Update column counts optimistically
      wrapper.querySelectorAll(".kanban-col").forEach((c) => {
        const cnt = c.querySelectorAll(".task-card").length;
        c.querySelector(".col-count").textContent = cnt;
      });

      try {
        await api.post(`/api/tasks/${taskId}/move/`, {
          column_id: targetColId,
          position: Math.max(0, newPos),
        });
        toast("Task moved and saved.", "success");
      } catch (err) {
        toast(`Could not move task: ${err.message}`, "error");
        refreshCurrentBoard();
      }
    });
  });
}

function getDragAfterElement(container, y) {
  const draggableElements = [...container.querySelectorAll(".task-card:not(.dragging)")];
  return draggableElements.reduce(
    (closest, child) => {
      const box = child.getBoundingClientRect();
      const offset = y - box.top - box.height / 2;
      if (offset < 0 && offset > closest.offset) {
        return { offset, element: child };
      }
      return closest;
    },
    { offset: Number.NEGATIVE_INFINITY, element: null }
  ).element;
}

function taskCardHtml(t) {
  const smartHint = t.smart_priority && t.smart_priority.should_change && ["critical", "high"].includes(t.smart_priority.suggested_priority)
    ? `<div class="smart-tip">Suggested: ${escapeHtml(t.smart_priority.suggested_priority)}</div>`
    : "";
  const labelsHtml = (t.labels_detail || []).slice(0, 3)
    .map((l) => `<span class="task-label-chip" style="background:${escapeHtml(l.color)}">${escapeHtml(l.name)}</span>`).join("");

  return `
    <article class="task-card ${t.is_overdue ? "overdue" : ""}" draggable="true" data-task-id="${t.id}">
      <div class="task-card-top">
        <span class="task-code">${escapeHtml(t.task_code)}</span>
        ${priorityBadge(t.priority)}
      </div>
      ${smartHint}
      <div class="task-card-title">${escapeHtml(t.title)}</div>
      ${labelsHtml ? `<div class="task-labels">${labelsHtml}</div>` : ""}
      ${t.completion_percentage > 0 && t.completion_percentage < 100 ? `
        <div class="progress mb-2"><div class="progress-fill" style="width:${t.completion_percentage}%"></div></div>` : ""}
      <div class="task-card-foot">
        <div class="task-meta-group">
          ${t.due_date ? `<span class="task-meta-item ${t.is_overdue ? "text-danger fw-700" : ""}">📅 ${shortDate(t.due_date)}</span>` : ""}
          ${t.subtask_total ? `<span class="task-meta-item">☑ ${t.subtask_done}/${t.subtask_total}</span>` : ""}
          ${t.comment_count ? `<span class="task-meta-item">💬 ${t.comment_count}</span>` : ""}
          ${t.attachment_count ? `<span class="task-meta-item">📎 ${t.attachment_count}</span>` : ""}
        </div>
        ${avatarHtml(t.assignee_detail, "avatar-sm")}
      </div>
    </article>`;
}

export async function refreshCurrentBoard() {
  if (!currentBoardState) return;
  const { projectId, filters, ctx } = currentBoardState;
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.assignee) params.set("assignee", filters.assignee);
  if (filters.label) params.set("label", filters.label);
  if (filters.sort) params.set("sort", filters.sort);
  if (filters.overdue) params.set("overdue", "1");
  try {
    const data = await api.get(`/api/projects/${projectId}/board-data/?${params.toString()}`);
    currentBoardState.data = data;
    renderColumnsOnly(data, ctx, projectId);
  } catch {}
}
