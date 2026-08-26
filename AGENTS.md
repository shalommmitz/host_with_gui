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
  scheduled reboot.
- The active Ansible playbooks are the source of truth for system behavior:
  `ansible/all_tasks.yml` controls the host configuration and
  `ansible/sched_auto_apt_upgrades.yml` controls updates and reboots.
- When documentation, wrapper scripts, reference files, or historical files
  disagree with an active playbook, follow the playbook and update the other
  material in the same change.
- Both playbooks use `connection: local` and privileged tasks. Never run them as
  tests in the development container or on a workstation that is not an
  intended deployment target.

### Repository map

- `README.md`: operator-facing prerequisites, risks, automated and manual
  procedures, verification, and recovery expectations.
- `ansible/all_tasks.yml`: current host playbook. It installs Xubuntu Core and
  LightDM, changes GRUB/network/firewall settings, configures autologin and XFCE,
  removes selected user folders, and disables reporting-related services.
- `ansible/sched_auto_apt_upgrades.yml`: current update playbook. It supports
  Ubuntu 20.04 through 24.04.x and enables a persistent daily reboot timer.
- `ansible/INSTALL` and `ansible/run_sched_auto_apt_upgrades`: local convenience
  wrappers. Keep their documented commands and repository behavior aligned with
  the corresponding playbooks.
- `ansible/hosts`: localhost inventory.
- `ansible/old_all_tasks.yml`: historical reference only. Do not copy behavior
  from it into current documentation or new implementation unless explicitly
  restoring a feature.
- `ansible/rules.v4`, `ansible/rules.v6`, and `ansible/rules.allow_all`:
  manual/reference firewall copies. The current deployed content is embedded in
  `all_tasks.yml`, which remains authoritative.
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
- The update playbook creates a reboot timer unconditionally and enables it when
  the timer unit changes. Its default is 03:00 with `Persistent=true`;
  `reboot_only_if_required` defaults to `false`.
- Avoid embedding secrets in playbooks, inventories, wrapper commands, logs, or
  example output. Privilege-escalation passwords must remain private prompts.

### Implementation conventions

- Prefer fully qualified `ansible.builtin.*` module names, descriptive task
  names, explicit file ownership/modes, handlers for restarts/reloads, and
  idempotent modules over shell commands.
- Validate required variables before any mutating task. Resolve user home
  directories through the password database rather than assuming `/home/USER`.
- Keep the main playbook locally executable and avoid adding collection
  dependencies when a built-in module or installed command is sufficient.
- Keep firewall policy in one authoritative location. If the reference rule
  files remain, update and compare them whenever the inline rules change.
- Update both `README.md` and this project-context section for changes to
  behavior, prerequisites, supported releases, defaults, file layout, or
  operator workflow.

### Validation

- Do not execute either playbook against the development container. Use syntax
  and static checks locally; reserve behavioral validation for a disposable VM
  with console access on each supported Ubuntu release.
- When Ansible is available, run:
  `ansible-playbook --syntax-check -i ansible/hosts --extra-vars "nonRootUser=test ansible_become_password=test" ansible/all_tasks.yml`
  and
  `ansible-playbook --syntax-check -i ansible/hosts --extra-vars "ansible_become_password=test" ansible/sched_auto_apt_upgrades.yml`.
- Run `bash -n ansible/INSTALL ansible/run_sched_auto_apt_upgrades` after wrapper
  changes and `git diff --check` before handoff.
- For behavior changes, test convergence with two playbook runs and verify the
  effective post-reboot firewall, networking, display manager, desktop, APT
  timers, and reboot timer state.
