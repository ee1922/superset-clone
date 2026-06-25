# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""Flask Blueprint exposing the Devin automation REST API and dashboard."""

from __future__ import annotations

import logging
from typing import Optional

from flask import Blueprint, jsonify, render_template_string, request

from superset.devin_automation.commands.metrics import (
    get_dashboard_data,
    get_metrics,
)
from superset.devin_automation.github_service import verify_webhook_signature
from superset.devin_automation.models import DevinTask
from superset.devin_automation.schemas import DevinTaskSchema
from superset.extensions import db
from superset.superset_typing import FlaskResponse

logger = logging.getLogger(__name__)

devin_automation_blueprint = Blueprint(
    "devin_automation",
    __name__,
    url_prefix="/devin-automation",
)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/health")
def health() -> FlaskResponse:
    return jsonify({"status": "ok", "service": "devin-automation"})


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/webhooks/github", methods=["POST"])
def github_webhook() -> FlaskResponse:
    """Receive a GitHub webhook, verify signature, and enqueue processing."""
    signature = request.headers.get("X-Hub-Signature-256", "")
    payload_bytes = request.get_data()

    if not verify_webhook_signature(payload_bytes, signature):
        logger.warning("Webhook signature verification failed")
        return jsonify({"error": "Invalid signature"}), 403

    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Invalid JSON"}), 400

    if (event_type := request.headers.get("X-GitHub-Event", "")) != "issues":
        return jsonify({"status": "ignored", "event": event_type}), 200

    # Dispatch to Celery for async processing
    try:
        from superset.devin_automation.tasks import process_webhook_task

        process_webhook_task.delay(payload)
    except Exception:
        logger.exception("Failed to enqueue webhook task; processing inline")
        from superset.devin_automation.commands.create_task import (
            handle_webhook,
            launch_devin_session,
        )

        task = handle_webhook(payload)
        if task is not None:
            launch_devin_session(task)

    return jsonify({"status": "accepted"}), 202


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/tasks")
def list_tasks() -> FlaskResponse:
    """Return all tasks, most recent first."""
    tasks: list[DevinTask] = (
        db.session.query(DevinTask).order_by(DevinTask.created_at.desc()).all()
    )
    schema = DevinTaskSchema(many=True)
    return jsonify({"count": len(tasks), "result": schema.dump(tasks)})


@devin_automation_blueprint.route("/tasks/<task_uuid>")
def get_task(task_uuid: str) -> FlaskResponse:
    """Return a single task by UUID."""
    task: Optional[DevinTask] = (
        db.session.query(DevinTask).filter_by(uuid=task_uuid).first()
    )
    if task is None:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(DevinTaskSchema().dump(task))


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/metrics")
def metrics() -> FlaskResponse:
    return jsonify(get_metrics())


# ---------------------------------------------------------------------------
# Dashboard data (JSON)
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/dashboard-data")
def dashboard_data() -> FlaskResponse:
    return jsonify(get_dashboard_data())


# ---------------------------------------------------------------------------
# Dashboard (HTML)
# ---------------------------------------------------------------------------
@devin_automation_blueprint.route("/dashboard")
def dashboard() -> FlaskResponse:
    """Lightweight HTML dashboard rendered from live system data."""
    data = get_dashboard_data()
    return render_template_string(_DASHBOARD_TEMPLATE, data=data)


# ---------------------------------------------------------------------------
# Dashboard HTML template
# ---------------------------------------------------------------------------
_DASHBOARD_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Devin Automation Dashboard</title>
<style>
  :root {
    --bg: #f4f6f9; --card: #fff; --border: #e0e4ea;
    --primary: #1a73e8; --success: #34a853; --danger: #ea4335;
    --text: #202124; --muted: #5f6368;
    --radius: 8px; --shadow: 0 1px 3px rgba(0,0,0,.08);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
    sans-serif; background: var(--bg); color: var(--text); padding: 2rem; }
  h1 { margin-bottom: 1.5rem; font-size: 1.5rem; }
  h2 { font-size: 1.1rem; margin-bottom: .75rem; color: var(--muted); }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px,
    1fr)); gap: 1rem; margin-bottom: 2rem; }
  .card { background: var(--card); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 1.25rem; box-shadow: var(--shadow); }
  .card .label { font-size: .8rem; color: var(--muted); text-transform:
    uppercase; letter-spacing: .5px; }
  .card .value { font-size: 1.75rem; font-weight: 600; margin-top: .25rem; }
  .success { color: var(--success); }
  .danger { color: var(--danger); }
  .primary { color: var(--primary); }
  table { width: 100%; border-collapse: collapse; margin-bottom: 2rem;
    background: var(--card); border-radius: var(--radius); overflow: hidden;
    box-shadow: var(--shadow); }
  th, td { padding: .75rem 1rem; text-align: left; border-bottom: 1px solid
    var(--border); font-size: .85rem; }
  th { background: #f8f9fa; color: var(--muted); font-weight: 600;
    text-transform: uppercase; font-size: .75rem; letter-spacing: .5px; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 12px;
    font-size: .75rem; font-weight: 600; }
  .badge-running { background: #e8f0fe; color: var(--primary); }
  .badge-completed { background: #e6f4ea; color: var(--success); }
  .badge-failed { background: #fce8e6; color: var(--danger); }
  .badge-pending { background: #fef7e0; color: #f9ab00; }
  .badge-cancelled { background: #f1f3f4; color: var(--muted); }
  .empty { text-align: center; padding: 2rem; color: var(--muted); }
  a { color: var(--primary); text-decoration: none; }
  a:hover { text-decoration: underline; }
  footer { margin-top: 3rem; text-align: center; color: var(--muted);
    font-size: .8rem; }
</style>
</head>
<body>
<h1>Devin Automation Dashboard</h1>

<h2>Overview</h2>
<div class="grid">
  <div class="card">
    <div class="label">Active Tasks</div>
    <div class="value primary">{{ data.overview.active_tasks }}</div>
  </div>
  <div class="card">
    <div class="label">Completed</div>
    <div class="value success">{{ data.overview.completed_tasks }}</div>
  </div>
  <div class="card">
    <div class="label">Failed</div>
    <div class="value danger">{{ data.overview.failed_tasks }}</div>
  </div>
  <div class="card">
    <div class="label">Success Rate</div>
    <div class="value">{{ data.overview.success_rate }}%</div>
  </div>
</div>

<h2>Operational Metrics</h2>
<div class="grid">
  <div class="card">
    <div class="label">Avg Completion Time</div>
    <div class="value">
      {% if data.operational_metrics.average_completion_time_seconds > 0 %}
        {{ "%.1f"|format(
          data.operational_metrics.average_completion_time_seconds / 60) }} min
      {% else %}
        &mdash;
      {% endif %}
    </div>
  </div>
  <div class="card">
    <div class="label">Total Sessions</div>
    <div class="value">{{ data.operational_metrics.total_sessions }}</div>
  </div>
  <div class="card">
    <div class="label">Pull Requests</div>
    <div class="value">
      {{ data.operational_metrics.pull_requests_created }}
    </div>
  </div>
  <div class="card">
    <div class="label">Est. Hours Saved</div>
    <div class="value success">
      {{ data.operational_metrics.estimated_hours_saved }}
    </div>
  </div>
</div>

<h2>Recent Activity</h2>
{% if data.recent_activity %}
<table>
  <thead>
    <tr>
      <th>Issue</th><th>Repository</th><th>State</th><th>Updated</th>
    </tr>
  </thead>
  <tbody>
    {% for t in data.recent_activity %}
    <tr>
      <td>
        <a href="{{ t.issue_url }}" target="_blank">
          #{{ t.issue_number }}: {{ t.issue_title }}
        </a>
      </td>
      <td>{{ t.repo_full_name }}</td>
      <td>
        <span class="badge badge-{{ t.state|lower }}">{{ t.state }}</span>
      </td>
      <td>{{ t.updated_at }}</td>
    </tr>
    {% endfor %}
  </tbody>
</table>
{% else %}
<div class="empty">No activity yet.</div>
{% endif %}

<h2>Recent Failures</h2>
{% if data.recent_failures %}
<table>
  <thead>
    <tr>
      <th>Issue</th><th>Repository</th><th>Error</th><th>Time</th>
    </tr>
  </thead>
  <tbody>
    {% for t in data.recent_failures %}
    <tr>
      <td>
        <a href="{{ t.issue_url }}" target="_blank">
          #{{ t.issue_number }}: {{ t.issue_title }}
        </a>
      </td>
      <td>{{ t.repo_full_name }}</td>
      <td>{{ t.error_message or '&mdash;' }}</td>
      <td>{{ t.updated_at }}</td>
    </tr>
    {% endfor %}
  </tbody>
</table>
{% else %}
<div class="empty">No failures.</div>
{% endif %}

<h2>Recent Completions</h2>
{% if data.recent_completions %}
<table>
  <thead>
    <tr>
      <th>Issue</th><th>Repository</th><th>PR</th><th>Completed</th>
    </tr>
  </thead>
  <tbody>
    {% for t in data.recent_completions %}
    <tr>
      <td>
        <a href="{{ t.issue_url }}" target="_blank">
          #{{ t.issue_number }}: {{ t.issue_title }}
        </a>
      </td>
      <td>{{ t.repo_full_name }}</td>
      <td>
        {% if t.pull_request_url %}
          <a href="{{ t.pull_request_url }}" target="_blank">View PR</a>
        {% else %}
          &mdash;
        {% endif %}
      </td>
      <td>{{ t.completed_at }}</td>
    </tr>
    {% endfor %}
  </tbody>
</table>
{% else %}
<div class="empty">No completions yet.</div>
{% endif %}

<footer>
  Devin Automation &mdash; Powered by Apache Superset |
  <a href="/devin-automation/metrics">API Metrics</a> |
  <a href="/devin-automation/tasks">API Tasks</a>
</footer>
</body>
</html>
"""
