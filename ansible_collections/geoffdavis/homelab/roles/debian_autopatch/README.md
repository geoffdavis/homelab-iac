# debian_autopatch

Unattended upgrades for Debian-family hosts (Debian, Raspbian, Raspberry Pi
OS), written for Raspberry Pis on Debian 13.

- `unattended-upgrades` installs everything from the distro (Debian stable,
  stable-updates and security, or Raspbian) and the Raspberry Pi archive,
  plus any `debian_autopatch_extra_origins` for third-party repos.
- `apt-daily-upgrade.timer` runs it at 03:00 (+ up to 20 min).
- When an upgrade writes `/var/run/reboot-required`, the host reboots at
  `debian_autopatch_reboot_time` (04:00 by default; staggered per host).
- `debian_autopatch_hold` packages are held and never upgraded unattended
  (for example a closed-source tool whose updates you want to apply by hand).

Logs: `/var/log/unattended-upgrades/`. Dry run on a host:
`sudo unattended-upgrade --dry-run -d`.

```yaml
- name: Debian autopatch
  hosts: debian_hosts
  gather_facts: false
  roles:
    - geoffdavis.homelab.debian_autopatch
```

The apt configuration is written as
`/etc/apt/apt.conf.d/52home-iac-unattended-upgrades`, a name kept from the
repository the role came from so existing hosts don't get a second file.
