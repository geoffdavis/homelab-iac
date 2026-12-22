# local_admin

A local administrator account for hosts whose people log in through a
directory (FreeIPA). Key-only ssh and passwordless sudo, so automation and
break-glass access keep working when the directory is unreachable, and no
person needs a local account that would hide their directory account.

## What it does

- Creates `local_admin_user` with no usable password (`*`: not a hash, so no
  password login, but not a locked account either).
- Replaces its `authorized_keys` with `local_admin_authorized_keys`.
- Drops `/etc/sudoers.d/050-<user>` granting `NOPASSWD: ALL`, checked with
  `visudo` before it is installed.

## Variables

| Variable | Default | |
|---|---|---|
| `local_admin_authorized_keys` | **required** | SSH public keys; the list is exclusive. |
| `local_admin_user` | `localadmin` | Choose a name no directory user has. |
| `local_admin_comment` | `Local administrator` | GECOS field. |

## Usage

```yaml
- hosts: pis
  roles:
    - role: geoffdavis.homelab.local_admin
      vars:
        local_admin_authorized_keys:
          - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleExampleExampleExampleExampleExample admin
```

Bootstrap: the first run has to connect as an existing account; point
`ansible_user` at `local_admin_user` afterwards.
