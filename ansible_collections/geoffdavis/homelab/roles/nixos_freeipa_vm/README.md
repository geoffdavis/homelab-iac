# nixos_freeipa_vm

Provisions a Rocky Linux 10 libvirt/KVM VM on a **NixOS** host as the
carrier for a FreeIPA replica. Stops at "the VM is up, netbird-connected,
packages installed". The actual `ipa-replica-install` runs separately
(for example with `freeipa.ansible_freeipa`'s `ipareplica` role), targeting
the VM directly.

The role drives libvirt directly — it shells out to `virsh` / `qemu-img` /
`zfs` over SSH; the host's libvirtd/OVMF/zfs come from its own NixOS
configuration (`virtualisation.libvirtd`, ZFS). Task flow: preflight →
provision → wait_reachable.

## What this role does

1. **Preflight** — assert the target actually runs NixOS (guards hosts
   that sit in the targeted group but aren't converted yet), assert
   the operator pinned `nixos_freeipa_vm_image_sha256`, assert libvirtd is
   active and `virsh`/`qemu-img` runnable, ensure the libvirt NAT network
   is active + autostarted, ensure the image-cache dataset exists and
   resolve its real ZFS mountpoint (no `/mnt/<pool>` assumption), and
   fetch the netbird setup key + operator SSH pubkey from 1Password.
2. **Provision** — probe `virsh domstate`; if the domain is absent:
   download the Rocky 10 GenericCloud qcow2 to the image-cache dir
   (sha256-verified, idempotent), render the cloud-init template
   (`templates/cloud-init-userdata.yaml.j2`), build the NoCloud seed ISO on
   the controller (`files/build_seed_iso.py`, pycdlib), copy it over,
   `zfs create` the
   `<pool>/vms` parent + sparse 30G zvol, `qemu-img convert` the image
   onto the zvol, `virsh define` a rendered domain XML, `virsh autostart`,
   `virsh start`. If the domain exists: start it if shut off, else no-op.
3. **Wait reachable** — poll DNS for the netbird FQDN → wait for SSH →
   wait for `cloud-init status --wait`; then eject the seed CDROM media
   **live** (`virsh change-media --eject --live --config` — no stop/start
   cycle) and delete the ISO. On failure, fetch `/var/log/cloud-init.log`
   to the controller.

Cloud-init inside the VM installs netbird + freeipa-server packages,
registers the netbird peer, patches `/etc/hosts` to map the FQDN to the
overlay IP, and scrubs the one-use setup key.

## Networking: NAT + overlay, no LAN bridge

The domain's NIC attaches to libvirt's stock `default` NAT network.
That's deliberate and sufficient: the VM is a netbird peer
(`ipa-<site>-replica`) and FreeIPA binds the **overlay** IP
(pass `--ip-address=<overlay>` to the replica install; `/etc/hosts` maps
the FQDN to it), so every consumer — replication peers, IPA clients, the NAS
itself — reaches the replica over netbird, never over the LAN. NAT gives
the VM the outbound path it needs (dnf, netbird registration) with zero
host network surgery.

Bridging the VM onto the LAN (for overlay-less access) is a **deferred
bench task** — it needs hands on the box to validate the bridge without
losing remote access, and nothing requires it today.

## What this role does NOT do

- Install FreeIPA — run the replica install against the VM afterwards.
- Manage the host's libvirt/OVMF/zfs installation — that belongs to the
  host's NixOS configuration; preflight only asserts it's there.

## Variable namespacing

All inputs are `nixos_freeipa_vm_*`. Set the identity vars once in a group's
inventory, derived from the site or `inventory_hostname`.

## Required variables

| Var | Description | Example |
|---|---|---|
| `nixos_freeipa_vm_name` | VM/domain name (also zvol leaf name) | `ipa-a` |
| `nixos_freeipa_vm_server_fqdn` | FreeIPA realm FQDN for this replica | `ipa-a.ipa.example.net` |
| `nixos_freeipa_vm_netbird_peer_name` | Netbird peer name | `ipa-a-replica` |
| `nixos_freeipa_vm_op_vault` | 1Password vault holding the two items below | — |
| `nixos_freeipa_vm_netbird_setup_key_op_item` | 1P item with a one-off netbird setup key | — |
| `nixos_freeipa_vm_ssh_pubkey_op_item` | 1P item with the operator SSH pubkey | — |
| `nixos_freeipa_vm_image_sha256` | SHA256 of the Rocky 10 qcow2 (forces pinning) | `28628abf...` |

Netbird setup keys are single use: mint a fresh one-off key for each
bring-up, or `netbird up` fails inside the VM and the role times out at the
DNS wait (its failure message has the recovery steps).

## Optional variables (defaults in `defaults/main.yml`)

| Var | Default | Notes |
|---|---|---|
| `nixos_freeipa_vm_image_url` | Rocky 10 GenericCloud x86_64 qcow2 URL | Override only for a local mirror |
| `nixos_freeipa_vm_image_cache_dataset` | `iso` | Relative to pool; directory = the dataset's ZFS mountpoint |
| `nixos_freeipa_vm_vcpus` | `2` | |
| `nixos_freeipa_vm_memory` | `4GB` | IPA-docs minimum; rendered as MiB in the domain XML |
| `nixos_freeipa_vm_disk_size` | `30GB` | Rocky + IPA + logs; passed to `zfs create -V` as bytes |
| `nixos_freeipa_vm_pool` | `nvme` | ZFS pool name |
| `nixos_freeipa_vm_libvirt_network` | `default` | Stock NAT network (see networking section) |
| `nixos_freeipa_vm_netbird_management_url` | `https://api.netbird.io` | |
| `nixos_freeipa_vm_nic_mac` | `null` → deterministic | `00:a0:98:` + sha256(name)[:6] |
| `nixos_freeipa_vm_operator_debug_password` | `null` | Set from 1P per-host for a `virsh console` fallback |

## Usage

```yaml
- hosts: nixos_vm_hosts
  gather_facts: true   # preflight needs the distribution; provisioning uses the epoch
  any_errors_fatal: true
  roles:
    - role: geoffdavis.homelab.nixos_freeipa_vm
```

Run one host at a time (`--limit`). After the role completes, run the
FreeIPA replica install against the resulting VM, then close the
replication topology.

## Check mode

`--check` reads for real (virsh/zfs queries, DNS, `cloud-init status`) and
skips every change, so on a host whose VM already exists it reports what a
run would do. On a host where the image-cache dataset does not exist yet,
check mode stops at the mountpoint check (the dataset is only created in a
real run).

## Controller-side dependency: pycdlib

The NoCloud seed ISO is built on the ansible controller with
`files/build_seed_iso.py` (pure-Python pycdlib, which the controller's
Python must have, e.g. from your project's `uv`/venv dependencies).
Building controller-side avoids maintaining a nix-shell ISO toolchain on
the host.

**Run ansible-playbook from the environment that has pycdlib** (e.g. `uv
run ansible-playbook ...`); a bare/nix-profile `ansible-playbook` does NOT
see it, and the resulting failure is `no_log`-censored (the ISO payload
carries the netbird setup key), which makes it miserable to diagnose — this
bit a replica bring-up on 2026-07-06. If you must run
outside uv, export `PYTHONPATH` pointing at a site-packages containing
pycdlib (the nix-built ansible wrapper prepends its own interpreter dirs to
PATH, so PATH-based tricks alone may not reach the delegated `python3`
subprocess).
