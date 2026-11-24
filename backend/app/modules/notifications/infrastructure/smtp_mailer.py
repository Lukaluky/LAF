import smtplib
from email.message import EmailMessage

from app.modules.notifications.domain.email import Email, PermanentDeliveryError, TemporaryDeliveryError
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
        try:
            with smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=15) as smtp:
                if self._s.smtp_starttls:
                    smtp.starttls()
                if self._s.smtp_user:
                    smtp.login(self._s.smtp_user, self._s.smtp_password)
                smtp.send_message(msg)
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused,
                smtplib.SMTPAuthenticationError) as e:
            raise PermanentDeliveryError(str(e)) from e
        except (smtplib.SMTPException, OSError) as e:
            raise TemporaryDeliveryError(str(e)) from e
