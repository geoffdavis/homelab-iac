# jetkvm_macros

Reproducible management of the keyboard macro set on a JetKVM OOB console.
Merges a declared set by `id` into the console's macros through the JetKVM
API (`getKeyboardMacros` / `setKeyboardMacros`), from the control node, and
reads them back to verify. The app applies and saves the list itself, so
nothing on the console's filesystem is touched and nothing reboots.

```yaml
- name: Reconcile the keyboard macro set on the JetKVM consoles
  hosts: jetkvm_consoles
  gather_facts: false
  roles:
    - role: geoffdavis.homelab.jetkvm_macros
      vars:
        jetkvm_macros_api_token: "{{ lookup('community.general.onepassword', inventory_hostname ~ '-api', field='credential', vault='Infrastructure') }}"
```

`--check` is a real dry run: the read runs for real and reports "CHANGE
NEEDED" or "already in sync" per console, and nothing is written.

## Requirements

- The JetKVM 0.5.x app, with **API access enabled** and a token with the
  **admin** role (`setKeyboardMacros` needs it). Switching API access on and
  creating a token are web-UI only on the device: do it in Settings, or, with
  root ssh, mint the token yourself and write its SHA-256 into
  `api_access.tokens` in `/userdata/kvm_config.json`, then reboot the console.
- The control node reaches the console's web port (`jetkvm_macros_api_url`).

## Motivation

Macros are not a convenience on these devices — they are **the only way to
send a chord at all**:

- The JetKVM virtual keyboard *taps* keys and does not hold modifiers, so
  it physically cannot compose `Ctrl+Alt+F12` or `Alt+SysRq+W`
  ([jetkvm/kvm#211][k211], [#401][k401]).
- Typing the chord into the operator's own browser doesn't work either —
  the operator's compositor (Hyprland on birdrock) grabs it before it ever
  reaches the KVM.
- `KeyboardMacroStep` carries `Keys` and `Modifiers` as separate fields, so
  only a macro genuinely holds a modifier down.

And `/` is reflashed by every firmware update. `/userdata` survives, so the
macros themselves persist — but a hand-installed set is still only as
durable as whoever remembers to reinstall it on the next unit. That is what
this role is for.

[k211]: https://github.com/jetkvm/kvm/issues/211
[k401]: https://github.com/jetkvm/kvm/discussions/401

## Naming rule

**Name a macro after the VT number or the SysRq letter, never after what
currently runs there.** The first set installed on `jetkvm-sdg-02` was
labelled `Console (Ctrl+Alt+F2)`; when that host moved from a Grafana kiosk
to `my.consoleDashboard`, "Console" started pointing at **btop** while the
actual login prompt had moved to tty3. An operator reaching for "Console"
in an emergency would have got a resource monitor. VT numbers are stable;
what runs on them is not.

## Why SysRq is one step, not two

This is the load-bearing detail in `defaults/main.yml`, and it was settled
empirically, not by reading docs.

Linux needs **Alt held → SysRq pressed → command key pressed**, in that
order, with Alt still down. Two shapes could plausibly express that:

| Shape | What it looks like |
| --- | --- |
| **one step** | `keys: [PrintScreen, KeyW]`, `modifiers: [AltLeft]` |
| two steps | step 1 `[PrintScreen]`, step 2 `[KeyW]`, both with `AltLeft` |

**The one-step shape is the one that works.** Both were fired at
`jetkvm-sdg-02` (the console bolted to `nas-sdg`, which already runs
`kernel.sysrq=1`) and the result read off the NAS's own kernel log:

```text
2026-09-10 15:23:29  one-step   → sysrq: Show Blocked State     ✓
2026-09-10 15:23:45  two-step   → (nothing in the kernel log)   ✗
2026-09-10 15:24:19  one-step   → sysrq: Show Blocked State     ✓  (reproduced)
```

A separate one-step `SysRq T` run produced a full task dump plus
`Showing busy workqueues and worker pools` — and a
`/dev/kmsg buffer overrun, some messages lost` from journald, which is why
`journalctl -k` can *lose the `sysrq:` header line* on a large dump. Don't
read that as "it didn't fire"; check `dmesg` for the dump body too.

The firmware source says why, and the two agree:

- Within one step, `useKeyboard.ts` builds a **single** HID report —
  `{ keys: keyValues, modifier: modifierMask }` — and `KeyboardReport()`
  writes it as `[modifier, 0x00, key0, key1, ...]`, preserving array order.
  The kernel's `hid_input_field()` then emits presses in array-index order,
  so `PrintScreen` really does arrive before `KeyW`, with Alt already down.
  That is exactly the sequence `sysrq_handle_keypress()` wants.
- **Between** steps the firmware pushes `MACRO_RESET_KEYBOARD_STATE` — an
  all-zero report — so **modifiers do not persist across steps**. In the
  two-step shape Alt is released before the command key is sent, which
  clears `sysrq->active`, and the kernel sees nothing but a stray `Alt+W`.

So: any chord that needs one key held while another is pressed must be
**one step**. Put the held key first in the `keys` array.

## Idempotency and the merge

The declared set is merged **by `id`** into whatever the console already
carries. A macro whose id this repo does not declare is kept verbatim — a
unit may carry macros nobody here knows about, and this role will not eat
them. Merged macros are appended after the foreign ones; array position is
cosmetic because the web UI sorts by `sortOrder` before rendering.

Drift is decided by comparing the **parsed** macro lists, so key order or
escaping in the API's JSON never counts as a change.

## Safety

1. The declared set is validated on the control node first: unique ids,
   step and key counts, delay range, and every key/modifier name checked
   against the firmware's own tables (`vars/main.yml`). An unknown key name
   is *silently dropped* by the UI's `.filter(Boolean)`, producing a macro
   that appears installed and sends nothing — the single worst outcome, so
   it fails here instead. (`setKeyboardMacros` validates too, and rejects the
   whole call on a bad macro.)
2. `setKeyboardMacros` replaces the whole list, so the role always sends
   the merge of the console's current list and the declared set, never the
   declared set alone.
3. After the write the macros are read back through the API and compared
   with what was sent.
4. The token is held in one fact and every API call is `no_log`.

Writing through the API rather than the config file matters: the app keeps
its config in memory and writes it back on every save, so a file edit is
only applied by a reboot and can be lost to a web-UI change in between.

## Variables

Required: `jetkvm_macros_api_token` (admin role). See `defaults/main.yml`
(the managed set, `jetkvm_macros_api_url`, `jetkvm_macros_api_timeout`) and
`vars/main.yml` (firmware-derived limits and the key/modifier allowlists,
validated against firmware 0.5.8 / rev `df5dbea`).

## Related

- The consuming repository's tooling for minting API tokens and its JetKVM
  provisioning notes.
