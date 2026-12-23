// TASKFLOW Application Shell, Client Router, Global Modals, Notifications & WebSocket Wiring
import { api } from "./api.js?v=3";
import { RealtimeManager } from "./realtime.js?v=3";
import { escapeHtml, openModal, timeAgo, toast } from "./ui.js?v=3";
import { renderDashboard } from "./pages/dashboard.js?v=4";
import { renderWorkspaces, renderWorkspaceDetail } from "./pages/workspaces.js?v=3";
import { renderProjectOverview } from "./pages/project.js?v=3";
import { renderBoard, refreshCurrentBoard } from "./pages/board.js?v=4";
import { openTaskDrawer, getOpenTaskId } from "./pages/task_panel.js?v=4";
import { renderTeam } from "./pages/team.js?v=3";
import { renderCalendar } from "./pages/calendar.js?v=3";
import { renderAnalytics } from "./pages/analytics.js?v=3";
import { renderNotifications } from "./pages/notifications.js?v=3";
import { renderActivity } from "./pages/activity.js?v=3";
import { renderProfile } from "./pages/profile.js?v=3";
import { renderSettings } from "./pages/settings.js?v=3";

let notifCount = 0;
let activeBoardCallback = null;
let activePresenceCallback = null;

const ctx = {
  user: null,
  workspaces: [],
  projects: [],
  realtime: null,

  applyTheme(pref) {
    localStorage.setItem("taskflow-theme", pref);
    const resolved = pref === "system"
      ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")
      : pref;
    document.documentElement.setAttribute("data-theme", resolved);
  },

  setNotifCount(count) {
    notifCount = Math.max(0, Number(count) || 0);
    const badges = [document.getElementById("topbarNotifBadge"), document.getElementById("sidebarNotifBadge")];
    badges.forEach((b) => {
      if (!b) return;
      b.textContent = notifCount > 99 ? "99+" : String(notifCount);
      b.classList.toggle("hidden", notifCount === 0);
    });
  },

  updateUserUI() {
    if (!this.user) return;
    const av = document.getElementById("sidebarUserAvatar");
    if (this.user.profile?.avatar_url) {
      av.outerHTML = `<img id="sidebarUserAvatar" class="avatar" src="${escapeHtml(this.user.profile.avatar_url)}" alt="">`;
    } else if (av) {
      av.textContent = this.user.initials || "TF";
      av.style.background = this.user.profile?.avatar_color || "#4f46e5";
    }
    document.getElementById("sidebarUserName").textContent = this.user.display_name;
    document.getElementById("sidebarUserRole").textContent = this.user.job_title || this.user.email;
    document.getElementById("adminNavLink")?.classList.toggle("hidden", !(this.user.is_staff || this.user.is_superuser));
  },

  async refreshSidebar() {
    try {
      const [workspaces, projects, unread] = await Promise.all([
        api.get("/api/workspaces/"),
        api.get("/api/projects/"),
        api.get("/api/notifications/unread-count/"),
      ]);
      this.workspaces = workspaces;
      this.projects = projects;
      this.setNotifCount(unread.unread_count);

      const list = document.getElementById("sidebarProjectsList");
      list.innerHTML = projects.length ? projects.map((p) => `
        <a href="/projects/${p.id}/board/" data-link class="nav-item" data-nav="proj-${p.id}">
          <span class="proj-dot" style="background:${escapeHtml(p.color)}"></span>
          <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap">${escapeHtml(p.name)}</span>
        </a>`).join("") : `<div class="text-xs text-muted" style="padding:6px 12px">No projects yet</div>`;
      highlightActiveNav(location.pathname);
    } catch {}
  },

  setActiveBoardProject(projectId, onEvent, onPresence) {
    activeBoardCallback = onEvent;
    activePresenceCallback = onPresence;
    this.realtime.joinProject(projectId);
  },

  onLiveComment(payload) {
    if (getOpenTaskId() && Number(payload.task_id) === Number(getOpenTaskId())) {
      openTaskDrawer(payload.task_id, ctx);
    }
  },

  openTaskDrawer(taskId) {
    openTaskDrawer(taskId, ctx);
  },

  openNewProjectModal(defaultWsId = null, defaultTemplate = "blank") {
    const wsOptions = this.workspaces.map(
      (ws) => `<option value="${ws.id}" ${String(ws.id) === String(defaultWsId) ? "selected" : ""}>${escapeHtml(ws.name)}</option>`
    ).join("");
    openModal({
      title: "Create Group Project",
      bodyHtml: `
        <form id="newProjForm">
          <div class="form-group">
            <label class="form-label">Workspace</label>
            <select name="workspace" class="form-control" required>${wsOptions}</select>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Project Name</label>
              <input name="name" class="form-control" required placeholder="e.g. Mobile App Launch">
            </div>
            <div class="form-group">
              <label class="form-label">Key (prefix)</label>
              <input name="key" class="form-control" maxlength="8" placeholder="MAL">
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">Template</label>
            <select name="template_type" class="form-control">
              <option value="blank" ${defaultTemplate === "blank" ? "selected" : ""}>Blank Project</option>
              <option value="software" ${defaultTemplate === "software" ? "selected" : ""}>Software Development (5 starter tasks)</option>
              <option value="marketing" ${defaultTemplate === "marketing" ? "selected" : ""}>Marketing Campaign (5 starter tasks)</option>
              <option value="college" ${defaultTemplate === "college" ? "selected" : ""}>College Project (5 starter tasks)</option>
              <option value="event" ${defaultTemplate === "event" ? "selected" : ""}>Event Planning (5 starter tasks)</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Description</label>
            <textarea name="description" class="form-control" placeholder="Goals, scope, and deliverables..."></textarea>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Priority</label>
              <select name="priority" class="form-control">
                <option value="low">Low</option>
                <option value="medium" selected>Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Deadline</label>
              <input name="deadline" type="date" class="form-control">
            </div>
          </div>
          <div class="flex items-center justify-between">
            <label class="flex items-center gap-2 text-sm"><input name="is_private" type="checkbox" checked> Private project (members only)</label>
            <input name="color" type="color" value="#4F46E5" style="width:44px; height:32px; border:none; background:none; cursor:pointer">
          </div>
        </form>`,
      footerHtml: `<button class="btn btn-secondary" id="npCancel" type="button">Cancel</button><button class="btn btn-primary" id="npSave" type="button">Create Project</button>`,
      onMount: (root, close) => {
        const saveProject = async () => {
          const f = document.getElementById("newProjForm");
          if (!f.workspace.value) return toast("Create a workspace first.", "warning");
          if (!f.name.value.trim()) return toast("Project name is required.", "error");
          const btn = document.getElementById("npSave");
          btn.disabled = true;
          try {
            const p = await api.post("/api/projects/", {
              workspace: Number(f.workspace.value),
              name: f.name.value.trim(),
              key: f.key.value.trim().toUpperCase(),
              template_type: f.template_type.value,
              description: f.description.value.trim(),
              priority: f.priority.value,
              deadline: f.deadline.value || null,
              is_private: f.is_private.checked,
              color: f.color.value,
            });
            toast(`Project '${p.name}' created!`, "success");
            close();
            await ctx.refreshSidebar();
            ctx.navigate(`/projects/${p.id}/board/`);
          } catch (err) {
            btn.disabled = false;
            toast(err.message, "error");
          }
        };
        document.getElementById("npCancel").onclick = close;
        document.getElementById("npSave").onclick = saveProject;
        document.getElementById("newProjForm").addEventListener("submit", (e) => {
          e.preventDefault();
          saveProject();
        });
      },
    });
  },

  async openNewTaskModal({ projectId = null, columnId = null, onSaved = null } = {}) {
    if (!this.projects.length) await this.refreshSidebar();
    if (!this.projects.length) return toast("Create a project first before adding tasks.", "warning");
    const chosenProjId = projectId || this.projects[0].id;
    let members = [];
    try { members = await api.get(`/api/projects/${chosenProjId}/members/`); } catch {}

    openModal({
      title: "Create New Task",
      bodyHtml: `
        <form id="newTaskForm">
          <div class="form-group">
            <label class="form-label">Project</label>
            <select name="project" id="ntProjectSelect" class="form-control">
              ${this.projects.map((p) => `<option value="${p.id}" ${Number(p.id) === Number(chosenProjId) ? "selected" : ""}>${escapeHtml(p.key)} — ${escapeHtml(p.name)}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Task Title</label>
            <input name="title" class="form-control" required placeholder="e.g. Implement WebSocket reconnection logic">
          </div>
          <div class="form-group">
            <label class="form-label">Description</label>
            <textarea name="description" class="form-control" placeholder="Details, acceptance criteria, notes..."></textarea>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Priority</label>
              <select name="priority" class="form-control">
                <option value="low">Low</option>
                <option value="medium" selected>Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Status</label>
              <select name="status" class="form-control">
                <option value="backlog">Backlog</option>
                <option value="todo" selected>To Do</option>
                <option value="in_progress">In Progress</option>
                <option value="in_review">In Review</option>
                <option value="completed">Completed</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label">Assignee</label>
              <select name="assignee" id="ntAssigneeSelect" class="form-control">
                <option value="">Unassigned</option>
                ${members.map((m) => `<option value="${m.user.id}">${escapeHtml(m.user.display_name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Due Date</label>
              <input name="due_date" type="date" class="form-control">
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">Estimated Effort (hours)</label>
            <input name="estimated_hours" type="number" step="0.5" min="0" value="4" class="form-control">
          </div>
        </form>`,
      footerHtml: `<button class="btn btn-secondary" id="ntCancel" type="button">Cancel</button><button class="btn btn-primary" id="ntSave" type="button">Create Task</button>`,
      onMount: (root, close) => {
        document.getElementById("ntProjectSelect").addEventListener("change", async (e) => {
          const list = await api.get(`/api/projects/${e.target.value}/members/`).catch(() => []);
          document.getElementById("ntAssigneeSelect").innerHTML = `<option value="">Unassigned</option>` + list.map((m) => `<option value="${m.user.id}">${escapeHtml(m.user.display_name)}</option>`).join("");
        });
        const saveTask = async () => {
          const f = document.getElementById("newTaskForm");
          if (!f.title.value.trim()) return toast("Task title is required.", "error");
          const btn = document.getElementById("ntSave");
          btn.disabled = true;
          const payload = {
            project: Number(f.project.value),
            title: f.title.value.trim(),
            description: f.description.value.trim(),
            priority: f.priority.value,
            status: f.status.value,
            assignee: f.assignee.value ? Number(f.assignee.value) : null,
            due_date: f.due_date.value || null,
            estimated_hours: Number(f.estimated_hours.value || 0),
          };
          if (columnId && Number(f.project.value) === Number(chosenProjId)) {
            payload.column = columnId;
          }
          try {
            const task = await api.post("/api/tasks/", payload);
            toast(`Created ${task.task_code}: ${task.title}!`, "success");
            close();
            if (onSaved) {
              onSaved(task);
            } else if (/^\/projects\/\d+\/board\/?$/.test(location.pathname)) {
              refreshCurrentBoard();
            } else {
              route();
            }
          } catch (err) {
            btn.disabled = false;
            toast(err.message, "error");
          }
        };
        document.getElementById("ntCancel").onclick = close;
        document.getElementById("ntSave").onclick = saveTask;
        document.getElementById("newTaskForm").addEventListener("submit", (e) => {
          e.preventDefault();
          saveTask();
        });
      },
    });
  },

  navigate(path) {
    closeMobileSidebar();
    document.getElementById("notifPopover")?.classList.add("hidden");
    history.pushState({}, "", path);
    route();
  },
};

function highlightActiveNav(pathname) {
  document.querySelectorAll("[data-nav]").forEach((el) => el.classList.remove("active"));
  let key = "dashboard";
  if (pathname.startsWith("/workspaces")) key = "workspaces";
  else if (pathname.startsWith("/calendar")) key = "calendar";
  else if (pathname.startsWith("/analytics")) key = "analytics";
  else if (pathname.startsWith("/team")) key = "team";
  else if (pathname.startsWith("/activity")) key = "activity";
  else if (pathname.startsWith("/notifications")) key = "notifications";
  else if (pathname.startsWith("/profile")) key = "profile";
  else if (pathname.startsWith("/settings")) key = "settings";
  else {
    const pm = pathname.match(/^\/projects\/(\d+)/);
    if (pm) key = `proj-${pm[1]}`;
  }
  document.querySelector(`[data-nav="${key}"]`)?.classList.add("active");
}

function route() {
  const pathname = location.pathname;
  const container = document.getElementById("pageContent");
  highlightActiveNav(pathname);

  // Leave previous project WebSocket unless navigating to a board
  const boardMatch = pathname.match(/^\/projects\/(\d+)\/board\/?$/);
  if (!boardMatch) {
    activeBoardCallback = null;
    activePresenceCallback = null;
    ctx.realtime?.leaveProject();
  }

  if (boardMatch) return renderBoard(container, ctx, Number(boardMatch[1]));
  const projMatch = pathname.match(/^\/projects\/(\d+)\/?$/);
  if (projMatch) return renderProjectOverview(container, ctx, Number(projMatch[1]));
  const wsMatch = pathname.match(/^\/workspaces\/(\d+)\/?$/);
  if (wsMatch) return renderWorkspaceDetail(container, ctx, Number(wsMatch[1]));
  if (pathname.startsWith("/workspaces")) return renderWorkspaces(container, ctx);
  if (pathname.startsWith("/team")) return renderTeam(container, ctx);
  if (pathname.startsWith("/calendar")) return renderCalendar(container, ctx);
  if (pathname.startsWith("/analytics")) return renderAnalytics(container, ctx);
  if (pathname.startsWith("/notifications")) return renderNotifications(container, ctx);
  if (pathname.startsWith("/activity")) return renderActivity(container, ctx);
  if (pathname.startsWith("/profile")) return renderProfile(container, ctx);
  if (pathname.startsWith("/settings")) return renderSettings(container, ctx);
  return renderDashboard(container, ctx);
}

function closeMobileSidebar() {
  document.getElementById("sidebar")?.classList.remove("open");
  document.getElementById("sidebarOverlay")?.classList.remove("open");
}

async function init() {
  try {
    ctx.user = await api.get("/api/auth/me/");
    if (ctx.user.profile?.theme_preference) {
      ctx.applyTheme(ctx.user.profile.theme_preference);
    }
    ctx.updateUserUI();

    ctx.realtime = new RealtimeManager({
      onStatusChange: (status) => {
        const pill = document.getElementById("realtimePill");
        const label = document.getElementById("realtimeLabel");
        pill.classList.remove("live", "polling");
        if (status === "live") {
          pill.classList.add("live");
          label.textContent = "Live";
        } else if (status === "polling") {
          pill.classList.add("polling");
          label.textContent = "Sync (Polling)";
        } else {
          label.textContent = "Connecting";
        }
      },
      onNotification: (payload) => {
        if (payload._pollCount !== undefined) {
          ctx.setNotifCount(payload._pollCount);
          return;
        }
        ctx.setNotifCount(notifCount + 1);
        toast(payload.title, "info");
      },
      onProjectEvent: (event, payload) => {
        if (activeBoardCallback) activeBoardCallback(event, payload);
      },
      onPresence: (members) => {
        if (activePresenceCallback) activePresenceCallback(members);
      },
    });
    ctx.realtime.connectNotifications();

    await ctx.refreshSidebar();
    route();
  } catch (err) {
    console.error("TASKFLOW init failed:", err);
  }

  // Global SPA link delegation
  document.body.addEventListener("click", (e) => {
    const link = e.target.closest("a[data-link]");
    if (!link) return;
    e.preventDefault();
    ctx.navigate(link.getAttribute("href"));
  });
  window.addEventListener("popstate", route);

  // Mobile sidebar toggles
  document.getElementById("openSidebarBtn").onclick = () => {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebarOverlay").classList.add("open");
  };
  document.getElementById("closeSidebarBtn").onclick = closeMobileSidebar;
  document.getElementById("sidebarOverlay").onclick = closeMobileSidebar;

  // Quick actions
  document.getElementById("quickNewProjectBtn").onclick = () => ctx.openNewProjectModal();
  document.getElementById("quickNewTaskBtn").onclick = () => ctx.openNewTaskModal();

  // Theme toggle
  document.getElementById("themeToggleBtn").onclick = () => {
    const cur = document.documentElement.getAttribute("data-theme");
    ctx.applyTheme(cur === "dark" ? "light" : "dark");
    if (location.pathname.startsWith("/analytics")) route();
  };

  // Logout
  document.getElementById("logoutBtn").onclick = async () => {
    ctx.realtime?.disconnectAll();
    await api.post("/api/auth/logout/").catch(() => {});
    location.href = "/";
  };

  // Global search (Enter jumps to first matching task drawer)
  document.getElementById("globalSearchInput").addEventListener("keydown", async (e) => {
    if (e.key !== "Enter") return;
    const q = e.target.value.trim();
    if (!q) return;
    try {
      const results = await api.get(`/api/tasks/?q=${encodeURIComponent(q)}&limit=12`);
      if (!results.length) return toast(`No tasks matching "${q}".`, "warning");
      openModal({
        title: `Search Results for "${q}"`,
        large: true,
        bodyHtml: results.map((t) => `
          <div class="flex items-center justify-between gap-2" style="padding:10px; border-bottom:1px solid var(--border-color); cursor:pointer" data-sr-task="${t.id}">
            <div>
              <span class="task-code">${escapeHtml(t.task_code)}</span>
              <strong style="margin-left:6px">${escapeHtml(t.title)}</strong>
              <div class="text-xs text-muted">${escapeHtml(t.project_name)} · ${escapeHtml(t.column_name)}</div>
            </div>
            <span class="badge badge-neutral">${escapeHtml(t.priority)}</span>
          </div>`).join(""),
        onMount: (root, close) => {
          root.querySelectorAll("[data-sr-task]").forEach((row) => {
            row.addEventListener("click", () => {
              close();
              ctx.openTaskDrawer(Number(row.dataset.srTask));
            });
          });
        },
      });
    } catch (err) { toast(err.message, "error"); }
  });

  // Notifications popover
  const popover = document.getElementById("notifPopover");
  document.getElementById("notifBellBtn").addEventListener("click", async (e) => {
    e.stopPropagation();
    const opening = popover.classList.contains("hidden");
    popover.classList.toggle("hidden");
    if (!opening) return;
    const list = document.getElementById("notifPopoverList");
    list.innerHTML = `<div class="spinner"></div>`;
    try {
      const data = await api.get("/api/notifications/");
      ctx.setNotifCount(data.unread_count);
      list.innerHTML = data.results.slice(0, 8).map((n) => `
        <div class="notif-item ${n.is_read ? "" : "unread"}" data-pop-id="${n.id}" data-pop-url="${escapeHtml(n.action_url)}">
          <div style="flex:1">
            <div class="flex justify-between gap-2"><strong class="text-sm">${escapeHtml(n.title)}</strong><span class="text-xs text-muted">${timeAgo(n.created_at)}</span></div>
            <div class="text-xs text-muted mt-2">${escapeHtml(n.message)}</div>
          </div>
        </div>`).join("") || `<div class="empty-state"><p>No notifications yet.</p></div>`;
      list.querySelectorAll("[data-pop-id]").forEach((row) => {
        row.addEventListener("click", async () => {
          await api.post(`/api/notifications/${row.dataset.popId}/read/`).catch(() => {});
          popover.classList.add("hidden");
          ctx.navigate(row.dataset.popUrl || "/notifications/");
        });
      });
    } catch (err) { list.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`; }
  });
  document.getElementById("popoverMarkAllBtn").addEventListener("click", async () => {
    await api.post("/api/notifications/mark-all-read/");
    ctx.setNotifCount(0);
    popover.classList.add("hidden");
    toast("All notifications marked as read.", "success");
  });
  document.addEventListener("click", (e) => {
    if (!popover.contains(e.target) && !e.target.closest(".notif-trigger")) {
      popover.classList.add("hidden");
    }
  });
}

init();
