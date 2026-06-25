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
"""Compute aggregated metrics and dashboard data from DevinTask records."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func

from superset.devin_automation.models import DevinTask, DevinTaskState
from superset.devin_automation.schemas import (
    DevinDashboardSchema,
    DevinMetricsSchema,
    DevinTaskSchema,
)
from superset.extensions import db

logger = logging.getLogger(__name__)

# Assumed average hours a human would spend on a task that Devin completes
_ESTIMATED_HOURS_PER_TASK = 4.0

_ACTIVITY_FEED_LIMIT = 20


def get_metrics() -> dict[str, Any]:
    """Return aggregated metrics for the automation system."""
    total = db.session.query(func.count(DevinTask.id)).scalar() or 0
    active = (
        db.session.query(func.count(DevinTask.id))
        .filter(DevinTask.state.in_([DevinTaskState.PENDING, DevinTaskState.RUNNING]))
        .scalar()
        or 0
    )
    completed = (
        db.session.query(func.count(DevinTask.id))
        .filter_by(state=DevinTaskState.COMPLETED)
        .scalar()
        or 0
    )
    failed = (
        db.session.query(func.count(DevinTask.id))
        .filter_by(state=DevinTaskState.FAILED)
        .scalar()
        or 0
    )
    cancelled = (
        db.session.query(func.count(DevinTask.id))
        .filter_by(state=DevinTaskState.CANCELLED)
        .scalar()
        or 0
    )

    terminal = completed + failed
    success_rate = (completed / terminal * 100) if terminal > 0 else 0.0

    avg_time = (
        db.session.query(func.avg(DevinTask.completion_time_seconds))
        .filter(DevinTask.completion_time_seconds.isnot(None))
        .scalar()
        or 0.0
    )

    sessions = (
        db.session.query(func.count(DevinTask.id))
        .filter(DevinTask.devin_session_id.isnot(None))
        .scalar()
        or 0
    )

    prs = (
        db.session.query(func.count(DevinTask.id))
        .filter(DevinTask.pull_request_url.isnot(None))
        .scalar()
        or 0
    )

    hours_saved = completed * _ESTIMATED_HOURS_PER_TASK

    result = {
        "total_issues_received": total,
        "active_tasks": active,
        "completed_tasks": completed,
        "failed_tasks": failed,
        "cancelled_tasks": cancelled,
        "success_rate": round(success_rate, 2),
        "average_completion_time_seconds": round(float(avg_time), 2),
        "total_sessions": sessions,
        "pull_requests_created": prs,
        "estimated_hours_saved": round(hours_saved, 2),
    }
    return DevinMetricsSchema().dump(result)


def get_dashboard_data() -> dict[str, Any]:
    """Return combined dashboard data: overview, metrics, activity feed."""
    metrics = get_metrics()

    task_schema = DevinTaskSchema()

    recent = (
        db.session.query(DevinTask)
        .order_by(DevinTask.updated_at.desc())
        .limit(_ACTIVITY_FEED_LIMIT)
        .all()
    )

    recent_failures = (
        db.session.query(DevinTask)
        .filter_by(state=DevinTaskState.FAILED)
        .order_by(DevinTask.updated_at.desc())
        .limit(_ACTIVITY_FEED_LIMIT)
        .all()
    )

    recent_completions = (
        db.session.query(DevinTask)
        .filter_by(state=DevinTaskState.COMPLETED)
        .order_by(DevinTask.completed_at.desc())
        .limit(_ACTIVITY_FEED_LIMIT)
        .all()
    )

    result = {
        "overview": {
            "active_tasks": metrics["active_tasks"],
            "completed_tasks": metrics["completed_tasks"],
            "failed_tasks": metrics["failed_tasks"],
            "success_rate": metrics["success_rate"],
        },
        "operational_metrics": {
            "average_completion_time_seconds": metrics[
                "average_completion_time_seconds"
            ],
            "total_sessions": metrics["total_sessions"],
            "pull_requests_created": metrics["pull_requests_created"],
            "estimated_hours_saved": metrics["estimated_hours_saved"],
        },
        "recent_activity": [task_schema.dump(t) for t in recent],
        "recent_failures": [task_schema.dump(t) for t in recent_failures],
        "recent_completions": [task_schema.dump(t) for t in recent_completions],
    }
    return DevinDashboardSchema().dump(result)
