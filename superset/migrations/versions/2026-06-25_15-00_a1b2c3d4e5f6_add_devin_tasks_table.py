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
"""add devin_tasks table

Creates the ``devin_tasks`` table used by the Devin automation pipeline to track
GitHub issues dispatched to Devin sessions.

Revision ID: a1b2c3d4e5f6
Revises: 78a40c08b4be
Create Date: 2026-06-25 15:00:00.000000

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy_utils import UUIDType

# revision identifiers, used by Alembic.
revision = "a1b2c3d4e5f6"
down_revision = "78a40c08b4be"


def upgrade() -> None:
    op.create_table(
        "devin_tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", UUIDType(binary=True), nullable=False),
        sa.Column("repo_full_name", sa.String(256), nullable=False),
        sa.Column("issue_number", sa.Integer(), nullable=False),
        sa.Column("issue_title", sa.String(512), nullable=False),
        sa.Column("issue_body", sa.Text(), nullable=True),
        sa.Column("issue_labels", sa.Text(), nullable=True),
        sa.Column("issue_creator", sa.String(256), nullable=True),
        sa.Column("issue_url", sa.String(512), nullable=True),
        sa.Column("devin_session_id", sa.String(256), nullable=True),
        sa.Column("devin_session_url", sa.String(512), nullable=True),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("pull_request_url", sa.String(512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completion_time_seconds", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_devin_tasks_state", "devin_tasks", ["state"])
    op.create_index(
        "ix_devin_tasks_repo_issue",
        "devin_tasks",
        ["repo_full_name", "issue_number"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_devin_tasks_repo_issue", table_name="devin_tasks")
    op.drop_index("ix_devin_tasks_state", table_name="devin_tasks")
    op.drop_table("devin_tasks")
