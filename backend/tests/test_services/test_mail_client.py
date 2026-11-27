from unittest.mock import AsyncMock

import aiosmtplib
import pytest

from app.core.config import Settings
from app.services import mail_client as mail_client_module
from app.services.mail_client import MailClient, MailUnavailable

SMTP_VARIABLES = (
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "SMTP_FROM",
    "SMTP_USE_TLS",
    "SMTP_START_TLS",
    "PUBLIC_URL",
)
LINK = "http://localhost:8080/reset-password#token=a&b"


@pytest.fixture(autouse=True)
def clean_smtp_environment(monkeypatch):
    for name in SMTP_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def send(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(aiosmtplib, "send", mock)
    return mock


def mail_client_for(monkeypatch) -> MailClient:
    monkeypatch.setattr(mail_client_module, "settings", Settings())
    return MailClient()


def test_defaults_point_at_the_bundled_catcher():
    settings = Settings()

    assert settings.SMTP_HOST == "mailpit"
    assert settings.SMTP_PORT == 1025
    assert settings.SMTP_USERNAME is None
    assert settings.SMTP_PASSWORD is None
    assert settings.PUBLIC_URL == "http://localhost:8080"


def test_empty_variable_behaves_as_unset(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "")

    assert Settings().SMTP_HOST == "mailpit"


async def test_send_reset_goes_to_mailpit_by_default(monkeypatch, send):
    await mail_client_for(monkeypatch).send_reset(to="a@b.test", link=LINK)

    send.assert_awaited_once()
    message = send.await_args.args[0]
    assert send.await_args.kwargs == {
        "hostname": "mailpit",
        "port": 1025,
        "username": None,
        "password": None,
        "use_tls": False,
        "start_tls": None,
        "timeout": 5,
    }
    assert message["To"] == "a@b.test"
    assert message["Subject"] == "Reset your password"
    text = message.get_body(("plain",)).get_content()
    html = message.get_body(("html",)).get_content()
    assert LINK in text
    assert "expires in 60 minutes" in text
    assert f'<a href="{LINK.replace("&", "&amp;")}">' in html


async def test_environment_overrides_select_a_real_server(monkeypatch, send):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "u")
    monkeypatch.setenv("SMTP_PASSWORD", "p")
    monkeypatch.setenv("SMTP_START_TLS", "true")

    await mail_client_for(monkeypatch).send_reset(to="a@b.test", link=LINK)

    assert send.await_args.kwargs == {
        "hostname": "smtp.example.com",
        "port": 587,
        "username": "u",
        "password": "p",
        "use_tls": False,
        "start_tls": True,
        "timeout": 5,
    }


@pytest.mark.parametrize("error", [aiosmtplib.SMTPException("refused"), OSError("unreachable")])
async def test_failed_send_surfaces_as_mail_unavailable(monkeypatch, send, error):
    send.side_effect = error

    with pytest.raises(MailUnavailable):
        await mail_client_for(monkeypatch).send_reset(to="a@b.test", link=LINK)
