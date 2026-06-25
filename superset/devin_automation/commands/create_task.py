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
"""Command to create a DevinTask from a GitHub webhook event."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from superset.devin_automation import devin_service, github_service
from superset.devin_automation.models import DevinTask, DevinTaskState
from superset.extensions import db
from superset.utils.json import dumps as json_dumps

logger = logging.getLogger(__name__)

TRIGGER_LABEL = "devin-task"


def _extract_issue_data(payload: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Pull relevant fields from a GitHub webhook payload.

    Returns ``None`` when the event is not actionable.
    """
    action = payload.get("action", "")
    issue = payload.get("issue", {})

    if action == "opened":
        labels = [lbl.get("name", "") for lbl in issue.get("labels", [])]
        if TRIGGER_LABEL not in labels:
            return None
    elif action == "labeled":
        label = payload.get("label", {})
        if label.get("name") != TRIGGER_LABEL:
            return None
    else:
        return None

    repo = payload.get("repository", {})
    return {
        "repo_full_name": repo.get("full_name", ""),
        "issue_number": issue.get("number", 0),
        "issue_title": issue.get("title", ""),
        "issue_body": issue.get("body", ""),
        "issue_labels": json_dumps(
            [lbl.get("name", "") for lbl in issue.get("labels", [])]
        ),
        "issue_creator": issue.get("user", {}).get("login", ""),
        "issue_url": issue.get("html_url", ""),
    }


def handle_webhook(payload: dict[str, Any]) -> Optional[DevinTask]:
    """Process a GitHub webhook payload and create a task if appropriate.

    Returns the created ``DevinTask`` or ``None`` when the event was skipped.
    """
    data = _extract_issue_data(payload)
    if data is None:
        logger.info("Webhook event skipped (not actionable)")
        return None

    # Prevent duplicate tasks for the same issue
    existing: Optional[DevinTask] = (
        db.session.query(DevinTask)
        .filter_by(
            repo_full_name=data["repo_full_name"],
            issue_number=data["issue_number"],
        )
        .first()
    )
    if existing is not None:
        logger.info(
            "Task already exists for %s#%d (uuid=%s, state=%s)",
            existing.repo_full_name,
            existing.issue_number,
            existing.uuid,
            existing.state,
        )
        return existing

    task = DevinTask(
        repo_full_name=data["repo_full_name"],
        issue_number=data["issue_number"],
        issue_title=data["issue_title"],
        issue_body=data["issue_body"],
        issue_labels=data["issue_labels"],
        issue_creator=data["issue_creator"],
        issue_url=data["issue_url"],
        state=DevinTaskState.PENDING,
    )
    db.session.add(task)
    db.session.commit()

    logger.info(
        "TASK_CREATED uuid=%s repo=%s issue=#%d",
        task.uuid,
        task.repo_full_name,
        task.issue_number,
    )
    return task


def launch_devin_session(task: DevinTask) -> bool:
    """Create a Devin session for the given task and update its record.

    Returns ``True`` on success.
    """
    prompt = devin_service.build_prompt(
        repo_full_name=task.repo_full_name,
        issue_number=task.issue_number,
        issue_title=task.issue_title,
        issue_body=task.issue_body or "",
    )

    session_info = devin_service.create_session(prompt)
    if session_info is None:
        task.state = DevinTaskState.FAILED
        task.error_message = "Failed to create Devin session"
        task.completed_at = datetime.now(timezone.utc)
        db.session.commit()

        logger.error(
            "DEVIN_SESSION_FAILED uuid=%s reason=creation_error",
            task.uuid,
        )
        github_service.post_issue_comment(
            task.repo_full_name,
            task.issue_number,
            github_service.build_failure_comment(
                session_id="N/A",
                error_message="Could not create Devin session",
            ),
        )
        return False

    task.devin_session_id = session_info["session_id"]
    task.devin_session_url = session_info["url"]
    task.state = DevinTaskState.RUNNING
    task.started_at = datetime.now(timezone.utc)
    db.session.commit()

    logger.info(
        "TASK_STARTED uuid=%s session_id=%s",
        task.uuid,
        task.devin_session_id,
    )

    github_service.post_issue_comment(
        task.repo_full_name,
        task.issue_number,
        github_service.build_session_started_comment(
            session_id=session_info["session_id"],
            session_url=session_info["url"],
        ),
    )
    return True
