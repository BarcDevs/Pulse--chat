"""Exports the OpenAPI document the Node server builds its types from.

Run `python -m app.openapi_schema <version>` (the value of CHAT_API_VERSION) after any route or
schema change; a test fails when docs/openapi.json is stale.
"""

import json
import sys
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from app.application import create_application
from app.config.settings import Settings

OPENAPI_PATH = Path(__file__).resolve().parent.parent / 'docs' / 'openapi.json'
PLACEHOLDER_KEY = 'x' * 16


def build_openapi_schema(api_version: str) -> dict[str, Any]:
    settings = Settings(
        _env_file=None,
        environment='development',
        chat_internal_api_key=SecretStr(PLACEHOLDER_KEY),
        chat_api_version=api_version,
        database_url='sqlite+aiosqlite:///:memory:',
        redis_url='redis://unused',
        llm_provider='echo',
    )
    return create_application(settings).openapi()


def render_openapi_schema(api_version: str) -> str:
    return (
        json.dumps(build_openapi_schema(api_version), indent=2, sort_keys=True, ensure_ascii=False)
        + '\n'
    )


if __name__ == '__main__':
    OPENAPI_PATH.write_text(render_openapi_schema(sys.argv[1]), encoding='utf-8')
