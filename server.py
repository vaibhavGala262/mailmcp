import os
import re
import json
import smtplib
import logging
from datetime import datetime, timezone
from typing import Union, Optional
from pydantic import BaseModel
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

mcp = FastMCP("Email MCP Server")

GMAIL_ADDRESS: str | None = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD: str | None = os.getenv("GMAIL_APP_PASSWORD")
MAX_EMAILS_PER_DAY: int = int(os.getenv("MAX_EMAILS_PER_DAY", "50"))
SENT_LOG_FILE: str = "sent_log.jsonl"

_daily_count: int = 0
_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


class BatchEmailItem(BaseModel):
    to: Union[str, list[str]]
    subject: str
    body: str
    html_body: Optional[str] = None


def _validate_email(email: str) -> bool:
    return bool(_EMAIL_REGEX.match(email))


def _extract_domain(email: str) -> str:
    return email.split("@")[-1] if "@" in email else "unknown"


def _check_daily_limit() -> tuple[bool, str | None]:
    global _daily_count
    if _daily_count >= MAX_EMAILS_PER_DAY:
        return False, f"Daily limit of {MAX_EMAILS_PER_DAY} emails reached"
    return True, None


def _increment_daily_count() -> None:
    global _daily_count
    _daily_count += 1


def _log_send(
    domain: str,
    subject: str,
    success: bool,
    message_id: str | None = None,
    error: str | None = None,
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "recipient_domain": domain,
        "subject": subject,
        "success": success,
        "message_id": message_id,
        "error": error,
    }
    with open(SENT_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _normalize_recipients(to: Union[str, list[str]]) -> list[str]:
    return [to] if isinstance(to, str) else to


def _validate_recipients(recipients: list[str]) -> str | None:
    for addr in recipients:
        if not _validate_email(addr):
            return f"Invalid email address: {addr}"
    return None


def _build_message(
    from_addr: str,
    to_addrs: list[str],
    subject: str,
    body: str,
    html_body: str | None = None,
) -> MIMEMultipart:
    msg = MIMEMultipart("alternative")
    msg["From"] = from_addr
    msg["To"] = ", ".join(to_addrs)
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "plain"))
    if html_body:
        msg.attach(MIMEText(html_body, "html"))

    return msg


def _send_single(
    to: Union[str, list[str]],
    subject: str,
    body: str,
    html_body: str | None = None,
) -> dict:
    recipients = _normalize_recipients(to)

    err = _validate_recipients(recipients)
    if err:
        return {"success": False, "message_id": None, "error": err}

    ok, limit_err = _check_daily_limit()
    if not ok:
        return {"success": False, "message_id": None, "error": limit_err}

    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        return {"success": False, "message_id": None, "error": "GMAIL_ADDRESS and GMAIL_APP_PASSWORD must be configured"}

    msg = _build_message(GMAIL_ADDRESS, recipients, subject, body, html_body)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_ADDRESS, recipients, msg.as_string())

        message_id = msg["Message-ID"] or f"<{datetime.now(timezone.utc).timestamp()}@{SMTP_HOST}>"
        _increment_daily_count()
        for addr in recipients:
            _log_send(_extract_domain(addr), subject, True, message_id=message_id)
        return {"success": True, "message_id": message_id, "error": None}
    except smtplib.SMTPAuthenticationError:
        error_msg = "SMTP authentication failed — check your Gmail address and App Password"
        for addr in recipients:
            _log_send(_extract_domain(addr), subject, False, error=error_msg)
        return {"success": False, "message_id": None, "error": error_msg}
    except Exception as e:
        error_msg = str(e)
        for addr in recipients:
            _log_send(_extract_domain(addr), subject, False, error=error_msg)
        return {"success": False, "message_id": None, "error": error_msg}


@mcp.tool
def send_email(
    to: Union[str, list[str]],
    subject: str,
    body: str,
    html_body: Optional[str] = None,
) -> dict:
    """Send an email via Gmail SMTP.

    Uses your Gmail address and App Password to send transactional or
    personal emails. Validates recipient address(es), enforces a configurable
    daily limit, and returns a structured result.

    Args:
        to: A single email address (e.g. "user@example.com") or a list of email
            addresses for multiple recipients.
        subject: The subject line of the email.
        body: The plain-text body of the email.
        html_body: An optional HTML-formatted body. When provided, the email
            is sent as multipart/alternative so clients prefer HTML over plain
            text.

    Returns:
        A dict with keys:
            - success (bool): whether the send succeeded.
            - message_id (str | None): the SMTP Message-ID on success.
            - error (str | None): a human-readable error message on failure.
    """
    return _send_single(to, subject, body, html_body)


@mcp.tool
def send_email_batch(emails: list[BatchEmailItem]) -> list[dict]:
    """Send multiple emails in sequence, with a hard cap of 20 per batch.

    Useful for sending a small batch of transactional emails (e.g.
    notifications, confirmations). Each email is sent independently so a
    single failure does not block the others.

    Args:
        emails: A list of email objects. Each object must contain:
            - to (str | list[str]): recipient address(es).
            - subject (str): email subject.
            - body (str): plain-text body.
            - html_body (str | None): optional HTML body.

    Returns:
        A list of per-email result dicts (one per input item), each with keys:
            - success (bool): whether that individual send succeeded.
            - message_id (str | None): the SMTP Message-ID on success.
            - error (str | None): a human-readable error message on failure.
    """
    MAX_BATCH_SIZE = 20
    if len(emails) > MAX_BATCH_SIZE:
        return [
            {
                "success": False,
                "message_id": None,
                "error": f"Batch size exceeds maximum of {MAX_BATCH_SIZE}",
            }
            for _ in emails
        ]

    results: list[dict] = []
    for item in emails:
        result = _send_single(item.to, item.subject, item.body, item.html_body)
        results.append(result)
    return results


if __name__ == "__main__":
    mcp.run()
