# unifi_network_port_forward

Keeps WAN port-forward rules on a UniFi Network controller in sync with a
list declared in inventory. A typical use is a fixed UDP port forwarded to
one host, for example a WireGuard listener that peers should reach
directly instead of through a relay.

## How it works

Every task runs on the control node (`delegate_to: localhost`). The role
never connects to the inventory host.

1. Asserts the required settings and the shape of the rules list.
2. Reads the controller login from 1Password.
3. Logs in with `POST /api/auth/login` and keeps the session cookie and the
   `X-CSRF-Token` response header for every later call.
4. Lists the site's port forwards once, then reconciles each declared rule.
5. Logs out (best effort; a failed logout is ignored).

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/proxy/network/api/s/<site>/rest/portforward` | List rules |
| `POST` | `/proxy/network/api/s/<site>/rest/portforward` | Create |
| `PUT` | `/proxy/network/api/s/<site>/rest/portforward/<_id>` | Update |
| `DELETE` | `/proxy/network/api/s/<site>/rest/portforward/<_id>` | Delete |

Rules are matched by `name`. The role owns `name`, `enabled`, `proto`,
`src`, `dst_port`, `fwd`, `fwd_port` and `log`. The live rule is projected
down to those keys and compared; other server-side fields (`_id`,
`site_id`, `pfwd_interface`, ...) are ignored. Ports are sent as strings,
which is how the controller stores them. A write happens only on drift, so
a second run reports no changes. Every write must come back with
`meta.rc == "ok"` or the run fails.

Rules on the controller that are not in the list are left alone. Only an
entry with `state: absent` deletes.

`--check`: the login and the list GET still run, and a debug task prints
current vs desired for each rule. The POST/PUT/DELETE calls are skipped
(`ansible.builtin.uri` has no check mode), so read the debug output rather
than the changed count.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `unifi_network_port_forward_enabled` | `false` | Opt-in per host |
| `unifi_network_port_forward_controller_url` | required when enabled | Controller base URL, no trailing slash |
| `unifi_network_port_forward_creds_op_item` | required when enabled | 1Password item with the controller login |
| `unifi_network_port_forward_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_port_forward_creds_username_field` | `username` | Field with the username |
| `unifi_network_port_forward_creds_password_field` | `password` | Field with the password |
| `unifi_network_port_forward_validate_certs` | `false` | The controller ships a self-signed certificate |
| `unifi_network_port_forward_site` | `default` | Site identifier as used in API paths |
| `unifi_network_port_forward_rules` | `[]` | Rules to reconcile; must be non-empty when enabled |

Each rule entry:

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `name` | yes | — | Display name; match key |
| `proto` | yes | — | `tcp`, `udp` or `tcp_udp` |
| `dst_port` | yes | — | External WAN port or range (`"start-end"`) |
| `fwd` | yes | — | Internal destination IP |
| `fwd_port` | yes | — | Internal destination port |
| `src` | no | `any` | WAN source filter |
| `enabled` | no | `true` | Rule active |
| `log` | no | `false` | Log matching packets |
| `state` | no | `present` | `present` or `absent` |

`name`, `proto`, `dst_port`, `fwd` and `fwd_port` are asserted even on
`state: absent` entries.

## Credentials

A 1Password item named by `unifi_network_port_forward_creds_op_item` in
vault `unifi_network_port_forward_creds_op_vault`, with `username` and
`password` fields (field names configurable). A local UniFi "Limited Admin"
account scoped to the site is enough. The lookup uses
`community.general.onepassword`, so the `op` CLI must be signed in on the
control node.

## Example

```yaml
# host_vars/nas-a.yml
unifi_network_port_forward_enabled: true
unifi_network_port_forward_controller_url: https://192.0.2.1
unifi_network_port_forward_creds_op_item: example-unifi-login
unifi_network_port_forward_creds_op_vault: example-vault
unifi_network_port_forward_rules:
  - name: wireguard-nas-a
    proto: udp
    dst_port: "51820"
    fwd: 192.0.2.20
    fwd_port: "51820"
```

```yaml
- name: Reconcile UniFi port forwards
  hosts: nas-a
  gather_facts: false
  roles:
    - geoffdavis.homelab.unifi_network_port_forward
```

## Failure modes

- **POST/PUT/DELETE returns `meta.rc` other than `ok`.** The run fails
  with the raw response.
- **No CSRF token after login.** The run fails with a `curl` command to
  inspect the login response headers.
- **Two controller rules with the same name.** Only the first match is
  compared and updated; give rules unique names.
- **Unknown rule name on `state: absent`.** No-op, not an error.
