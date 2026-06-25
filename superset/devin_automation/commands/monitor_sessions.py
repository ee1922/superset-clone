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
"""Command to poll running Devin sessions and update task state."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from superset.devin_automation import devin_service, github_service
from superset.devin_automation.models import DevinTask, DevinTaskState
from superset.extensions import db

logger = logging.getLogger(__name__)

# Devin API status values mapped to internal states
_TERMINAL_STATUSES: dict[str, DevinTaskState] = {
    "finished": DevinTaskState.COMPLETED,
    "stopped": DevinTaskState.CANCELLED,
    "failed": DevinTaskState.FAILED,
    "blocked": DevinTaskState.FAILED,
}


def monitor_running_sessions() -> int:
    """Check all RUNNING tasks and update state from the Devin API.

    Returns the number of tasks that transitioned to a terminal state.
    """
    running_tasks: list[DevinTask] = (
        db.session.query(DevinTask).filter_by(state=DevinTaskState.RUNNING).all()
    )

    transitioned = 0

    for task in running_tasks:
        if not task.devin_session_id:
            continue

        status = devin_service.get_session_status(task.devin_session_id)
        if status is None:
            logger.warning(
                "Could not fetch status for session %s (task %s)",
                task.devin_session_id,
                task.uuid,
            )
            continue

        new_state = _TERMINAL_STATUSES.get(status["status"])
        if new_state is None:
            # Session is still running
            continue

        now = datetime.now(timezone.utc)
        task.state = new_state
        task.completed_at = now

        if task.started_at:
            task.completion_time_seconds = (now - task.started_at).total_seconds()

        if status.get("pull_request_url"):
            task.pull_request_url = status["pull_request_url"]

        if status.get("error_message"):
            task.error_message = status["error_message"]

        db.session.commit()
        transitioned += 1

        _post_terminal_comment(task, status)

        log_event = (
            "DEVIN_SESSION_COMPLETED"
            if new_state == DevinTaskState.COMPLETED
            else "DEVIN_SESSION_FAILED"
        )
        logger.info(
            "%s uuid=%s session_id=%s state=%s",
            log_event,
            task.uuid,
            task.devin_session_id,
            new_state,
        )

    if transitioned:
        logger.info(
            "METRICS_UPDATED transitioned=%d total_running=%d",
            transitioned,
            len(running_tasks) - transitioned,
        )

    return transitioned


def _post_terminal_comment(
    task: DevinTask,
    status: devin_service.DevinSessionStatus,
) -> None:
    """Post a GitHub comment based on the terminal state."""
    if task.state == DevinTaskState.COMPLETED:
        body = github_service.build_completion_comment(
            session_id=task.devin_session_id or "",
            pull_request_url=task.pull_request_url,
        )
    elif task.state == DevinTaskState.FAILED:
        body = github_service.build_failure_comment(
            session_id=task.devin_session_id or "",
            error_message=task.error_message or "",
        )
    else:
        body = github_service.build_progress_comment(
            state=task.state,
            details=f"Session ID: `{task.devin_session_id}`",
        )

    github_service.post_issue_comment(
        task.repo_full_name,
        task.issue_number,
        body,
    )
