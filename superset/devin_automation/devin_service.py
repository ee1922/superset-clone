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
"""Devin API integration for creating and monitoring sessions."""

from __future__ import annotations

import logging
import os
from typing import Optional, TypedDict

import requests

logger = logging.getLogger(__name__)

_DEVIN_API = "https://api.devin.ai/v1"
_REQUEST_TIMEOUT = 60


class DevinSessionInfo(TypedDict):
    session_id: str
    url: str
    status: str


class DevinSessionStatus(TypedDict):
    status: str
    pull_request_url: Optional[str]
    error_message: Optional[str]


def _api_key() -> str:
    key = os.environ.get("DEVIN_API_KEY", "")
    if not key:
        logger.warning("DEVIN_API_KEY is not set; Devin API calls will fail")
    return key


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
    }


def build_prompt(
    repo_full_name: str,
    issue_number: int,
    issue_title: str,
    issue_body: str,
) -> str:
    """Construct a structured prompt to send to Devin from a GitHub issue."""
    return (
        f"Please work on the following GitHub issue:\n\n"
        f"Repository: {repo_full_name}\n"
        f"Issue #{issue_number}: {issue_title}\n\n"
        f"Description:\n{issue_body or '(no description provided)'}\n\n"
        f"Please create a pull request with your changes when complete."
    )


def create_session(
    prompt: str,
) -> Optional[DevinSessionInfo]:
    """Create a Devin session. Returns session info or ``None`` on failure."""
    api_key = _api_key()
    if not api_key:
        logger.error("Cannot create Devin session: DEVIN_API_KEY not set")
        return None

    try:
        resp = requests.post(
            f"{_DEVIN_API}/sessions",
            json={"prompt": prompt},
            headers=_headers(),
            timeout=_REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        session_id = data.get("session_id", "")
        url = data.get("url", f"https://app.devin.ai/sessions/{session_id}")
        status = data.get("status", "started")
        logger.info(
            "DEVIN_SESSION_CREATED session_id=%s url=%s",
            session_id,
            url,
        )
        return DevinSessionInfo(
            session_id=session_id,
            url=url,
            status=status,
        )
    except requests.RequestException:
        logger.exception("Failed to create Devin session")
        return None


def get_session_status(session_id: str) -> Optional[DevinSessionStatus]:
    """Poll a Devin session for its status."""
    api_key = _api_key()
    if not api_key:
        return None

    try:
        resp = requests.get(
            f"{_DEVIN_API}/session/{session_id}",
            headers=_headers(),
            timeout=_REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        structured = data.get("structured_output", {})
        pr_url = structured.get("pull_request_url")

        return DevinSessionStatus(
            status=data.get("status_enum", "unknown"),
            pull_request_url=pr_url,
            error_message=data.get("error", None),
        )
    except requests.RequestException:
        logger.exception("Failed to fetch Devin session status for %s", session_id)
        return None
