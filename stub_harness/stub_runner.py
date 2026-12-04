#!/usr/bin/env python3
"""GET-only CEG stub runner with an injected test-client adapter.

The runner never imports the application or opens a database. The caller
supplies an adapter callable(method, route, fixture_data) -> response.
"""
import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys

# When invoked as `python stub_harness/stub_runner.py`, Python puts the
# harness directory first on sys.path; that shadows the package directory
# during `module:function` adapter imports. Pin the candidate root first.
_CANDIDATE_ROOT = Path(__file__).resolve().parents[1]
if str(_CANDIDATE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CANDIDATE_ROOT))

_HARNESS_PATH = Path(__file__).with_name("stub_harness.py")
_HARNESS_SPEC = importlib.util.spec_from_file_location("ceg_stub_harness", _HARNESS_PATH)
harness = importlib.util.module_from_spec(_HARNESS_SPEC)
_HARNESS_SPEC.loader.exec_module(harness)


def _response_bytes(response):
    if hasattr(response, "get_data"):
        body = response.get_data()
        if isinstance(body, str):
            return body.encode("utf-8")
        return bytes(body)
    if hasattr(response, "data"):
        body = response.data
        if isinstance(body, str):
            return body.encode("utf-8")
        return bytes(body)
    if hasattr(response, "json"):
        value = response.json
        if callable(value):
            value = value()
        return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    raise TypeError("adapter response must expose get_data(), data, or json")


def run_profile(data, profile, adapter):
    if not callable(adapter):
        raise TypeError("adapter must be callable")
    stubs = harness.validate_profile(data, profile)
    results = []
    for stub in stubs:
        response = adapter(stub["method"], stub["route"], stub["fixture_data"])
        status = getattr(response, "status_code", None)
        if not isinstance(status, int):
            raise TypeError(f"{stub['stub']}: response lacks integer status_code")
        if status not in stub["expected_status"]:
            raise AssertionError(
                f"{stub['stub']}: {stub['route']} returned {status}; "
                f"expected one of {stub['expected_status']}"
            )
        digest = hashlib.sha256(_response_bytes(response)).hexdigest()
        results.append({
            "stub": stub["stub"],
            "method": stub["method"],
            "route": stub["route"],
            "status": status,
            "response_sha256": digest,
        })
    return results


def _load_adapter(spec):
    if ":" not in spec:
        raise ValueError("adapter must be module:function")
    module_name, function_name = spec.split(":", 1)
    module = importlib.import_module(module_name)
    adapter = getattr(module, function_name)
    if not callable(adapter):
        raise TypeError("injected adapter is not callable")
    return adapter


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--regression-id", required=True)
    parser.add_argument("--regression-sequence", required=True, type=int)
    parser.add_argument("--adapter", required=True,
                        help="injected Python callable as module:function")
    args = parser.parse_args(argv)
    try:
        data = harness.load_manifest()
        profile, index = harness.select_profile(
            data, args.regression_id, args.regression_sequence
        )
        adapter = _load_adapter(args.adapter)
        results = run_profile(data, profile, adapter)
    except Exception as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "manifest": data["schema"],
        "version": data["version"],
        "regression_id": args.regression_id,
        "regression_sequence": args.regression_sequence,
        "profile_index": index,
        "profile_id": profile["id"],
        "results": results,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
