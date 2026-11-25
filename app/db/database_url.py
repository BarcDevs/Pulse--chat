import ssl
from typing import Any

from sqlalchemy.engine import URL, make_url

POSTGRES_DRIVERS = ('postgresql', 'postgres')
ASYNC_POSTGRES_DRIVER = 'postgresql+asyncpg'
VERIFYING_SSL_MODES = ('verify-ca', 'verify-full')
LIBPQ_ONLY_PARAMS = ('sslmode', 'sslrootcert', 'uselibpqcompat')


def build_ssl_context(sslmode: str | None, ca_path: str) -> ssl.SSLContext | None:
    if sslmode == 'require':
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        return context
    if sslmode in VERIFYING_SSL_MODES:
        context = ssl.create_default_context(cafile=ca_path)
        context.check_hostname = sslmode == 'verify-full'
        return context
    return None


def to_async_engine_target(raw_url: str, ca_path: str) -> tuple[URL, dict[str, Any]]:
    url = make_url(raw_url)
    if url.drivername not in POSTGRES_DRIVERS:
        return url, {}
    sslmode = url.query.get('sslmode')
    # libpq style: the CA bundle can ride in the URL (the deploy secret does), else the setting.
    root_cert = str(url.query.get('sslrootcert') or ca_path)
    query = {key: value for key, value in url.query.items() if key not in LIBPQ_ONLY_PARAMS}
    url = url.set(drivername=ASYNC_POSTGRES_DRIVER, query=query)
    context = build_ssl_context(str(sslmode) if sslmode else None, root_cert)
    return url, ({'ssl': context} if context else {})
