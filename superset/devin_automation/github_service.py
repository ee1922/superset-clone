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
"""GitHub API integration for posting issue comments and reading issues."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
from typing import Optional

import requests

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"
_REQUEST_TIMEOUT = 30


def _github_token() -> str:
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        logger.warning("GITHUB_TOKEN is not set; GitHub API calls will fail")
    return token


def _webhook_secret() -> str:
    return os.environ.get("GITHUB_WEBHOOK_SECRET", "")


def verify_webhook_signature(payload_body: bytes, signature_header: str) -> bool:
    """Verify the HMAC-SHA256 signature sent by GitHub on each webhook delivery.

    Returns ``True`` when the signature is valid or when no webhook secret has
    been configured (development mode).
    """
    secret = _webhook_secret()
    if not secret:
        logger.warning(
            "GITHUB_WEBHOOK_SECRET is not configured; skipping signature verification"
        )
        return True

    if not signature_header:
        return False

    if not signature_header.startswith("sha256="):
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        payload_body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(f"sha256={expected}", signature_header)


def post_issue_comment(
    repo_full_name: str,
    issue_number: int,
    body: str,
) -> Optional[int]:
    """Create a comment on a GitHub issue. Returns the comment id or ``None``."""
    token = _github_token()
    if not token:
        logger.error("Cannot post comment: GITHUB_TOKEN not set")
        return None

    url = f"{_GITHUB_API}/repos/{repo_full_name}/issues/{issue_number}/comments"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json",
    }
    try:
        resp = requests.post(
            url,
            json={"body": body},
            headers=headers,
            timeout=_REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        comment_id: int = resp.json().get("id", 0)
        logger.info(
            "GITHUB_COMMENT_POSTED repo=%s issue=#%d comment_id=%d",
            repo_full_name,
            issue_number,
            comment_id,
        )
        return comment_id
    except requests.RequestException:
        logger.exception(
            "Failed to post GitHub comment on %s#%d",
            repo_full_name,
            issue_number,
        )
        return None


def build_session_started_comment(
    session_id: str,
    session_url: str,
) -> str:
    """Markdown comment posted when a Devin session starts."""
    return (
        "## Devin Automation - Session Started\n\n"
        f"A Devin session has been created to work on this issue.\n\n"
        f"- **Session ID:** `{session_id}`\n"
        f"- **Session URL:** {session_url}\n\n"
        "Progress updates will be posted here as the session progresses."
    )


def build_progress_comment(state: str, details: str = "") -> str:
    """Markdown comment posted on state transitions."""
    extra = f"\n\n{details}" if details else ""
    return f"## Devin Automation - Status Update\n\n**State:** `{state}`{extra}"


def build_completion_comment(
    session_id: str,
    pull_request_url: Optional[str] = None,
) -> str:
    """Markdown comment posted when a Devin session completes."""
    pr_line = ""
    if pull_request_url:
        pr_line = f"\n- **Pull Request:** {pull_request_url}"
    return (
        "## Devin Automation - Completed\n\n"
        f"- **Status:** Completed\n"
        f"- **Session ID:** `{session_id}`{pr_line}\n\n"
        "The session has finished processing this issue."
    )


def build_failure_comment(
    session_id: str,
    error_message: str = "",
) -> str:
    """Markdown comment posted when a Devin session fails."""
    error_line = ""
    if error_message:
        error_line = f"\n- **Error:** {error_message}"
    return (
        "## Devin Automation - Failed\n\n"
        f"- **Status:** Failed\n"
        f"- **Session ID:** `{session_id}`{error_line}\n\n"
        "Please review the error and consider retrying."
    )
