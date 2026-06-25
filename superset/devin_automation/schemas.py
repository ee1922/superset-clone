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
"""Marshmallow schemas for Devin automation API responses."""

from __future__ import annotations

from marshmallow import fields, Schema


class DevinTaskSchema(Schema):
    """Serialises a single DevinTask record."""

    uuid = fields.UUID(dump_only=True)
    repo_full_name = fields.String()
    issue_number = fields.Integer()
    issue_title = fields.String()
    issue_body = fields.String()
    issue_labels = fields.String()
    issue_creator = fields.String()
    issue_url = fields.String()
    devin_session_id = fields.String()
    devin_session_url = fields.String()
    state = fields.String()
    error_message = fields.String()
    pull_request_url = fields.String()
    created_at = fields.DateTime()
    started_at = fields.DateTime()
    completed_at = fields.DateTime()
    updated_at = fields.DateTime()
    completion_time_seconds = fields.Float()


class DevinMetricsSchema(Schema):
    """Aggregated metrics for the Devin automation system."""

    total_issues_received = fields.Integer()
    active_tasks = fields.Integer()
    completed_tasks = fields.Integer()
    failed_tasks = fields.Integer()
    cancelled_tasks = fields.Integer()
    success_rate = fields.Float()
    average_completion_time_seconds = fields.Float()
    total_sessions = fields.Integer()
    pull_requests_created = fields.Integer()
    estimated_hours_saved = fields.Float()


class DevinDashboardSchema(Schema):
    """Dashboard view combining overview, metrics, and activity feed."""

    overview = fields.Dict()
    operational_metrics = fields.Dict()
    recent_activity = fields.List(fields.Dict())
    recent_failures = fields.List(fields.Dict())
    recent_completions = fields.List(fields.Dict())
