# The public/private contract

homelab-iac is the public half of a pair. The private half is an **instance
repository** (for this author, `home-iac`) that holds the inventory,
credentials and workflows, and consumes this repository by commit. This
document is the contract between the two. The instance repository keeps a
short pointer to it in its own agent notes; this file is the authority.

The shape is the same as a public nix module library consumed by a private
fleet of host configs: code is public, data and operations are private.

## What lives where

| homelab-iac (public) | Instance repository (private) |
|---|---|
| Roles, with `meta/argument_specs.yml` | Inventory, `group_vars`, `host_vars`, NetBox config contexts |
| Generic playbooks | Playbooks that bind roles to inventory groups, gates and schedules |
| Filter plugins and their unit tests (documentation-address fixtures) | Tests against real inventory |
| OpenTofu modules | OpenTofu environments, state, provider credentials |
| Generic design docs | Instance appendices: hosts, windows, addresses, which host has which quirk |
| Lint and unit-test CI on GitHub-hosted runners | Every workflow on a self-hosted runner or holding a credential |

Secrets live in neither repository. The instance repository references them
(password manager, sops, CI secrets) and injects them at run time.

## The interface is `argument_specs`

- Each role's `meta/argument_specs.yml` is its public API. Every input is
  declared there with a type and a description.
- **Instance values never get a default here.** Anything that identifies a
  network or account is either a required option (no default) or defaults to
  something neutral: an empty map or list, an empty string, a documentation
  address (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`,
  `2001:db8::/32`) or `example.net`.
- Instance values reach a role only through the consumer's inventory.
- A role must not read a variable it does not declare. Where a role needs an
  inventory-wide fact such as a site code, it declares its own option and
  the consumer maps it (`freeipa_autopatch_site: "{{ site }}"`).
- Renaming or removing an option, or changing what an existing value means,
  is a **breaking change** (see below).

## How the consumer pins this repository

1. **Full commit SHA, git source.** In the consumer's
   `collections/requirements.yml`:

   ```yaml
   - name: https://github.com/geoffdavis/homelab-iac.git#ansible_collections/geoffdavis/homelab
     type: git
     version: <full 40-character sha>
   ```

   Never a branch or tag. OpenTofu modules are pinned the same way:
   `git::https://github.com/geoffdavis/homelab-iac.git//tofu/modules/<name>?ref=<sha>`.
2. **Install with `--force`.** `galaxy.yml`'s version is not bumped for every
   change, and `ansible-galaxy collection install` skips a collection whose
   installed version matches, even when the pinned SHA moved. Every install
   in the consumer (CI, task runner, docs) uses `--force`.
3. **The pin must be on `main` here.** The consumer's CI fails if the pinned
   SHA is not an ancestor of homelab-iac's `main`. A branch commit is never
   pinned, even while testing; test from a local path instead (below).
4. **Bump with a task, not by hand.** The consumer's `task update:homelab`
   moves the pin to the tip of `main` and puts the commit subjects in between
   into the bump commit's body, so the consumer's history says what changed.

## Changing a role: two steps

1. **Here:** a PR to homelab-iac. CI (pre-commit, gitleaks, ansible-test
   sanity) must pass. Record option additions, renames and removals in the
   collection's `CHANGELOG.md`. Merge.
2. **In the consumer:** `task update:homelab`, plus any inventory changes the
   new version needs, in one PR. Verify with `--check --diff` against the
   real inventory before merging.

**Breaking changes** ship with their consumer change in the same bump: the
consumer PR that moves the pin also renames the variables. For a role with
more than one consumer, add the new option alongside the old one first and
remove the old one in a later change.

**Testing an unmerged change** against the real inventory: install the
working tree over the pinned copy, run `--check --diff`, then reinstall the
pin.

```sh
ansible-galaxy collection install --force ../homelab-iac/ansible_collections/geoffdavis/homelab
# ... ansible-playbook ... --check --diff
ansible-galaxy collection install --force -r collections/requirements.yml
```

## Moving a role from the instance repository

1. Copy the role here. Move instance values out of `defaults/` and into
   options per the interface rules above; rewrite test fixtures onto
   documentation addresses; split the README so only the mechanism comes
   here.
2. Pass this repository's CI, including ansible-lint's `production` profile
   and the gitleaks rules. Merge.
3. In the consumer: bump the pin, set the options the role now requires in
   inventory, and point playbooks at `geoffdavis.homelab.<role>`.
4. **Gate:** `--check --diff` from the collection against the real inventory
   shows no changes, or only the changes the PR lists as intended. Keep
   rendered files byte-identical by default, so the diff stays empty and
   anything in it is a surprise. When a move deliberately changes deployed
   output (scrubbing instance details from a deployed comment, or fixing a
   bug found along the way), list each change in the PR, and the gate's
   diff must show exactly those and nothing else.
5. Delete the consumer's local copy of the role in the same PR.

## Security boundary

- CI here runs on GitHub-hosted runners only, with a read-only token and no
  repository secrets. No self-hosted runner, no `pull_request_target`.
  Pull requests from forks need approval before any workflow runs.
- `.gitleaks.toml` blocks private and overlay addresses, internal DNS names,
  MAC addresses and password-manager references, in pre-commit and in CI.
- Nothing here runs against real hosts. Applying a role is always the
  consumer's job, with the consumer's credentials, on the consumer's
  runners.
