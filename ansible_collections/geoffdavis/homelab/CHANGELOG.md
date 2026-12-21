# Changelog

## 0.1.0 (unreleased)

- Empty collection scaffold: metadata, CI, and the public-repo leak guard.
- Add `freeipa_autopatch`. New option `freeipa_autopatch_site` replaces the
  role's read of the inventory-wide `site` variable, and
  `freeipa_autopatch_reboot_site_offset_hours` now defaults to `{}`: set both
  in inventory.
- Add `jetkvm_macros`. Internal variables renamed from `_jetkvm_*` to
  `jetkvm_macros__*`; no option changes.
