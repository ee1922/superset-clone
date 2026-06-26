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

from typing import Any

from flask import Flask
from pytest_mock import MockerFixture


def _build_config(**overrides: Any) -> dict[str, Any]:
    config: dict[str, Any] = {
        "ENABLE_CORS": False,
        "CORS_OPTIONS": {},
        "ENABLE_PROXY_FIX": False,
        "ENABLE_CHUNK_ENCODING": False,
        "UPLOAD_FOLDER": None,
        "ADDITIONAL_MIDDLEWARE": [],
        "TALISMAN_ENABLED": False,
        "TALISMAN_CONFIG": {},
        "TALISMAN_DEV_CONFIG": {},
        "DEBUG": False,
        "CONTENT_SECURITY_POLICY_WARNING": False,
    }
    config.update(overrides)
    return config


def _init_middlewares(config: dict[str, Any]) -> None:
    from superset.initialization import SupersetAppInitializer

    app = Flask(__name__)
    app.config.update(config)
    initializer = SupersetAppInitializer(app)
    initializer.configure_middlewares()


def test_cors_disabled_by_default(mocker: MockerFixture) -> None:
    from superset import config

    assert config.ENABLE_CORS is False

    cors = mocker.patch("flask_cors.CORS")
    _init_middlewares(_build_config(ENABLE_CORS=False))
    cors.assert_not_called()


def test_cors_enabled_when_opted_in(mocker: MockerFixture) -> None:
    cors = mocker.patch("flask_cors.CORS")
    options = {"origins": ["https://example.com"]}
    _init_middlewares(_build_config(ENABLE_CORS=True, CORS_OPTIONS=options))
    cors.assert_called_once()
