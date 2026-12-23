// Slide-over Task Details Panel (Subtasks, Attachments, Comments, Replies, @Mentions, Smart Priority)
import { api } from "../api.js?v=3";
import { avatarHtml, confirmDialog, escapeHtml, formatBytes, formatMentions, priorityBadge, statusBadge, timeAgo, toast } from "../ui.js?v=3";
import { refreshCurrentBoard } from "./board.js?v=4";

let openTaskId = null;

export async function openTaskDrawer(taskId, ctx) {
  openTaskId = taskId;
  const root = document.getElementById("drawerRoot");
  root.innerHTML = `<div class="drawer-backdrop"><div class="drawer"><div class="spinner"></div></div></div>`;

  try {
    const task = await api.get(`/api/tasks/${taskId}/`);
    const members = await api.get(`/api/projects/${task.project}/members/`);
    renderDrawer(root, task, members, ctx);
  } catch (err) {
    root.innerHTML = "";
    toast(err.message, "error");
  }
}

export function closeTaskDrawer() {
  openTaskId = null;
  const root = document.getElementById("drawerRoot");
  if (root) root.innerHTML = "";
}

export function getOpenTaskId() {
  return openTaskId;
}

function renderDrawer(root, task, members, ctx) {
  const sp = task.smart_priority || {};
  root.innerHTML = `
    <div class="drawer-backdrop" id="drawerBackdrop">
      <div class="drawer" role="dialog" aria-modal="true">
        <div class="drawer-header">
          <div class="flex items-center gap-2">
            <span class="badge badge-brand">${escapeHtml(task.project_key)}</span>
            <span class="task-code" style="font-size:13px">${escapeHtml(task.task_code)}</span>
            ${statusBadge(task.status)}
            ${task.is_overdue ? '<span class="badge badge-danger">Overdue</span>' : ""}
          </div>
          <div class="flex items-center gap-2">
            <button id="tdDeleteBtn" class="btn btn-danger-outline btn-sm" type="button">Delete</button>
            <button id="tdCloseBtn" class="btn btn-ghost btn-icon" type="button" aria-label="Close">✕</button>
          </div>
        </div>

        <div class="drawer-body">
          <!-- Title & Description -->
          <form id="tdMetaForm">
            <div class="form-group">
              <input name="title" class="form-control fw-700" style="font-size:17px" value="${escapeHtml(task.title)}" required>
            </div>
            <div class="form-group">
              <label class="form-label">Description</label>
              <textarea name="description" class="form-control" rows="3" placeholder="Add context, acceptance criteria, or links...">${escapeHtml(task.description)}</textarea>
            </div>

            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Status</label>
                <select name="status" class="form-control">
                  ${[
                    ["backlog", "Backlog"],
                    ["todo", "To Do"],
                    ["in_progress", "In Progress"],
                    ["in_review", "In Review"],
                    ["completed", "Completed"],
                  ].map(([k, lbl]) => `<option value="${k}" ${task.status === k ? "selected" : ""}>${lbl}</option>`).join("")}
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Priority</label>
                <select name="priority" class="form-control">
                  ${["low", "medium", "high", "critical"].map((p) => `<option value="${p}" ${task.priority === p ? "selected" : ""}>${p.toUpperCase()}</option>`).join("")}
                </select>
              </div>
            </div>

            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Assignee</label>
                <select name="assignee" class="form-control">
                  <option value="">Unassigned</option>
                  ${members.map((m) => `<option value="${m.user.id}" ${task.assignee === m.user.id ? "selected" : ""}>${escapeHtml(m.user.display_name)} (@${escapeHtml(m.user.username)})</option>`).join("")}
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Due Date</label>
                <input name="due_date" type="date" class="form-control" value="${task.due_date || ""}">
              </div>
            </div>

            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Estimated Effort (hours)</label>
                <input name="estimated_hours" type="number" step="0.5" min="0" class="form-control" value="${task.estimated_hours || 0}">
              </div>
              <div class="form-group">
                <label class="form-label">Completion (${task.completion_percentage}%)</label>
                <input name="completion_percentage" type="range" min="0" max="100" value="${task.completion_percentage}" style="width:100%; margin-top:8px">
              </div>
            </div>

            <div class="flex justify-between items-center">
              <span class="text-xs text-muted">Created ${timeAgo(task.created_at)} by ${escapeHtml(task.reporter_detail?.display_name || "System")}</span>
              <button class="btn btn-primary btn-sm" type="submit">Save Task Changes</button>
            </div>
          </form>

          <!-- Smart Priority Recommendation -->
          <div class="smart-box">
            <div class="flex items-center justify-between gap-2" style="flex-wrap:wrap">
              <div>
                <span class="badge badge-brand">Priority Score: ${sp.score ?? 0}/100</span>
                <span class="text-xs fw-600" style="margin-left:6px">Suggested: ${priorityBadge(sp.suggested_priority || task.priority)}</span>
              </div>
              ${sp.should_change ? `<button id="applySmartBtn" class="btn btn-primary btn-sm" type="button">Apply Suggested Priority</button>` : `<span class="text-xs text-success fw-600">✓ Optimal priority</span>`}
            </div>
            <div class="text-xs text-muted mt-2">${(sp.reasons || []).map((r) => `• ${escapeHtml(r)}`).join(" ")}</div>
          </div>

          <!-- Subtasks -->
          <section>
            <div class="flex items-center justify-between mb-2">
              <div class="drawer-section-title" style="margin:0">Subtasks (${task.subtask_done}/${task.subtask_total})</div>
              <span class="text-xs fw-700">${task.completion_percentage}% complete</span>
            </div>
            <div class="progress mb-2"><div class="progress-fill success" id="tdProgressBar" style="width:${task.completion_percentage}%"></div></div>
            <div class="flex-col gap-2 mb-2" id="tdSubtasksList">
              ${(task.subtasks || []).map((s) => `
                <div class="subtask-item ${s.is_completed ? "done" : ""}">
                  <input type="checkbox" ${s.is_completed ? "checked" : ""} data-toggle-subtask="${s.id}">
                  <span style="flex:1" class="text-sm">${escapeHtml(s.title)}</span>
                  <button class="btn btn-ghost btn-sm text-danger" data-del-subtask="${s.id}" type="button">✕</button>
                </div>`).join("")}
            </div>
            <form id="addSubtaskForm" class="flex gap-2">
              <input name="title" class="form-control" placeholder="Add a subtask..." required>
              <button class="btn btn-secondary btn-sm" type="submit">Add</button>
            </form>
          </section>

          <!-- File Attachments -->
          <section>
            <div class="drawer-section-title">Attachments (${(task.attachments || []).length})</div>
            <div class="flex-col gap-2 mb-2">
              ${(task.attachments || []).map((att) => `
                <div class="flex items-center justify-between gap-2" style="padding:8px 12px; border:1px solid var(--border-color); border-radius:9px; background:var(--bg-surface-2)">
                  <div style="min-width:0">
                    <a href="${escapeHtml(att.file_url)}" target="_blank" rel="noopener" class="fw-600 text-sm">📎 ${escapeHtml(att.original_filename)}</a>
                    <div class="text-xs text-muted">${formatBytes(att.file_size)} · ${escapeHtml(att.uploaded_by?.display_name || "")} · ${timeAgo(att.created_at)}</div>
                  </div>
                  <button class="btn btn-ghost btn-sm text-danger" data-del-att="${att.id}" type="button">Delete</button>
                </div>`).join("") || `<p class="text-xs text-muted">No files attached yet.</p>`}
            </div>
            <label class="btn btn-secondary btn-sm" style="cursor:pointer; display:inline-flex">
              Upload File (max 10 MB)
              <input id="tdFileInput" type="file" hidden>
            </label>
          </section>

          <!-- Comments & Threaded Replies -->
          <section>
            <div class="drawer-section-title">Comments & Discussion (${(task.comments || []).length})</div>
            <form id="addCommentForm" class="mb-3">
              <textarea name="content" class="form-control mb-2" rows="2" placeholder="Write a comment... Tip: tag members with @${escapeHtml(members[0]?.user.username || "username")}" required></textarea>
              <div class="flex items-center justify-between" style="flex-wrap:wrap; gap:8px">
                <div class="flex gap-1" style="flex-wrap:wrap">
                  ${members.slice(0, 4).map((m) => `<button type="button" class="btn btn-ghost btn-sm text-xs" data-mention="@${escapeHtml(m.user.username)}">@${escapeHtml(m.user.username)}</button>`).join("")}
                </div>
                <button class="btn btn-primary btn-sm" type="submit">Post Comment</button>
              </div>
            </form>

            <div class="flex-col gap-3" id="tdCommentsList">
              ${(task.comments || []).map((c) => `
                <div class="comment-item" data-comment-id="${c.id}">
                  <div class="flex items-center justify-between gap-2 mb-2">
                    <div class="flex items-center gap-2">
                      ${avatarHtml(c.author, "avatar-sm")}
                      <span class="fw-600 text-sm">${escapeHtml(c.author.display_name)}</span>
                      <span class="text-xs text-muted">${timeAgo(c.created_at)}${c.is_edited ? " · edited" : ""}</span>
                    </div>
                    <div class="flex gap-1">
                      <button class="btn btn-ghost btn-sm text-xs" data-reply-btn="${c.id}" type="button">Reply</button>
                      ${c.can_edit ? `<button class="btn btn-ghost btn-sm text-xs" data-edit-comment="${c.id}" type="button">Edit</button><button class="btn btn-ghost btn-sm text-xs text-danger" data-del-comment="${c.id}" type="button">Delete</button>` : ""}
                    </div>
                  </div>
                  <div class="text-sm comment-body">${formatMentions(c.content)}</div>
                  ${(c.replies || []).map((r) => `
                    <div class="comment-reply">
                      <div class="flex items-center justify-between gap-2 mb-1">
                        <div class="flex items-center gap-2">
                          ${avatarHtml(r.author, "avatar-sm")}
                          <span class="fw-600 text-xs">${escapeHtml(r.author.display_name)}</span>
                          <span class="text-xs text-muted">${timeAgo(r.created_at)}</span>
                        </div>
                        ${r.can_edit ? `<button class="btn btn-ghost btn-sm text-xs text-danger" data-del-reply="${r.id}" type="button">Delete</button>` : ""}
                      </div>
                      <div class="text-sm">${formatMentions(r.content)}</div>
                    </div>`).join("")}
                  <div id="replyFormSlot-${c.id}"></div>
                </div>`).join("") || `<p class="text-sm text-muted">No comments yet. Start the discussion!</p>`}
            </div>
          </section>
        </div>
      </div>
    </div>`;

  // Wire close
  document.getElementById("tdCloseBtn").onclick = closeTaskDrawer;
  document.getElementById("drawerBackdrop").addEventListener("click", (e) => {
    if (e.target.id === "drawerBackdrop") closeTaskDrawer();
  });

  // Delete task
  document.getElementById("tdDeleteBtn").onclick = async () => {
    if (!(await confirmDialog({ title: "Delete Task", message: `Delete ${task.task_code}: '${task.title}'?`, confirmText: "Delete Task" }))) return;
    try {
      await api.del(`/api/tasks/${task.id}/`);
      toast("Task deleted.", "success");
      closeTaskDrawer();
      refreshCurrentBoard();
    } catch (err) { toast(err.message, "error"); }
  };

  // Save meta edits
  document.getElementById("tdMetaForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      await api.patch(`/api/tasks/${task.id}/`, {
        title: f.title.value.trim(),
        description: f.description.value.trim(),
        status: f.status.value,
        priority: f.priority.value,
        assignee: f.assignee.value ? Number(f.assignee.value) : null,
        due_date: f.due_date.value || null,
        estimated_hours: Number(f.estimated_hours.value || 0),
        completion_percentage: Number(f.completion_percentage.value || 0),
      });
      toast("Task updated!", "success");
      refreshCurrentBoard();
      openTaskDrawer(task.id, ctx);
    } catch (err) { toast(err.message, "error"); }
  });

  // Smart priority apply
  document.getElementById("applySmartBtn")?.addEventListener("click", async () => {
    try {
      await api.post(`/api/tasks/${task.id}/smart-priority/`);
      toast("Smart priority applied!", "success");
      refreshCurrentBoard();
      openTaskDrawer(task.id, ctx);
    } catch (err) { toast(err.message, "error"); }
  });

  // Subtasks
  document.getElementById("addSubtaskForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = e.target.title.value.trim();
    if (!title) return;
    try {
      await api.post(`/api/tasks/${task.id}/subtasks/`, { title });
      openTaskDrawer(task.id, ctx);
      refreshCurrentBoard();
    } catch (err) { toast(err.message, "error"); }
  });
  root.querySelectorAll("[data-toggle-subtask]").forEach((cb) => {
    cb.addEventListener("change", async () => {
      try {
        await api.patch(`/api/subtasks/${cb.dataset.toggleSubtask}/`, { is_completed: cb.checked });
        openTaskDrawer(task.id, ctx);
        refreshCurrentBoard();
      } catch (err) { toast(err.message, "error"); }
    });
  });
  root.querySelectorAll("[data-del-subtask]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.del(`/api/subtasks/${btn.dataset.delSubtask}/`);
        openTaskDrawer(task.id, ctx);
        refreshCurrentBoard();
      } catch (err) { toast(err.message, "error"); }
    });
  });

  // Attachments
  document.getElementById("tdFileInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await api.upload(`/api/tasks/${task.id}/attachments/`, fd);
      toast("File uploaded!", "success");
      openTaskDrawer(task.id, ctx);
      refreshCurrentBoard();
    } catch (err) { toast(err.message, "error"); }
  });
  root.querySelectorAll("[data-del-att]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.del(`/api/attachments/${btn.dataset.delAtt}/`);
        toast("Attachment removed.", "success");
        openTaskDrawer(task.id, ctx);
        refreshCurrentBoard();
      } catch (err) { toast(err.message, "error"); }
    });
  });

  // @mention quick buttons
  const commentTextarea = root.querySelector('#addCommentForm textarea[name="content"]');
  root.querySelectorAll("[data-mention]").forEach((btn) => {
    btn.addEventListener("click", () => {
      commentTextarea.value += (commentTextarea.value && !commentTextarea.value.endsWith(" ") ? " " : "") + btn.dataset.mention + " ";
      commentTextarea.focus();
    });
  });

  // Add comment
  document.getElementById("addCommentForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = e.target.content.value.trim();
    if (!content) return;
    try {
      await api.post(`/api/tasks/${task.id}/comments/`, { content });
      toast("Comment posted.", "success");
      openTaskDrawer(task.id, ctx);
      refreshCurrentBoard();
    } catch (err) { toast(err.message, "error"); }
  });

  // Edit comment
  root.querySelectorAll("[data-edit-comment]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const cid = btn.dataset.editComment;
      const existing = task.comments.find((x) => String(x.id) === String(cid));
      const updated = prompt("Edit comment:", existing ? existing.content : "");
      if (updated === null || !updated.trim()) return;
      try {
        await api.patch(`/api/comments/${cid}/`, { content: updated.trim() });
        toast("Comment updated.", "success");
        openTaskDrawer(task.id, ctx);
      } catch (err) { toast(err.message, "error"); }
    });
  });

  // Delete comment
  root.querySelectorAll("[data-del-comment]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!(await confirmDialog({ title: "Delete Comment", message: "Remove this comment and its replies?", confirmText: "Delete" }))) return;
      try {
        await api.del(`/api/comments/${btn.dataset.delComment}/`);
        toast("Comment deleted.", "success");
        openTaskDrawer(task.id, ctx);
        refreshCurrentBoard();
      } catch (err) { toast(err.message, "error"); }
    });
  });

  // Reply form
  root.querySelectorAll("[data-reply-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cid = btn.dataset.replyBtn;
      const slot = document.getElementById(`replyFormSlot-${cid}`);
      if (!slot) return;
      slot.innerHTML = `
        <form class="flex gap-2 mt-2" data-send-reply="${cid}">
          <input name="content" class="form-control" placeholder="Write a reply..." required>
          <button class="btn btn-primary btn-sm" type="submit">Reply</button>
        </form>`;
      slot.querySelector("input").focus();
      slot.querySelector("form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const content = e.target.content.value.trim();
        if (!content) return;
        try {
          await api.post(`/api/comments/${cid}/replies/`, { content });
          openTaskDrawer(task.id, ctx);
        } catch (err) { toast(err.message, "error"); }
      });
    });
  });

  // Delete reply
  root.querySelectorAll("[data-del-reply]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.del(`/api/replies/${btn.dataset.delReply}/`);
        openTaskDrawer(task.id, ctx);
      } catch (err) { toast(err.message, "error"); }
    });
  });
}
