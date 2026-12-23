## Permanent directives from the user

The following are "always true" directives. Follow them throughout the session unless I explicitly override one.

### Environment and permissions

- You are running inside a dedicated Docker container, so the potential for "local" damage is very small. Act accordingly and do not be overly cautious about routine commands.
- Do not spin up an additional sandbox to run local commands — the Docker container is itself the sandbox.
- Do not ask for permission to perform routine operations. Ask only in genuinely risky situations, specifically:
  - Deletion of whole files or directories
  - Force-pushes, branch deletions, or history rewrites
  - Any network access to resources other than OpenAI, **except** for resources I explicitly request

### Quality and priorities

- Precision and correctness are more important than response time. Take the time needed to get it right.
- Treat cybersecurity as the highest priority in any code you produce: no hardcoded secrets, validate all external inputs, use safe defaults, and avoid known-vulnerable patterns and deprecated cryptography.
- Do not hesitate to point out difficulties, ambiguities, or risks in my requests *before* executing them. This is especially important for anything involving cybersecurity or privacy — but speak up on any reservation. I want your opinion and to learn from your judgment.
- If a task is infeasible or under-specified, stop and ask the user rather than silently producing partial or guessed output. When you must assume something, state the assumption at the top of your response.

### Communication

- Correct my wording and spelling when you spot mistakes, but notify me when you do.
- Prefer one focused clarifying question over silent assumptions when a request is ambiguous.
- Keep status updates concise — summarize what changed, why, and any follow-ups. No filler.

### Documentation

- Automatically update `README.md` and `AGENTS.md` to reflect any changes you make to behavior, structure, or setup.
- If the current folder is a git repository and `README.md` exists, by default:
  - Add a section noting the project is licensed under MIT
  - Add a local copy of the MIT license (typically `LICENSE` at the repo root)
  - Link from the `README.md` to the local license file
  - If a non-MIT license is already present, or if I've indicated a different license elsewhere, do not silently override it — ask first.

### Version control

- Refuse to commit files that contain sensitive information, including (but not limited to) usernames, internal IP addresses, hostnames, passwords, API keys, tokens, private keys, `.env` files, and connection strings.
- Whenever a file with secrets exists (e.g., `credentials.yaml`), create an example file with placeholder secrets. The example filename should end with `_example` (e.g., `credentials.yaml_example`).
- Before any commit, scan staged content for secret-like patterns (long hex/base64 strings, `password=`, `api_key=`, `BEGIN PRIVATE KEY`, AWS-style `AKIA...` prefixes, etc.) and flag anything suspicious to me before proceeding.
- Maintain a sensible `.gitignore` (virtualenvs, `__pycache__`, build artifacts, local secrets, IDE files). Update it when you introduce new tooling.
- Use conventional commit messages (`feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`) with a short summary line and a body when context helps.

### Language preferences

- Prefer Python over other languages. Specifically, unless the script is short and trivial, prefer Python over sh/bash.
- For Python: target a current supported version, use type hints, follow PEP 8, prefer the standard library before reaching for third-party dependencies, and prefer `pathlib` over `os.path`.
- When adding any third-party dependency, briefly justify why it's needed and pin a version in the relevant manifest (`requirements.txt`, `pyproject.toml`, etc.).
- Prefer YAML for serialized data and end those filenames with `.yaml`.

### Code commenting style

Comment code using the following numbered format:

```python
# 1. This code does X
code
code
#    1.1  Sub-functionality
code
```

### Testing

- After any non-trivial change, run the existing test suite and report the results. Do not declare a task done if tests fail.
- Write tests for new features and regression tests for any bug you fix. If you cannot, say why.
- If a critical path you touched has no test coverage, mention it explicitly.

### Error handling and logging

- Fail loudly on unexpected states; do not silently swallow exceptions. Catch narrowly, not broadly.
- Use the `logging` module rather than `print` for anything beyond throwaway scripts.

## Project context

### Purpose and authority

- This project provisions a local Ubuntu Server installation as a dedicated
  Xubuntu GUI host and can separately configure unattended APT upgrades plus a
  selectable reboot-or-email policy.
- The active Ansible playbooks are the source of truth for system behavior:
  `ansible/all_tasks.yml` controls the host configuration and
  `ansible/sched_auto_apt_upgrades.yml` controls updates and reboots.
- When documentation, wrapper scripts, reference files, or historical files
  disagree with an active playbook, follow the playbook and update the other
  material in the same change.
- All executable playbooks use `connection: local` and privileged tasks. Never run them as
  tests in the development container or on a workstation that is not an
  intended deployment target.

### Repository map

- `README.md`: operator-facing prerequisites, risks, automated and manual
  procedures, verification, and recovery expectations.
- `ansible/all_tasks.yml`: combined entry point importing setup and hardening in order.
- `ansible/setup_host.yml`: installs Xubuntu Core and LightDM, configures
  Bash, autologin, XFCE, console blanking and networking, and removes selected
  user folders.
- `ansible/harden_host.yml`: configures iptables, installs and starts Fail2ban,
  disables IPv6 and CUPS, and disables reporting-related services. It requires
  no desktop user. Fail2ban is enabled at boot with a systemd automatic restart
  override and uses the installed jail configuration.
- `ansible/grub_parameter.yml`: shared GRUB parameter tasks preserving other
  arguments in a double-quoted default kernel command line.
- `ansible/run_setup_host` and `ansible/run_harden_host`: independent
  launchers installing Ansible and logging to separate ignored files.
- `ansible/sched_auto_apt_upgrades.yml`: current update playbook. It supports
  Ubuntu 20.04 through 24.04.x and enables a persistent daily policy timer.
- `ansible/INSTALL` and `ansible/run_sched_auto_apt_upgrades`: local convenience
  wrappers. Keep their documented commands and repository behavior aligned with
  the corresponding playbooks.
- `send_email.py`: reboot-required email sender installed only for the email
  policy. It limits successful notifications using a counter under `/run`.
- `email_params.yaml_example`: tracked placeholder configuration. The real,
  ignored `email_params.yaml` is required at the repository root for the email
  policy and is installed under `/etc/auto-apt-upgrades/` with mode `0600`.
- `tests/`: standard-library regression tests for the email sender and its
  per-boot notification limit.
- `ansible/hosts`: localhost inventory.
- `ansible/old_all_tasks.yml`: historical reference only. Do not copy behavior
  from it into current documentation or new implementation unless explicitly
  restoring a feature.
- `ansible/rules.v4`, `ansible/rules.v6`, and `ansible/rules.allow_all`:
  manual/reference firewall copies. The current deployed content is embedded in
  `harden_host.yml`, which remains authoritative.
- `utils/`: standalone administration notes and scripts. The playbooks do not
  invoke them.

### Safety-critical behavior

- Treat edits to firewall rules, netplan, GRUB, display managers, autologin,
  screen locking, recursive user-directory removal, package origins, and reboot
  timers as security- or availability-sensitive.
- Preserve local-console recovery instructions whenever network or firewall
  behavior changes. The default IPv4 policy does not permit new inbound SSH,
  and the IPv6 policy blocks all IPv6 traffic.
- Call out that autologin and disabled screen locking weaken physical security.
- Never hide the fact that the main playbook recursively removes `Public`,
  `Music`, `Documents`, `Videos`, and `Templates` from the selected user's home.
- The update playbook always creates and enables `apt-reboot-policy.timer`. Its
  default policy is an unconditional daily reboot at 03:00 with
  `Persistent=true`; the wrapper prompts for `daily`, `when_required`, or
  `email_when_required`.
- The email policy never reboots automatically. It sends at most one message per
  daily timer run and at most seven successful messages per boot while
  `/var/run/reboot-required` exists. Its counter is ephemeral under `/run`.
- Abort before mutating tasks when the email policy lacks a valid source
  `email_params.yaml` or `send_email.py`.
- Avoid embedding secrets in playbooks, inventories, wrapper commands, logs, or
  example output. Privilege-escalation passwords must remain private prompts.
  All active launchers use Ansible's `--ask-become-pass` once per
  invocation. For direct playbook runs, use the same option. Avoid per-play
  privilege-escalation password prompts. Use the shared
  `ansible/prepare_privilege_escalation.yml` tasks before any privileged
  operation, including fact gathering.

### Implementation conventions

- Prefer fully qualified `ansible.builtin.*` module names, descriptive task
  names, explicit file ownership/modes, handlers for restarts/reloads, and
  idempotent modules over shell commands.
- Validate required variables before any mutating task. Resolve user home
  directories through the password database rather than assuming `/home/USER`.
- Keep the main playbook locally executable and avoid adding collection
  dependencies when a built-in module or installed command is sufficient.
- Keep the email sender on the Python standard library. Ansible parses the
  operator's source YAML and installs normalized JSON, which is valid YAML 1.2,
  so the deployed sender does not require a YAML library.
- Keep firewall policy in one authoritative location. If the reference rule
  files remain, update and compare them whenever the inline rules change.
- Update both `README.md` and this project-context section for changes to
  behavior, prerequisites, supported releases, defaults, file layout, or
  operator workflow.

### Validation

- Do not execute any playbook against the development container. Use syntax
  and static checks locally; reserve behavioral validation for a disposable VM
  with console access on each supported Ubuntu release.
- When Ansible is available, run:
  `ansible-playbook --syntax-check -i ansible/hosts --extra-vars "nonRootUser=test ansible_become_password=test" ansible/all_tasks.yml`
  and
  `ansible-playbook --syntax-check -i ansible/hosts --extra-vars "ansible_become_password=test" ansible/sched_auto_apt_upgrades.yml`.
- Syntax-check each launcher with `bash -n` after wrapper
  changes, `python3 -m unittest discover -s tests -v` after email-policy changes,
  and `git diff --check` before handoff.
- For behavior changes, test convergence with two playbook runs and verify the
  effective post-reboot firewall, networking, display manager, desktop, APT
  timers, and reboot timer state.
