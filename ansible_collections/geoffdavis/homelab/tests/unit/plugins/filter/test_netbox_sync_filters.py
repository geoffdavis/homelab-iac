"""Unit tests for the netbox_sync filter plugin: the full symmetric-set
comparison, external-dns ownership exclusion, and the NetBox->UDM record
transform. Names and addresses are documentation values (example.net,
RFC 5737).

Plain Python, no Ansible/Templar involved — these functions are called
as Jinja filters from the role tasks, but the logic itself is ordinary
Python and is tested as such.
"""

from ansible_collections.geoffdavis.homelab.plugins.filter.netbox_sync import (
    dns_exclude_owned,
    dns_external_dns_owned_keys,
    dns_in_zone,
    dns_orphans,
    netbox_dns_records_to_udm,
)

# ── dns_external_dns_owned_keys ─────────────────────────────────────────


def test_owned_keys_finds_txt_heritage_marker():
    """Simple registry config: TXT record key equals the protected name
    verbatim (no txt-prefix, no type infix) -- left as-is."""
    existing = [
        {"record_type": "A", "key": "app.k8s.home.example.net", "value": "192.0.2.1"},
        {
            "record_type": "TXT",
            "key": "app.k8s.home.example.net",
            "value": '"heritage=external-dns,external-dns/owner=pi-talos-home-ops"',
        },
    ]
    assert dns_external_dns_owned_keys(existing, "heritage=external-dns") == [
        "app.k8s.home.example.net"
    ]


def test_owned_keys_decodes_externaldns_prefix_and_type_infix():
    """A registry config with a prefix and type infix:
    txt-prefix "_externaldns." plus a "<type>-" infix to avoid TXT-name
    collisions, e.g. "_externaldns.a-hubble.k8s.home.example.net"
    protects "hubble.k8s.home.example.net", not a name matching its
    own literal key. Both the decoded protected name AND the registry
    record's own key are returned -- the registry record itself must
    also be excluded from set B, or it shows up as a false orphan every
    run (this sync's A/AAAA-only source can never match a TXT record)."""
    existing = [
        {"record_type": "A", "key": "hubble.k8s.home.example.net", "value": "192.0.2.55"},
        {
            "record_type": "TXT",
            "key": "_externaldns.a-hubble.k8s.home.example.net",
            "value": '"heritage=external-dns,external-dns/owner=pi-talos-home-ops"',
        },
    ]
    assert dns_external_dns_owned_keys(existing, "heritage=external-dns") == [
        "_externaldns.a-hubble.k8s.home.example.net",
        "hubble.k8s.home.example.net",
    ]


def test_owned_keys_ignores_unrelated_txt():
    existing = [{"record_type": "TXT", "key": "spf.home.example.net", "value": "v=spf1 -all"}]
    assert dns_external_dns_owned_keys(existing, "heritage=external-dns") == []


def test_owned_keys_ignores_non_txt_records():
    existing = [{"record_type": "A", "key": "x.home.example.net", "value": "heritage=external-dns"}]
    assert dns_external_dns_owned_keys(existing, "heritage=external-dns") == []


# ── dns_in_zone ──────────────────────────────────────────────────────────


def test_in_zone_matches_apex_and_subdomain():
    records = [
        {"key": "home.example.net"},
        {"key": "syslog.home.example.net"},
        {"key": "other.example.com"},
    ]
    result = dns_in_zone(records, "home.example.net")
    assert {r["key"] for r in result} == {"home.example.net", "syslog.home.example.net"}


def test_in_zone_does_not_match_lookalike_suffix():
    """'example.net' must not match 'evilexample.net' — a naive
    str.endswith(suffix) without the dot-boundary check would."""
    records = [{"key": "evilexample.net"}]
    assert dns_in_zone(records, "example.net") == []


# ── dns_exclude_owned / dns_orphans ─────────────────────────────────────


def test_exclude_owned_drops_matching_keys():
    records = [{"key": "a.home.example.net"}, {"key": "b.home.example.net"}]
    assert dns_exclude_owned(records, ["a.home.example.net"]) == [
        {"key": "b.home.example.net"}
    ]


def test_orphans_finds_records_only_in_current():
    current = [
        {"record_type": "A", "key": "a.home.example.net", "value": "203.0.113.1"},
        {"record_type": "A", "key": "orphan.home.example.net", "value": "203.0.113.2"},
    ]
    desired = [{"record_type": "A", "key": "a.home.example.net", "value": "203.0.113.1"}]
    orphans = dns_orphans(current, desired)
    assert [o["key"] for o in orphans] == ["orphan.home.example.net"]


def test_orphans_distinguishes_by_record_type_not_just_key():
    """The same key with a different record_type in 'desired' must not
    mask an orphan of the type actually missing (design doc: identity is
    key + record_type)."""
    current = [
        {"record_type": "A", "key": "x.home.example.net", "value": "203.0.113.1"},
        {"record_type": "TXT", "key": "x.home.example.net", "value": "v=1"},
    ]
    desired = [{"record_type": "A", "key": "x.home.example.net", "value": "203.0.113.1"}]
    orphans = dns_orphans(current, desired)
    assert [(o["record_type"], o["key"]) for o in orphans] == [("TXT", "x.home.example.net")]


def test_orphans_empty_when_sets_match():
    current = [{"record_type": "A", "key": "a.home.example.net", "value": "203.0.113.1"}]
    desired = [{"record_type": "A", "key": "a.home.example.net", "value": "203.0.113.1"}]
    assert dns_orphans(current, desired) == []


# ── netbox_dns_records_to_udm ───────────────────────────────────────────
#
# Fixtures below mirror the real, live-verified shape of netbox-dns
# Record objects (GET /api/plugins/netbox-dns/records/, checked against a
# live zone on 2026-08-26), not a guessed schema. In particular: `status` is a plain string (not the
# nested {value, label} shape ipam.IPAddress used), `fqdn` is a real,
# server-computed, trailing-dot field, and `managed` is present and
# boolean on every record (true only for the zone's own auto-generated
# SOA/apex-NS bookkeeping).


def test_transform_plain_a_record():
    records = [
        {
            "type": "A",
            "name": "media",
            "fqdn": "media.home.example.net.",
            "value": "192.0.2.20",
            "ttl": None,
            "status": "active",
            "managed": False,
        }
    ]
    result = netbox_dns_records_to_udm(records)
    assert result == [
        {
            "record_type": "A",
            "key": "media.home.example.net",
            "value": "192.0.2.20",
            "enabled": True,
            "state": "present",
        }
    ]


def test_transform_cname_record_strips_trailing_dot_from_value():
    records = [
        {
            "type": "CNAME",
            "name": "syslog",
            "fqdn": "syslog.home.example.net.",
            "value": "nas-a.lan.example.net.",
            "ttl": None,
            "status": "active",
            "managed": False,
        }
    ]
    result = netbox_dns_records_to_udm(records)
    assert result == [
        {
            "record_type": "CNAME",
            "key": "syslog.home.example.net",
            "value": "nas-a.lan.example.net",
            "enabled": True,
            "state": "present",
        }
    ]


def test_transform_wildcard_record_uses_fqdn_directly():
    """Wildcards use the literal '*' in the relative name; `fqdn` already
    carries it through correctly server-side (*.nas.home.example.net.)
    — this transform trusts that rather than re-deriving it from `name`
    + a zone-suffix string."""
    records = [
        {
            "type": "A",
            "name": "*.nas",
            "fqdn": "*.nas.home.example.net.",
            "value": "198.51.100.103",
            "ttl": 3600,
            "status": "active",
            "managed": False,
        }
    ]
    result = netbox_dns_records_to_udm(records)
    assert result[0]["key"] == "*.nas.home.example.net"
    assert result[0]["value"] == "198.51.100.103"


def test_transform_status_is_plain_string_not_nested_choice():
    """The exact bug netbox_import_udm_dns_records's reconcile_one.yml
    hit live: netbox-dns Record.status serializes as a plain string
    ("active"), unlike ipam.IPAddress.status's nested {value, label}
    shape. A record whose status is anything other than the literal
    string "active" (e.g. "inactive") must map to enabled=False without
    crashing on a `.value` attribute access that doesn't exist here."""
    records = [
        {
            "type": "A",
            "name": "old",
            "fqdn": "old.home.example.net.",
            "value": "192.0.2.99",
            "ttl": None,
            "status": "inactive",
            "managed": False,
        }
    ]
    result = netbox_dns_records_to_udm(records)
    assert len(result) == 1
    assert result[0]["enabled"] is False


def test_transform_skips_managed_records():
    """managed=true marks netbox-dns's own auto-generated zone
    bookkeeping (SOA, apex NS) — these have no UDM static-DNS
    equivalent and must never be proposed as a create."""
    records = [
        {
            "type": "SOA",
            "name": "@",
            "fqdn": "home.example.net.",
            "value": "unifi.home.example.net. hostmaster.example.net. 1 172800 7200 2419200 3600",
            "ttl": 3600,
            "status": "active",
            "managed": True,
        },
        {
            "type": "NS",
            "name": "@",
            "fqdn": "home.example.net.",
            "value": "unifi.home.example.net.",
            "ttl": None,
            "status": "active",
            "managed": True,
        },
        {
            "type": "A",
            "name": "media",
            "fqdn": "media.home.example.net.",
            "value": "192.0.2.20",
            "ttl": None,
            "status": "active",
            "managed": False,
        },
    ]
    result = netbox_dns_records_to_udm(records)
    assert [r["key"] for r in result] == ["media.home.example.net"]


def test_transform_apex_record_fqdn_has_no_leading_at():
    """The zone apex's relative `name` is the literal "@", but `fqdn`
    already resolves that to the real apex name server-side — this
    transform must use fqdn's value, not leak the "@" through."""
    records = [
        {
            "type": "A",
            "name": "@",
            "fqdn": "home.example.net.",
            "value": "192.0.2.2",
            "ttl": None,
            "status": "active",
            "managed": False,
        }
    ]
    result = netbox_dns_records_to_udm(records)
    assert result[0]["key"] == "home.example.net"
