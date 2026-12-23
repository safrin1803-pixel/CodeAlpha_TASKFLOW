// Workspaces List & Workspace Detail pages
import { api } from "../api.js?v=3";
import { avatarHtml, escapeHtml, openModal, priorityBadge, roleBadge, shortDate, toast } from "../ui.js?v=3";

export async function renderWorkspaces(container, ctx) {
  container.innerHTML = `<div class="spinner"></div>`;
  try {
    const [workspaces, projects, templates] = await Promise.all([
      api.get("/api/workspaces/"),
      api.get("/api/projects/"),
      api.get("/api/templates/"),
    ]);

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Workspaces & Projects</h1>
          <p class="page-subtitle">Organize teams into workspaces and launch projects from reusable templates.</p>
        </div>
        <div class="flex gap-2">
          <button class="btn btn-secondary" id="newWsBtn" type="button">+ New Workspace</button>
          <button class="btn btn-primary" id="newProjBtn" type="button">+ New Project</button>
        </div>
      </div>

      <h2 class="card-title mb-3">Your Workspaces (${workspaces.length})</h2>
      <div class="grid-3 mb-4">
        ${workspaces.map((ws) => `
          <div class="project-card" data-open-ws="/workspaces/${ws.id}/">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <div class="project-key-badge" style="background:${escapeHtml(ws.color)}">${escapeHtml(ws.icon || ws.name.slice(0, 2).toUpperCase())}</div>
                <div>
                  <h3 style="font-size:15.5px">${escapeHtml(ws.name)}</h3>
                  <div class="text-xs text-muted">${ws.project_count} project(s) · ${ws.member_count} member(s)</div>
                </div>
              </div>
              ${roleBadge(ws.my_role)}
            </div>
            <p class="text-sm text-muted">${escapeHtml(ws.description || "Collaborative team workspace.")}</p>
          </div>
        `).join("")}
      </div>

      <div class="flex items-center justify-between mb-3" style="flex-wrap:wrap; gap:8px">
        <h2 class="card-title">All Accessible Projects (${projects.length})</h2>
      </div>
      <div class="grid-3 mb-4">
        ${projects.map((p) => {
          const h = p.health || {};
          return `
          <div class="project-card" data-open-proj="/projects/${p.id}/board/">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <div class="project-key-badge" style="background:${escapeHtml(p.color)}">${escapeHtml(p.key)}</div>
                <div style="min-width:0">
                  <h3 style="font-size:15px">${escapeHtml(p.name)}</h3>
                  <div class="text-xs text-muted">${escapeHtml(p.workspace_name)}${p.is_private ? " · Private" : " · Public"}</div>
                </div>
              </div>
              ${priorityBadge(p.priority)}
            </div>
            <p class="text-sm text-muted" style="display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden">${escapeHtml(p.description || "No description provided.")}</p>
            <div>
              <div class="flex justify-between text-xs mb-2">
                <span class="text-muted">${h.completed_tasks || 0}/${h.total_tasks || 0} completed</span>
                <span class="fw-700">${h.completion_percentage || 0}%</span>
              </div>
              <div class="progress"><div class="progress-fill ${h.completion_percentage === 100 ? "success" : ""}" style="width:${h.completion_percentage || 0}%"></div></div>
            </div>
            <div class="flex items-center justify-between text-xs text-muted">
              <span>${p.member_count} member(s)${p.deadline ? ` · Due ${shortDate(p.deadline)}` : ""}</span>
              <a href="/projects/${p.id}/" data-link class="fw-600" onclick="event.stopPropagation()">Overview →</a>
            </div>
          </div>`;
        }).join("")}
      </div>

      <h2 class="card-title mb-3">Launch from a Template</h2>
      <div class="grid-2">
        ${templates.map((tpl) => `
          <div class="card flex items-center justify-between gap-3" style="flex-wrap:wrap">
            <div style="flex:1; min-width:200px">
              <div class="flex items-center gap-2 mb-2">
                <span class="proj-dot" style="background:${escapeHtml(tpl.color)}"></span>
                <h3 style="font-size:15px">${escapeHtml(tpl.name)}</h3>
                <span class="badge badge-neutral">${tpl.sample_task_count} starter tasks</span>
              </div>
              <p class="text-sm text-muted">${escapeHtml(tpl.description)}</p>
            </div>
            <button class="btn btn-secondary btn-sm" data-use-tpl="${escapeHtml(tpl.id)}" type="button">Use Template</button>
          </div>
        `).join("")}
      </div>
    `;

    document.getElementById("newWsBtn").addEventListener("click", () => openNewWorkspaceModal(ctx, () => renderWorkspaces(container, ctx)));
    document.getElementById("newProjBtn").addEventListener("click", () => ctx.openNewProjectModal());
    container.querySelectorAll("[data-open-ws]").forEach((el) => el.addEventListener("click", () => ctx.navigate(el.dataset.openWs)));
    container.querySelectorAll("[data-open-proj]").forEach((el) => el.addEventListener("click", () => ctx.navigate(el.dataset.openProj)));
    container.querySelectorAll("[data-use-tpl]").forEach((btn) => btn.addEventListener("click", () => ctx.openNewProjectModal(null, btn.dataset.useTpl)));
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

export function openNewWorkspaceModal(ctx, onCreated) {
  openModal({
    title: "Create New Workspace",
    bodyHtml: `
      <form id="wsForm">
        <div class="form-group">
          <label class="form-label">Workspace Name</label>
          <input name="name" class="form-control" required placeholder="e.g. Product Engineering">
        </div>
        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea name="description" class="form-control" placeholder="What does this workspace organize?"></textarea>
        </div>
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Accent Color</label>
            <input name="color" type="color" class="form-control" value="#4F46E5" style="height:40px; padding:4px">
          </div>
          <div class="form-group">
            <label class="form-label">Icon Letters</label>
            <input name="icon" class="form-control" maxlength="3" placeholder="PE">
          </div>
        </div>
      </form>`,
    footerHtml: `
      <button class="btn btn-secondary" id="wsCancel" type="button">Cancel</button>
      <button class="btn btn-primary" id="wsSave" type="button">Create Workspace</button>`,
    onMount: (root, close) => {
      const saveWs = async () => {
        const f = document.getElementById("wsForm");
        const name = f.name.value.trim();
        if (!name) return toast("Workspace name is required.", "error");
        const btn = document.getElementById("wsSave");
        btn.disabled = true;
        try {
          const ws = await api.post("/api/workspaces/", {
            name,
            description: f.description.value.trim(),
            color: f.color.value,
            icon: f.icon.value.trim().toUpperCase(),
          });
          toast(`Workspace '${ws.name}' created!`, "success");
          close();
          await ctx.refreshSidebar();
          if (onCreated) onCreated(ws);
        } catch (err) {
          btn.disabled = false;
          toast(err.message, "error");
        }
      };
      document.getElementById("wsCancel").addEventListener("click", close);
      document.getElementById("wsSave").addEventListener("click", saveWs);
      document.getElementById("wsForm").addEventListener("submit", (e) => {
        e.preventDefault();
        saveWs();
      });
    },
  });
}

export async function renderWorkspaceDetail(container, ctx, workspaceId) {
  container.innerHTML = `<div class="spinner"></div>`;
  try {
    const ws = await api.get(`/api/workspaces/${workspaceId}/`);
    container.innerHTML = `
      <div class="page-header">
        <div class="flex items-center gap-3">
          <div class="project-key-badge" style="background:${escapeHtml(ws.color)}; width:48px; height:48px; font-size:16px">${escapeHtml(ws.icon)}</div>
          <div>
            <h1 class="page-title">${escapeHtml(ws.name)}</h1>
            <p class="page-subtitle">${escapeHtml(ws.description || "Workspace overview")} · ${roleBadge(ws.my_role)}</p>
          </div>
        </div>
        <div class="flex gap-2">
          <button class="btn btn-secondary" id="wsAddMemberBtn" type="button">Add Member</button>
          <button class="btn btn-primary" id="wsNewProjBtn" type="button">+ New Project</button>
        </div>
      </div>

      <div class="grid-dash">
        <div>
          <h2 class="card-title mb-3">Projects (${ws.projects.length})</h2>
          <div class="grid-2">
            ${ws.projects.length ? ws.projects.map((p) => `
              <div class="project-card" data-open-proj="/projects/${p.id}/board/">
                <div class="flex justify-between items-center">
                  <span class="badge badge-brand">${escapeHtml(p.key)}</span>
                  ${priorityBadge(p.priority)}
                </div>
                <h3>${escapeHtml(p.name)}</h3>
                <p class="text-sm text-muted">${escapeHtml(p.description || "")}</p>
                <div class="progress"><div class="progress-fill" style="width:${p.health?.completion_percentage || 0}%"></div></div>
                <div class="flex justify-between text-xs text-muted">
                  <span>${p.health?.completed_tasks || 0}/${p.health?.total_tasks || 0} done</span>
                  <a href="/projects/${p.id}/" data-link onclick="event.stopPropagation()">Settings →</a>
                </div>
              </div>
            `).join("") : `<div class="card empty-state"><h3>No projects yet</h3><p>Create a project inside this workspace.</p></div>`}
          </div>
        </div>

        <div class="card">
          <h2 class="card-title mb-3">Workspace Members (${ws.members.length})</h2>
          <div class="flex-col gap-2">
            ${ws.members.map((m) => `
              <div class="flex items-center justify-between gap-2" style="padding:8px 0; border-bottom:1px solid var(--border-color)">
                <div class="flex items-center gap-2">
                  ${avatarHtml(m.user, "avatar-sm")}
                  <div>
                    <div class="text-sm fw-600">${escapeHtml(m.user.display_name)}</div>
                    <div class="text-xs text-muted">${escapeHtml(m.user.email)}</div>
                  </div>
                </div>
                ${roleBadge(m.role)}
              </div>
            `).join("")}
          </div>
        </div>
      </div>
    `;

    document.getElementById("wsNewProjBtn").addEventListener("click", () => ctx.openNewProjectModal(ws.id));
    document.getElementById("wsAddMemberBtn").addEventListener("click", () => {
      openModal({
        title: `Add Member to ${ws.name}`,
        bodyHtml: `
          <form id="wsMemForm">
            <div class="form-group">
              <label class="form-label">User Email</label>
              <input name="email" type="email" class="form-control" required placeholder="member@taskflow.demo">
            </div>
            <div class="form-group">
              <label class="form-label">Role</label>
              <select name="role" class="form-control">
                <option value="member">Team Member</option>
                <option value="manager">Project Manager</option>
                <option value="admin">Project Administrator</option>
              </select>
            </div>
          </form>`,
        footerHtml: `<button class="btn btn-secondary" id="mCancel" type="button">Cancel</button><button class="btn btn-primary" id="mSave" type="button">Add Member</button>`,
        onMount: (root, close) => {
          document.getElementById("mCancel").addEventListener("click", close);
          document.getElementById("mSave").addEventListener("click", async () => {
            const f = document.getElementById("wsMemForm");
            try {
              await api.post(`/api/workspaces/${ws.id}/members/`, { email: f.email.value.trim(), role: f.role.value });
              toast("Member added to workspace!", "success");
              close();
              renderWorkspaceDetail(container, ctx, workspaceId);
            } catch (err) {
              toast(err.message, "error");
            }
          });
        },
      });
    });
    container.querySelectorAll("[data-open-proj]").forEach((el) => el.addEventListener("click", () => ctx.navigate(el.dataset.openProj)));
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
