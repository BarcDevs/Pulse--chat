from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from scripts.eval_chat_model.models import AuditConfig

OUTPUT_ROOT = Path('eval-output')
CANDIDATES_FILE = Path(__file__).parent / 'candidates.json'


class EvalSettings(BaseSettings):
    """Keys come from the env file passed to uv. Claude has none: it uses the ant sign-in."""

    model_config = SettingsConfigDict(extra='ignore')

    openai_api_key: str = ''
    google_ai_api_key: str = ''


def load_config() -> AuditConfig:
    return AuditConfig.model_validate_json(CANDIDATES_FILE.read_text(encoding='utf-8'))


def run_dir(run_id: str) -> Path:
    path = OUTPUT_ROOT / f'chat-audit-{run_id}'
    path.mkdir(parents=True, exist_ok=True)
    return path
