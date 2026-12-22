# freeipa_client

Joins a Debian-family host to a FreeIPA realm and gives it its realm-side
access: the IPA host groups it belongs to and the HBAC rules for them.

## What it does

1. **Join.** Runs `freeipa.ansible_freeipa.ipaclient` as the `admin`
   principal. That role installs `freeipa-client`, detects a host that is
   already enrolled and leaves it alone, and passes the password to its
   own modules, never on a command line. Defaults here: home directories
   created at first login, time sync left alone (`systemd-timesyncd`), no
   DNS updates. The join also sets the system hostname to
   `freeipa_client_hostname`.
2. **Host groups.** Ensures each group in `freeipa_client_hostgroups` and
   adds the host to it without removing other members.
3. **HBAC rules.** Ensures each rule in `freeipa_client_hbac_rules`, and the
   user groups and host groups it names (created empty if missing). Rules
   point at host groups, so a new host is covered by joining its group;
   no host ever edits a rule's host list.
4. **Shadowed users.** Fails if a local account (uid 1000–59999 in
   `/etc/passwd`) has the same name as a realm user. With nsswitch
   `files sss` the local account wins the name lookup, so the realm user
   can't log in as themselves.

In check mode the join is only reported (enrolled or would join):
`ipaclient` can't run in check mode on ansible-core 2.19+.

Steps 2–4 run from the host itself (`ipaapi_context: client`), so they need
an enrolled host: in check mode before the first join they are skipped.

## Variables

| Variable | Default | |
|---|---|---|
| `freeipa_client_domain` | **required** | FreeIPA DNS domain. |
| `freeipa_client_realm` | **required** | Kerberos realm. |
| `freeipa_client_servers` | **required** | IPA servers to enrol against; list only ones that answer. |
| `freeipa_client_admin_password` | **required** | IPA `admin` password. Resolve it once per play (see Usage). |
| `freeipa_client_hostname` | FQDN fact | Name in the realm; also becomes the system hostname. |
| `freeipa_client_mkhomedir` | `true` | `pam_mkhomedir`. |
| `freeipa_client_no_ntp` | `true` | Leave time sync alone. |
| `freeipa_client_extra_packages` | `[]` | Packages realm users need, above all their login shells: sshd refuses a user whose shell is missing. |
| `freeipa_client_hostgroups` | `[]` | `{name, description}` host groups to join. |
| `freeipa_client_hbac_rules` | `[]` | `{name, description, groups, hostgroups, services}`; `services` defaults to `[sshd, login]`. |
| `freeipa_client_check_shadowed_users` | `true` | The local-account check above. |

## Requirements

- Collection `freeipa.ansible_freeipa` on the controller.
- The host can reach the IPA servers (Kerberos, LDAP and HTTPS).

## Usage

```yaml
- hosts: console_servers
  pre_tasks:
    # Resolve the secret once per play (from your secret store, via an
    # inventory variable); the role keeps the value for all its tasks.
    - name: Read the IPA admin password
      ansible.builtin.set_fact:
        ipa_admin_password: "{{ secret_ipa_admin_password }}"
      no_log: true
  roles:
    - role: geoffdavis.homelab.freeipa_client
      vars:
        freeipa_client_domain: ipa.example.net
        freeipa_client_realm: IPA.EXAMPLE.NET
        freeipa_client_servers: [ipa-a.ipa.example.net]
        freeipa_client_admin_password: "{{ ipa_admin_password }}"
        freeipa_client_hostgroups:
          - name: console-servers
        freeipa_client_hbac_rules:
          - name: allow_console_users_on_console_servers
            groups: [console-users]
            hostgroups: [console-servers]
```
