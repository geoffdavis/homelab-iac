#!/usr/bin/env python3
"""Fail when requirements.yml and galaxy.yml disagree on a collection range.

requirements.yml is what ansible-lint installs; galaxy.yml's dependencies are
what consumers install. Renovate only updates requirements.yml, so this check
is what keeps the two in step.
"""

import sys

import yaml

REQUIREMENTS = "requirements.yml"
GALAXY = "ansible_collections/geoffdavis/homelab/galaxy.yml"


def main() -> int:
    with open(REQUIREMENTS, encoding="utf-8") as f:
        req = {c["name"]: str(c.get("version", "*")) for c in yaml.safe_load(f)["collections"]}
    with open(GALAXY, encoding="utf-8") as f:
        gal = {k: str(v) for k, v in (yaml.safe_load(f).get("dependencies") or {}).items()}

    errors = []
    for name in sorted(set(req) | set(gal)):
        if name not in gal:
            errors.append(f"{name}: in {REQUIREMENTS} but not in {GALAXY}")
        elif name not in req:
            errors.append(f"{name}: in {GALAXY} but not in {REQUIREMENTS}")
        elif req[name] != gal[name]:
            errors.append(f"{name}: {REQUIREMENTS} has {req[name]!r}, {GALAXY} has {gal[name]!r}")
    for e in errors:
        print(e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
