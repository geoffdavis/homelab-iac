# zigbee_sniffer_capture

An always-on Zigbee capture on a Raspberry Pi with a ConBee II:

- **ZShark** (`zshark.service`), dresden elektronik's sniffer tool, drives a
  ConBee II on sniffer firmware, headless (`QT_QPA_PLATFORM=offscreen`), and
  sends ZEP to `127.0.0.1:17754`. It comes from dresden elektronik's apt repo
  (closed source, armhf `.deb`), installed here with its signing key.
- **The ring** (`zigbee-capture.service`): tcpdump on `lo`, 50 × 20 MB in
  `/var/lib/zigbee-capture`. A drop-in moves the last run to `prev/` on
  start, because tcpdump starts again at `pcap00`.

Required: `zigbee_sniffer_capture_device` (the ConBee's by-id path) and
`zigbee_sniffer_capture_channel` (must follow the Zigbee network's channel).
ZShark runs as `zigbee_sniffer_capture_zshark_user` (default `zshark`), a
system account in `dialout` that the role creates if it doesn't exist
(an existing account is left as it is), unless
`zigbee_sniffer_capture_zshark_user_create` is false.

Before each start, `zshark-clear-stale-lock` removes a dead
`/run/lock/LCK..<tty>`. ZShark leaves one behind when it is killed, and can't
clear one written by a different account, so changing
`zigbee_sniffer_capture_zshark_user` used to stop the capture while the service
stayed active. The role ends by checking that ZShark has the ConBee open.

Restarting either service (a unit change) leaves a few seconds' gap; the
previous ring is kept.

Known quirk kept as-is: the ZShark unit orders after `dev-ttyACM0.device`
while ExecStart uses the by-id path.
