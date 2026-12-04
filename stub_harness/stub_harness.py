#!/usr/bin/env python3
"""Versioned external CEG stub-profile validator.

Validation is read-only: it selects profiles, verifies route inventory and
JSON fixtures, and never generates suites or mutates application state.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "manifest.v2.json"
ROUTE_INVENTORY = ROOT / "route_inventory.v2.json"


def load_manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if data.get("schema") != "ceg-stub-harness/v2" or data.get("version") != 2:
        raise ValueError("unsupported stub manifest schema/version")
    required = data.get("required_stubs")
    profiles = data.get("profiles")
    if not isinstance(required, list) or not required:
        raise ValueError("manifest must declare required_stubs")
    if not isinstance(profiles, list) or not profiles:
        raise ValueError("manifest must declare profiles")
    ids = [p.get("id") for p in profiles]
    if len(ids) != len(set(ids)) or any(not x for x in ids):
        raise ValueError("profile IDs must be unique and non-empty")
    return data


def select_profile(data, regression_id, regression_sequence):
    if not isinstance(regression_id, str) or not regression_id.strip():
        raise ValueError("regression_id must be non-empty")
    if not isinstance(regression_sequence, int) or regression_sequence < 1:
        raise ValueError("regression_sequence must be a positive integer")
    profiles = data["profiles"]
    index = (regression_sequence - 1) % len(profiles)
    return profiles[index], index


def route_matches(pattern, route):
    if pattern == "/":
        return route == "/"
    pparts, rparts = pattern.strip("/").split("/"), route.strip("/").split("/")
    has_path_converter = any(p.startswith("<path:") and p.endswith(">") for p in pparts)
    if (not has_path_converter and len(pparts) != len(rparts)) or (has_path_converter and len(rparts) < len(pparts)):
        return False
    for i, p in enumerate(pparts):
        if p.startswith("<path:") and p.endswith(">"):
            # Werkzeug path converters consume the remaining slash-delimited path.
            return i < len(rparts) and all(bool(part) for part in rparts[i:])
        if i >= len(rparts):
            return False
        r = rparts[i]
        if p.startswith("<int:") and p.endswith(">"):
            if not r.isdigit():
                return False
        elif p.startswith("<") and p.endswith(">"):
            if not r:
                return False
        elif p != r:
            return False
    return len(pparts) == len(rparts)


def validate_profile(data, profile):
    missing = sorted(set(data["required_stubs"]) - set(profile.get("stubs", {})))
    if missing:
        raise ValueError("required stub declarations missing: " + ", ".join(missing))
    inv = json.loads(ROUTE_INVENTORY.read_text(encoding="utf-8"))
    if inv.get("schema") != "ceg-route-inventory/v2" or not inv.get("routes"):
        raise ValueError("route inventory missing or unsupported")
    source = Path(inv.get("source", ""))
    if not source.is_file():
        raise ValueError("route inventory source file is missing")
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    if source_sha != inv.get("source_sha256"):
        raise ValueError("route inventory source hash mismatch")
    methods = inv.get("methods")
    if not isinstance(methods, dict):
        raise ValueError("route inventory method map missing")
    checked = []
    for key in data["required_stubs"]:
        stub = profile["stubs"][key]
        route, fixture = stub.get("route"), stub.get("fixture")
        method = stub.get("method")
        expected = stub.get("expected_status")
        if method != "GET":
            raise ValueError(f"{key}: only GET stub traversals are permitted")
        if not isinstance(expected, list) or not expected or any(
            not isinstance(x, int) or x < 200 or x >= 400 for x in expected
        ):
            raise ValueError(f"{key}: expected_status must be a non-empty list of 2xx/3xx integers")
        if not isinstance(route, str) or not route.startswith("/"):
            raise ValueError(f"{key}: missing/invalid route")
        matches = [pattern for pattern in inv["routes"] if route_matches(pattern, route)]
        if not matches:
            raise ValueError(f"{key}: route absent from source inventory: {route}")
        if not any(method in methods.get(pattern, []) for pattern in matches):
            raise ValueError(f"{key}: method {method} not allowed by source inventory for {route}")
        if not isinstance(fixture, str) or not fixture:
            raise ValueError(f"{key}: missing fixture path")
        path = (ROOT / fixture).resolve()
        if ROOT.resolve() not in path.parents or not path.is_file():
            raise ValueError(f"{key}: fixture missing or escapes harness root: {fixture}")
        fixture_data = json.loads(path.read_text(encoding="utf-8"))
        checked.append({
            "stub": key, "route": route, "method": method,
            "expected_status": expected, "fixture": fixture,
            "fixture_data": fixture_data,
        })
    return checked


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--regression-id", required=True)
    ap.add_argument("--regression-sequence", required=True, type=int)
    args = ap.parse_args()
    try:
        data = load_manifest()
        profile, index = select_profile(data, args.regression_id, args.regression_sequence)
        checked = validate_profile(data, profile)
    except Exception as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "manifest": data["schema"], "version": data["version"],
        "regression_id": args.regression_id,
        "regression_sequence": args.regression_sequence,
        "profile_index": index, "profile_id": profile["id"],
        "validated_stubs": [{k:v for k,v in row.items() if k != "fixture_data"} for row in checked],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
