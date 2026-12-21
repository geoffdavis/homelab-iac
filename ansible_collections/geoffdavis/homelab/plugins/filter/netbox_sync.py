"""Filter plugins backing a NetBox -> UniFi UDM static-DNS sync.

Why plain Python instead of nested Jinja in the role tasks: the sync needs
a *full, symmetric set comparison* between NetBox's desired records and
the UDM's current ones (so records that exist only on the UDM are reported,
not silently ignored), plus an ownership-exclusion filter for records that
external-dns manages. That logic is easier to get right, and to unit-test,
as ordinary Python; the role tasks call it as filters.

netbox_dns_records_to_udm reads the netbox-dns plugin's Record objects,
which can express CNAME, wildcard and split-horizon (non-IPAM) records.
An ipam.IPAddress.dns_name source can't, which is why it isn't used.
"""

from __future__ import annotations

import re

# external-dns's TXT-registry ownership records aren't always named
# identically to the record they protect. With a "_externaldns." txt-prefix
# and a record-type infix (configured to avoid colliding with other TXT
# records on the same name), the protected name is embedded as
# "_externaldns.<type>-<name>", e.g. "_externaldns.a-app.k8s.example.net"
# protects "app.k8s.example.net". Returning the TXT key unmodified would
# exclude nothing real (the exclusion set and the A/AAAA keys it is meant
# to match never share a string) and let external-dns-owned names show up
# as orphans. So decode the prefix when present; a TXT record whose key
# already equals the protected name (a registry config with no prefix) is
# left as-is.
_EXTERNAL_DNS_TXT_PREFIX = "_externaldns."
_EXTERNAL_DNS_TXT_TYPE_INFIX_RE = re.compile(r"^(?:a|aaaa|cname|txt|mx|ns|srv|ptr|ds|naptr|caa)-")


def _dns_id(record):
    return (record.get("record_type"), record.get("key"))


def dns_external_dns_owned_keys(existing_records, heritage_marker):
    """Return the sorted set of record `key`s the UDM's current
    static-DNS list marks as owned by external-dns: decoded from any TXT
    record whose value contains `heritage_marker` (external-dns's
    TXT-registry ownership convention, default "heritage=external-dns").

    Includes BOTH the protected name (e.g. "app.k8s.example.net") AND the
    TXT registry record's own literal key (e.g.
    "_externaldns.a-app.k8s.example.net"). The registry record is
    external-dns bookkeeping too; without excluding its own key it shows up
    as a false "orphan" on every run, because the NetBox source never
    carries external-dns's TXT records.

    Recovering the *protected* name means decoding the
    "_externaldns.<type>-" prefix those TXT keys carry when external-dns
    uses a txt-prefix with a type infix (see the comment above).
    """
    owned = set()
    for r in existing_records:
        if r.get("record_type") != "TXT" or heritage_marker not in (r.get("value") or ""):
            continue
        key = r.get("key") or ""
        owned.add(key)
        if key.startswith(_EXTERNAL_DNS_TXT_PREFIX):
            decoded = _EXTERNAL_DNS_TXT_TYPE_INFIX_RE.sub("", key[len(_EXTERNAL_DNS_TXT_PREFIX) :])
            owned.add(decoded)
    return sorted(owned)


def dns_in_zone(records, zone_suffix):
    """Records whose `key` is the zone apex or a subdomain of it.

    Dot-aware suffix match -- "example.net" must not match
    "evilexample.net".
    """
    suffix = zone_suffix.lstrip(".")
    return [r for r in records if r.get("key") == suffix or r.get("key", "").endswith("." + suffix)]


def dns_exclude_owned(records, excluded_keys):
    """Drop any record whose key is in excluded_keys (the external-dns
    ownership exclusion set) -- applied to BOTH set A and set B before
    they're compared, so an external-dns-owned name is invisible to this
    sync in either direction (never proposed as a create/update, never
    reported as an orphan)."""
    excluded = set(excluded_keys)
    return [r for r in records if r.get("key") not in excluded]


def dns_orphans(current_records, desired_records):
    """set B (current UDM state, already zone-filtered + ownership-
    excluded) minus set A (NetBox desired state) -- the case a
    walk-only-the-desired-list reconciler misses entirely (design doc,
    "Sync direction and idempotency", point 3). Never auto-deleted; the
    caller logs these loudly."""
    desired_ids = {_dns_id(r) for r in desired_records}
    return [r for r in current_records if _dns_id(r) not in desired_ids]


def netbox_dns_records_to_udm(records):
    """Transform netbox-dns plugin `Record` objects (GET
    /api/plugins/netbox-dns/records/) into this repo's UDM static-DNS
    record-dict shape ({record_type, key, value, enabled, state}).

    netbox-dns models DNS records as first-class Record objects --
    arbitrary `type`, arbitrary string `value`, not derived from an IP
    address -- so CNAME, NS, wildcard (`*.`) names and split-horizon values
    with no IPAM presence (e.g. overlay-network A records) all transform
    cleanly, which an ipam.IPAddress.dns_name source could not represent.

    Facts this transform relies on, verified against the live netbox-dns
    API (2026-08-26):

    - `fqdn` is a real, server-computed, trailing-dot FQDN (e.g.
      "*.lab.example.net.", and "example.net." for
      the zone apex, whose relative `name` is the literal string "@") --
      used directly here (dot stripped) rather than reconstructed from
      `name` + a zone-suffix string, since the server already handles
      the apex/wildcard cases correctly and reconstructing it
      independently would just be duplicating that logic with a second
      chance to get it wrong.
    - `value` for a name-shaped record (CNAME/NS/MX) carries a trailing
      dot (netbox-dns's own FQDN convention); the UDM's static-DNS
      `value` field does not -- stripped here
      unconditionally. A/AAAA values are IP literals and never carry a
      trailing dot, so unconditional stripping is safe for every
      record_type.
    - `status` serializes as a **plain string** ("active"), NOT the
      nested {value, label} choice shape ipam.IPAddress's `status` field
      uses. Compared directly here as a string, no `.value`.
    - `managed` (bool) marks netbox-dns's own auto-generated
      zone-bookkeeping records -- the zone's SOA and its apex NS
      (confirmed live: both carry managed=true on this zone; every
      real, UDM-sourced record carries managed=false). These have no
      UDM static-DNS equivalent (the UDM's static-DNS feature has no
      SOA record type, and the apex NS is bookkeeping nothing queries) and
      are unconditionally skipped here.
    """
    out = []
    for record in records:
        if record.get("managed"):
            continue
        fqdn = record.get("fqdn") or ""
        key = fqdn[:-1] if fqdn.endswith(".") else fqdn
        if not key:
            continue
        value = record.get("value") or ""
        if value.endswith("."):
            value = value[:-1]
        out.append(
            {
                "record_type": record.get("type"),
                "key": key,
                "value": value,
                "enabled": record.get("status") == "active",
                "state": "present",
            }
        )
    return out


class FilterModule:
    def filters(self):
        return {
            "dns_external_dns_owned_keys": dns_external_dns_owned_keys,
            "dns_in_zone": dns_in_zone,
            "dns_exclude_owned": dns_exclude_owned,
            "dns_orphans": dns_orphans,
            "netbox_dns_records_to_udm": netbox_dns_records_to_udm,
        }
