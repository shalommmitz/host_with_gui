"""Static regression checks for the independent host entry points."""
import re
import unittest
from pathlib import Path

ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"


class HostPlaybookLayoutTests(unittest.TestCase):
    def test_grub_default_with_embedded_quotes_uses_yaml_block_scalar(self):
        content = (ANSIBLE / "grub_parameter.yml").read_text()
        self.assertIn(
            "    grub_arguments: >-\n"
            "      {{ (grub_lines | first | default('GRUB_CMDLINE_LINUX_DEFAULT=\"\"'))[28:-1] }}",
            content,
        )

    def test_hardening_installs_and_keeps_fail2ban_running(self):
        harden = (ANSIBLE / "harden_host.yml").read_text()
        tasks = re.split(r"(?m)^    - name: ", harden)
        install = next(task for task in tasks if task.startswith("Install Fail2ban\n"))
        override = next(
            task for task in tasks if task.startswith("Configure Fail2ban automatic restart\n")
        )
        service = next(task for task in tasks if task.startswith("Enable and start Fail2ban\n"))
        self.assertIn("name: fail2ban\n", install)
        self.assertIn("state: present", install)
        self.assertIn("Restart=always", override)
        self.assertIn("notify: Restart Fail2ban", override)
        self.assertIn("name: fail2ban.service", service)
        self.assertIn("enabled: true", service)
        self.assertIn("state: started", service)
        self.assertLess(tasks.index(install), tasks.index(service))
        self.assertNotIn("fail2ban", (ANSIBLE / "setup_host.yml").read_text())

    def test_combined_entry_point_imports_setup_then_hardening(self):
        imports = re.findall(
            r"ansible\.builtin\.import_playbook: (\S+)",
            (ANSIBLE / "all_tasks.yml").read_text(),
        )
        self.assertEqual(imports, ["setup_host.yml", "harden_host.yml"])

    def test_firewall_policy_matches_reference_files(self):
        harden = (ANSIBLE / "harden_host.yml").read_text()
        for filename in ("rules.v4", "rules.v6", "rules.allow_all"):
            with self.subTest(filename=filename):
                block = harden.split(f"dest: /etc/iptables/{filename}\n", 1)[1]
                content = block.split("        content: |\n", 1)[1]
                rules = []
                for line in content.splitlines():
                    if not line.startswith("          "):
                        break
                    if not line.lstrip().startswith("#"):
                        rules.append(line.strip())
                reference = [
                    line.strip()
                    for line in (ANSIBLE / filename).read_text().splitlines()
                    if line.strip() and not line.lstrip().startswith("#")
                ]
                self.assertEqual(rules, reference)

    def test_each_playbook_manages_only_its_grub_parameter(self):
        for name, expected in (
            ("setup_host.yml", "consoleblank=0"),
            ("harden_host.yml", "ipv6.disable=1"),
        ):
            with self.subTest(playbook=name):
                content = (ANSIBLE / name).read_text()
                self.assertIn("ansible.builtin.include_tasks: grub_parameter.yml", content)
                self.assertEqual(
                    re.findall(r"grub_parameter: (\S+)", content), [expected]
                )
