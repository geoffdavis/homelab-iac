# Changelog

## 0.1.0 (unreleased)

- Empty collection scaffold: metadata, CI, and the public-repo leak guard.
- Add `freeipa_autopatch`. New option `freeipa_autopatch_site` replaces the
  role's read of the inventory-wide `site` variable, and
  `freeipa_autopatch_reboot_site_offset_hours` now defaults to `{}`: set both
  in inventory.
- Add `console_server`. Now required, no longer defaulted to the author's
  values: the FreeIPA domain, realm and servers, the IPA admin and break-glass
  1Password items/vaults, and `console_server_authelia_url`;
  `console_server_ipa_group_members` defaults to `[]`. New collection
  dependency: `freeipa.ansible_freeipa`. Deployed comments and one index-page
  phrase no longer describe the author's deployment.
- Remove the `netbox_reservations` filter plugin (`udm_reservation_backfill_plan`,
  `udm_dhcp_range_plan`) and its tests. Its only user was a one-time
  UDM -> NetBox reservation backfill that is being retired rather than
  moved here.
- Add the five `unifi_network_*` roles (`dhcp_pxe`, `dns_record`,
  `firewall_group`, `ip_reservation`, `port_forward`), each with
  `meta/argument_specs.yml`. No longer defaulted to the author's values, and
  asserted for enabled hosts only: every role's `controller_url` and
  `creds_op_item`/`_op_vault`; `dns_record`'s `netbox_url`,
  `netbox_host_header`, `netbox_token_op_item`/`_op_vault` and
  `managed_zone_suffix`; `ip_reservation`'s `netbox_url` and
  `netbox_creds_op_item`/`_op_vault`. Internal `_udm_*` variables renamed to
  `<role>__*`. `unifi_network_dns_record`'s reconcile drift test moves to
  `tests/unit/roles/`.
- Add the NetBox filter plugins (`netbox_sync`: `netbox_dns_records_to_udm`,
  `dns_in_zone`, `dns_external_dns_owned_keys`, `dns_exclude_owned`,
  `dns_orphans`; `netbox_reservations`: `udm_reservation_backfill_plan`,
  `udm_dhcp_range_plan`) with their unit tests, on documentation addresses.
- Add `netbox_status_gate`, a role form of the shared NetBox status gate
  (previously a task file imported by playbooks). It reads the declared
  option `netbox_status_gate_status`, not the ambient `status`; map it in
  inventory (`"{{ status | default(none) }}"`).
- Add `freeipa_rsyslog` and `cloudflare_tunnel_ingress`. Both gain
  `meta/argument_specs.yml`. Now required, no longer defaulted to the
  author's values: `freeipa_rsyslog_target`,
  `cloudflare_tunnel_ingress_account_id`,
  `cloudflare_tunnel_ingress_token_op_item` and `_op_vault`.
  `cloudflare_tunnel_ingress` internal variables renamed `_cf_*` ->
  `cloudflare_tunnel_ingress__*`.
- Deployed files no longer name the repositories the roles came from
  (`ugreen-nas-compose`, `home-iac`, `nix-personal`, `truenas_freeipa_vm`);
  they name the collection role instead. Comment-only changes to
  `freeipa_metrics`, `freeipa_autopatch` and `zigbee_sniffer_display` output.
- Add `debian_autopatch`, `freeipa_metrics`, `zigbee_sniffer_capture`,
  `zigbee_sniffer_display` and `zigbee_sniffer_wifi`.
  `zigbee_sniffer_capture_zshark_user` no longer defaults to the author's
  account and is now required. `freeipa_metrics` gains an
  `argument_specs.yml`. Internal variables of the display and Wi-Fi roles
  renamed to `<role>__*`; no option changes.
- Add `jetkvm_macros`. Internal variables renamed from `_jetkvm_*` to
  `jetkvm_macros__*`; no option changes.
- Add `freeipa_client`: the realm join, now through
  `freeipa.ansible_freeipa.ipaclient` (already-enrolled hosts are skipped by
  its own test, and the admin password no longer goes on a command line),
  plus IPA host-group membership, HBAC rules pointed at host groups, and a
  check that no local account hides a realm user.
- `console_server` no longer joins the realm or manages its HBAC rule: run
  `freeipa_client` first. Removed `console_server_ipa_domain`, `_realm`,
  `_servers` and `_admin_op_item`/`_op_vault`; new required
  `console_server_ipa_admin_password`, resolved once by the play. The role
  stops on a host that is not enrolled, and installs certmonger itself.
- Add `local_admin`: a local key-only admin with passwordless sudo.
- `zigbee_sniffer_capture`: ZShark runs as a system account,
  `zigbee_sniffer_capture_zshark_user` (now default `zshark`), which the
  role creates unless `zigbee_sniffer_capture_zshark_user_create` is false.
- Add `jetkvm_freeze_catcher`. Internal variables renamed from `_fc_*` to
  `jetkvm_freeze_catcher__*`; no option changes. Deployed comments in
  `catcher.sh`, `supervise.sh` and the init script no longer describe the
  author's deployment (consoles, hosts, addresses), so the files differ and
  an enabled console gets them reinstalled and its catcher restarted on the
  next run.
- `jetkvm_macros` now works through the JetKVM API (JetKVM 0.5.x app):
  `getKeyboardMacros` / `setKeyboardMacros` from the control node, read back
  to verify. No ssh, no file edit, no reboot. New required
  `jetkvm_macros_api_token` (admin role); new `jetkvm_macros_api_url`
  (default `http://{{ ansible_host }}`) and `jetkvm_macros_api_timeout`.
  Removed `jetkvm_macros_config_path`, `_backup_dir`, `_backup_keep`,
  `_reboot` and `_reboot_timeout`.
- Add `nixos_freeipa_vm`. `nixos_freeipa_vm_op_vault` is now required (no
  default vault). Internal variables renamed to `nixos_freeipa_vm__*`
  (from `_nixos_freeipa_vm_*`, `_netbird_setup_key`, `_operator_ssh_pubkey`
  and `_cloud_init_*`). Comments and the README no longer name the author's
  hosts, realm or repositories; the seed-ISO helper's docstring example uses
  example names. No change to what the role renders for a given input.
  Read-only queries now carry `check_mode: false`, so `--check` works (it
  failed at the image-cache mountpoint check before).
- `zigbee_sniffer_capture` clears a dead serial lock before each ZShark start
  (a lock left by a different account stopped the capture while the service
  stayed active), and fails if ZShark doesn't open the ConBee.
