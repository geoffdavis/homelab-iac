# geoffdavis.homelab

Ansible collection for a small multi-site homelab. Every role is
inventory-agnostic: anything that identifies a particular network (addresses,
hostnames' domains, vault items) is a required variable, declared with a
description in the role's `meta/argument_specs.yml`, and supplied by the
consuming repository's inventory.

Roles move in from the private instance repository one at a time; see
[the contract](../../../docs/contract.md) for how it pins and consumes this
collection.

## Roles

| Role | Does |
|---|---|
| [`cloudflare_tunnel_ingress`](roles/cloudflare_tunnel_ingress/README.md) | Keeps a host's Cloudflare Tunnel ingress rules in sync with inventory (controller-side) |
| [`debian_autopatch`](roles/debian_autopatch/README.md) | unattended-upgrades on Debian-family hosts, with held packages and a reboot when one is required |
| [`freeipa_autopatch`](roles/freeipa_autopatch/README.md) | Security-only dnf-automatic, daily netbird upgrade and a per-site staggered reboot on FreeIPA replica VMs |
| [`freeipa_rsyslog`](roles/freeipa_rsyslog/README.md) | Forwards FreeIPA replica journals to a syslog catcher (RFC5424/TCP) and pins UTC |
| [`freeipa_metrics`](roles/freeipa_metrics/README.md) | node_exporter plus ipa-healthcheck and netbird textfile metrics on FreeIPA replicas |
| [`jetkvm_macros`](roles/jetkvm_macros/README.md) | Merges a declared `keyboard_macros` set into JetKVM consoles, reboots to apply and verifies the reload |
| [`zigbee_sniffer_capture`](roles/zigbee_sniffer_capture/README.md) | ZShark on a ConBee II feeding a tcpdump ring of Zigbee traffic |
| [`zigbee_sniffer_display`](roles/zigbee_sniffer_display/README.md) | Status display for the sniffer on an Adafruit Mini PiTFT |
| [`zigbee_sniffer_wifi`](roles/zigbee_sniffer_wifi/README.md) | Wi-Fi watchdog, power save off and a persistent journal for a Wi-Fi-only Pi |

## Install

Not published to Galaxy. Pin a full commit SHA from a git source:

```yaml
# collections/requirements.yml
collections:
  - name: https://github.com/geoffdavis/homelab-iac.git#ansible_collections/geoffdavis/homelab
    type: git
    version: <full commit sha>
```

## Layout

| Path | Contents |
|---|---|
| `roles/` | Roles, each with `meta/argument_specs.yml` |
| `playbooks/` | Generic playbooks, run as `geoffdavis.homelab.<name>` |
| `plugins/filter/` | Filter plugins shared by several roles |
| `tests/unit/` | Unit tests, with fixtures on documentation addresses |
