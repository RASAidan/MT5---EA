import json
from pathlib import Path
import shutil
import tempfile
import unittest
import uuid

from research.native_ledger_smoke import receipt_gate as gate

REPO = Path(__file__).resolve().parents[1]


class ReceiptGateTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.run_id = str(uuid.UUID("9f2b87b6-f010-4f99-bdb4-fa20917cb637"))
        self.run = self.root / self.run_id
        self.run.mkdir()
        self.registry = self.root / "prior.json"
        self.write_registry([])
        for dest, source in (
            ("NativeLedgerSmoke.mq5", "smoke/NativeLedgerSmoke.mq5"),
            ("Signal.mqh", "src/include/Signal.mqh"),
            ("expected_ledger.txt", "smoke/expected_ledger.txt"),
        ):
            shutil.copyfile(REPO / source, self.run / dest)
        # Opaque fake binary deliberately proves hashes do NOT prove compilation.
        (self.run / "NativeLedgerSmoke.ex5").write_bytes(b"synthetic bytes, not an executable")
        self.config("3")
        text = (self.run / "expected_ledger.txt").read_text(encoding="ascii")
        self.log = "\n".join("fixture timestamp > " + line for line in text.splitlines())
        self.write_log()
        self.receipt = {
            "schema": gate.SCHEMA, "run_id": self.run_id, "attempt": 1,
            "retry_of": None, "status": "COMPLETE_UNVERIFIED",
            "mode": "MATH_CALCULATIONS", "fixture_kind": "SYNTHETIC",
            "isolation_status": "NOT_VERIFIED", "frozen_commit": gate.FROZEN_COMMIT,
            "artifacts": {},
        }
        for role, name in gate.ROLES.items():
            self.receipt["artifacts"][role] = {
                "file": name, "sha256": gate.sha((self.run / name).read_bytes())
            }
        self.write_receipt()

    def write_registry(self, ids):
        self.registry.write_text(json.dumps({"schema": gate.REGISTRY_SCHEMA, "run_ids": ids}), encoding="utf-8")

    def write_receipt(self):
        (self.run / "receipt.json").write_text(json.dumps(self.receipt), encoding="utf-8")

    def write_log(self, text=None, encoding="utf-8"):
        (self.run / "tester.log").write_text(self.log if text is None else text, encoding=encoding)

    def config(self, model, extra=""):
        (self.run / "tester.ini").write_text(
            f"""[Tester]
Expert=NativeLedgerSmoke.ex5
Symbol=RAS_SYNTH_LEDGER
Period=M1
Model={model}
Optimization=0
FromDate=2023.01.03
ToDate=2023.01.04
UseLocal=1
UseRemote=0
UseCloud=0
Visual=0
ForwardMode=0
ExecutionMode=0
ShutdownTerminal=1
{extra}""", encoding="utf-8")

    def rehash(self, role):
        self.receipt["artifacts"][role]["sha256"] = gate.sha(
            (self.run / gate.ROLES[role]).read_bytes())
        self.write_receipt()

    def result(self):
        return gate.verify(self.run, self.registry)

    def reject(self, message):
        with self.assertRaisesRegex(gate.ReceiptError, message):
            self.result()

    def test_valid_math(self):
        result = self.result()
        self.assertEqual(result["rows"], 15)
        self.assertEqual(result["mode"], "MATH_CALCULATIONS")
        for field in ("runtime_verified", "isolation_verified", "binary_provenance_verified",
                      "quote_execution_verified"):
            self.assertIs(result[field], False)

    def test_valid_synthetic_quote_mode_does_not_prove_quotes(self):
        self.config("4")
        self.receipt["mode"] = "SYNTHETIC_QUOTE_TEST"
        self.rehash("config")
        result = self.result()
        self.assertEqual(result["mode"], "SYNTHETIC_QUOTE_TEST")
        self.assertIs(result["quote_execution_verified"], False)

    def test_wrong_mode_config(self):
        self.receipt["mode"] = "SYNTHETIC_QUOTE_TEST"
        self.write_receipt()
        self.reject("fixture mode")

    def test_missing_manifest_field(self):
        del self.receipt["attempt"]
        self.write_receipt()
        self.reject("wrong receipt fields")

    def test_duplicate_nested_json_key(self):
        p = self.run / "receipt.json"
        p.write_text(p.read_text().replace('"file": "NativeLedgerSmoke.mq5"',
                     '"file": "bad.mq5", "file": "NativeLedgerSmoke.mq5"'), encoding="utf-8")
        self.reject("duplicate JSON key")

    def test_wrong_hash_every_role(self):
        for role in gate.ROLES:
            with self.subTest(role=role):
                original = self.receipt["artifacts"][role]["sha256"]
                self.receipt["artifacts"][role]["sha256"] = "0" * 64
                self.write_receipt()
                self.reject(f"SHA-256 mismatch: {role}")
                self.receipt["artifacts"][role]["sha256"] = original

    def test_missing_artifact(self):
        (self.run / "NativeLedgerSmoke.ex5").unlink()
        self.reject("missing artifact: NativeLedgerSmoke.ex5")

    def test_invalid_digest_type(self):
        self.receipt["artifacts"]["binary"]["sha256"] = True
        self.write_receipt()
        self.reject("invalid SHA-256")

    def test_rehashed_source_cannot_replace_frozen_content(self):
        for role in gate.FROZEN_LF_SHA256:
            with self.subTest(role=role):
                path = self.run / gate.ROLES[role]
                orig = path.read_bytes()
                path.write_bytes(orig + b"\nmodified")
                self.rehash(role)
                self.reject(f"frozen content mismatch: {role}")
                path.write_bytes(orig)
                self.rehash(role)

    def test_invalid_reused_id(self):
        self.write_registry([self.run_id])
        self.reject("reused run ID")

    def test_duplicate_registry_ids(self):
        self.write_registry([self.run_id, self.run_id])
        self.reject("duplicate registry run ID")

    def test_malformed_registry_fails_closed(self):
        self.registry.write_text('{"schema":"native-ledger-run-registry-v1","run_ids":[],"run_ids":[]}')
        self.reject("duplicate JSON key")

    def test_ambiguous_retry_and_bool_type(self):
        for attempt, retry in [(2, None), (1, str(uuid.uuid4())), (True, None), (1.0, None)]:
            with self.subTest(attempt=attempt, retry=retry):
                self.receipt["attempt"], self.receipt["retry_of"] = attempt, retry
                self.write_receipt()
                self.reject("ambiguous attempt")

    def test_unexpected_status(self):
        self.receipt["status"] = "PASS"
        self.write_receipt()
        self.reject("unexpected receipt status")

    def test_isolation_claim_not_accepted(self):
        self.receipt["isolation_status"] = "VERIFIED"
        self.write_receipt()
        self.reject("isolation claim prohibited")

    def test_malformed_mode(self):
        self.receipt["mode"] = ["MATH_CALCULATIONS"]
        self.write_receipt()
        self.reject("unknown tester mode")

    def test_no_path_traversal(self):
        self.receipt["artifacts"]["source"]["file"] = "../NativeLedgerSmoke.mq5"
        self.write_receipt()
        self.reject("wrong artifact name")

    def test_wrong_frozen_revision(self):
        self.receipt["frozen_commit"] = "0" * 40
        self.write_receipt()
        self.reject("wrong frozen source revision")

    def test_config_rehashed_real_symbol_remote_or_duplicate_rejected(self):
        self.config("3", "Model=3")
        self.rehash("config")
        self.reject("malformed tester config")
        self.config("3")
        p = self.run / "tester.ini"
        base = p.read_text()
        for old, new in (("RAS_SYNTH_LEDGER", "BTCUSD"), ("UseRemote=0", "UseRemote=1"),
                         ("UseCloud=0", "UseCloud=1")):
            with self.subTest(old=old):
                p.write_text(base.replace(old, new))
                self.rehash("config")
                self.reject("fixture mode")

    def test_log_rehashed_missing_duplicate_changed_reordered(self):
        lines = self.log.splitlines()
        cases = [lines[:-1], lines + [lines[-2]], lines[:1] + lines[2:],
                 lines[:1] + [lines[1].replace("MATCH", "SKIP")] + lines[2:],
                 lines[:1] + [lines[2], lines[1]] + lines[3:]]
        for case in cases:
            with self.subTest(log=case[0], length=len(case)):
                self.write_log("\n".join(case))
                self.rehash("observed_log")
                self.reject("ledger row")

    def test_utf16_observed_log_preserved_in_hash(self):
        self.write_log(encoding="utf-16")
        self.rehash("observed_log")
        self.assertEqual(self.result()["rows"], 15)


if __name__ == "__main__":
    unittest.main()
