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
"""Celery tasks for asynchronous Devin automation work."""

from __future__ import annotations

import logging

from celery.schedules import crontab

from superset.extensions import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="devin_automation.process_webhook")
def process_webhook_task(payload: dict) -> dict:  # type: ignore[type-arg]
    """Async task: create a DevinTask and launch a Devin session.

    Called from the webhook handler so the HTTP response returns immediately.
    """
    # Import inside task to avoid circular imports at module level
    from superset.devin_automation.commands.create_task import (
        handle_webhook,
        launch_devin_session,
    )

    task = handle_webhook(payload)
    if task is None:
        return {"status": "skipped", "reason": "not actionable"}

    success = launch_devin_session(task)
    return {
        "status": "launched" if success else "failed",
        "task_uuid": str(task.uuid),
    }


@celery_app.task(name="devin_automation.monitor_sessions")
def monitor_sessions_task() -> dict:  # type: ignore[type-arg]
    """Periodic task: poll all RUNNING Devin sessions and update state."""
    from superset.devin_automation.commands.monitor_sessions import (
        monitor_running_sessions,
    )

    transitioned = monitor_running_sessions()
    return {"transitioned": transitioned}


# Register the periodic beat schedule
celery_app.conf.beat_schedule = {
    **getattr(celery_app.conf, "beat_schedule", {}),
    "devin-monitor-sessions": {
        "task": "devin_automation.monitor_sessions",
        "schedule": crontab(minute="*/5"),
    },
}
