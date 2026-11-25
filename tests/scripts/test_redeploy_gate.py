import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'REDEPLOY_SOURCE_ONLY=1 source scripts/deploy/ec2-redeploy.sh 1'

# Git bash on this Windows machine sometimes stalls for 30 seconds and then answers wrongly (about
# 1 run in 40; the script logic is not the cause). The Linux CI and the Docker run execute these.
pytestmark = pytest.mark.skipif(
    shutil.which('bash') is None or sys.platform == 'win32',
    reason='needs a reliable bash: runs on Linux CI and in Docker',
)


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
    # grep semantics: 0 = destructive, 1 = safe. Anything else is bash failing, not a verdict.
    assert result.returncode in (0, 1), result.stderr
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
    assert result.returncode == 1, result.stderr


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


def test_a_large_migration_is_judged_the_same_every_time() -> None:
    """Regression: `echo | grep -q` under pipefail passed destructive SQL depending on timing."""
    sql = 'DROP TABLE a;\n' + 'CREATE TABLE t (id UUID);\n' * 20000
    assert all(gate(sql) for _ in range(5))
