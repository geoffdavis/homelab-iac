# geoffdavis.homelab

Ansible collection for a small multi-site homelab. Every role is
inventory-agnostic: anything that identifies a particular network (addresses,
hostnames' domains, vault items) is a required variable, declared with a
description in the role's `meta/argument_specs.yml`, and supplied by the
consuming repository's inventory.

The collection is empty while roles move in from the private instance
repository one at a time. See [the repository README](../../../README.md).

## Install

Not published to Galaxy. Pin a full commit SHA from a git source:

```yaml
# collections/requirements.yml
collections:
  - name: https://github.com/geoffdavis/homelab-iac.git#ansible_collections/geoffdavis/homelab
    type: git
    version: <full commit sha>
```

## Layout

| Path | Contents |
|---|---|
| `roles/` | Roles, each with `meta/argument_specs.yml` |
| `playbooks/` | Generic playbooks, run as `geoffdavis.homelab.<name>` |
| `plugins/filter/` | Filter plugins shared by several roles |
| `tests/unit/` | Unit tests, with fixtures on documentation addresses |
