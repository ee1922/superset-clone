# Devin Automation Module

Event-driven automation system that orchestrates [Devin](https://devin.ai)
sessions from GitHub issues, tracks progress, and reports results back to
GitHub — all integrated into the existing Apache Superset platform.

---

## Architecture

```
GitHub Issue (labeled "devin-task")
  │
  ▼
POST /devin-automation/webhooks/github   ← HMAC-SHA256 verified
  │
  ▼
Celery task: process_webhook_task        ← returns 202 immediately
  │
  ├─ Create DevinTask (state=PENDING)
  ├─ Call Devin API → create session     (state=RUNNING)
  └─ Post GitHub comment: "Session started"
  │
  ▼
Celery beat: monitor_sessions_task       ← every 5 minutes
  │
  ├─ Poll Devin API for each RUNNING task
  ├─ Transition to COMPLETED / FAILED / CANCELLED
  ├─ Post GitHub completion/failure comment
  └─ Log METRICS_UPDATED event
  │
  ▼
Dashboard & API
  GET /devin-automation/dashboard        ← HTML dashboard
  GET /devin-automation/dashboard-data   ← JSON
  GET /devin-automation/metrics          ← aggregated metrics
  GET /devin-automation/tasks            ← task list
  GET /devin-automation/tasks/<uuid>     ← single task
  GET /devin-automation/health           ← service health
```

### Module Layout

```
superset/devin_automation/
├── __init__.py
├── api.py                  # Flask Blueprint (endpoints + dashboard HTML)
├── models.py               # SQLAlchemy model: DevinTask
├── schemas.py              # Marshmallow serialization schemas
├── github_service.py       # GitHub API: webhook verification, comments
├── devin_service.py        # Devin API: session creation, status polling
├── tasks.py                # Celery async tasks + beat schedule
├── commands/
│   ├── __init__.py
│   ├── create_task.py      # Webhook processing + session launch
│   ├── monitor_sessions.py # Session polling + state transitions
│   └── metrics.py          # Aggregated metrics computation
└── README.md               # This file
```

### Design Decisions

| Decision | Rationale |
|---|---|
| Uses Superset's existing metadata DB | No new infrastructure; leverages existing Flask-Migrate / Alembic |
| Celery for async work | Superset already uses Celery for reports, thumbnails, cache warming |
| Flask Blueprint (not `BaseApi`) | Webhook endpoint must be publicly accessible without FAB auth |
| UUID primary keys | Follows Superset's UUID migration guidelines |
| `render_template_string` for dashboard | Zero additional frontend build step; self-contained |

---

## Setup

### 1. Environment Variables

```bash
# Required
export GITHUB_TOKEN="ghp_..."           # GitHub PAT with repo scope
export GITHUB_WEBHOOK_SECRET="..."      # Shared secret for webhook HMAC
export DEVIN_API_KEY="..."              # Devin API key

# Already configured by Superset
# SQLALCHEMY_DATABASE_URI, CELERY_CONFIG, etc.
```

### 2. Database Migration

```bash
superset db upgrade
```

This runs the migration `a1b2c3d4e5f6_add_devin_tasks_table` which creates
the `devin_tasks` table.

### 3. Celery Worker

The Celery worker must be running to process webhooks asynchronously and
monitor Devin sessions:

```bash
celery -A superset.tasks.celery_app:app worker --loglevel=info
celery -A superset.tasks.celery_app:app beat --loglevel=info
```

### 4. GitHub Webhook Configuration

In your GitHub repository settings:

1. Go to **Settings > Webhooks > Add webhook**
2. **Payload URL:** `https://<your-superset-host>/devin-automation/webhooks/github`
3. **Content type:** `application/json`
4. **Secret:** Same value as `GITHUB_WEBHOOK_SECRET`
5. **Events:** Select "Issues"

---

## API Reference

### `POST /devin-automation/webhooks/github`

Receives GitHub webhook payloads. Verifies HMAC-SHA256 signature.
Returns `202 Accepted` when the event is enqueued.

### `GET /devin-automation/tasks`

Returns all tasks ordered by creation date (newest first).

```json
{
  "count": 2,
  "result": [
    {
      "uuid": "abc-123",
      "repo_full_name": "org/repo",
      "issue_number": 42,
      "state": "COMPLETED",
      "pull_request_url": "https://github.com/org/repo/pull/43"
    }
  ]
}
```

### `GET /devin-automation/tasks/<uuid>`

Returns a single task by UUID.

### `GET /devin-automation/metrics`

```json
{
  "total_issues_received": 10,
  "active_tasks": 2,
  "completed_tasks": 6,
  "failed_tasks": 2,
  "cancelled_tasks": 0,
  "success_rate": 75.0,
  "average_completion_time_seconds": 1200.5,
  "total_sessions": 10,
  "pull_requests_created": 5,
  "estimated_hours_saved": 24.0
}
```

### `GET /devin-automation/dashboard-data`

JSON payload that powers the HTML dashboard.

### `GET /devin-automation/dashboard`

Lightweight HTML dashboard showing overview, metrics, and activity feed.

### `GET /devin-automation/health`

```json
{"status": "ok", "service": "devin-automation"}
```

---

## Example Webhook Payloads

### Issue Opened with `devin-task` Label

```json
{
  "action": "opened",
  "issue": {
    "number": 42,
    "title": "Add dark mode toggle to settings page",
    "body": "We need a dark mode toggle in the user settings...",
    "html_url": "https://github.com/org/repo/issues/42",
    "user": {"login": "developer"},
    "labels": [{"name": "devin-task"}, {"name": "enhancement"}]
  },
  "repository": {
    "full_name": "org/repo"
  }
}
```

### Issue Labeled with `devin-task`

```json
{
  "action": "labeled",
  "label": {"name": "devin-task"},
  "issue": {
    "number": 42,
    "title": "Fix pagination bug in dashboard list",
    "body": "When navigating to page 3...",
    "html_url": "https://github.com/org/repo/issues/42",
    "user": {"login": "developer"},
    "labels": [{"name": "devin-task"}, {"name": "bug"}]
  },
  "repository": {
    "full_name": "org/repo"
  }
}
```

---

## End-to-End Workflow

1. Engineer creates GitHub issue describing a bug or feature
2. Engineer (or automation) adds the `devin-task` label
3. GitHub sends webhook to `/devin-automation/webhooks/github`
4. System verifies HMAC-SHA256 signature
5. Celery task creates a `DevinTask` record (state: `PENDING`)
6. System calls Devin API to create a session with a structured prompt
7. Task transitions to `RUNNING`; GitHub comment posted with session link
8. Celery beat polls Devin API every 5 minutes
9. When session finishes: task transitions to `COMPLETED` or `FAILED`
10. GitHub comment posted with completion status and PR link (if any)
11. Metrics updated; dashboard reflects progress
12. Engineering leadership views dashboard at `/devin-automation/dashboard`

---

## Task States

```
PENDING ──► RUNNING ──► COMPLETED
                   └──► FAILED
                   └──► CANCELLED
```

All transitions are timestamped (`created_at`, `started_at`, `completed_at`).

---

## Structured Logging Events

| Event | When |
|---|---|
| `TASK_CREATED` | New DevinTask record persisted |
| `TASK_STARTED` | Devin session created, task moved to RUNNING |
| `DEVIN_SESSION_CREATED` | Devin API returns session info |
| `DEVIN_SESSION_COMPLETED` | Session finished successfully |
| `DEVIN_SESSION_FAILED` | Session failed or was blocked |
| `GITHUB_COMMENT_POSTED` | Comment posted on GitHub issue |
| `METRICS_UPDATED` | Monitor cycle completed with state transitions |

---

## Security

- Webhook payloads verified via HMAC-SHA256 (`X-Hub-Signature-256`)
- All secrets stored in environment variables (never hardcoded)
- API failures handled gracefully with structured error responses
- Duplicate session prevention via unique index on `(repo_full_name, issue_number)`
