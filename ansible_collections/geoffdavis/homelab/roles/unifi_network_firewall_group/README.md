# unifi_network_firewall_group

Idempotent management of firewall groups (address groups and port
groups) on a UDM Pro / UniFi Network controller via the v1 REST API.
Runs entirely controller-side (`delegate_to: localhost`).

Mirrors [`unifi_network_port_forward`](../unifi_network_port_forward/README.md):
same UDM cookie + CSRF auth flow, same GET→diff→mutate pattern, same
1Password credential convention.

## Why

The UDM's zone-based firewall policies match traffic against these
groups (e.g. *Allow Shelly Devices to Shelly.cloud* uses the
`Shelly Devices` address group). Editing them by hand in the UniFi UI
left no record of why a block was there; on 2026-12-20 a new Shelly was
reserved outside the group and silently lost cloud access. The groups
now live in `host_vars/nas-sdg.yml`, and the scheduled
`ansible-reconcile.yml` workflow puts them back if they drift.

The policies themselves are still edited in the UniFi UI.

## Credentials

Shares the 1Password item of the other `unifi_network_*` roles — vault
`Automation`, item `UniFi UDM Pro (ansible)`, fields `username` +
`password`. CI overrides the vault to `nas-overlay`.

## API endpoints

- `GET /proxy/network/api/s/<site>/rest/firewallgroup` — list groups
- `POST /proxy/network/api/s/<site>/rest/firewallgroup` — create
- `PUT /proxy/network/api/s/<site>/rest/firewallgroup/<id>` — update
- `DELETE /proxy/network/api/s/<site>/rest/firewallgroup/<id>` — delete

Identity for idempotency: `name`. A group found by name is compared on
`group_type` and its member **set** (order is ignored); a PUT fires only
on drift.

Policies reference groups by `_id`. So:

- **Never rename a group here.** A new name creates a second group and
  the policy keeps the old one. Rename it in the UniFi UI first, then
  change the name here to match.
- **Groups on the UDM that are not in the list are left alone.** Only
  `state: absent` deletes, and the UDM refuses to delete a group a
  policy still uses.

## Variables

| Variable | Default | Purpose |
|---|---|---|
| `unifi_network_firewall_group_enabled` | `false` | Opt-in gate |
| `unifi_network_firewall_group_controller_url` | required when enabled | UDM base URL |
| `unifi_network_firewall_group_validate_certs` | `false` | UDM ships self-signed |
| `unifi_network_firewall_group_site` | `default` | UniFi site identifier |
| `unifi_network_firewall_group_creds_op_item` | required when enabled | 1P item name |
| `unifi_network_firewall_group_creds_op_vault` | required when enabled | 1P vault name |
| `unifi_network_firewall_group_groups` | `[]` | List of group dicts (see below) |

### Group dict fields

| Field | Required | Default | Description |
|---|---|---|---|
| `name` | yes | — | Display label; idempotency key; unique |
| `group_type` | yes | — | `address-group` \| `ipv6-address-group` \| `port-group` |
| `members` | yes (unless absent) | — | IPs/CIDRs, or ports/ranges as strings |
| `state` | no | `present` | `present` or `absent` |

## Usage

```sh
cd ansible
uv run ansible-playbook playbooks/unifi-network.yml --limit nas-sdg --check --diff
```
