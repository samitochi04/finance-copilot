"""Email delivery for login codes.

The brief asked for Nodemailer, which is a Node.js library. The backend here is
FastAPI (Python), so we send mail directly over SMTP using aiosmtplib with the
same provider credentials any Nodemailer setup would use (host, port, user,
password). The environment variables mirror a standard SMTP transport, so any
provider works: Gmail, Postmark, Resend SMTP, SES, Mailtrap, and so on.

In development, if SMTP is not configured the code is logged to the server
console instead of being emailed, so you can sign in without an email provider.
"""
import logging
from email.message import EmailMessage

import aiosmtplib

from .config import settings

logger = logging.getLogger("finance_copilot.email")


def _build_message(to_email: str, code: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = "Your Finance Copilot verification code"
    msg.set_content(
        f"Your Finance Copilot verification code is {code}.\n\n"
        f"It expires in {settings.code_ttl_minutes} minutes.\n\n"
        "If you did not request this, you can ignore this email."
    )
    msg.add_alternative(_html_body(code), subtype="html")
    return msg


def _html_body(code: str) -> str:
    return f"""\
<div style="font-family:Inter,-apple-system,Segoe UI,Roboto,sans-serif;background:#F7F7F5;padding:40px">
  <div style="max-width:440px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E5E5;border-radius:20px;padding:40px">
    <p style="color:#8A8A8A;font-size:14px;margin:0 0 24px;letter-spacing:0.04em">FINANCE COPILOT</p>
    <h1 style="color:#0D0D0D;font-size:20px;font-weight:600;margin:0 0 8px">Verify your email</h1>
    <p style="color:#6B6B6B;font-size:16px;line-height:1.6;margin:0 0 24px">
      Enter this code to access your workspace.
    </p>
    <div style="font-size:32px;font-weight:600;letter-spacing:0.3em;color:#0D0D0D;
                background:#F7F7F5;border-radius:12px;padding:20px;text-align:center">{code}</div>
    <p style="color:#8A8A8A;font-size:14px;margin:24px 0 0">
      This code expires in {settings.code_ttl_minutes} minutes.
    </p>
  </div>
</div>"""


class EmailDeliveryError(RuntimeError):
    """Raised when SMTP is configured but the message could not be delivered."""


async def send_login_code(to_email: str, code: str) -> None:
    """Deliver a login code, or fall back to the console when SMTP is absent.

    Port 465 speaks TLS from the first byte (implicit TLS) while 587 upgrades
    with STARTTLS. Sending STARTTLS to 465 hangs or errors, so the mode is
    derived from the port unless SMTP_STARTTLS says otherwise. This is the
    single most common reason a Gmail or provider setup silently fails.
    """
    if not settings.smtp_host:
        logger.warning("SMTP not configured. Login code for %s is %s", to_email, code)
        print(f"\n[dev] Login code for {to_email}: {code}\n", flush=True)
        return

    implicit_tls = settings.smtp_port == 465
    use_start_tls = settings.smtp_starttls and not implicit_tls

    message = _build_message(to_email, code)
    try:
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user or None,
            password=settings.smtp_password or None,
            start_tls=use_start_tls,
            use_tls=implicit_tls,
            timeout=20,
        )
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "SMTP delivery to %s failed via %s:%s (%s). Check SMTP_USER, "
            "SMTP_PASSWORD, and that the From address is allowed to send.",
            to_email, settings.smtp_host, settings.smtp_port, exc,
        )
        if settings.environment != "production":
            # Never let a mail misconfiguration lock you out of your own app in
            # development. Surface the code so the flow can still be tested.
            print(f"\n[dev fallback] Login code for {to_email}: {code}\n", flush=True)
            return
        raise EmailDeliveryError(str(exc)) from exc

    logger.info("Sent login code to %s", to_email)
