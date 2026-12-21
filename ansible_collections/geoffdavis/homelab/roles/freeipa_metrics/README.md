# freeipa_metrics

node_exporter + ipa-healthcheck textfile metrics on the FreeIPA replica
VMs, scraped over the netbird overlay by a Prometheus-compatible hub
(VictoriaMetrics in the author's setup).

## What it installs

- **node_exporter** (upstream release binary, pinned + checksummed in
  `defaults/main.yml` — EPEL10 does not package it as of 2026-07-08) as a
  systemd service on `:9100` with the systemd collector and a textfile
  collector dir at `/var/lib/node_exporter/textfile`. Versioned install
  under `/opt/node_exporter-<ver>...` with a `/usr/local/bin` symlink —
  bumping version+checksum and re-running the playbook upgrades cleanly.
- **ipa-healthcheck-metrics** (script + oneshot service + 30-min timer):
  runs `ipa-healthcheck --output-type json` as root and emits:
  - `ipa_healthcheck_results_total{severity}` — counts per severity
  - `ipa_healthcheck_failed{source,check,severity}` — one series per
    non-SUCCESS check (empty on a healthy replica)
  - `ipa_healthcheck_cert_days_min` — minimum days-to-expiry across all
    checks reporting a `days` kw (the silent-cert-expiry signal)
  - `ipa_healthcheck_{exit_code,parse_ok,last_run_timestamp_seconds,duration_seconds}`
- **netbird-metrics** (script + oneshot service + 1-min timer): runs
  `netbird status --json` as root and emits five gauges, matching what the
  author's NixOS hosts export, so dashboards read one overlay-health signal
  fleet-wide:
  `netbird_up`, `netbird_management_connected`,
  `netbird_signal_connected`, `netbird_peers_total`,
  `netbird_peers_connected`. The dead-man heartbeat only proves the host
  has *some* route out; this catches "WAN up, overlay down" — the state
  that makes a replica unreachable for scrapes and SSH.

## Reachability / firewall

No firewall changes: the VMs' netbird interface (`wt0`) is in firewalld's
`trusted` zone, while the LAN/NAT interface stays in `public` (blocks
9100). The monitoring hub scrapes each replica's overlay address on 9100;
nothing is exposed beyond the overlay.

## Usage

```yaml
- name: FreeIPA replica metrics
  hosts: ipa_replicas
  become: true
  roles:
    - geoffdavis.homelab.freeipa_metrics
```

Idempotent; safe to re-run. The scrape job, dashboards and alert rules
belong to the monitoring hub, not this role.
