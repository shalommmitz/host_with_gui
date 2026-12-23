from __future__ import annotations

import json
import smtplib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import send_email as email_sender


class ParseEmailConfigTests(unittest.TestCase):
    def test_parses_valid_configuration_with_default_port(self) -> None:
        config = email_sender.parse_email_config(
            {
                "smtp_server": "smtp.example.com",
                "sender_mail": "alerts@example.com",
                "recipients_list": ["admin@example.com"],
            }
        )

        self.assertEqual(config.smtp_port, 25)
        self.assertEqual(config.recipients_list, ("admin@example.com",))

    def test_rejects_misspelled_recipient_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "recipients_list"):
            email_sender.parse_email_config(
                {
                    "smtp_server": "smtp.example.com",
                    "sender_mail": "alerts@example.com",
                    "receipients_list": ["admin@example.com"],
                }
            )

    def test_loads_normalized_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            config_path = Path(temporary_directory) / "email_params.yaml"
            config_path.write_text(
                json.dumps(
                    {
                        "smtp_server": "smtp.example.com",
                        "smtp_port": 2525,
                        "sender_mail": "alerts@example.com",
                        "recipients_list": ["admin@example.com"],
                    }
                ),
                encoding="utf-8",
            )

            config = email_sender.load_email_config(config_path)

        self.assertEqual(config.smtp_port, 2525)


class SendEmailTests(unittest.TestCase):
    def test_uses_configured_sender_and_all_envelope_recipients(self) -> None:
        config = email_sender.EmailConfig(
            smtp_server="smtp.example.com",
            smtp_port=2525,
            sender_mail="alerts@example.com",
            recipients_list=("first@example.com", "second@example.com"),
        )

        with mock.patch.object(email_sender.smtplib, "SMTP") as smtp_class:
            smtp_connection = smtp_class.return_value.__enter__.return_value
            email_sender.send_email(
                config,
                "Reboot required",
                "A reboot is required.",
                "<p>A reboot is required.</p>",
            )

        smtp_class.assert_called_once_with(
            "smtp.example.com",
            2525,
            timeout=30,
        )
        _, keyword_arguments = smtp_connection.send_message.call_args
        self.assertEqual(keyword_arguments["from_addr"], "alerts@example.com")
        self.assertEqual(
            keyword_arguments["to_addrs"],
            ["first@example.com", "second@example.com"],
        )


class RebootNotificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        root = Path(self.temporary_directory.name)
        self.config_path = root / "email_params.yaml"
        self.config_path.touch()
        self.reboot_required_file = root / "reboot-required"
        self.state_file = root / "run" / "reboot-email-count"
        self.config = email_sender.EmailConfig(
            smtp_server="smtp.example.com",
            smtp_port=25,
            sender_mail="alerts@example.com",
            recipients_list=("admin@example.com",),
        )

    def test_does_nothing_when_reboot_is_not_required(self) -> None:
        with mock.patch.object(email_sender, "send_email") as send_mock:
            sent = email_sender.send_reboot_notification(
                config_path=self.config_path,
                state_file=self.state_file,
                reboot_required_file=self.reboot_required_file,
            )

        self.assertFalse(sent)
        send_mock.assert_not_called()
        self.assertFalse(self.state_file.exists())

    def test_sends_no_more_than_seven_notifications_per_boot(self) -> None:
        self.reboot_required_file.touch()
        with (
            mock.patch.object(
                email_sender,
                "load_email_config",
                return_value=self.config,
            ),
            mock.patch.object(email_sender, "send_email") as send_mock,
        ):
            results = [
                email_sender.send_reboot_notification(
                    config_path=self.config_path,
                    state_file=self.state_file,
                    reboot_required_file=self.reboot_required_file,
                )
                for _ in range(8)
            ]

        self.assertEqual(results, [True] * 7 + [False])
        self.assertEqual(send_mock.call_count, 7)
        self.assertEqual(self.state_file.read_text(encoding="utf-8"), "7\n")

    def test_failed_delivery_does_not_increment_counter(self) -> None:
        self.reboot_required_file.touch()
        with (
            mock.patch.object(
                email_sender,
                "load_email_config",
                return_value=self.config,
            ),
            mock.patch.object(
                email_sender,
                "send_email",
                side_effect=smtplib.SMTPException("delivery failed"),
            ),
            self.assertRaises(smtplib.SMTPException),
        ):
            email_sender.send_reboot_notification(
                config_path=self.config_path,
                state_file=self.state_file,
                reboot_required_file=self.reboot_required_file,
            )

        self.assertFalse(self.state_file.exists())

    def test_counter_starts_again_after_runtime_state_is_cleared(self) -> None:
        self.reboot_required_file.touch()
        self.state_file.parent.mkdir(parents=True)
        self.state_file.write_text("7\n", encoding="utf-8")
        self.state_file.unlink()

        with (
            mock.patch.object(
                email_sender,
                "load_email_config",
                return_value=self.config,
            ),
            mock.patch.object(email_sender, "send_email") as send_mock,
        ):
            sent = email_sender.send_reboot_notification(
                config_path=self.config_path,
                state_file=self.state_file,
                reboot_required_file=self.reboot_required_file,
            )

        self.assertTrue(sent)
        send_mock.assert_called_once()
        self.assertEqual(self.state_file.read_text(encoding="utf-8"), "1\n")


if __name__ == "__main__":
    unittest.main()
