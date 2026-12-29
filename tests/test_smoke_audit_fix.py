"""Independent cross-audit regressions, bounded synthetic only."""
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from research.synthetic_smoke.fixture import SCHEMA, expected_rows, meta, validate, template_text
from research.synthetic_smoke.qa_profiles import audit_profile

BTC="BTC_SYNTH_QA_ONLY"
XAU="XAU_SYNTH_QA_ONLY"


class AuditFixTests(unittest.TestCase):
    def small_rehashed_bundle(self,root):
        m=meta(BTC,2022)
        path=root/m["csv_name"]
        with path.open("w",newline="",encoding="ascii") as f:
            w=csv.writer(f,lineterminator="\n")
            w.writerow(SCHEMA)
            w.writerow(next(expected_rows(BTC,2022)))
        m["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
        return m

    def test_bool_int_float_aliases_rejected_before_row_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            base=self.small_rehashed_bundle(root)
            for key,value in (("synthetic_only",1),("header_rows",True),
                              ("expected_rows",float(base["expected_rows"])),
                              ("schema",["date","time","open","high","low","close",
                                         "tickvol","volume","spread_points"])):
                m=dict(base)
                if key!="schema":
                    self.assertEqual(value,base[key])
                m[key]=value
                (root/"manifest.json").write_text(json.dumps(m))
                with self.assertRaisesRegex(ValueError,"tampered manifest"):
                    validate(root)

    def test_duplicate_keys_rejected_even_when_last_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=self.small_rehashed_bundle(root)
            text=json.dumps(m).replace('"synthetic_only": true',
                                        '"synthetic_only": false, "synthetic_only": true')
            self.assertEqual(json.loads(text),m)
            (root/"manifest.json").write_text(text)
            with self.assertRaisesRegex(ValueError,"duplicate JSON manifest field"):
                validate(root)

    def test_qa_profile_metadata_cannot_be_mislabeled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=self.small_rehashed_bundle(root)
            m["profile"]="qualifying_long" # baseline metadata and rehashed CSV persist
            (root/"manifest.json").write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,"tampered manifest"):
                validate(root)
        with self.assertRaises(ValueError):
            meta(BTC,2022,"unknown")
        self.assertNotIn("profile",meta(BTC,2022)) # preserve baseline v1 metadata

    def test_bounded_long_and_short_reach_sizing(self):
        for symbol,year,profile,side in (
                (BTC,2022,"qualifying_long",1),(XAU,2023,"qualifying_short",-1)):
            case=audit_profile(symbol,year,profile)
            self.assertEqual(case["path"],"qualifies_to_sizing")
            self.assertEqual(case["side"],side)
            self.assertEqual(case["impulse_ticks"],side*481)
            self.assertGreater(abs(case["impulse_ticks"]),.25*case["daily_atr_ticks"])
            self.assertGreater(case["trend_log"]*side,0)
            self.assertLessEqual(case["spread_points"],.10*case["hourly_atr_ticks"])
            self.assertEqual(meta(symbol,year,profile)["expected_shadow_path"],case["path"])

    def test_bounded_gap_and_spread_fail_before_sizing(self):
        gap=audit_profile(BTC,2022,"qualifying_gap")
        self.assertEqual(gap["shadow_gate_if_tick"],"qualifies_to_sizing")
        self.assertEqual(gap["path"],"no_decision_tick")
        self.assertEqual(gap["day"],2)
        wide=audit_profile(XAU,2023,"wide_spread")
        self.assertGreater(wide["impulse_ticks"],.25*wide["daily_atr_ticks"])
        self.assertGreater(wide["trend_log"],0)
        self.assertGreater(wide["spread_points"],.10*wide["hourly_atr_ticks"])
        self.assertEqual(wide["path"],"wide_spread")

    def test_template_no_forward_or_random_execution(self):
        template=template_text(meta(BTC,2022,"qualifying_long"))
        self.assertIn("ForwardMode=0",template)
        self.assertIn("ExecutionMode=0",template)


if __name__=="__main__":
    unittest.main()
