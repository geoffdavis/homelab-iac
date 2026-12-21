# unifi_network_dhcp_pxe

Sets the DHCP network-boot options on one or more named networks of a UniFi
Network controller: Option 66 (next-server, the TFTP server) and Option 67
(boot filename). Declaring them in inventory keeps DHCP from silently
pointing PXE clients at a server that has moved or gone away.

## How it works

Every task runs on the control node (`delegate_to: localhost`). The role
never connects to the inventory host.

1. Asserts the required settings, a non-empty next-server and filename, and
   that the target network list is a non-empty list of strings.
2. Reads the controller login from 1Password.
3. Logs in with `POST /api/auth/login` and keeps the session cookie and the
   `X-CSRF-Token` response header for every later call.
4. Lists every network on the site once and picks the target networks by
   display name (case-sensitive). If any name is missing, it fails and
   prints the requested, found, missing and available names.
5. For each target network, compares and updates the three boot fields.
6. Logs out (best effort; a failed logout is ignored).

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/proxy/network/api/s/<site>/rest/networkconf` | List networks (`{data: [...]}`) |
| `PUT` | `/proxy/network/api/s/<site>/rest/networkconf/<_id>` | Partial update |
| `GET` | `/proxy/network/api/s/<site>/rest/networkconf/<_id>` | Verify after PUT |

The desired state is always:

```json
{"dhcpd_boot_enabled": true, "dhcpd_boot_server": "<next_server>", "dhcpd_boot_filename": "<boot_filename>"}
```

The controller merges a partial PUT into the stored network, so the role
sends only these three fields and cannot rewrite VLAN, gateway or DNS
settings it does not manage. A PUT happens only when any of the three
differs, so a second run reports no changes. After a PUT the role re-reads
the network and asserts the values stuck.

What it never does: create or delete networks, touch networks not in the
list, or turn network boot off (`dhcpd_boot_enabled` is always `true`; to
disable it, remove the network from the list and clear it in the UI).

`--check`: the login and the list GET still run, and a debug task prints
current vs desired per network. The PUT and the verify step are skipped.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `unifi_network_dhcp_pxe_enabled` | `false` | Opt-in per host |
| `unifi_network_dhcp_pxe_controller_url` | required when enabled | Controller base URL, no trailing slash |
| `unifi_network_dhcp_pxe_creds_op_item` | required when enabled | 1Password item with the controller login |
| `unifi_network_dhcp_pxe_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_dhcp_pxe_creds_username_field` | `username` | Field with the username |
| `unifi_network_dhcp_pxe_creds_password_field` | `password` | Field with the password |
| `unifi_network_dhcp_pxe_validate_certs` | `false` | The controller ships a self-signed certificate |
| `unifi_network_dhcp_pxe_site` | `default` | Site identifier, as in the UI URL `/manage/site/<site>/...` |
| `unifi_network_dhcp_pxe_target_network_names` | `[]` | Network display names to manage; must be non-empty when enabled |
| `unifi_network_dhcp_pxe_next_server` | `""` | Option 66, the TFTP server IP; must be set when enabled |
| `unifi_network_dhcp_pxe_boot_filename` | `netboot.xyz.efi` | Option 67; use e.g. `netboot.xyz.kpxe` for legacy BIOS clients |

Enable PXE only on networks where hosts should network-boot. Leave guest
and DMZ networks out.

## Credentials

A 1Password item named by `unifi_network_dhcp_pxe_creds_op_item` in vault
`unifi_network_dhcp_pxe_creds_op_vault`, with `username` and `password`
fields (field names configurable). A local UniFi "Limited Admin" account
scoped to the site is enough. The lookup uses
`community.general.onepassword`, so the `op` CLI must be signed in on the
control node.

## Example

```yaml
# host_vars/nas-a.yml (the host that serves TFTP)
unifi_network_dhcp_pxe_enabled: true
unifi_network_dhcp_pxe_controller_url: https://192.0.2.1
unifi_network_dhcp_pxe_creds_op_item: example-unifi-login
unifi_network_dhcp_pxe_creds_op_vault: example-vault
unifi_network_dhcp_pxe_target_network_names: [Default, Lab]
unifi_network_dhcp_pxe_next_server: 192.0.2.20
```

```yaml
- name: Set PXE boot options on UniFi networks
  hosts: nas-a
  gather_facts: false
  roles:
    - geoffdavis.homelab.unifi_network_dhcp_pxe
```

## Failure modes

- **Network name not found.** Usually a typo (names are case-sensitive) or
  the wrong `unifi_network_dhcp_pxe_site`. The failure lists every network
  on the site.
- **Values differ after the PUT.** The verify assert fails. A concurrent
  save in the UI can cause this; re-run.
- **No CSRF token after login.** The run fails with a `curl` command to
  inspect the login response headers.
- **Certificate errors.** Set `unifi_network_dhcp_pxe_validate_certs: true`
  only once the controller has a trusted certificate.
