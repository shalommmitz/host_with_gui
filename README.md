# Ubuntu Server with an Xubuntu GUI

This repository configures a local Ubuntu Server installation as a lightweight
Xubuntu GUI host. The intended result is a dedicated machine with a graphical
desktop and a restricted inbound network policy, rather than a general-purpose
desktop for browsing or office work.

The active Ansible playbooks are the source of truth. This README explains
their current behavior; it does not override them.

## Important safety notes

Run the main playbook from a local console, not through a network connection
that must remain available. It applies network and firewall changes during the
run.

Review and account for these effects before proceeding:

- LightDM automatically logs in the selected desktop user without asking for a
  password.
- XFCE screen locking, screen saving, display power management, and idle
  blanking are disabled. Anyone with physical access can use an active session.
- The selected user's `Public`, `Music`, `Documents`, `Videos`, and `Templates`
  directories are removed recursively, including any files they contain.
- UFW is removed. The installed IPv4 policy rejects new inbound connections by
  default, including SSH; the IPv6 policy rejects all input, output, and
  forwarding.
- Netplan is switched to NetworkManager and applied immediately. Existing
  connectivity may be interrupted.
- The GRUB default kernel command line is updated independently by setup
  (`consoleblank=0`) and hardening (`ipv6.disable=1`), preserving other
  arguments. A single double-quoted assignment is expected.
- The update wrapper asks whether to reboot daily, reboot only when required,
  or send email instead of rebooting. Pressing Enter selects the daily 03:00
  reboot policy.

Back up the host and the listed user directories first. There is no automated
rollback procedure.

## Playbooks and supported systems

### Main host configuration

[`ansible/all_tasks.yml`](ansible/all_tasks.yml) targets a local system and
uses Ubuntu-specific APT packages, repositories, and service names. It does not
enforce an Ubuntu release range, so compatibility with a particular release
must be verified before deployment.

The playbook requires:

- an installed Ubuntu system with working networking;
- a regular local user with sudo privileges;
- `/usr/bin/python3`;
- Ansible from the Ubuntu package repository; and
- local console access for recovery from network, display-manager, or firewall
  changes.

All active playbooks check for `/usr/bin/sudo.ws` and use it when present;
otherwise, they use `sudo`. Fact gathering runs without privilege escalation
after this selection. All launchers use Ansible's private `--ask-become-pass`
prompt once per playbook invocation.

### Automatic updates and scheduled reboots

[`ansible/sched_auto_apt_upgrades.yml`](ansible/sched_auto_apt_upgrades.yml)
explicitly accepts Ubuntu 20.04 through Ubuntu 24.04.x. It rejects non-Ubuntu
systems and releases outside that range. This version gate is independent of
the main playbook.

## Automated installation

1. Install Ubuntu Server, create a regular sudo-capable desktop user, and make
   sure networking works.
2. Back up any data that must be retained, especially the desktop user's
   standard directories listed in the safety notes.
3. Copy or clone this repository onto the target host.
4. Log in as the user that should own the desktop session. Do **not** run the
   wrapper as `root`, because it passes the current `$USER` as the autologin
   account.
5. Run:

   ```bash
   cd ansible
   ./INSTALL
   ```

The wrapper updates APT, installs `software-properties-common` and Ansible,
then runs:

```bash
ansible-playbook --ask-become-pass -i hosts --extra-vars "nonRootUser=$USER" all_tasks.yml \
  | tee ansible.log
```

Ansible prompts privately once per invocation for the sudo password, including
when the combined playbook imports both host plays.
The generated `ansible.log` is ignored by Git. Reboot after a successful run so
the GRUB, firewall, and display-manager configuration is fully active.

To invoke setup or the combined playbook directly, `nonRootUser` is the
required external variable. The account must already exist. Its home directory
is read from the system password database rather than assumed to be under
`/home`. Hardening does not require a desktop account.

### Run setup or hardening independently

From the repository's `ansible` directory, run either launcher as a regular
sudo-capable user from the local console.

```bash
./run_setup_host
./run_harden_host
```

Each installs Ansible, prompts privately for privilege escalation, writes its
own ignored log, and requests a reboot after success. Run hardening after
setup when applying both policies. The combined `all_tasks.yml` imports setup
first and hardening second.

With Ansible already installed, the equivalent direct commands are:

```bash
ansible-playbook --ask-become-pass -i hosts --extra-vars "nonRootUser=$USER" setup_host.yml
ansible-playbook --ask-become-pass -i hosts harden_host.yml
```

## Host setup (setup_host.yml)

### Shell environment

- Creates the selected user's and root's `.bashrc` when absent and enforces mode
  `0644` and the expected ownership.
- Adds `h2d` and `d2h` hexadecimal/decimal conversion functions to the desktop
  user's `.bashrc`.
- Configures timestamped, appended Bash history for the desktop user and root,
  with `HISTSIZE=10000`, `HISTFILESIZE=20000`, and duplicate removal.

### Packages and graphical login

- Enables Ubuntu's `universe` component.
- Installs `build-essential`, `net-tools`, `xubuntu-core`, LightDM and its GTK
  greeter/settings, Xubuntu defaults/artwork, `dbus-x11`, and `xfconf`.
- Preselects and configures LightDM as the default display manager.
- Enables LightDM and disables GDM/GDM3 for the next boot when those units are
  available. The playbook does not stop the active display manager during the
  run.
- Creates `/etc/lightdm/lightdm.conf.d/70-autologin.conf` for immediate
  passwordless login of `nonRootUser`.

### Boot and networking

- Sets `consoleblank=0` in the GRUB default kernel arguments and runs
  `update-grub`.
- Writes `/etc/netplan/99-network-manager.yaml` when `/etc/netplan` exists,
  selects NetworkManager as the renderer, and immediately runs
  `netplan generate` and `netplan apply`.
- Stops and disables `systemd-networkd-wait-online` when installed. It also
  stops and disables `systemd-networkd` when `disable_systemd_networkd` is true
  and both NetworkManager and networkd are present.

### Desktop

- Disables XFCE idle activation, screen saving and locking, lock-on-suspend,
  DPMS, and AC idle blanking for the selected user.
- Recursively removes the selected user's `Public`, `Music`, `Documents`,
  `Videos`, and `Templates` directories.

## Host hardening (harden_host.yml)

### Boot and firewall

- Sets `ipv6.disable=1` in the GRUB default kernel arguments and runs
  `update-grub`.
- Removes UFW and installs `iptables-persistent`.
- Writes `/etc/iptables/rules.v4`, `/etc/iptables/rules.v6`, and the inactive
  diagnostic file `/etc/iptables/rules.allow_all`, all owned by root with mode
  `0600`.

The persisted IPv4 rules accept loopback traffic and established or related
connections, allow outbound traffic, and reject other input and forwarding.
Commented examples for SSH on TCP port 7777 and multicast are not enabled. The
IPv6 rules reject all input, output, and forwarding. Merely editing a commented
example does not activate it; update the playbook policy deliberately and
ensure access is tested from a recovery-capable console.

### Fail2ban

- Installs Fail2ban from the configured Ubuntu APT repositories, enables its
  systemd service at boot, and starts it immediately.
- Configures systemd to restart Fail2ban five seconds after an unexpected
  exit, subject to systemd start limits. An explicit service stop is respected.
- Uses the installed Fail2ban jail configuration. Protection depends on active
  jails and their available logs. The existing firewall still rejects new
  inbound SSH connections.

### Printing and reporting

- Stops and disables CUPS when installed.
- Stops and masks Apport when its service exists, sets `enabled=0` in
  `/etc/default/apport`, and purges `ubuntu-report` and `popularity-contest`.

## Manual procedure

Ansible is preferred because it records the exact desired state. If the
configuration must be reproduced manually, use the active tasks in
[`setup_host.yml`](ansible/setup_host.yml) and
[`harden_host.yml`](ansible/harden_host.yml) as the authoritative details
and follow this order:

1. Create or verify the regular desktop user and back up its data.
2. Enable Ubuntu `universe`, preseed LightDM as the default display manager,
   then install the package set listed above.
3. Configure `/etc/X11/default-display-manager` with `/usr/sbin/lightdm`, enable
   LightDM, and disable GDM/GDM3 for the next boot. Do not stop the active
   display manager from within a GUI session.
4. Apply the `.bashrc` conversions and history settings shown in the
   playbook's `bash_history_lines` variable.
5. Set both managed GRUB parameters as described above and run
   `sudo update-grub`.
6. Remove UFW, install `iptables-persistent`, and install the firewall files as
   root-owned mode-`0600` files. The repository's `ansible/rules.*` files are
   manual/reference copies; the inline content in `harden_host.yml` remains
   authoritative. Validate the rules before loading them. They are loaded by
   `iptables-persistent` at boot; `sudo netfilter-persistent reload` applies
   them immediately when an immediate change is intended.
7. Create `/etc/netplan/99-network-manager.yaml` with:

   ```yaml
   network:
     version: 2
     renderer: NetworkManager
   ```

   From a local console, run `sudo netplan generate` and
   `sudo netplan apply`. Only after NetworkManager is confirmed active should
   networkd and its wait-online service be disabled.
8. Configure LightDM autologin and the seven XFCE settings listed in the
   playbook's `xfce_settings` variable. These deliberately remove session-lock
   protection.
9. Remove the five standard user directories only after verifying their
   contents are backed up or disposable.
10. Disable CUPS and the reporting components as described above.
11. Install Fail2ban, configure its systemd restart override as described above,
    run `sudo systemctl daemon-reload` and `sudo systemctl enable --now fail2ban`,
    then reboot.

This procedure intentionally avoids duplicating every configuration line in
the README, where it could drift from the playbook.

## Automatic APT upgrades and reboot schedule

The convenience wrapper installs Ansible, asks for a reboot policy, validates
email-policy prerequisites when applicable, and passes the selection to the
playbook:

```bash
cd ansible
./run_sched_auto_apt_upgrades
```

The three choices map to these playbook values:

| Choice | `reboot_policy` | Daily action at `reboot_time` |
| --- | --- | --- |
| Daily (default) | `daily` | Reboot unconditionally |
| Only when needed | `when_required` | Reboot only when `/var/run/reboot-required` exists |
| Email instead | `email_when_required` | Never reboot; email when the marker exists |

For the email policy, first create the ignored source configuration at the
repository root:

```bash
cp email_params.yaml_example email_params.yaml
chmod 600 email_params.yaml
```

Edit every placeholder. The required YAML fields are `smtp_server`,
`sender_mail`, and a non-empty `recipients_list`; `smtp_port` is optional and
defaults to 25. Both the wrapper and playbook abort before installation tasks if
the email policy is selected without this file. Ansible validates the source
YAML, installs a normalized YAML-compatible representation at
`/etc/auto-apt-upgrades/email_params.yaml` with mode `0600`, and installs
`send_email.py` under `/usr/local/lib/auto-apt-upgrades/`.

Unlike the main `INSTALL` wrapper, the update wrapper currently enables the
external `ppa:ansible/ansible` repository. If Ansible is already installed and
that additional repository is not wanted, invoke the playbook directly:

```bash
cd ansible
ansible-playbook --ask-become-pass -i hosts sched_auto_apt_upgrades.yml \
  --extra-vars 'reboot_policy=when_required' \
  | tee sched_auto_apt_upgrades.log
```

A direct invocation defaults to `reboot_policy=daily` when the variable is
omitted. `reboot_time` can be overridden in the same command, for example
`reboot_time=04:30:00`.

The update playbook:

- installs `unattended-upgrades` and `apt-listchanges`;
- enables the `apt-daily.timer` and `apt-daily-upgrade.timer` units;
- permits the Ubuntu release, security, ESM security, and non-security updates
  pockets;
- prevents `unattended-upgrades` from initiating its own reboot; and
- installs and enables `apt-reboot-policy.timer` and
  `apt-reboot-policy.service`.

The timer runs daily at 03:00 by default and uses `Persistent=true`, so a missed
event may run after the machine next becomes active. The playbook disables and
removes the obsolete `daily-reboot.*` units from earlier versions.

Under `email_when_required`, one email is attempted per timer run while a reboot
is required. Only successful deliveries increment the counter. After seven
successful messages, no more are sent during that boot. The counter is stored
at `/run/auto-apt-upgrades/reboot-email-count`, so rebooting clears it; the
reboot-required marker also normally disappears after reboot.

There is no policy that omits the timer entirely. It can be disabled manually,
but every subsequent playbook run ensures that it is enabled and started:

```bash
sudo systemctl disable --now apt-reboot-policy.timer
```

Choose a reboot time that does not conflict with backups, workloads, or package
installation. The playbook does not coordinate the reboot timer with an
in-progress APT transaction.

## Verification

After reboot, inspect the effective state rather than relying only on a
successful Ansible exit code:

```bash
cat /etc/X11/default-display-manager
cat /proc/cmdline
sudo iptables -S
sudo ip6tables -S
systemctl is-enabled lightdm.service
systemctl is-enabled systemd-networkd-wait-online.service
systemctl is-enabled fail2ban.service
systemctl is-active fail2ban.service
systemctl show fail2ban.service -p Restart -p RestartUSec
sudo fail2ban-client status
```

After configuring automatic updates, also check:

```bash
systemctl list-timers apt-daily.timer apt-daily-upgrade.timer apt-reboot-policy.timer
systemctl cat apt-reboot-policy.service apt-reboot-policy.timer
journalctl -u apt-reboot-policy.service
```

Confirm NetworkManager connectivity and the required inbound/outbound behavior
from the deployment environment.

## Repository layout

- `ansible/all_tasks.yml`: imports setup and hardening in sequence.
- `ansible/setup_host.yml`: desktop and general host configuration.
- `ansible/harden_host.yml`: firewall, Fail2ban, IPv6, CUPS, and privacy configuration.
- `ansible/grub_parameter.yml`: shared kernel-parameter editing tasks.
- `ansible/prepare_privilege_escalation.yml`: shared sudo selection and
  unprivileged fact gathering.
- `ansible/run_setup_host` and `ansible/run_harden_host`: independent launchers.
- `ansible/sched_auto_apt_upgrades.yml`: authoritative unattended-update and
  reboot configuration.
- `ansible/INSTALL` and `ansible/run_sched_auto_apt_upgrades`: convenience
  wrappers for local execution.
- `send_email.py`: installed by the update playbook for the email reboot policy.
- `email_params.yaml_example`: placeholder source configuration. Copy it to the
  ignored `email_params.yaml` before selecting the email policy.
- `tests/`: standard-library regression tests for the email notification limit
  and configuration validation.
- `ansible/hosts`: localhost inventory used by the playbooks.
- `ansible/old_all_tasks.yml`: historical playbook retained for reference; do
  not use it as current configuration.
- `ansible/rules.v4`, `ansible/rules.v6`, and `ansible/rules.allow_all`:
  manual/reference copies. The hardening playbook embeds the deployed rules.
- `utils/`: independent operational notes and helper scripts; these are not run
  by the playbooks.

## Storage note

The playbooks do not configure disk encryption. For a laptop or other
physically exposed host, use full-disk encryption during installation and
verify that recovery material is stored securely. Hardware encryption support
alone does not protect data unless it is correctly enabled and managed.

## Author and credits

**Shalom Mitz** — [shalommmitz](https://github.com/shalommmitz)

Nothing in this repository is claimed as novel; it assembles common Ubuntu and
Xubuntu administration practices into repeatable playbooks and utilities.

## License

This project is licensed under the MIT License. See the local
[`LICENSE`](LICENSE) file for the full text.
