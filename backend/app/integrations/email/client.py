"""SMTP Email Adapter using aiosmtplib."""
from email.message import EmailMessage
import aiosmtplib
from app.core.config import settings


class EmailClient:
    def __init__(self) -> None:
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD

    @property
    def is_configured(self) -> bool:
        return bool(self.host and self.user and self.password)

    async def send_email(self, *, to_email: str, subject: str, body: str) -> dict:
        if not self.is_configured:
            return {"status": "sandbox_logged", "to": to_email, "subject": subject}

        msg = EmailMessage()
        msg["From"] = self.user
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        await aiosmtplib.send(
            msg,
            hostname=self.host,
            port=self.port,
            username=self.user,
            password=self.password,
            start_tls=True,
            timeout=10.0,
        )
        return {"status": "sent", "to": to_email}

