// Real-time WebSocket client with automatic HTTP polling fallback
import { api } from "./api.js";

function wsBase() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}`;
}

export class RealtimeManager {
  constructor({ onStatusChange, onNotification, onProjectEvent, onPresence }) {
    this.onStatusChange = onStatusChange || (() => {});
    this.onNotification = onNotification || (() => {});
    this.onProjectEvent = onProjectEvent || (() => {});
    this.onPresence = onPresence || (() => {});

    this.notifSocket = null;
    this.projectSocket = null;
    this.currentProjectId = null;
    this.pollTimer = null;
    this.notifPollTimer = null;
    this.lastProjectSync = null;
    this.reconnectTimer = null;
    this.wsHealthy = false;
  }

  connectNotifications() {
    if (this.notifSocket) {
      this.notifSocket.close();
      this.notifSocket = null;
    }
    try {
      const ws = new WebSocket(`${wsBase()}/ws/notifications/`);
      this.notifSocket = ws;

      ws.onopen = () => {
        this.wsHealthy = true;
        this.onStatusChange("live");
        this._stopNotifPolling();
      };
      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data);
          if (msg.event === "notification.created") {
            this.onNotification(msg.payload);
          }
        } catch {}
      };
      ws.onerror = () => {
        this.wsHealthy = false;
      };
      ws.onclose = () => {
        this.wsHealthy = false;
        this.onStatusChange("polling");
        this._startNotifPolling();
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = setTimeout(() => this.connectNotifications(), 12000);
      };
    } catch {
      this.onStatusChange("polling");
      this._startNotifPolling();
    }
  }

  joinProject(projectId) {
    this.leaveProject();
    this.currentProjectId = projectId;
    this.lastProjectSync = new Date().toISOString();
    if (!projectId) return;

    try {
      const ws = new WebSocket(`${wsBase()}/ws/projects/${projectId}/`);
      this.projectSocket = ws;

      ws.onopen = () => {
        this.onStatusChange("live");
        this._stopProjectPolling();
      };
      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data);
          if (msg.event === "connection.ready" || msg.event === "presence.update") {
            this.onPresence(msg.payload.online_members || []);
          } else {
            this.onProjectEvent(msg.event, msg.payload);
          }
        } catch {}
      };
      ws.onclose = () => {
        if (this.currentProjectId === projectId) {
          this.onStatusChange("polling");
          this._startProjectPolling(projectId);
        }
      };
    } catch {
      this.onStatusChange("polling");
      this._startProjectPolling(projectId);
    }
  }

  leaveProject() {
    this.currentProjectId = null;
    this._stopProjectPolling();
    if (this.projectSocket) {
      const old = this.projectSocket;
      this.projectSocket = null;
      old.onclose = null;
      old.close();
    }
  }

  _startNotifPolling() {
    if (this.notifPollTimer) return;
    this.notifPollTimer = setInterval(async () => {
      try {
        const res = await api.get("/api/notifications/unread-count/");
        this.onNotification({ _pollCount: res.unread_count });
      } catch {}
    }, 15000);
  }

  _stopNotifPolling() {
    clearInterval(this.notifPollTimer);
    this.notifPollTimer = null;
  }

  _startProjectPolling(projectId) {
    if (this.pollTimer) return;
    this.pollTimer = setInterval(async () => {
      if (this.currentProjectId !== projectId) return;
      try {
        const since = encodeURIComponent(this.lastProjectSync || "");
        const res = await api.get(`/api/projects/${projectId}/updates/?since=${since}`);
        this.lastProjectSync = res.server_time;
        if ((res.updated_tasks || []).length > 0) {
          res.updated_tasks.forEach((t) => this.onProjectEvent("task.updated", t));
        }
        if ((res.new_activities || []).length > 0) {
          res.new_activities.forEach((a) => this.onProjectEvent("activity.created", a));
        }
      } catch {}
    }, 9000);
  }

  _stopProjectPolling() {
    clearInterval(this.pollTimer);
    this.pollTimer = null;
  }

  disconnectAll() {
    this.leaveProject();
    this._stopNotifPolling();
    clearTimeout(this.reconnectTimer);
    if (this.notifSocket) {
      this.notifSocket.onclose = null;
      this.notifSocket.close();
      this.notifSocket = null;
    }
  }
}
