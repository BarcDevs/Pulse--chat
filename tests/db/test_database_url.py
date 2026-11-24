from app.db.database_url import to_async_engine_target


def test_postgres_url_gets_asyncpg_and_loses_libpq_params() -> None:
    url, args = to_async_engine_target(
        'postgresql://u:p@host:5432/db?uselibpqcompat=true&sslmode=require',
        '/unused',
    )
    assert url.drivername == 'postgresql+asyncpg'
    assert dict(url.query) == {}
    assert 'ssl' in args


def test_no_sslmode_means_no_ssl_context() -> None:
    _, args = to_async_engine_target('postgresql://u:p@host/db', '/unused')
    assert args == {}


def test_non_postgres_url_is_untouched() -> None:
    url, args = to_async_engine_target('sqlite+aiosqlite:///:memory:', '/unused')
    assert url.drivername == 'sqlite+aiosqlite'
    assert args == {}
