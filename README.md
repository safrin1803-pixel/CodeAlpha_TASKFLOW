# TASKFLOW

Collaborative project management web application built with **Django**, **Django REST Framework**, **Django Channels**, **PostgreSQL**, and vanilla **HTML5 / CSS3 / ES6+**.

## Features

- **Authentication & Accounts**: Registration, login/logout, session listing and remote sign-out, profile editing, avatar upload, password change, and token-based password reset.
- **Workspaces & Group Projects**: Multi-workspace organization, reusable templates (Software Development, Marketing Campaign, College Project, Event Planning), email invitations with accept/decline flow, and role-based access (`owner`, `admin`, `manager`, `member`).
- **Kanban Boards**: Drag-and-drop task movement across Backlog, To Do, In Progress, In Review, and Completed columns with atomic PostgreSQL position updates, search, filters (priority, assignee, label, overdue), and sorting.
- **Task Details**: Subtasks with automatic completion percentage, estimated hours, file attachments (10 MB limit, extension allowlist), labels, due-date warnings, and priority suggestions based on deadline proximity, status, project importance, and effort.
- **Comments & Collaboration**: Task comments, threaded replies, `@username` mention notifications, edit/delete ownership checks, and full activity history.
- **Real-Time Updates**: Django Channels WebSockets for live board updates, comments, notifications, and active member presence. Falls back automatically to HTTP polling (`/api/projects/<id>/updates/?since=<iso>`) if the WebSocket drops.
- **Tracking & Analytics**: Dashboard health monitor, calendar view, team workload summary, activity timeline, CSV export, Canvas-based charts (no external CDN dependency), and light/dark/system themes.
- **Admin Console**: Full Django admin management for users, workspaces, projects, memberships, tasks, comments, notifications, and activity logs.

## Tech Stack

- **Backend**: Python 3.11+, Django 6.1, Django REST Framework, Django Channels, Daphne (ASGI)
- **Database**: PostgreSQL (via `psycopg`)
- **Frontend**: HTML5, CSS3 custom properties, ES6+ modules, HTML5 Canvas charts

## Folder Structure

```text
manage.py
requirements.txt
.env.example
config/              Django settings, URLs, WSGI, ASGI routing
apps/
  accounts/          Custom User, UserProfile, auth, reset, sessions
  workspaces/        Workspaces, Projects, Memberships, Invitations, RBAC, Templates
  tasks/             Boards, Columns, Labels, Tasks, Subtasks, Comments, Replies, Attachments
  collaboration/     ActivityLog, Notification, WebSocket consumers, Analytics, Calendar
  core/              Page views, validators, error handler, seed_demo command
templates/           Landing, auth pages, and app shell
static/              CSS, ES6+ modules, Canvas charts, SVG favicon
tests/               API, RBAC, upload validation, and WebSocket tests
```

## Local Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create `.env` from `.env.example` and configure your PostgreSQL connection:
   ```bash
   cp .env.example .env
   ```

3. Create the database in PostgreSQL:
   ```sql
   CREATE DATABASE taskflow_db;
   ```

4. Run migrations and load sample data:
   ```bash
   python manage.py migrate
   python manage.py seed_demo
   ```

5. Start the server (Daphne ASGI serves both HTTP and WebSockets):
   ```bash
   python manage.py runserver 127.0.0.1:8000
   ```

6. Open in your browser:
   - App: `http://127.0.0.1:8000/`
   - Dashboard: `http://127.0.0.1:8000/dashboard/`
   - Admin: `http://127.0.0.1:8000/admin/`

## Demo Accounts

All seeded accounts use password `TaskFlow@2026`:

| Username | Email | Role |
|---|---|---|
| `aarav` | `aarav@taskflow.demo` | Workspace Owner / Superuser |
| `maya` | `maya@taskflow.demo` | Project Admin / Staff |
| `rohan` | `rohan@taskflow.demo` | Project Manager |
| `elena` | `elena@taskflow.demo` | Team Member |
| `sofia` | `sofia@taskflow.demo` | Member (has a pending project invitation) |

## Testing

```bash
python manage.py test tests.test_taskflow
```

Tests cover authentication, password reset, workspaces, templates, invitations, RBAC (`403` on private projects and `4403` on unauthorized WebSocket connections), drag-and-drop persistence, smart priority scoring, subtasks, comments/`@mentions`, attachment validation, analytics, calendar, notifications, and live WebSocket handshakes.

## Production Notes

- Set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, `SESSION_COOKIE_SECURE=True`, and `CSRF_COOKIE_SECURE=True`.
- Set `CHANNEL_REDIS_URL=redis://localhost:6379/0` with `channels-redis` when running multiple ASGI workers.
- Switch `EMAIL_BACKEND` to SMTP for real password reset emails.
