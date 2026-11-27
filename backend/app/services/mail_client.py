from email.message import EmailMessage
from html import escape

import aiosmtplib

from app.core.config import settings


class MailUnavailable(Exception):
    pass


class MailClient:
    def __init__(self) -> None:
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.username = settings.SMTP_USERNAME
        self.password = settings.SMTP_PASSWORD
        self.use_tls = settings.SMTP_USE_TLS
        self.start_tls = settings.SMTP_START_TLS
        self.timeout = settings.SMTP_TIMEOUT_SECONDS
        self.sender = settings.SMTP_FROM
        self.reset_minutes = settings.PASSWORD_RESET_HOURS * 60

    async def send_reset(self, *, to: str, link: str) -> None:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = to
        message["Subject"] = "Reset your password"
        notice = f"The link works once and expires in {self.reset_minutes} minutes."
        message.set_content(f"Open this link to set a new password: {link}\n\n{notice}\n")
        href = escape(link)
        message.add_alternative(
            f'<p>Open this link to set a new password: <a href="{href}">{href}</a></p>'
            f"<p>{notice}</p>",
            subtype="html",
        )
        try:
            await aiosmtplib.send(
                message,
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                use_tls=self.use_tls,
                start_tls=self.start_tls,
                timeout=self.timeout,
            )
        except (aiosmtplib.SMTPException, OSError) as error:
            raise MailUnavailable from error


mail_client = MailClient()
