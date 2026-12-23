// Project Overview Page (Health Monitor, Members & Roles, Invitations, Settings & Delete)
import { api } from "../api.js?v=3";
import { avatarHtml, confirmDialog, escapeHtml, formatDate, openModal, priorityBadge, roleBadge, timeAgo, toast } from "../ui.js?v=3";

export async function renderProjectOverview(container, ctx, projectId) {
  container.innerHTML = `<div class="spinner"></div>`;
  try {
    const [project, activity] = await Promise.all([
      api.get(`/api/projects/${projectId}/`),
      api.get(`/api/activity/?project=${projectId}`),
    ]);
    const h = project.health || {};
    const canManage = ["owner", "admin"].includes(project.my_role) || ctx.user.is_superuser;
    const canEdit = ["owner", "admin", "manager"].includes(project.my_role) || ctx.user.is_superuser;

    container.innerHTML = `
      <div class="page-header">
        <div class="flex items-center gap-3">
          <div class="project-key-badge" style="background:${escapeHtml(project.color)}; width:48px; height:48px; font-size:15px">${escapeHtml(project.key)}</div>
          <div>
            <div class="flex items-center gap-2" style="flex-wrap:wrap">
              <h1 class="page-title">${escapeHtml(project.name)}</h1>
              ${priorityBadge(project.priority)}
              <span class="badge badge-neutral">${project.is_private ? "Private" : "Workspace Public"}</span>
              ${roleBadge(project.my_role)}
            </div>
            <p class="page-subtitle">${escapeHtml(project.workspace_name)} · Deadline: ${formatDate(project.deadline)}</p>
          </div>
        </div>
        <div class="flex gap-2" style="flex-wrap:wrap">
          <a href="/projects/${project.id}/board/" data-link class="btn btn-primary">Open Kanban Board →</a>
          ${canEdit ? `<button class="btn btn-secondary" id="editProjBtn" type="button">Edit Project</button>` : ""}
          ${canManage ? `<button class="btn btn-danger-outline" id="delProjBtn" type="button">Delete</button>` : ""}
        </div>
      </div>

      <p class="text-muted mb-4" style="max-width:820px; font-size:14.5px">${escapeHtml(project.description || "No description provided.")}</p>

      <section class="kpi-grid">
        <div class="kpi-card">
          <span class="kpi-label">Total Tasks</span>
          <span class="kpi-value">${h.total_tasks || 0}</span>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Completed</span>
          <span class="kpi-value text-success">${h.completed_tasks || 0}</span>
          <div class="progress mt-2"><div class="progress-fill success" style="width:${h.completion_percentage || 0}%"></div></div>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Pending Tasks</span>
          <span class="kpi-value">${h.pending_tasks || 0}</span>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Overdue Tasks</span>
          <span class="kpi-value ${h.overdue_tasks > 0 ? "text-danger" : ""}">${h.overdue_tasks || 0}</span>
          <span class="kpi-meta">${h.days_until_deadline !== null ? `${h.days_until_deadline >= 0 ? `${h.days_until_deadline} day(s) left` : `${Math.abs(h.days_until_deadline)} day(s) overdue`}` : "No deadline"}</span>
        </div>
      </section>

      <div class="grid-dash">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Team Members (${project.members.length})</h2>
              <p class="card-subtitle">Role-based access permissions for this project</p>
            </div>
            ${canManage ? `
              <div class="flex gap-2">
                <button class="btn btn-secondary btn-sm" id="addDirectMemberBtn" type="button">+ Add Member</button>
                <button class="btn btn-primary btn-sm" id="inviteEmailBtn" type="button">Invite by Email</button>
              </div>` : ""}
          </div>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Member</th><th>Role</th><th>Joined</th>${canManage ? "<th></th>" : ""}</tr></thead>
              <tbody>
                ${project.members.map((pm) => `
                  <tr>
                    <td>
                      <div class="flex items-center gap-2">
                        ${avatarHtml(pm.user, "avatar-sm")}
                        <div>
                          <div class="fw-600 text-sm">${escapeHtml(pm.user.display_name)}</div>
                          <div class="text-xs text-muted">${escapeHtml(pm.user.email)}</div>
                        </div>
                      </div>
                    </td>
                    <td>
                      ${canManage && pm.role !== "owner" ? `
                        <select class="form-control" style="padding:4px 8px; width:auto; font-size:12px" data-role-member="${pm.id}">
                          <option value="member" ${pm.role === "member" ? "selected" : ""}>Team Member</option>
                          <option value="manager" ${pm.role === "manager" ? "selected" : ""}>Project Manager</option>
                          <option value="admin" ${pm.role === "admin" ? "selected" : ""}>Project Admin</option>
                        </select>` : roleBadge(pm.role)}
                    </td>
                    <td class="text-xs text-muted">${timeAgo(pm.joined_at)}</td>
                    ${canManage ? `<td>${pm.role !== "owner" ? `<button class="btn btn-ghost btn-sm text-danger" data-remove-member="${pm.id}" type="button">Remove</button>` : ""}</td>` : ""}
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
          ${project.invitations?.length ? `
            <div class="mt-4">
              <div class="drawer-section-title">Pending Invitations</div>
              ${project.invitations.map((inv) => `
                <div class="flex items-center justify-between text-sm" style="padding:8px 10px; background:var(--bg-surface-2); border-radius:8px; margin-bottom:6px">
                  <span>${escapeHtml(inv.email)} (${escapeHtml(inv.role)})</span>
                  <span class="badge badge-warning">Pending</span>
                </div>
              `).join("")}
            </div>` : ""}
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Project Activity</h2>
            <a href="/activity/" data-link class="btn btn-ghost btn-sm">All →</a>
          </div>
          <div class="timeline">
            ${activity.length ? activity.slice(0, 12).map((a) => `
              <div class="timeline-item">
                ${avatarHtml(a.actor, "avatar-sm")}
                <div>
                  <div class="text-sm">${escapeHtml(a.description)}</div>
                  <div class="text-xs text-muted mt-2">${timeAgo(a.created_at)}</div>
                </div>
              </div>
            `).join("") : `<div class="empty-state"><p>No activity recorded yet.</p></div>`}
          </div>
        </div>
      </div>
    `;

    container.querySelectorAll("[data-role-member]").forEach((sel) => {
      sel.addEventListener("change", async () => {
        try {
          await api.patch(`/api/projects/${projectId}/members/${sel.dataset.roleMember}/`, { role: sel.value });
          toast("Member role updated.", "success");
        } catch (err) {
          toast(err.message, "error");
          renderProjectOverview(container, ctx, projectId);
        }
      });
    });
    container.querySelectorAll("[data-remove-member]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!(await confirmDialog({ title: "Remove Member", message: "Remove this user from the project?", confirmText: "Remove" }))) return;
        try {
          await api.del(`/api/projects/${projectId}/members/${btn.dataset.removeMember}/`);
          toast("Member removed.", "success");
          renderProjectOverview(container, ctx, projectId);
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });

    document.getElementById("addDirectMemberBtn")?.addEventListener("click", () => {
      openModal({
        title: "Add Project Member",
        bodyHtml: `<form id="pmForm">
          <div class="form-group"><label class="form-label">Email</label><input name="email" type="email" class="form-control" required placeholder="rohan@taskflow.demo"></div>
          <div class="form-group"><label class="form-label">Role</label><select name="role" class="form-control">
            <option value="member">Team Member</option><option value="manager">Project Manager</option><option value="admin">Project Administrator</option>
          </select></div></form>`,
        footerHtml: `<button class="btn btn-secondary" id="c" type="button">Cancel</button><button class="btn btn-primary" id="s" type="button">Add</button>`,
        onMount: (root, close) => {
          document.getElementById("c").onclick = close;
          document.getElementById("s").onclick = async () => {
            const f = document.getElementById("pmForm");
            try {
              await api.post(`/api/projects/${projectId}/members/`, { email: f.email.value.trim(), role: f.role.value });
              toast("Member added!", "success");
              close();
              renderProjectOverview(container, ctx, projectId);
            } catch (err) { toast(err.message, "error"); }
          };
        },
      });
    });

    document.getElementById("inviteEmailBtn")?.addEventListener("click", () => {
      openModal({
        title: "Send Project Invitation",
        bodyHtml: `<form id="invForm">
          <div class="form-group"><label class="form-label">Email</label><input name="email" type="email" class="form-control" required placeholder="teammate@taskflow.demo"></div>
          <div class="form-group"><label class="form-label">Role</label><select name="role" class="form-control">
            <option value="member">Team Member</option><option value="manager">Project Manager</option><option value="admin">Project Administrator</option>
          </select></div>
          <div class="form-group"><label class="form-label">Message</label><textarea name="message" class="form-control" placeholder="Welcome to the project!"></textarea></div></form>`,
        footerHtml: `<button class="btn btn-secondary" id="c" type="button">Cancel</button><button class="btn btn-primary" id="s" type="button">Send Invite</button>`,
        onMount: (root, close) => {
          document.getElementById("c").onclick = close;
          document.getElementById("s").onclick = async () => {
            const f = document.getElementById("invForm");
            try {
              await api.post(`/api/projects/${projectId}/invite/`, { email: f.email.value.trim(), role: f.role.value, message: f.message.value.trim() });
              toast("Invitation sent!", "success");
              close();
              renderProjectOverview(container, ctx, projectId);
            } catch (err) { toast(err.message, "error"); }
          };
        },
      });
    });

    document.getElementById("editProjBtn")?.addEventListener("click", () => {
      openModal({
        title: "Edit Project Details",
        bodyHtml: `<form id="epForm">
          <div class="form-group"><label class="form-label">Name</label><input name="name" class="form-control" value="${escapeHtml(project.name)}" required></div>
          <div class="form-group"><label class="form-label">Description</label><textarea name="description" class="form-control">${escapeHtml(project.description)}</textarea></div>
          <div class="form-row">
            <div class="form-group"><label class="form-label">Priority</label><select name="priority" class="form-control">
              ${["low", "medium", "high", "critical"].map((v) => `<option value="${v}" ${project.priority === v ? "selected" : ""}>${v.toUpperCase()}</option>`).join("")}
            </select></div>
            <div class="form-group"><label class="form-label">Status</label><select name="status" class="form-control">
              ${["planning", "active", "on_hold", "completed", "archived"].map((v) => `<option value="${v}" ${project.status === v ? "selected" : ""}>${v.replace("_", " ").toUpperCase()}</option>`).join("")}
            </select></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label class="form-label">Deadline</label><input name="deadline" type="date" class="form-control" value="${project.deadline || ""}"></div>
            <div class="form-group"><label class="form-label">Color</label><input name="color" type="color" class="form-control" style="height:40px; padding:4px" value="${escapeHtml(project.color)}"></div>
          </div>
          <label class="flex items-center gap-2 text-sm"><input name="is_private" type="checkbox" ${project.is_private ? "checked" : ""}> Private project (members only)</label>
        </form>`,
        footerHtml: `<button class="btn btn-secondary" id="c" type="button">Cancel</button><button class="btn btn-primary" id="s" type="button">Save Changes</button>`,
        onMount: (root, close) => {
          document.getElementById("c").onclick = close;
          document.getElementById("s").onclick = async () => {
            const f = document.getElementById("epForm");
            try {
              await api.patch(`/api/projects/${projectId}/`, {
                name: f.name.value.trim(),
                description: f.description.value.trim(),
                priority: f.priority.value,
                status: f.status.value,
                deadline: f.deadline.value || null,
                color: f.color.value,
                is_private: f.is_private.checked,
              });
              toast("Project updated!", "success");
              close();
              await ctx.refreshSidebar();
              renderProjectOverview(container, ctx, projectId);
            } catch (err) { toast(err.message, "error"); }
          };
        },
      });
    });

    document.getElementById("delProjBtn")?.addEventListener("click", async () => {
      if (!(await confirmDialog({ title: "Delete Project", message: `Permanently delete '${project.name}' and all its tasks? This cannot be undone.`, confirmText: "Delete Project" }))) return;
      try {
        await api.del(`/api/projects/${projectId}/`);
        toast("Project deleted.", "success");
        await ctx.refreshSidebar();
        ctx.navigate("/workspaces/");
      } catch (err) { toast(err.message, "error"); }
    });
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
