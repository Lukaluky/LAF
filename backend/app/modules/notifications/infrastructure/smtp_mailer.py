import smtplib
from email.message import EmailMessage

from app.modules.notifications.domain.email import Email
from app.shared.config import Settings


class SmtpMailer:
    def __init__(self, s: Settings) -> None:
        self._s = s

    def send(self, email: Email) -> None:
        msg = EmailMessage()
        msg["From"] = self._s.mail_from
        msg["To"] = email.to
        msg["Subject"] = email.subject
        msg.set_content(email.body)
        with smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=15) as smtp:
            if self._s.smtp_starttls:
                smtp.starttls()
            if self._s.smtp_user:
                smtp.login(self._s.smtp_user, self._s.smtp_password)
            smtp.send_message(msg)
