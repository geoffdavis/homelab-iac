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
| [`console_server`](roles/console_server/README.md) | Serial console server: conserver + ttyd behind nginx with Authelia SSO, break-glass port; on a host `freeipa_client` enrolled |
| [`freeipa_client`](roles/freeipa_client/README.md) | Joins a Debian host to FreeIPA (via `ipaclient`), adds it to its host groups, ensures their HBAC rules, and refuses local accounts that hide realm users |
| [`debian_autopatch`](roles/debian_autopatch/README.md) | unattended-upgrades on Debian-family hosts, with held packages and a reboot when one is required |
| [`freeipa_autopatch`](roles/freeipa_autopatch/README.md) | Security-only dnf-automatic, daily netbird upgrade and a per-site staggered reboot on FreeIPA replica VMs |
| [`freeipa_rsyslog`](roles/freeipa_rsyslog/README.md) | Forwards FreeIPA replica journals to a syslog catcher (RFC5424/TCP) and pins UTC |
| [`freeipa_metrics`](roles/freeipa_metrics/README.md) | node_exporter plus ipa-healthcheck and netbird textfile metrics on FreeIPA replicas |
| [`nixos_freeipa_vm`](roles/nixos_freeipa_vm/README.md) | Rocky Linux libvirt/KVM VM on a NixOS host (zvol, cloud-init seed ISO, netbird) as the carrier for a FreeIPA replica |
| [`netbox_status_gate`](roles/netbox_status_gate/README.md) | Skips hosts whose NetBox status isn't `active`/`staged`, before connecting; import from `pre_tasks` |
| [`unifi_network_dhcp_pxe`](roles/unifi_network_dhcp_pxe/README.md) | Network-boot (PXE) DHCP options on selected UniFi networks |
| [`unifi_network_dns_record`](roles/unifi_network_dns_record/README.md) | UniFi static DNS records, from host vars or from NetBox (netbox-dns), with orphan reporting |
| [`unifi_network_firewall_group`](roles/unifi_network_firewall_group/README.md) | UniFi firewall address and port groups |
| [`unifi_network_ip_reservation`](roles/unifi_network_ip_reservation/README.md) | NetBox DHCP reservations pushed to UniFi fixed-IP client settings |
| [`unifi_network_port_forward`](roles/unifi_network_port_forward/README.md) | UniFi port-forward rules |
| [`local_admin`](roles/local_admin/README.md) | A local, key-only admin account with passwordless sudo, for hosts whose people log in through FreeIPA |
| [`jetkvm_freeze_catcher`](roles/jetkvm_freeze_catcher/README.md) | Resident watcher on a JetKVM that sends Magic SysRq W then C from the console keyboard when the host behind it freezes, so the freeze lands in `efi_pstore`; default off, disarms where not enabled |
| [`jetkvm_macros`](roles/jetkvm_macros/README.md) | Merges a declared `keyboard_macros` set into JetKVM consoles, reboots to apply and verifies the reload |
| [`zigbee_sniffer_capture`](roles/zigbee_sniffer_capture/README.md) | ZShark on a ConBee II feeding a tcpdump ring of Zigbee traffic |
| [`zigbee_sniffer_display`](roles/zigbee_sniffer_display/README.md) | Status display for the sniffer on an Adafruit Mini PiTFT |
| [`zigbee_sniffer_wifi`](roles/zigbee_sniffer_wifi/README.md) | Wi-Fi watchdog, power save off and a persistent journal for a Wi-Fi-only Pi |

## Filter plugins

| Filter | Does |
|---|---|
| `geoffdavis.homelab.netbox_dns_records_to_udm` | netbox-dns `Record` objects to UniFi static-DNS records |
| `geoffdavis.homelab.dns_in_zone` | Records at or under a zone (dot-aware suffix match) |
| `geoffdavis.homelab.dns_external_dns_owned_keys` | Names owned by external-dns, decoded from its TXT registry |
| `geoffdavis.homelab.dns_exclude_owned` | Drop records whose key is in an exclusion list |
| `geoffdavis.homelab.dns_orphans` | Records present only on the UDM (key + type identity) |

Unit tests are in `tests/unit/plugins/filter/` (`ansible-test units`).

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
