"""Smart Task Prioritization engine.

Computes an explainable priority score and recommendation using:
1. Due date proximity / overdue urgency
2. Current status & stagnation
3. Project importance (priority + deadline closeness)
4. Urgency cues in task title/description and subtask progress
"""
from django.utils import timezone


PROJECT_WEIGHT = {
    "low": 4,
    "medium": 10,
    "high": 18,
    "critical": 25,
}

STATUS_WEIGHT = {
    "backlog": 4,
    "todo": 10,
    "in_progress": 14,
    "in_review": 8,
    "completed": -100,
}

URGENCY_KEYWORDS = {
    "blocker", "critical", "urgent", "hotfix", "outage", "security",
    "crash", "deadline", "production", "prod", "vulnerability", "bug", "asap",
}


def suggest_task_priority(task):
    """Return a structured smart-priority suggestion for a Task instance."""
    if task.status == "completed":
        return {
            "suggested_priority": task.priority,
            "current_priority": task.priority,
            "score": 0,
            "confidence": 1.0,
            "should_change": False,
            "reasons": ["Task is already completed."],
        }

    today = timezone.localdate()
    score = 0
    reasons = []

    # 1. Due date urgency
    from django.utils.dateparse import parse_date
    due = parse_date(task.due_date) if isinstance(task.due_date, str) else task.due_date
    if due:
        days_left = (due - today).days
        if days_left < 0:
            score += 48
            reasons.append(f"Overdue by {abs(days_left)} day(s).")
        elif days_left == 0:
            score += 42
            reasons.append("Due today.")
        elif days_left <= 2:
            score += 34
            reasons.append(f"Due in {days_left} day(s).")
        elif days_left <= 5:
            score += 24
            reasons.append(f"Due soon ({days_left} days left).")
        elif days_left <= 10:
            score += 14
            reasons.append(f"Upcoming deadline ({days_left} days left).")
        else:
            score += 6
            reasons.append(f"Deadline is {days_left} days away.")
    else:
        score += 8
        reasons.append("No due date set yet; moderate scheduling baseline.")

    # 2. Current status impact
    status_pts = STATUS_WEIGHT.get(task.status, 8)
    score += status_pts
    if task.status == "in_progress":
        reasons.append("Currently active in progress.")
    elif task.status == "todo" and due and (due - today).days <= 3:
        score += 8
        reasons.append("Still in To Do despite approaching deadline.")
    elif task.status == "backlog" and due and (due - today).days <= 5:
        score += 10
        reasons.append("Still in Backlog with near-term due date.")

    # 3. Project importance
    project_priority = getattr(task.project, "priority", "medium")
    score += PROJECT_WEIGHT.get(project_priority, 10)
    if project_priority in ("high", "critical"):
        reasons.append(f"Belongs to a {project_priority}-priority project.")

    if task.project.deadline:
        proj_days = (task.project.deadline - today).days
        if proj_days <= 7:
            score += 10
            reasons.append("Project deadline is within 7 days.")

    # 4. Urgency keyword cues
    text = f"{task.title} {task.description}".lower()
    matched = [kw for kw in URGENCY_KEYWORDS if kw in text]
    if matched:
        score += min(18, len(matched) * 9)
        reasons.append(f"Contains urgency cue(s): {', '.join(sorted(matched)[:3])}.")

    # 5. Effort vs completion gap
    if float(task.estimated_hours or 0) >= 12 and task.completion_percentage < 40:
        score += 8
        reasons.append("High remaining effort relative to current completion.")

    # Map score to priority band
    score = max(0, min(100, score))
    if score >= 75:
        suggested = "critical"
    elif score >= 52:
        suggested = "high"
    elif score >= 30:
        suggested = "medium"
    else:
        suggested = "low"

    return {
        "suggested_priority": suggested,
        "current_priority": task.priority,
        "score": score,
        "confidence": round(min(0.98, 0.62 + (score / 280)), 2),
        "should_change": suggested != task.priority,
        "reasons": reasons,
    }
