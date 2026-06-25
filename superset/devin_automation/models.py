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
"""ORM models for the Devin automation pipeline."""

from __future__ import annotations

import uuid as uuid_module

from flask_appbuilder import Model
from sqlalchemy import Column, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.sql import func
from sqlalchemy_utils import UUIDType

from superset.utils.backports import StrEnum


class DevinTaskState(StrEnum):
    """Lifecycle states for a Devin automation task."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class DevinTask(Model):
    """Tracks a GitHub issue that has been dispatched to Devin."""

    __tablename__ = "devin_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    uuid = Column(
        UUIDType(binary=True),
        default=uuid_module.uuid4,
        unique=True,
        nullable=False,
    )

    # GitHub issue metadata
    repo_full_name = Column(String(256), nullable=False)
    issue_number = Column(Integer, nullable=False)
    issue_title = Column(String(512), nullable=False)
    issue_body = Column(Text, nullable=True)
    issue_labels = Column(Text, nullable=True)
    issue_creator = Column(String(256), nullable=True)
    issue_url = Column(String(512), nullable=True)

    # Devin session tracking
    devin_session_id = Column(String(256), nullable=True)
    devin_session_url = Column(String(512), nullable=True)

    # Task state
    state = Column(
        String(32),
        nullable=False,
        default=DevinTaskState.PENDING,
    )
    error_message = Column(Text, nullable=True)
    pull_request_url = Column(String(512), nullable=True)

    # Timestamps
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Metrics
    completion_time_seconds = Column(Float, nullable=True)

    __table_args__ = (
        Index("ix_devin_tasks_state", "state"),
        Index(
            "ix_devin_tasks_repo_issue",
            "repo_full_name",
            "issue_number",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<DevinTask uuid={self.uuid} "
            f"repo={self.repo_full_name} "
            f"issue=#{self.issue_number} "
            f"state={self.state}>"
        )
