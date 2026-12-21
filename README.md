# homelab-iac

Reusable infrastructure-as-code for a small multi-site homelab:

- **`ansible_collections/geoffdavis/homelab/`**, the `geoffdavis.homelab`
  Ansible collection: roles, playbooks and filter plugins.
- **`tofu/modules/`**: OpenTofu modules.
- **`docs/`**: generic design notes.

This is the public half of a public/private pair. It holds code only. The
inventory, OpenTofu environments, credentials and the workflows that run
against real hosts live in a private instance repository that pins this one
by commit SHA. The same split as a public nix module library and a private
fleet of host configs. **[docs/contract.md](docs/contract.md)** is the contract
between the two: what goes where, the role interface, pinning and the change
flow.

## What belongs here

| Here | In the private instance repo |
|---|---|
| Roles, playbooks, filter plugins | Inventory, `group_vars`/`host_vars` |
| OpenTofu modules | OpenTofu environments and state |
| Generic design docs | Host tables, maintenance windows, addresses |
| Lint and unit-test CI on GitHub-hosted runners | Anything on a self-hosted runner or holding a credential |

`.gitleaks.toml` enforces the boundary in pre-commit and in CI. It fails on
private and overlay addresses, internal DNS names, MAC addresses and
password-manager references, on top of gitleaks' default secret rules.
Examples use the documentation ranges (`192.0.2.0/24`, `198.51.100.0/24`,
`203.0.113.0/24`, `2001:db8::/32`) and `example.net`.

## Development

```sh
pre-commit install
pre-commit run --all-files
cd ansible_collections/geoffdavis/homelab && ansible-test sanity --venv
```

## Licence

MIT. See [LICENSE](LICENSE).
