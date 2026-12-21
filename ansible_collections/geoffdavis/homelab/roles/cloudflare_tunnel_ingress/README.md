# cloudflare_tunnel_ingress

Keeps a host's Cloudflare Tunnel ingress rules in sync with what the host
actually serves, declared per host in inventory. It owns only the
steady-state `config.ingress` list: creating a tunnel, its DNS records,
Access apps and tokens is outside it.

## What it does

Every task delegates to localhost, because the ingress lives at Cloudflare's
edge, not on the host. The role never connects to the host, so it can manage
hosts that are never SSH targets.

1. Fetches the Cloudflare API token from 1Password once per play
   (`run_once`; the fact reaches every host in the batch, so one prompt per
   run, not one per host).
2. Looks up the tunnel by name (default `inventory_hostname`) and asserts
   exactly one active match.
3. GETs the current ingress and warp-routing config.
4. Builds the desired ingress: `cloudflare_tunnel_ingress_rules` with the
   catchall appended last.
5. Shows the diff, and PUTs **only on drift**, preserving `warp-routing`.
6. Re-GETs and asserts the new ingress took effect (skipped in `--check`).

`--check` is a real dry run: the GETs run, the diff is shown, nothing is
written.

## Variables

See `meta/argument_specs.yml` for the full list.

| Variable | Default | Purpose |
| --- | --- | --- |
| `cloudflare_tunnel_ingress_enabled` | `false` | Opt-in per host |
| `cloudflare_tunnel_ingress_account_id` | **required** | Account that owns the tunnels |
| `cloudflare_tunnel_ingress_token_op_item` | **required** | 1Password item with the API token |
| `cloudflare_tunnel_ingress_token_op_vault` | **required** | Its vault |
| `cloudflare_tunnel_ingress_token_op_field` | `credential` | Field holding the token |
| `cloudflare_tunnel_ingress_rules` | `[]` | Ordered rules before the catchall; first match wins |
| `cloudflare_tunnel_ingress_tunnel_name` | `inventory_hostname` | Tunnel to manage |
| `cloudflare_tunnel_ingress_catchall` | `{service: http_status:404}` | Appended last |
| `cloudflare_tunnel_ingress_require_real_upstream` | `true` | Refuse a catchall-only ingress |

The token needs Cloudflare Tunnel read and edit on the account. A token
without *User > API Tokens > Read* is reported invalid by
`/user/tokens/verify` while working fine for tunnels, so test it against a
tunnel GET, not the verify endpoint.

## Example

```yaml
# host_vars/nas-a.yml
cloudflare_tunnel_ingress_enabled: true
cloudflare_tunnel_ingress_rules:
  - hostname: ssh-nas-a.example.net
    service: tcp://localhost:22
  - hostname: nas-a.example.net
    service: https://localhost:443
    originRequest:
      noTLSVerify: true
```

```yaml
- name: Reconcile Cloudflare Tunnel ingress rules
  hosts: cloudflare_tunnels
  gather_facts: false
  roles:
    - geoffdavis.homelab.cloudflare_tunnel_ingress
```

## Safety guards

- **No rules, no PUT.** An enabled host with an empty rules list fails
  instead of shrinking the tunnel to the catchall.
- **A real upstream is required** (`cloudflare_tunnel_ingress_require_real_upstream`):
  rules whose services are all `http_status:*` are refused unless you turn
  the guard off to retire a tunnel.
- **Exactly one tunnel must match** the name; zero or several fail with
  instructions for each case.
- **warp-routing is preserved** from the current config on every PUT.
