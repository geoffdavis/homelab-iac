# unifi_network_dns_record

Keeps static DNS records on a UniFi Network controller in sync with a
desired list. The list comes either from inventory (`static` source) or
from the NetBox `netbox-dns` plugin (`netbox` source). Typical use is a
stable alias such as `syslog.home.example.net` whose target can move
without reconfiguring every client.

## How it works

Every task runs on the control node (`delegate_to: localhost`). The role
never connects to the inventory host.

1. Asserts the required settings, that the source is `static` or `netbox`,
   and (for `static`) the shape of the records list.
2. Reads the controller login from 1Password and logs in with
   `POST /api/auth/login`, keeping the session cookie and the
   `X-CSRF-Token` response header for every later call.
3. Lists the site's static DNS records once.
4. Builds the desired list (see "Sources"), then reconciles each record.
5. Logs out (best effort; a failed logout is ignored).

Static DNS lives under the v2 API:

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/proxy/network/v2/api/site/<site>/static-dns` | List records |
| `POST` | `/proxy/network/v2/api/site/<site>/static-dns` | Create |
| `PUT` | `/proxy/network/v2/api/site/<site>/static-dns/<_id>` | Update (body includes `_id`) |
| `DELETE` | `/proxy/network/v2/api/site/<site>/static-dns/<_id>` | Delete |

Two v2 differences from the v1 `rest/` endpoints: the list is a bare JSON
array, not a `{data: [...]}` envelope; and there is no `meta.rc`. The role
treats a returned `_id` as success for POST/PUT and HTTP 200 for DELETE.

Records are matched by `key` + `record_type`, since one name can carry
records of several types. A matched record is compared on `value` and
`enabled`; other server-side fields (`ttl`, ...) are ignored. A write
happens only on drift, so a second run reports no changes.

`--check`: the controller and NetBox GETs still run, orphans are logged,
and a debug task prints current vs desired per record. The
POST/PUT/DELETE calls are skipped.

## Sources

**`static`** (default): the desired list is `unifi_network_dns_record_records`
as written. Only listed records are touched; an entry with `state: absent`
is the only way to delete.

**`netbox`**: the desired list (set A) comes from `netbox-dns` `Record`
objects:

1. Resolves the zone named `unifi_network_dns_record_managed_zone_suffix`
   to an id (`GET /api/plugins/netbox-dns/zones/?name=<zone>`) and fails
   unless exactly one zone matches.
2. Pages through `GET <records_endpoint>?zone_id=<id>&limit=<n>`,
   following `next` up to `unifi_network_dns_record_netbox_max_pages`.
3. Transforms with the `geoffdavis.homelab.netbox_dns_records_to_udm`
   filter: `fqdn` (trailing dot stripped) becomes `key`, `type` becomes
   `record_type`, `value` loses any trailing dot, `enabled` is
   `status == "active"`. Zone bookkeeping records (`managed: true`, the
   SOA and apex NS) are skipped.

Set B is the controller's current records. Both sets are filtered to the
managed zone (dot-aware suffix match), and names owned by external-dns are
removed from both before comparing. A name is external-dns-owned when a
TXT record's value contains `unifi_network_dns_record_external_dns_heritage_marker`;
the TXT registry record itself is excluded too. Records in B but not in A
are logged as orphans and **never deleted**. Remove them by hand if they
are stale.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `unifi_network_dns_record_enabled` | `false` | Opt-in per host |
| `unifi_network_dns_record_controller_url` | required when enabled | Controller base URL, no trailing slash |
| `unifi_network_dns_record_creds_op_item` | required when enabled | 1Password item with the controller login |
| `unifi_network_dns_record_creds_op_vault` | required when enabled | Vault holding that item |
| `unifi_network_dns_record_creds_username_field` / `_password_field` | `username` / `password` | Field names in that item |
| `unifi_network_dns_record_validate_certs` | `false` | The controller ships a self-signed certificate |
| `unifi_network_dns_record_site` | `default` | Site identifier as used in API paths |
| `unifi_network_dns_record_source` | `static` | `static` or `netbox` |
| `unifi_network_dns_record_records` | `[]` | Desired records (`static`); must be non-empty |
| `unifi_network_dns_record_netbox_url` | required when enabled with `netbox` | NetBox base URL |
| `unifi_network_dns_record_netbox_host_header` | required when enabled with `netbox` | `Host` header sent to NetBox |
| `unifi_network_dns_record_netbox_token_op_item` | required when enabled with `netbox` | 1Password item with a NetBox API token |
| `unifi_network_dns_record_netbox_token_op_vault` | required when enabled with `netbox` | Vault holding that item |
| `unifi_network_dns_record_netbox_token_op_field` | `token` | Field holding the token |
| `unifi_network_dns_record_netbox_validate_certs` | `true` | NetBox certificate validation |
| `unifi_network_dns_record_netbox_records_endpoint` | `/api/plugins/netbox-dns/records/` | Record list endpoint |
| `unifi_network_dns_record_netbox_page_limit` / `_max_pages` | `200` / `20` | Pagination bounds |
| `unifi_network_dns_record_managed_zone_suffix` | required when enabled with `netbox` | Zone to read from NetBox and to scope set B |
| `unifi_network_dns_record_external_dns_heritage_marker` | `heritage=external-dns` | TXT value marking external-dns ownership |

Each `static` record entry: `record_type` (`A`, `AAAA`, `CNAME`, `MX`,
`TXT`, ...), `key` (FQDN), `value`, all required; `enabled` (default
`true`); `state` (`present` or `absent`, default `present`).

## Credentials

- **Controller:** a 1Password item named by
  `unifi_network_dns_record_creds_op_item` in vault
  `unifi_network_dns_record_creds_op_vault`, with `username` and
  `password` fields. A local UniFi "Limited Admin" account scoped to the
  site is enough.
- **NetBox (`netbox` source):** the item named by
  `unifi_network_dns_record_netbox_token_op_item` in vault
  `unifi_network_dns_record_netbox_token_op_vault`, field `token`. It is
  sent as `Authorization: Bearer <token>`. A read-only token that can read
  `netbox_dns` objects is enough; the role never writes to NetBox.

## Example

```yaml
# host_vars/nas-a.yml — static source
unifi_network_dns_record_enabled: true
unifi_network_dns_record_controller_url: https://192.0.2.1
unifi_network_dns_record_creds_op_item: example-unifi-login
unifi_network_dns_record_creds_op_vault: example-vault
unifi_network_dns_record_records:
  - record_type: CNAME
    key: syslog.home.example.net
    value: nas-a.home.example.net
```

```yaml
# host_vars/nas-a.yml — netbox source
unifi_network_dns_record_source: netbox
unifi_network_dns_record_netbox_url: https://netbox.example.net
unifi_network_dns_record_netbox_host_header: netbox.example.net
unifi_network_dns_record_netbox_token_op_item: example-netbox-readonly
unifi_network_dns_record_netbox_token_op_vault: example-vault
unifi_network_dns_record_managed_zone_suffix: home.example.net
```

```yaml
- name: Reconcile UniFi static DNS
  hosts: nas-a
  gather_facts: false
  roles:
    - geoffdavis.homelab.unifi_network_dns_record
```

## Failure modes

- **Zone lookup returns zero or several zones.** The run fails; check that
  the zone exists in `netbox-dns` and the name matches exactly.
- **Pagination hits the page cap.** The run fails rather than act on a
  partial list; raise `unifi_network_dns_record_netbox_max_pages`.
- **POST/PUT response without `_id`.** The run fails with the raw response.
- **No CSRF token after login.** The run fails with a `curl` command to
  inspect the login response headers.
- **Unknown record on `state: absent`.** No-op, not an error.
