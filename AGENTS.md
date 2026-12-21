# Agent notes for homelab-iac

This repository is **public**. Read this before adding anything.

The contract with the private instance repository (what goes where, the
role interface, pinning, the two-step change flow, moving a role in) is
[docs/contract.md](docs/contract.md). Follow it; update it when it changes.

## Nothing instance-specific

Never commit a value that identifies a particular network or account:

- RFC 1918 or CGNAT/overlay (100.64/10) addresses, MAC addresses
- internal DNS zones or overlay peer FQDNs
- 1Password vault or item names and secret references
- sops recipients, cloud account IDs, bucket names, state backends

Bare hostnames are fine. Examples use RFC 5737/3849 documentation addresses
and `example.net`. `.gitleaks.toml` catches most of this; it is a backstop,
not permission to rely on it.

## Roles

- Instance values never go in `defaults/`. Each becomes a required variable
  in `meta/argument_specs.yml` (no default, with a description) or a neutral
  default on a documentation address.
- Tests move with their role, with fixtures rewritten onto documentation
  addresses.
- A role moved here from the private repo is only done when running it from
  this collection against the private inventory with `--check --diff` shows
  an empty diff.

## CI

- GitHub-hosted runners only. Never add a self-hosted runner, a
  `pull_request_target` trigger or a repository secret: fork pull requests
  must not reach anything private.
- Every action is pinned to a full commit SHA with the version as a comment;
  Renovate keeps them current.

## Commits

- Run `pre-commit run --all-files` before committing; never `--no-verify`.
- Squash-merge only. Refresh a stale branch by merging `main` in, never by
  force-pushing.
