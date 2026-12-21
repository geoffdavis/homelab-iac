# freeipa_rsyslog

Forwards a FreeIPA replica VM's journal (Rocky Linux / RHEL family) to a
fleet syslog catcher as RFC5424 over TCP, and pins the VM's timezone to UTC.

## What it does

- **UTC pin** (`community.general.timezone`): RFC5424 timestamps carry an
  explicit offset either way, but local logs, cron and cert-expiry math
  shouldn't depend on the site's timezone.
- **rsyslog install** (`dnf`): Rocky minimal is journald-only; its stock
  `/etc/rsyslog.conf` already loads `imjournal`, so installing the package is
  all the journal-to-rsyslog wiring needed.
- **`/etc/rsyslog.d/30-forward-fleet-syslog.conf`**: a single `omfwd` action,
  `RSYSLOG_SyslogProtocol23Format` (RFC5424) over TCP to
  `freeipa_rsyslog_target:freeipa_rsyslog_port`, with a bounded in-memory
  queue (10k, shedding severity 6 and below past 8k) and infinite retry every
  10 s. A catcher outage never wedges local logging. The drop-in loads no
  modules; the base config owns that.
- **Local logging untouched**: `/var/log/messages` keeps working.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `freeipa_rsyslog_target` | **required** | Syslog catcher hostname |
| `freeipa_rsyslog_port` | `514` | Catcher TCP port |

## Usage

```yaml
- name: FreeIPA replica syslog forwarding
  hosts: ipa_replicas
  become: true
  gather_facts: false
  roles:
    - geoffdavis.homelab.freeipa_rsyslog
```

Idempotent. The catcher itself and its DNS record are outside this role.
