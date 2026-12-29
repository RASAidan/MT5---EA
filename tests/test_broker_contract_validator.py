"""Synthetic contract/evidence tests; never call MT5 or read broker history."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from research.broker_contract_validator import Expected, validate

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
START = "2021-01-04T00:00:00Z"
END = "2021-02-01T00:00:00Z"
ENTITY = "synthetic.example.invalid"


def fixture(symbol="BTC.TEST"):
    return json.loads((FIXTURES / ("synthetic_btc.json" if symbol == "BTC.TEST"
                                   else "synthetic_xau.json")).read_text())


def run(m, *, entity=ENTITY, symbol=None, currency="USD", lot="0.02",
        start=START, end=END, allow=True, digest=None):
    return validate(m, Expected(entity, symbol or m["symbol"], currency), start, end,
                    lot, allow_synthetic=allow, evidence_sha256=digest)


class ContractManifestQA(unittest.TestCase):
    def assert_block(self, result, message):
        self.assertEqual(result.status, "BLOCKED")
        self.assertTrue(any(message in error for error in result.errors), result.errors)

    def test_fixture_btc_and_gold_have_different_multiplier(self):
        btc, xau = fixture(), fixture("XAU.TEST")
        self.assertEqual(run(btc).status, "SYNTHETIC_FIXTURE_ONLY")
        self.assertEqual(run(xau).status, "SYNTHETIC_FIXTURE_ONLY")
        self.assertEqual(btc["spec"]["contract_size"], "1")
        self.assertEqual(xau["spec"]["contract_size"], "100")
        self.assertEqual(btc["spec"]["tick_value_loss"], "0.01")
        self.assertEqual(xau["spec"]["tick_value_loss"], "1.00")
        xau["spec"]["tick_value_loss"] = "0.01"
        self.assert_block(run(xau), "contract/tick-value mismatch")

    def test_synthetic_requires_explicit_flag(self):
        self.assert_block(run(fixture(), allow=False), "explicit opt-in")
        m = fixture()
        del m["synthetic"]
        self.assert_block(run(m), "synthetic flag")

    def test_exact_instrument_entity_currency(self):
        m = fixture()
        self.assert_block(run(m, symbol="BTCUSD"), "symbol identifier mismatch")
        self.assert_block(run(m, entity="other.example.invalid"), "legal entity mismatch")
        self.assert_block(run(m, currency="EUR"), "account currency mismatch")

    def test_lot_step_min_max_and_directional_limit(self):
        m = fixture()
        self.assert_block(run(m, lot="0.015"), "off-grid")
        self.assert_block(run(m, lot="0.001"), "out-of-bounds")
        self.assert_block(run(m, lot="101"), "out-of-bounds")
        m["spec"]["volume"]["limit"] = "0.01"
        self.assert_block(run(m, lot="0.02"), "directional volume")

    def test_zero_limits_spread_stop_values_documented(self):
        m = fixture()
        m["spec"]["volume"]["limit"] = "0"
        m["spec"]["stops_level_points"] = 0
        m["spec"]["freeze_level_points"] = 0
        m["spec"]["spread"]["ask"] = m["spec"]["spread"]["bid"]
        m["spec"]["spread"]["observed_points"] = 0
        self.assertEqual(run(m).status, "SYNTHETIC_FIXTURE_ONLY")
        del m["spec"]["freeze_level_points"]
        self.assert_block(run(m), "freeze_level_points")

    def test_unknown_fee_blocks_even_if_zero_value(self):
        m = fixture()
        m["costs"]["commission"]["status"] = "unknown"
        self.assert_block(run(m), "commission unknown")
        m = fixture()
        m["costs"]["swap"]["status"] = "unknown"
        self.assert_block(run(m), "swap unknown")
        m = fixture()
        del m["costs"]["commission"]["source_id"]
        self.assert_block(run(m), "commission source")

    def test_wrong_fee_mode_units_or_undocumented_zero(self):
        m = fixture()
        m["costs"]["commission"]["buy"] = "0.01"
        self.assert_block(run(m), "documented-zero commission")
        m = fixture()
        m["costs"]["swap"]["mode"] = "INTEREST_CURRENT"
        self.assert_block(run(m), "swap mode/units")
        m = fixture()
        m["costs"]["swap"]["mode"] = {}
        self.assert_block(run(m), "swap mode/units")

    def test_point_tick_size_and_spread_are_distinct(self):
        m = fixture("XAU.TEST")
        m["spec"]["tick_size"] = "0.05"
        m["spec"]["tick_value_profit"] = "5"
        m["spec"]["tick_value_loss"] = "5"
        self.assertEqual(run(m).status, "SYNTHETIC_FIXTURE_ONLY")
        m["spec"]["spread"]["observed_points"] = 3
        self.assert_block(run(m), "spread/quote arithmetic")
        m = fixture()
        m["spec"]["tick_size"] = "0.005"
        self.assert_block(run(m), "tick size not on point grid")

    def test_margin_formula_fallback_and_stopout(self):
        m = fixture()
        m["spec"]["margin"]["zero_basis"] = "not_applicable"
        self.assert_block(run(m), "zero margin value")
        m = fixture()
        del m["spec"]["margin"]["stopout_mode"]
        self.assert_block(run(m), "stop-out mode")
        m = fixture()
        m["spec"]["margin"]["tier_model"] = "tiered"
        m["spec"]["margin"]["tiers"][0]["up_to_lots"] = "10"
        self.assert_block(run(m), "open final tier")
        m["spec"]["margin"]["tiers"].append(copy.deepcopy(m["spec"]["margin"]["tiers"][0]))
        m["spec"]["margin"]["tiers"][-1]["up_to_lots"] = None
        self.assertEqual(run(m).status, "SYNTHETIC_FIXTURE_ONLY")

    def test_historical_scope_exact_interval_and_point_observation(self):
        m = fixture()
        self.assert_block(run(m, start="2020-12-31T23:59:59Z"), "interval not completely covered")
        self.assert_block(run(m, end="2021-02-02T00:00:00Z"), "interval not completely covered")
        self.assert_block(run(m, start="2021-01-04T11:00:00"), "UTC timestamps")
        m["provenance"]["kind"] = "point_in_time"
        self.assert_block(run(m), "point-in-time")
        m = fixture()
        m["provenance"]["coverage_basis"] = "current_snapshot"
        self.assert_block(run(m), "no documented effective interval")

    def test_archive_candidate_requires_matching_original_bytes(self):
        # Fictional archive metadata is used only to exercise the structural gate.
        # Matching an arbitrary digest does not establish truth.
        m = fixture()
        digest = hashlib.sha256(b"fictional archive bytes").hexdigest()
        m["synthetic"] = False
        m["provenance"]["kind"] = "broker_archived_export"
        m["provenance"]["sha256"] = digest
        self.assert_block(run(m, allow=False), "artifact digest")
        self.assert_block(run(m, allow=False, digest="0"*64), "artifact digest")
        self.assertEqual(run(m, allow=False, digest=digest).status, "ARCHIVE_CANDIDATE")

    def test_sessions_and_dst_fail_closed(self):
        m = fixture()
        m["clock"]["offset_basis"] = "current_offset_only"
        self.assert_block(run(m), "UTC/DST")
        m = fixture()
        m["sessions"]["weekly"].append(copy.deepcopy(m["sessions"]["weekly"][0]))
        self.assert_block(run(m), "overlapping")
        m = fixture()
        m["sessions"]["weekly"][0]["start_minute"] = 1200
        m["sessions"]["weekly"][0]["end_minute"] = 300
        self.assert_block(run(m), "split across UTC midnight")
        m = fixture()
        del m["sessions"]["exceptions"]
        self.assert_block(run(m), "holiday exceptions")

    def test_nonfinite_and_extreme_input_fail_cleanly(self):
        m = fixture()
        m["spec"]["tick_size"] = "NaN"
        self.assert_block(run(m), "tick size")
        m = fixture()
        m["spec"]["tick_size"] = "1E100000"
        self.assert_block(run(m), "tick size")
        m = fixture()
        m["spec"]["volume"]["step"] = True
        self.assert_block(run(m), "volume.step")

    def test_placeholders_bad_flags_and_duplicate_json_rejected(self):
        m = fixture()
        m["contract_unit"] = "unknown"
        self.assert_block(run(m), "contract_unit")
        m = fixture()
        m["spec"]["order_modes"] = ["MARKET", "UNKNOWN"]
        self.assert_block(run(m), "order_modes")
        m = fixture()
        m["spec"]["order_modes"] = ["MARKET", "MARKET"]
        self.assert_block(run(m), "order_modes")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "duplicate.json"
            p.write_text('{"synthetic":true,"synthetic":false}')
            args = [sys.executable, str(ROOT/"research"/"broker_contract_validator.py"), str(p),
                    "--entity", ENTITY, "--symbol", "BTC.TEST", "--account-currency", "USD",
                    "--start", START, "--end", END, "--lot", "0.02"]
            proc = subprocess.run(args, capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("duplicate JSON field", proc.stdout)


    def test_cli_success_and_wrong_symbol(self):
        path = ROOT / "research" / "broker_contract_validator.py"
        args = [sys.executable, str(path), str(FIXTURES / "synthetic_btc.json"),
                "--entity", ENTITY, "--symbol", "BTC.TEST", "--account-currency", "USD",
                "--start", START, "--end", END, "--lot", "0.02", "--allow-synthetic"]
        p = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["status"], "SYNTHETIC_FIXTURE_ONLY")
        args[args.index("--symbol")+1] = "XAU.TEST"
        p = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
