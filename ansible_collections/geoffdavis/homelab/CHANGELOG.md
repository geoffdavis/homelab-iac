# Changelog

## 0.1.0 (unreleased)

- Empty collection scaffold: metadata, CI, and the public-repo leak guard.
- Add `freeipa_autopatch`. New option `freeipa_autopatch_site` replaces the
  role's read of the inventory-wide `site` variable, and
  `freeipa_autopatch_reboot_site_offset_hours` now defaults to `{}`: set both
  in inventory.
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
