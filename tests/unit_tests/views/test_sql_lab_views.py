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
"""Unit tests for superset.views.sql_lab.views — TabStateView field allowlist."""

from superset.views.sql_lab.views import TabStateView


def test_mutable_fields_excludes_user_id() -> None:
    """user_id must not be updatable via PUT to prevent ownership manipulation."""
    assert "user_id" not in TabStateView._MUTABLE_FIELDS


def test_mutable_fields_excludes_id() -> None:
    """id (primary key) must not be updatable via PUT."""
    assert "id" not in TabStateView._MUTABLE_FIELDS


def test_mutable_fields_includes_expected_columns() -> None:
    """Verify the allowlist contains the columns the frontend legitimately updates."""
    expected = {
        "active",
        "autorun",
        "catalog",
        "database_id",
        "extra_json",
        "hide_left_bar",
        "label",
        "latest_query_id",
        "query_limit",
        "saved_query_id",
        "schema",
        "sql",
        "template_params",
    }
    assert TabStateView._MUTABLE_FIELDS == expected
