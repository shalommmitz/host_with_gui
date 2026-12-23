#!/usr/bin/env python3
"""Send a bounded daily notification when Ubuntu requires a reboot."""

from __future__ import annotations

import argparse
import html
import json
import logging
import smtplib
import socket
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)
DEFAULT_REBOOT_REQUIRED_FILE = Path("/var/run/reboot-required")
DEFAULT_STATE_FILE = Path("/run/auto-apt-upgrades/reboot-email-count")
DEFAULT_MAX_NOTIFICATIONS = 7


@dataclass(frozen=True)
class EmailConfig:
    """Validated SMTP delivery configuration."""

    smtp_server: str
    smtp_port: int
    sender_mail: str
    recipients_list: tuple[str, ...]


def _required_string(config: dict[str, Any], key: str) -> str:
    value = config.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    normalized = value.strip()
    if "\r" in normalized or "\n" in normalized:
        raise ValueError(f"{key} must not contain line breaks")
    return normalized


def parse_email_config(raw_config: object) -> EmailConfig:
    """Validate the deserialized YAML configuration."""

    if not isinstance(raw_config, dict):
        raise ValueError("email configuration must be a YAML mapping")

    smtp_server = _required_string(raw_config, "smtp_server")
    sender_mail = _required_string(raw_config, "sender_mail")

    smtp_port = raw_config.get("smtp_port", 25)
    if isinstance(smtp_port, bool) or not isinstance(smtp_port, int):
        raise ValueError("smtp_port must be an integer")
    if not 1 <= smtp_port <= 65535:
        raise ValueError("smtp_port must be between 1 and 65535")

    raw_recipients = raw_config.get("recipients_list")
    if not isinstance(raw_recipients, list) or not raw_recipients:
        raise ValueError("recipients_list must be a non-empty YAML list")

    recipients: list[str] = []
    for index, recipient in enumerate(raw_recipients):
        if not isinstance(recipient, str) or not recipient.strip():
            raise ValueError(
                f"recipients_list item {index + 1} must be a non-empty string"
            )
        normalized = recipient.strip()
        if "\r" in normalized or "\n" in normalized:
            raise ValueError(
                f"recipients_list item {index + 1} must not contain line breaks"
            )
        recipients.append(normalized)

    return EmailConfig(
        smtp_server=smtp_server,
        smtp_port=smtp_port,
        sender_mail=sender_mail,
        recipients_list=tuple(recipients),
    )


def load_email_config(config_path: Path) -> EmailConfig:
    """Load and validate the normalized JSON/YAML configuration."""

    try:
        with config_path.open(encoding="utf-8") as config_file:
            raw_config = json.load(config_file)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid normalized email configuration in {config_path}: {exc}"
        ) from exc

    return parse_email_config(raw_config)


def send_email(
    config: EmailConfig,
    subject: str,
    text: str,
    html_text: str | None = None,
) -> None:
    """Send one email through the configured SMTP relay."""

    if "\r" in subject or "\n" in subject:
        raise ValueError("subject must not contain line breaks")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.sender_mail
    message["To"] = ", ".join(config.recipients_list)
    message.set_content(text)
    if html_text is not None:
        message.add_alternative(html_text, subtype="html")

    with smtplib.SMTP(
        config.smtp_server,
        config.smtp_port,
        timeout=30,
    ) as smtp_connection:
        smtp_connection.send_message(
            message,
            from_addr=config.sender_mail,
            to_addrs=list(config.recipients_list),
        )


def read_notification_count(state_file: Path) -> int:
    """Read the count of successful notifications sent during this boot."""

    if not state_file.exists():
        return 0

    raw_count = state_file.read_text(encoding="utf-8").strip()
    try:
        count = int(raw_count)
    except ValueError as exc:
        raise ValueError(f"invalid notification state in {state_file}") from exc
    if count < 0:
        raise ValueError(f"notification state in {state_file} is negative")
    return count


def write_notification_count(state_file: Path, count: int) -> None:
    """Atomically persist the notification count."""

    state_file.parent.mkdir(mode=0o750, parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=state_file.parent,
            prefix=".reboot-email-count-",
            delete=False,
        ) as temporary_file:
            temporary_file.write(f"{count}\n")
            temporary_path = Path(temporary_file.name)
        temporary_path.chmod(0o600)
        temporary_path.replace(state_file)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def send_reboot_notification(
    config_path: Path,
    state_file: Path = DEFAULT_STATE_FILE,
    reboot_required_file: Path = DEFAULT_REBOOT_REQUIRED_FILE,
    max_notifications: int = DEFAULT_MAX_NOTIFICATIONS,
) -> bool:
    """Send one notification if needed and below the per-boot limit."""

    if max_notifications < 1:
        raise ValueError("max_notifications must be at least 1")

    if not reboot_required_file.is_file():
        LOGGER.info("No reboot is required")
        return False

    sent_count = read_notification_count(state_file)
    if sent_count >= max_notifications:
        LOGGER.info(
            "Notification limit already reached: %d of %d",
            sent_count,
            max_notifications,
        )
        return False

    config = load_email_config(config_path)
    host_name = socket.getfqdn() or socket.gethostname()
    reminder_number = sent_count + 1
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    subject = (
        f"Reboot required on {host_name} "
        f"(reminder {reminder_number}/{max_notifications})"
    )
    text = (
        f"The host {host_name} requires a reboot.\n\n"
        f"This is reminder {reminder_number} of {max_notifications}.\n"
        f"Checked at {timestamp}.\n"
    )
    escaped_host_name = html.escape(host_name)
    html_text = (
        f"<p>The host <strong>{escaped_host_name}</strong> requires a reboot.</p>"
        f"<p>This is reminder {reminder_number} of "
        f"{max_notifications}.<br>Checked at {timestamp}.</p>"
    )

    send_email(config, subject, text, html_text)
    write_notification_count(state_file, reminder_number)
    LOGGER.info(
        "Sent reboot notification %d of %d",
        reminder_number,
        max_notifications,
    )
    return True


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Send a bounded notification when a reboot is required."
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to the normalized email configuration.",
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        default=DEFAULT_STATE_FILE,
        help="Per-boot notification counter.",
    )
    parser.add_argument(
        "--reboot-required-file",
        type=Path,
        default=DEFAULT_REBOOT_REQUIRED_FILE,
        help="File whose presence indicates that a reboot is required.",
    )
    parser.add_argument(
        "--max-notifications",
        type=int,
        default=DEFAULT_MAX_NOTIFICATIONS,
        help="Maximum successful notifications to send during one boot.",
    )
    return parser


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    arguments = build_argument_parser().parse_args()
    try:
        send_reboot_notification(
            config_path=arguments.config,
            state_file=arguments.state_file,
            reboot_required_file=arguments.reboot_required_file,
            max_notifications=arguments.max_notifications,
        )
    except (OSError, RuntimeError, ValueError, smtplib.SMTPException) as exc:
        LOGGER.error("Unable to send reboot notification: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
