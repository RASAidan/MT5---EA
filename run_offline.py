"""Checksum-verified offline research suite. Never starts terminals or connects."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parent
MANIFEST=ROOT/"release/integration_manifest.json"
PROVENANCE=ROOT/"release/source_provenance.json"


def verify():
    release=json.loads(MANIFEST.read_text(encoding="utf-8"))
    raw=PROVENANCE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=release["source_provenance_sha256"]:
        raise ValueError("source provenance checksum mismatch")
    imported=json.loads(raw)["source_files"]
    if len(imported)!=release["imported_files"]:
        raise ValueError("source provenance count mismatch")
    for rel,info in imported.items():
        path=(ROOT/rel).resolve()
        if ROOT not in path.parents or not path.is_file() or path.is_symlink():
            raise ValueError(f"missing or unsafe source: {rel}")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=info["sha256"]:
            raise ValueError(f"source checksum mismatch: {rel}")
    return release


def main():
    if sys.version_info<(3,10):
        print("Python 3.10+ required",file=sys.stderr)
        return 2
    try:
        release=verify()
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(f"Offline suite blocked: {exc}",file=sys.stderr)
        return 2
    print(f"LOCAL INTEGRATION {release['version']}: {release['imported_files']} pinned source files verified")
    print("Synthetic/reference tests only; no native execution, no trading, no real/market data.")
    print(f"Python {sys.version.split()[0]}; expected tests {release['expected_tests']}")
    sys.dont_write_bytecode=True
    suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"))
    if suite.countTestCases()!=release["expected_tests"]:
        print(f"Test count mismatch: {suite.countTestCases()}",file=sys.stderr)
        return 2
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    print(f"RESULT run={result.testsRun} fail={len(result.failures)} error={len(result.errors)} skip={len(result.skipped)}")
    return 0 if result.wasSuccessful() and result.testsRun==release["expected_tests"] and not result.skipped else 1


if __name__=="__main__":
    raise SystemExit(main())
