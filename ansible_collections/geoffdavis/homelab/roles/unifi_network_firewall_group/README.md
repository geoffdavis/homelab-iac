# unifi_network_firewall_group

Keeps firewall groups (address groups and port groups) on a UniFi Network
controller in sync with a list declared in inventory. Zone-based firewall
policies match traffic against these groups, so declaring them in code keeps
a record of what each group holds and puts it back if someone edits it by
hand. The policies themselves are out of scope.

## How it works

Every task runs on the control node (`delegate_to: localhost`). The role
never connects to the inventory host.

1. Asserts the required settings and the shape of the groups list.
2. Reads the controller login from 1Password.
3. Logs in with `POST /api/auth/login` and keeps the session cookie and the
   `X-CSRF-Token` response header for every later call.
4. Lists the site's groups once, then reconciles each declared group.
5. Logs out (best effort; a failed logout is ignored).

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/proxy/network/api/s/<site>/rest/firewallgroup` | List groups |
| `POST` | `/proxy/network/api/s/<site>/rest/firewallgroup` | Create |
| `PUT` | `/proxy/network/api/s/<site>/rest/firewallgroup/<_id>` | Update |
| `DELETE` | `/proxy/network/api/s/<site>/rest/firewallgroup/<_id>` | Delete |

Groups are matched by `name`. A matched group is compared on `group_type`
and on its member **set**: order is ignored, and members are compared as
strings (the controller stores port numbers as strings). A write happens
only on drift, so a second run reports no changes. Every write must come
back with `meta.rc == "ok"` or the run fails.

What it never does:

- **Rename.** Policies reference groups by `_id`. A new name here creates a
  second group and the policy keeps the old one. Rename in the UniFi UI
  first, then change the name in inventory to match.
- **Delete unlisted groups.** Groups on the controller that are not in the
  list are left alone. Only an entry with `state: absent` deletes.

`--check`: the login and the list GET still run, and a debug task prints
current vs desired for each group. The POST/PUT/DELETE calls are skipped
(`ansible.builtin.uri` has no check mode), so read the debug output rather
than the changed count.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `unifi_network_firewall_group_enabled` | `false` | Opt-in per host |
| `unifi_network_firewall_group_controller_url` | required when enabled | Controller base URL, no trailing slash |
| `unifi_network_firewall_group_creds_op_item` | required when enabled | 1Password item with the controller login |
| `unifi_network_firewall_group_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_firewall_group_creds_username_field` | `username` | Field with the username |
| `unifi_network_firewall_group_creds_password_field` | `password` | Field with the password |
| `unifi_network_firewall_group_validate_certs` | `false` | The controller ships a self-signed certificate |
| `unifi_network_firewall_group_site` | `default` | Site identifier as used in API paths |
| `unifi_network_firewall_group_groups` | `[]` | Groups to reconcile; must be non-empty when enabled |

Each group entry:

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `name` | yes | — | Display name; match key; must be unique in the list |
| `group_type` | yes | — | `address-group`, `ipv6-address-group` or `port-group` |
| `members` | yes, unless `state: absent` | — | IPs/CIDRs, or ports and ranges such as `"8000-8010"` |
| `state` | no | `present` | `present` or `absent` |

## Credentials

A 1Password item named by `unifi_network_firewall_group_creds_op_item` in
vault `unifi_network_firewall_group_creds_op_vault`, with `username` and
`password` fields (field names configurable). A local UniFi "Limited Admin"
account scoped to the site is enough. The lookup uses
`community.general.onepassword`, so the `op` CLI must be signed in on the
control node.

## Example

```yaml
# host_vars/nas-a.yml
unifi_network_firewall_group_enabled: true
unifi_network_firewall_group_controller_url: https://192.0.2.1
unifi_network_firewall_group_creds_op_item: example-unifi-login
unifi_network_firewall_group_creds_op_vault: example-vault
unifi_network_firewall_group_groups:
  - name: Cloud-managed devices
    group_type: address-group
    members: [198.51.100.40/29, 198.51.100.56/29]
  - name: Web ports
    group_type: port-group
    members: [80, 443, "8000-8010"]
  - name: Retired group
    group_type: address-group
    state: absent
```

```yaml
- name: Reconcile UniFi firewall groups
  hosts: nas-a
  gather_facts: false
  roles:
    - geoffdavis.homelab.unifi_network_firewall_group
```

## Failure modes

- **Changing `group_type` on a group a policy uses.** The role sends the
  PUT; the controller refuses it and the run fails with the raw response.
- **Deleting a group a policy still uses.** The controller refuses the
  DELETE and the run fails. Remove it from the policy first.
- **No CSRF token after login.** The run fails with a `curl` command to
  inspect the login response headers.
- **Unknown group name on `state: absent`.** No-op, not an error.
