# netbox_status_gate

Skips hosts that NetBox doesn't expect to answer, before anything connects
to them.

With per-host execution and no `any_errors_fatal`, an unreachable host
doesn't abort a run; it fails loudly on its first connecting task, every
run. That buries real new failures among known-offline noise, for example a
whole site that is down. This gate ends the play for those hosts cleanly,
using the only signal available before connecting: the device `status` the
`netbox.netbox.nb_inventory` plugin puts in host vars.

- **Allowlist:** only `active` and `staged` are targeted. Any other or
  future status (`planned`, `failed`, `inventory`, `decommissioning`, …) is
  skipped, never targeted by accident.
- **`status.value`, not `status`:** the inventory plugin delivers status as
  NetBox's nested `{value, label}` dict, even with `plurals: false`.
- **No status, no skip:** hosts from a static inventory carry no `status`,
  so the gate leaves them alone instead of failing.

## Usage

Import it from `pre_tasks`, and keep `gather_facts: false`: the implicit
fact gathering runs before `pre_tasks` and would connect to a host the gate
is about to skip. If the play needs facts, gather them with
`ansible.builtin.setup` in a task after the gate.

```yaml
- name: Something on NetBox-sourced hosts
  hosts: appliances
  gather_facts: false
  pre_tasks:
    - name: NetBox reachability gate
      ansible.builtin.import_role:
        name: geoffdavis.homelab.netbox_status_gate
  roles:
    - some_role
```
