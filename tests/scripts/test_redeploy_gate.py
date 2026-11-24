import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'REDEPLOY_SOURCE_ONLY=1 source scripts/deploy/ec2-redeploy.sh 1'

pytestmark = pytest.mark.skipif(shutil.which('bash') is None, reason='needs bash')


def gate(sql: str) -> bool:
    """True when the redeploy script's gate calls the SQL destructive."""
    result = subprocess.run(
        [
            'bash',
            '-c',
            f'{SOURCE}; is_destructive_sql',
        ],
        input=sql,
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    return result.returncode == 0


@pytest.mark.parametrize(
    'sql',
    [
        'CREATE TABLE a (id UUID PRIMARY KEY);',
        'CREATE INDEX ix_a ON a (id);',
        'DROP INDEX ix_a;',
        'ALTER TABLE a ADD COLUMN note TEXT;',
        'ALTER TABLE a ADD COLUMN n INT NOT NULL DEFAULT 0;',
        '-- DROP TABLE a (only a comment)\nCREATE TABLE b (id UUID);',
    ],
)
def test_safe_migrations_pass_the_gate(sql: str) -> None:
    assert gate(sql) is False


@pytest.mark.parametrize(
    'sql',
    [
        'DROP TABLE a;',
        'ALTER TABLE a DROP COLUMN note;',
        'ALTER TABLE a RENAME COLUMN x TO y;',
        'ALTER TABLE a ALTER COLUMN x TYPE BIGINT;',
        'ALTER TABLE a ALTER COLUMN x SET NOT NULL;',
        'ALTER TABLE a ADD COLUMN n INT NOT NULL;',
        'TRUNCATE a;',
        'DELETE FROM a;',
        'UPDATE a SET x = 1;',
    ],
)
def test_destructive_migrations_are_refused(sql: str) -> None:
    assert gate(sql) is True


def test_alembic_bookkeeping_does_not_trip_the_gate() -> None:
    result = subprocess.run(
        [
            'bash',
            '-c',
            f'{SOURCE}; without_alembic_bookkeeping | is_destructive_sql',
        ],
        input="UPDATE alembic_version SET version_num='0002' WHERE version_num = '0001';\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert result.returncode != 0


def test_snapshot_name_uses_only_allowed_characters() -> None:
    result = subprocess.run(
        [
            'bash',
            '-c',
            f'{SOURCE}; snapshot_name_for_tag "runner_v1.2/x" 20261124120000',
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert result.stdout == 'pre-migrate-chat-runner-v1-2-x-20261124120000'
