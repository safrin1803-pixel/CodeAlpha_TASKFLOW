"""Reusable project templates for TASKFLOW."""
from datetime import timedelta
from django.utils import timezone

PROJECT_TEMPLATES = {
    "software": {
        "id": "software",
        "name": "Software Development",
        "description": "Agile sprint workflow with engineering labels, architecture review, QA, and release tasks.",
        "color": "#4F46E5",
        "labels": [
            ("Backend", "#4F46E5"),
            ("Frontend", "#0891B2"),
            ("Bug", "#DC2626"),
            ("Feature", "#059669"),
            ("DevOps", "#D97706"),
        ],
        "tasks": [
            ("Define system architecture & API contracts", "Document core REST endpoints, auth flow, and database schema.", "todo", "high", 6, 4, ["Backend"]),
            ("Set up CI/CD pipeline & staging environment", "Configure automated lint, unit tests, and preview deployment.", "backlog", "medium", 8, 10, ["DevOps"]),
            ("Build responsive dashboard UI components", "Implement design tokens, cards, filters, and light/dark themes.", "in_progress", "high", 12, 5, ["Frontend", "Feature"]),
            ("Implement automated integration test suite", "Cover RBAC permissions, WebSocket updates, and core workflows.", "backlog", "high", 10, 14, ["Backend"]),
            ("QA regression & security audit checklist", "Verify CSRF, auth boundaries, upload limits, and edge cases.", "in_review", "critical", 6, 2, ["Bug"]),
        ],
    },
    "marketing": {
        "id": "marketing",
        "name": "Marketing Campaign",
        "description": "End-to-end launch planner covering positioning, creative assets, social calendar, and analytics.",
        "color": "#7C3AED",
        "labels": [
            ("Content", "#7C3AED"),
            ("Design", "#DB2777"),
            ("Social", "#2563EB"),
            ("Paid Ads", "#D97706"),
            ("Analytics", "#059669"),
        ],
        "tasks": [
            ("Finalize campaign messaging & audience personas", "Align positioning pillar, headline hooks, and target segments.", "todo", "high", 5, 3, ["Content"]),
            ("Design hero banners & social carousel kit", "Produce dark/light asset variants for web, LinkedIn, and X.", "in_progress", "high", 10, 5, ["Design", "Social"]),
            ("Draft product launch blog post & email sequence", "Write announcement post and 3-part nurture series.", "todo", "medium", 7, 7, ["Content"]),
            ("Configure conversion tracking & UTM taxonomy", "Set up funnel events and weekly attribution dashboard.", "backlog", "medium", 4, 10, ["Analytics"]),
            ("Launch A/B test ad creatives", "Monitor CTR, CPA, and landing page conversion rates.", "backlog", "low", 6, 14, ["Paid Ads"]),
        ],
    },
    "college": {
        "id": "college",
        "name": "College Project",
        "description": "Structured capstone template for research, prototype milestones, report writing, and viva prep.",
        "color": "#0891B2",
        "labels": [
            ("Research", "#0891B2"),
            ("Prototype", "#4F46E5"),
            ("Report", "#7C3AED"),
            ("Presentation", "#D97706"),
            ("Testing", "#059669"),
        ],
        "tasks": [
            ("Complete literature review & problem statement", "Summarize 10+ peer-reviewed references and highlight research gaps.", "in_review", "high", 8, 2, ["Research"]),
            ("Design methodology & system diagram", "Prepare UML diagrams, ER schema, and evaluation metrics.", "todo", "high", 6, 6, ["Prototype"]),
            ("Implement working proof-of-concept demo", "Build core features and capture screenshots for the appendix.", "in_progress", "critical", 16, 8, ["Prototype"]),
            ("Write final project report chapters", "Draft introduction, design, implementation, and results sections.", "backlog", "medium", 12, 16, ["Report"]),
            ("Prepare slide deck & rehearse defense demo", "Time the 10-minute presentation and assign Q&A topics.", "backlog", "medium", 5, 20, ["Presentation"]),
        ],
    },
    "event": {
        "id": "event",
        "name": "Event Planning",
        "description": "Checklist for venue logistics, speakers, sponsorships, registrations, and run-of-show.",
        "color": "#059669",
        "labels": [
            ("Venue", "#059669"),
            ("Logistics", "#2563EB"),
            ("Speakers", "#7C3AED"),
            ("Promotion", "#DB2777"),
            ("Budget", "#D97706"),
        ],
        "tasks": [
            ("Confirm venue contract & AV requirements", "Lock capacity, Wi-Fi bandwidth, stage mic, and catering timing.", "in_progress", "critical", 5, 4, ["Venue", "Budget"]),
            ("Finalize speaker lineup & session abstracts", "Collect headshots, slide deadlines, and travel preferences.", "todo", "high", 6, 7, ["Speakers"]),
            ("Publish registration page & early-bird tickets", "Test QR check-in flow and confirmation email templates.", "todo", "high", 4, 5, ["Promotion"]),
            ("Draft detailed run-of-show schedule", "Assign volunteer leads for registration, stage, and photography.", "backlog", "medium", 5, 14, ["Logistics"]),
            ("Post-event feedback survey & wrap report", "Gather attendee NPS scores and budget variance summary.", "backlog", "low", 3, 21, ["Logistics"]),
        ],
    },
}


def list_template_summaries():
    return [
        {
            "id": tpl["id"],
            "name": tpl["name"],
            "description": tpl["description"],
            "color": tpl["color"],
            "labels": [name for name, _ in tpl["labels"]],
            "sample_task_count": len(tpl["tasks"]),
        }
        for tpl in PROJECT_TEMPLATES.values()
    ]


def apply_project_template(project, board, actor, template_id):
    tpl = PROJECT_TEMPLATES.get(template_id)
    if not tpl:
        return []
    from apps.tasks.models import TaskLabel, Task, TaskAssignment
    columns_by_status = {col.status_key: col for col in board.columns.all()}
    labels_map = {}
    for lname, lcolor in tpl["labels"]:
        label, _ = TaskLabel.objects.get_or_create(
            project=project, name=lname, defaults={"color": lcolor}
        )
        labels_map[lname] = label

    created_tasks = []
    today = timezone.localdate()
    for idx, (title, desc, status_key, priority, est_hours, offset_days, lnames) in enumerate(tpl["tasks"]):
        col = columns_by_status.get(status_key) or board.columns.first()
        project.task_counter += 1
        task_code = f"{project.key}-{project.task_counter}"
        task = Task.objects.create(
            project=project,
            board=board,
            column=col,
            task_code=task_code,
            title=title,
            description=desc,
            assignee=actor,
            reporter=actor,
            priority=priority,
            status=col.status_key,
            position=idx,
            due_date=today + timedelta(days=offset_days),
            estimated_hours=est_hours,
            completion_percentage=100 if col.status_key == "completed" else (75 if col.status_key == "in_review" else (40 if col.status_key == "in_progress" else 0)),
        )
        for ln in lnames:
            if ln in labels_map:
                task.labels.add(labels_map[ln])
        TaskAssignment.objects.get_or_create(task=task, user=actor, defaults={"assigned_by": actor})
        created_tasks.append(task)
    project.save(update_fields=["task_counter", "updated_at"])
    return created_tasks
