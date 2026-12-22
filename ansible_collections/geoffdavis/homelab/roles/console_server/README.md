# console_server

An Opengear-style serial console server on a Debian host. conserver owns
each serial port and logs it continuously, ttyd puts each console in a
browser, and nginx fronts the browser terminals with Authelia SSO plus a
local break-glass login that works when the identity provider is down.
Users who are members of a FreeIPA group can also ssh in and run
`console <name>`.

```
browser ──https:443──▶ nginx ──auth_request──▶ Authelia
   │                     │   └─ Authelia unreachable ─▶ 302 to :8443
   └──https:8443─▶ nginx (basic auth, local break-glass account)
                         │
                         └─ /<name>/ ──unix socket──▶ ttyd@<name> ──▶ console <name>
ssh (IPA user, HBAC) ──────────────────────────────────────────────▶ console <name>
                                                                          │
                                      conserver (loopback, logs every byte) ──▶ /dev/serial/by-id/…
```

## How it works

### FreeIPA objects

The host must already be enrolled: run
[`freeipa_client`](../freeipa_client/README.md) first in the same play. That
role joins the realm and owns the HBAC rule letting the console group onto
console servers (point it at a host group the console servers join). This
role checks for `/etc/ipa/default.conf` and stops if it is missing. Then,
from the host itself, it ensures the IPA group (`console_server_ipa_group`,
members added without removing others) and an `HTTP/<fqdn>` service
principal (created with `force`, so the name need not resolve in IPA's DNS).

### conserver

Each entry of `console_server_consoles` becomes a conserver console on its
`/dev/serial/by-id` (or `by-path`) device, logged to
`/var/log/conserver/<name>.log` whether or not anyone is attached. conserver
listens on loopback only (`/etc/conserver/server.local`, `-p 3109`) and
trusts loopback clients read-write; who may be on the host is FreeIPA's
decision. Its `conservr` user is added to `dialout` and `plugdev`.

### ttyd, nginx and Authelia

ttyd is installed from upstream's static release, pinned by version and
SHA-256. One `ttyd@<name>` unit per console runs `console <name>` as the
unprivileged `console-web` account on a UNIX socket only nginx can reach;
units for consoles removed from the list are stopped and disabled. nginx
serves a port list at `/` and each console at `/<name>/`. On `:443` every
request goes through Authelia's `/api/authz/auth-request` endpoint at
`console_server_authelia_url`; unauthenticated users are redirected to the
portal. Access is logged with the user to
`/var/log/nginx/console-server.log`.

### TLS

`ipa-getcert` requests a certificate for `HTTP/<fqdn>` from the IPA CA into
`/etc/ssl/console-server/`; certmonger renews it and reloads nginx.
Browsers must trust the IPA CA.

### Break-glass and fallback

A second nginx server on `console_server_breakglass_port` (default `8443`)
takes HTTP basic auth for `console_server_breakglass_user` (default
`console`), whose bcrypt hash is generated from a 1Password item. It needs
no identity provider. If the auth subrequest on `:443` fails outright
(Authelia unreachable or broken), nginx sends the browser to the
break-glass port instead of showing an error.

nginx resolves the Authelia URL per request (`resolver` with
`console_server_resolvers`), not when it loads its config. Otherwise a name
that doesn't resolve at boot stops nginx from starting at all, break-glass
included; this way a failed lookup is just another Authelia outage. A
systemd drop-in also restarts nginx whenever it fails
(`Restart=on-failure`, no start limit).

## Variables

| Variable | Default | Description |
| --- | --- | --- |
| `console_server_consoles` | **required** | List of `{name, channel, device, baud?}`. `name`: `[a-z0-9-]`, used as console, unit and URL path. `device`: `/dev/serial/by-id/…` or `by-path`. |
| `console_server_baud` | `115200` | Baud rate when a console sets none. |
| `console_server_fqdn` | `{{ ansible_host }}` | Browser name, certificate subject and HTTP service principal; keep it equal to the host's IPA name. Must sit under Authelia's session cookie domain. |
| `console_server_ipa_admin_password` | **required** | IPA admin password, resolved once per play (the value `freeipa_client` gets). |
| `console_server_ipa_group` | `console-users` | IPA group allowed on the host. |
| `console_server_ipa_group_members` | `[]` | Users added to the group. |
| `console_server_ttyd_version` / `_sha256` | `1.7.7` / pinned | ttyd release and its checksum. |
| `console_server_authelia_url` | **required** | Authelia portal URL. |
| `console_server_resolvers` | host's IPv4 nameservers | DNS servers for the per-request Authelia lookup. Needs gathered facts, or set it. |
| `console_server_breakglass_port` | `8443` | Break-glass HTTPS port. |
| `console_server_breakglass_user` | `console` | Break-glass basic-auth user. |
| `console_server_breakglass_op_item` / `_op_vault` | **required** | 1Password item and vault holding the break-glass password. |

## Prerequisites (not done by this role)

- **An Authelia access rule** for `console_server_fqdn` restricting it to
  the IPA group. Without one, Authelia's default policy decides, and that
  may let any authenticated user in.
- The host is enrolled in FreeIPA (`freeipa_client`), with an HBAC rule
  for the console group.
- The break-glass 1Password item exists, and the controller can read it
  with `op` (the `community.general.onepassword` lookup).
- Collections `community.general` and `freeipa.ansible_freeipa` on the
  controller.

## Usage

```yaml
- hosts: console_servers
  become: true
  pre_tasks:
    - name: Read the IPA admin password once
      ansible.builtin.set_fact:
        ipa_admin_password: "{{ lookup('community.general.onepassword', 'ipa-admin', field='password', vault='Infrastructure') }}"
      no_log: true
  roles:
    - role: geoffdavis.homelab.freeipa_client
      vars:
        freeipa_client_admin_password: "{{ ipa_admin_password }}"
    - role: geoffdavis.homelab.console_server
      vars:
        console_server_ipa_admin_password: "{{ ipa_admin_password }}"
```

```yaml
# host_vars/console-a.yml
console_server_fqdn: console-a.example.net
freeipa_client_hostname: console-a.example.net
freeipa_client_domain: ipa.example.net
freeipa_client_realm: IPA.EXAMPLE.NET
freeipa_client_servers: [ipa-a.ipa.example.net]
freeipa_client_hostgroups:
  - name: console-servers
freeipa_client_hbac_rules:
  - name: allow_console_users_on_console_servers
    groups: [console-users]
    hostgroups: [console-servers]
console_server_ipa_group_members: [alice]
console_server_authelia_url: https://auth.example.net
console_server_breakglass_op_vault: Infrastructure
console_server_breakglass_op_item: console-a-breakglass
console_server_consoles:
  - name: node-1
    channel: "A"
    device: /dev/serial/by-id/usb-FTDI_Quad_RS232-HS-if00-port0
  - name: switch-1
    channel: "B"
    device: /dev/serial/by-id/usb-FTDI_Quad_RS232-HS-if01-port0
    baud: 9600
```

Then: `https://console-a.example.net/`, or
`ssh -t console-a.example.net console node-1`. In a console, `Ctrl-E c ?`
lists commands, `Ctrl-E c .` detaches and `Ctrl-E c l 0` sends BREAK.

## Failure modes

- **Every visitor lands on break-glass**: the auth subrequest is failing.
  Check Authelia is reachable from the host and its certificate chain
  verifies against the system CA bundle (the role sets
  `proxy_ssl_verify_depth 3`; nginx's default of 1 rejects common chains).
- **Terminal connects then drops at once**: ttyd's `--check-origin`
  compares `Origin` with `Host`; the role proxies `$http_host` so the port
  survives. A proxy in front that rewrites `Host` breaks this.
- **conserver will not start**: `server.local` replaces the package's
  `OPTS`, so it must keep `-p 3109`; every console needs a `master`
  (set by `default *`).
- **No or expired certificate**: certmonger cannot reach the IPA CA
  (`getcert list` shows `CA_UNREACHABLE`); fix the CA, certmonger retries.
- **Enrolment hangs**: an unreachable server in `console_server_ipa_servers`
  adds a timeout to every attempt.
- **Role refuses to start**: a console name is not `[a-z0-9-]`, or a device
  is a `ttyUSBn` path, which renumbers across reboots.
- A local account with the same name as an IPA user takes precedence for
  ssh; web logins always go through Authelia.
