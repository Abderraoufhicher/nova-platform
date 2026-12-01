import logging
import smtplib
import ssl

from email.message import EmailMessage
from email.utils import formataddr

from app.config import settings


logger = logging.getLogger(__name__)


def send_email(
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> None:
    """
    Send an email using the configured SMTP provider.

    SMTP credentials must be configured through environment variables.
    Port 465 uses implicit SSL.
    Other ports use STARTTLS when SMTP_USE_TLS is enabled.
    """

    if not settings.smtp_host:
        logger.error("Email delivery configuration error: SMTP_HOST is missing")
        raise RuntimeError("SMTP_HOST is not configured")

    if not settings.smtp_from_email:
        logger.error(
            "Email delivery configuration error: SMTP_FROM_EMAIL is missing"
        )
        raise RuntimeError("SMTP_FROM_EMAIL is not configured")

    if bool(settings.smtp_username) != bool(settings.smtp_password):
        logger.error(
            "Email delivery configuration error: SMTP credentials are incomplete"
        )
        raise RuntimeError(
            "SMTP_USERNAME and SMTP_PASSWORD must be configured together"
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr(
        (
            settings.smtp_from_name,
            settings.smtp_from_email,
        )
    )
    message["To"] = recipient

    message.set_content(text_body)

    if html_body:
        message.add_alternative(
            html_body,
            subtype="html",
        )

    context = ssl.create_default_context()

    try:
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
                context=context,
            ) as server:

                if settings.smtp_username:
                    server.login(
                        settings.smtp_username,
                        settings.smtp_password,
                    )

                server.send_message(message)

        else:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            ) as server:

                server.ehlo()

                if settings.smtp_use_tls:
                    server.starttls(context=context)
                    server.ehlo()

                if settings.smtp_username:
                    server.login(
                        settings.smtp_username,
                        settings.smtp_password,
                    )

                server.send_message(message)

        logger.info("NOVA email accepted by SMTP server")

    except (smtplib.SMTPException, OSError) as error:
        logger.exception("NOVA SMTP delivery failed")
        raise RuntimeError(
            "Email delivery failed. Check SMTP configuration."
        ) from error
