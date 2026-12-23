import ssl

import pytest
from pydantic import SecretStr

from mb_01_api.app.core.config import Settings
from mb_01_api.app.db.session import mysql_ssl_context


@pytest.mark.parametrize(
    ("env", "host"),
    [
        ("production", "localhost"),
        ("production", "mysql"),
        ("development", "db.example.org"),
        ("docker", "db.example.org"),
    ],
)
def test_mysql_verifies_identity_by_default(env, host):
    context = mysql_ssl_context(Settings(app_env=env, mysql_host=host, mysql_ssl_ca=""))
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname


@pytest.mark.parametrize(("env", "host"), [("development", "127.0.0.1"), ("docker", "mysql")])
def test_local_mysql_uses_tls_with_generated_certificate(env, host):
    context = mysql_ssl_context(Settings(app_env=env, mysql_host=host, mysql_ssl_ca=""))
    assert context.protocol == ssl.PROTOCOL_TLS_CLIENT
    assert context.verify_mode == ssl.CERT_NONE


def test_local_mysql_does_not_ignore_configured_ca(tmp_path):
    settings = Settings(
        app_env="docker", mysql_host="mysql", mysql_ssl_ca=str(tmp_path / "missing.pem")
    )
    with pytest.raises(FileNotFoundError):
        mysql_ssl_context(settings)


def test_mysql_password_preserves_url_delimiters():
    password = "a:@#/%?&"
    url = Settings(mysql_password=SecretStr(password)).mysql_url
    assert url.password == password
    assert password not in str(url)
