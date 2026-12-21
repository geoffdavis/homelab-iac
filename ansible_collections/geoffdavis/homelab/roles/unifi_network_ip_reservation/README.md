# unifi_network_ip_reservation

Pushes DHCP fixed-IP reservations from NetBox to a UniFi Network
controller. NetBox is the source of truth: every IP address with
`status=dhcp` (and, by default, a tag) becomes a fixed IP on the
controller's known-client record for that device's MAC. The role only adds
and corrects reservations; it never removes one.

## How it works

Every task runs on the control node (`delegate_to: localhost`). The role
never connects to the inventory host.

1. Asserts the required settings.
2. Reads the NetBox token from 1Password and pages through
   `GET /api/ipam/ip-addresses/?status=dhcp&tag=<tag>&limit=<n>`, following
   `next` up to `unifi_network_ip_reservation_netbox_max_pages`. An empty
   tag drops the `tag=` filter.
3. Resolves a MAC for each address (see below). Addresses without one are
   logged and dropped.
4. If any address has a MAC: reads the controller login, logs in with
   `POST /api/auth/login`, and keeps the session cookie and `X-CSRF-Token`.
5. Resolves the controller network for each address (see below).
   Addresses without one are logged and dropped.
6. Lists the controller's known clients and reconciles each reservation
   by MAC.
7. Logs out (best effort; a failed logout is ignored).

Nothing is ever guessed: an address missing a MAC or a network is reported
with a reason and skipped, never pushed with a made-up value.

### MAC resolution

A NetBox `ipam.IPAddress` has no MAC. The MAC lives on the interface the
address is assigned to, through the generic `assigned_object_type` /
`assigned_object_id` pair. For each address the role does a second GET:

| `assigned_object_type` | Request |
| --- | --- |
| `dcim.interface` | `GET /api/dcim/interfaces/<id>/` |
| `virtualization.vminterface` | `GET /api/virtualization/interfaces/<id>/` |
| anything else, or none | dropped: "no assigned interface" |

It does not read the MAC from the brief `assigned_object` embedded in the
address list, which does not reliably include one. NetBox 4.2 moved MACs to
a separate `dcim.MACAddress` object referenced by
`Interface.primary_mac_address`, while keeping a `mac_address` convenience
field. The role reads `mac_address` first and falls back to
`primary_mac_address.mac_address`, so either shape works. The MAC is
lowercased before matching. An interface with neither field set is
dropped: "assigned interface has no mac_address / primary_mac_address".

### Network resolution

The controller needs a `network_id` for each reservation. For each address
the role calls `GET /api/ipam/prefixes/?contains=<ip>`, takes the most
specific match (largest `_depth`), and reads that prefix's VLAN name. It
then looks the name up in the controller's
`GET /proxy/network/api/s/<site>/rest/networkconf` list (fetched once).
The NetBox VLAN name must equal the controller network's display name
exactly. No VLAN on the prefix, or no network by that name: dropped.

### Controller side

Fixed IPs live on known-client objects in the v1 REST API:

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/proxy/network/api/s/<site>/rest/user` | List known clients |
| `PUT` | `/proxy/network/api/s/<site>/rest/user/<_id>` | Set the reservation on an existing client |
| `POST` | `/proxy/network/api/s/<site>/rest/user` | Create a client with a reservation |

Each client record carries `mac`, `use_fixedip`, `fixed_ip`, `network_id`
and `_id`, inside the usual `{data: [...], meta: {rc: "ok"}}` envelope. The
role owns exactly these fields and sends only them:

```json
{"mac": "00:00:5e:00:53:01", "use_fixedip": true, "fixed_ip": "192.0.2.50", "network_id": "<networkconf _id>"}
```

The client's name, notes and other fields are never touched. The live
record is projected down to these keys and compared; a write happens only
on drift. Every write must return `meta.rc == "ok"` or the run fails.

`--check`: all NetBox and controller GETs still run. For each reservation
that would be written, a debug task prints `POST` or `PUT` with the IP and
MAC and is reported as changed, so the recap counts pending writes. The
writes themselves are skipped.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `unifi_network_ip_reservation_enabled` | `false` | Opt-in per host |
| `unifi_network_ip_reservation_controller_url` | required when enabled | Controller base URL, no trailing slash |
| `unifi_network_ip_reservation_creds_op_item` | required when enabled | 1Password item with the controller login |
| `unifi_network_ip_reservation_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_ip_reservation_creds_username_field` / `_password_field` | `username` / `password` | Field names in that item |
| `unifi_network_ip_reservation_validate_certs` | `false` | The controller ships a self-signed certificate |
| `unifi_network_ip_reservation_site` | `default` | Site identifier as used in API paths |
| `unifi_network_ip_reservation_netbox_url` | required when enabled | NetBox base URL |
| `unifi_network_ip_reservation_netbox_creds_op_item` | required when enabled | 1Password item with a NetBox API token |
| `unifi_network_ip_reservation_netbox_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_ip_reservation_netbox_creds_token_field` | `token` | Field holding the token |
| `unifi_network_ip_reservation_netbox_validate_certs` | `true` | NetBox certificate validation |
| `unifi_network_ip_reservation_netbox_tag` | `unifi-managed` | Tag slug an address must carry; `""` disables the filter |
| `unifi_network_ip_reservation_netbox_page_limit` / `_max_pages` | `200` / `20` | Pagination bounds |

Keep the tag filter on. Without it the first run reserves every
`status=dhcp` address in NetBox.

## Credentials

- **Controller:** a 1Password item named by
  `unifi_network_ip_reservation_creds_op_item` in vault
  `unifi_network_ip_reservation_creds_op_vault`, with `username` and
  `password` fields. A local UniFi "Limited Admin" account scoped to the
  site is enough.
- **NetBox:** the item named by
  `unifi_network_ip_reservation_netbox_creds_op_item` in vault
  `unifi_network_ip_reservation_netbox_creds_op_vault`, field `token`,
  sent as `Authorization: Bearer <token>`. Use a read-only token; the role
  never writes to NetBox. It needs read access to IP addresses, prefixes,
  VLANs, interfaces and VM interfaces.

## Example

In NetBox: tag the address `unifi-managed`, set `status=dhcp`, assign it to
an interface that has a MAC, and give its prefix a VLAN named like the
controller network.

```yaml
# host_vars/nas-a.yml
unifi_network_ip_reservation_enabled: true
unifi_network_ip_reservation_controller_url: https://192.0.2.1
unifi_network_ip_reservation_creds_op_item: example-unifi-login
unifi_network_ip_reservation_creds_op_vault: example-vault
unifi_network_ip_reservation_netbox_url: https://netbox.example.net
unifi_network_ip_reservation_netbox_creds_op_item: example-netbox-readonly
unifi_network_ip_reservation_netbox_creds_op_vault: example-vault
```

```yaml
- name: Push NetBox DHCP reservations to UniFi
  hosts: nas-a
  gather_facts: false
  roles:
    - geoffdavis.homelab.unifi_network_ip_reservation
```

Run it with `--check --diff` first and read the "would write" lines.

## Known gaps

- **No un-reserve path.** An address that leaves NetBox's `status=dhcp`
  set keeps its fixed IP on the controller. The controller has no marker
  that separates role-managed reservations from ones set by hand, so the
  role does not guess which to remove. Clear stale ones in the UI.
- **POST for a never-seen MAC is unproven.** Updating an existing known
  client is the tested path. Whether a POST for a MAC the controller has
  never observed pre-provisions a working reservation is not confirmed.
  Let the device connect once before adding its reservation, or test the
  POST on a disposable MAC.
- **`hostname` is collected but not sent.** The address's `dns_name` is
  read but the role does not set the client name.
- **One NetBox prefix lookup per address.** Fine for tens of
  reservations, slow for thousands.

## Failure modes

- **NetBox token rejected.** The first NetBox GET fails the run; an auth
  error is never treated as "no addresses".
- **Address without an interface or MAC, or prefix without a matching
  network.** Logged with a reason and skipped.
- **`meta.rc` other than `ok` on POST/PUT.** The run fails with the raw
  response.
- **No CSRF token after login.** The run fails with a `curl` command to
  inspect the login response headers.
