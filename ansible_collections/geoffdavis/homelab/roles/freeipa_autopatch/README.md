# freeipa_autopatch

Makes FreeIPA replica VMs (Rocky Linux / RHEL family) self-patch between full
rebuilds. Runs **on the VMs**, not on the hypervisor that hosts them.

## Why

The replicas are treated as cattle: major upgrades replace a replica every few
years rather than patching in place. That covers major versions but leaves a gap for routine **security patching**
(kernel/glibc/openssl CVEs) and for keeping the **netbird** client current. This
role closes that gap.

## What it does

1. **dnf-automatic, security-only.** Installs `dnf-automatic`, writes
   `/etc/dnf/automatic.conf` with `upgrade_type = security` +
   `apply_updates = yes`, and pins `dnf-automatic.timer` (drop-in) to run
   before the reboot windows (default 02:00).
2. **Daily netbird upgrade.** netbird's RPM repo carries no security
   updateinfo, so security-only dnf-automatic skips it. A dedicated
   `freeipa-netbird-update.timer` runs `dnf -y upgrade netbird` daily and
   restarts the daemon **only if the package actually changed** (a netbird
   restart briefly blips the `wt0` overlay → a few seconds of replication /
   Kerberos pause).
3. **Staggered post-patch reboot.** `freeipa-autoreboot.timer` runs
   `needs-restarting -r` (from `dnf-utils`) and reboots **only when a reboot is
   actually required**. Otherwise, if any IPA-stack package (tomcat, pki-*,
   java-*, httpd, 389-ds, krb5, bind, ipa-*, sssd, certmonger) was installed
   after `pki-tomcatd` last started, it runs `ipactl restart` instead: a
   tomcat9 update under a running Dogtag once left a CA renewal master
   answering 404 for three weeks, and nothing restarted it.
   Windows are staggered per site so the mesh never loses two replicas at
   once: `base_hour` + the site's offset, at `reboot_minute`, with
   `RandomizedDelaySec` jitter on top.

The role is re-runnable and idempotent: it converges existing VMs, whatever
patching baseline their image shipped with, and adds the netbird and
staggered-reboot timers on top.

## Usage

```yaml
- name: Configure self-patching on the FreeIPA replicas
  hosts: ipa_replicas
  become: true
  gather_facts: false
  roles:
    - geoffdavis.homelab.freeipa_autopatch
```

Run it as part of replica bring-up, after the replica is installed.

## Variables

All optional, but set the two site variables whenever there is more than one
replica. See [`defaults/main.yml`](defaults/main.yml) and
[`meta/argument_specs.yml`](meta/argument_specs.yml). Highlights:

| Var | Default | Notes |
|---|---|---|
| `freeipa_autopatch_security_enabled` | `true` | dnf-automatic security patching |
| `freeipa_autopatch_security_oncalendar` | `*-*-* 02:00:00` | keep before reboot windows |
| `freeipa_autopatch_netbird_enabled` | `true` | daily netbird upgrade |
| `freeipa_autopatch_netbird_oncalendar` | `*-*-* 03:00:00` | |
| `freeipa_autopatch_reboot_enabled` | `true` | staggered post-patch reboot |
| `freeipa_autopatch_site` | `""` | this replica's site code |
| `freeipa_autopatch_reboot_base_hour` | `4` | window = base + per-site offset |
| `freeipa_autopatch_reboot_minute` | `30` | |
| `freeipa_autopatch_reboot_site_offset_hours` | `{}` | hour offset per site code |
| `freeipa_autopatch_reboot_oncalendar` | `""` | full override; bypasses the computation |
| `freeipa_autopatch_randomized_delay` | `20m` | jitter on every timer |

For example, three sites rebooting at 04:30, 05:30 and 06:30:

```yaml
# group_vars for the replicas
freeipa_autopatch_site: "{{ site }}"
freeipa_autopatch_reboot_site_offset_hours:
  site-a: 0
  site-b: 1
  site-c: 2
```

A site not present in the offset map falls back to offset 0. Set
`freeipa_autopatch_reboot_oncalendar` explicitly for it, or add it to the map.
