"""Offline artifact/ledger consistency gate; never a native-runtime attestation.

Synthetic fixture receipts only. No launching programs or connecting to MT5.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import json
from pathlib import Path
import re
import uuid

SCHEMA = "native-ledger-receipt-v1"
REGISTRY_SCHEMA = "native-ledger-run-registry-v1"
FROZEN_COMMIT = "f1e3bb98f3a8df059b0c0a0ccf7f100b4d5aac43"
PREFIX = "RAS_LEDGER_SMOKE|"
ROLES = {
    "source": "NativeLedgerSmoke.mq5",
    "include": "Signal.mqh",
    "binary": "NativeLedgerSmoke.ex5",
    "config": "tester.ini",
    "expected_ledger": "expected_ledger.txt",
    "observed_log": "tester.log",
}
# Freeze content independently of a claimed manifest. Windows checkout line
# endings may differ, while each run's raw file digest remains exact.
FROZEN_LF_SHA256 = {
    "source": "f03bae8f99e561233326efcb7de4bebdcacd935029d7e359bceaf00f8a3cfcb3",
    "include": "cd34537f96d438c75cc777d17e0e275bc0e86cbfa6855105736f775b12f88b88",
    "expected_ledger": "f1996e4b745c5c706c522721657893840aa0264779a36620435c6d8662ee7a25",
}
MODELS = {"MATH_CALCULATIONS": "3", "SYNTHETIC_QUOTE_TEST": "4"}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class ReceiptError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ReceiptError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def strict_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"),
                          object_pairs_hook=unique_object,
                          parse_constant=lambda _: (_ for _ in ()).throw(
                              ReceiptError("non-finite JSON constant")))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReceiptError("unreadable JSON") from exc


def exact_fields(obj, fields, label):
    require(type(obj) is dict and set(obj) == set(fields), f"wrong {label} fields")


def canonical_run_id(value):
    require(type(value) is str, "run ID must be text")
    try:
        parsed = uuid.UUID(value)
    except ValueError as exc:
        raise ReceiptError("invalid run ID") from exc
    require(parsed.version == 4 and str(parsed) == value, "noncanonical v4 run ID")
    return value


def read_registry(path):
    registry = strict_json(path)
    exact_fields(registry, {"schema", "run_ids"}, "registry")
    require(registry["schema"] == REGISTRY_SCHEMA, "wrong registry schema")
    ids = registry["run_ids"]
    require(type(ids) is list, "registry run_ids must be list")
    ids = [canonical_run_id(i) for i in ids]
    require(len(ids) == len(set(ids)), "duplicate registry run ID")
    return set(ids)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_artifact(run_dir, name):
    p = run_dir / name
    require(not p.is_symlink() and p.resolve().parent == run_dir,
            f"artifact must remain inside run directory: {name}")
    require(p.is_file(), f"missing artifact: {name}")
    try:
        size = p.stat().st_size
        require(0 < size <= 16 * 1024 * 1024, f"invalid artifact size: {name}")
        return p.read_bytes()
    except OSError as exc:
        raise ReceiptError(f"unreadable artifact: {name}") from exc


def validate_config(raw, mode):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    try:
        parser.read_string(raw.decode("utf-8-sig"))
    except (configparser.Error, UnicodeError) as exc:
        raise ReceiptError("malformed tester config") from exc
    require(not parser.defaults() and parser.sections() == ["Tester"],
            "only explicit Tester section permitted")
    # This intentionally accepts only a minimal, reviewable fixture config.
    # It is NOT a launch template, nor proof these flags were honored.
    expected = {
        "Expert": "NativeLedgerSmoke.ex5", "Symbol": "RAS_SYNTH_LEDGER",
        "Period": "M1", "Model": MODELS[mode], "Optimization": "0",
        "FromDate": "2023.01.03", "ToDate": "2023.01.04",
        "UseLocal": "1", "UseRemote": "0", "UseCloud": "0",
        "Visual": "0", "ForwardMode": "0", "ExecutionMode": "0",
        "ShutdownTerminal": "1",
    }
    require(dict(parser["Tester"]) == expected, "config does not match declared fixture mode")


def decode_log(raw):
    try:
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            return raw.decode("utf-16")
        return raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ReceiptError("invalid log encoding") from exc


def verify(run_dir, registry_path):
    """Validate one immutable artifact snapshot against a supplied prior ID list.

    Does not claim global replay prevention, authentic compile, runtime origin,
    successful isolated execution, or custom-symbol quote behavior.
    """
    run_dir = Path(run_dir)
    require(not run_dir.is_symlink(), "run directory cannot be symlink")
    run_dir = run_dir.resolve()
    require(run_dir.is_dir(), "missing run directory")
    manifest = run_dir / "receipt.json"
    require(not manifest.is_symlink(), "manifest cannot be symlink")
    receipt = strict_json(manifest)
    exact_fields(receipt, {"schema", "run_id", "attempt", "retry_of", "status",
                           "mode", "fixture_kind", "isolation_status",
                           "frozen_commit", "artifacts"}, "receipt")
    require(receipt["schema"] == SCHEMA, "wrong receipt schema")
    run_id = canonical_run_id(receipt["run_id"])
    require(run_dir.name == run_id, "run directory does not match run ID")
    require(run_id not in read_registry(Path(registry_path)), "reused run ID")
    require(type(receipt["attempt"]) is int and receipt["attempt"] == 1 and
            receipt["retry_of"] is None, "retry not supported; ambiguous attempt")
    require(receipt["status"] == "COMPLETE_UNVERIFIED", "unexpected receipt status")
    require(receipt["fixture_kind"] == "SYNTHETIC", "synthetic fixture required")
    require(receipt["isolation_status"] == "NOT_VERIFIED", "isolation claim prohibited")
    require(receipt["frozen_commit"] == FROZEN_COMMIT, "wrong frozen source revision")
    mode = receipt["mode"]
    require(type(mode) is str and mode in MODELS, "unknown tester mode")
    artifacts = receipt["artifacts"]
    exact_fields(artifacts, ROLES, "artifact roles")
    contents = {}
    for role, name in ROLES.items():
        spec = artifacts[role]
        exact_fields(spec, {"file", "sha256"}, role)
        require(spec["file"] == name, f"wrong artifact name: {role}")
        digest = spec["sha256"]
        require(type(digest) is str and HEX64.fullmatch(digest) is not None,
                f"invalid SHA-256: {role}")
        raw = read_artifact(run_dir, name)
        require(sha(raw) == digest, f"SHA-256 mismatch: {role}")
        if role in FROZEN_LF_SHA256:
            require(sha(raw.replace(b"\r\n", b"\n")) == FROZEN_LF_SHA256[role],
                    f"frozen content mismatch: {role}")
        contents[role] = raw
    validate_config(contents["config"], mode)
    expected = contents["expected_ledger"].decode("ascii").splitlines()
    require(len(expected) == 17 and expected[0] == PREFIX + "BEGIN|v1" and
            expected[-1] == PREFIX + "END|15", "invalid frozen 15-row ledger")
    observed = [line[line.index(PREFIX):] for line in
                decode_log(contents["observed_log"]).splitlines() if PREFIX in line]
    require(observed == expected, "missing, duplicated, altered or reordered ledger row")
    return {
        "run_id": run_id, "mode": mode, "rows": 15,
        "artifact_verification": "CONSISTENT_SYNTHETIC_TEXT_ONLY",
        "runtime_verified": False, "isolation_verified": False,
        "binary_provenance_verified": False, "quote_execution_verified": False,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir")
    p.add_argument("--prior-run-registry", required=True)
    args = p.parse_args(argv)
    try:
        outcome = verify(args.run_dir, args.prior_run_registry)
    except ReceiptError as exc:
        p.exit(2, f"REJECTED: {exc}\n")
    print(json.dumps(outcome, sort_keys=True))


if __name__ == "__main__":
    main()
