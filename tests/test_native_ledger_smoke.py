from pathlib import Path
import re
import tempfile
import unittest

from research.native_ledger_smoke.reference import (
    reference_ledger,compare_log,read_log,CASES)

ROOT=Path(__file__).resolve().parents[1]


class NativeLedgerReferenceTests(unittest.TestCase):
    def test_frozen_expected_ledger_exact(self):
        expected=(ROOT/"smoke/expected_ledger.txt").read_text().splitlines()
        self.assertEqual(reference_ledger(),expected)
        self.assertEqual(len(expected),17)
        self.assertEqual(expected[0],"RAS_LEDGER_SMOKE|BEGIN|v1")
        self.assertEqual(expected[-1],"RAS_LEDGER_SMOKE|END|15")

    def test_threshold_gap_duplicate_offset_and_missing(self):
        rows=reference_ledger()
        self.assertIn("RAS_LEDGER_SMOKE|01|S01_THRESHOLD_EQUAL|1672754400|MATCH|qualifies|1|1000|4000",rows)
        self.assertIn("RAS_LEDGER_SMOKE|02|S02_THRESHOLD_BELOW|1672754400|SKIP|weak_impulse|0|875|4000",rows)
        self.assertIn("RAS_LEDGER_SMOKE|03|S03_SHORT_EQUAL|1672754400|MATCH|qualifies|-1|-1000|4000",rows)
        self.assertIn("RAS_LEDGER_SMOKE|05|S05_GAP|1672754400|UNKNOWN|missing_session_bars|0|NA|NA",rows)
        self.assertIn("RAS_LEDGER_SMOKE|06|S06_DUPLICATE_BAR|1672754400|UNKNOWN|invalid_h1|0|NA|NA",rows)
        self.assertIn("RAS_LEDGER_SMOKE|09|S09_OFFSET_120|1672754400|MATCH|qualifies|1|1000|4000",rows)
        self.assertIn("RAS_LEDGER_SMOKE|10|S10_WRONG_OFFSET|1672758000|SKIP|outside_window_no_backfill|0|NA|NA",rows)
        self.assertIn("RAS_LEDGER_SMOKE|11|S11_INVALID_OFFSET|NA|UNKNOWN|invalid_offset|0|NA|NA",rows)
        self.assertIn("RAS_LEDGER_SMOKE|13|S01_THRESHOLD_EQUAL|1672754400|SKIP|duplicate_event|0|NA|NA",rows)
        self.assertIn("RAS_LEDGER_SMOKE|15|S15_ZERO_DAILY_RANGE|1672754400|UNKNOWN|zero_range|0|1000|0",rows)

    def test_parses_prefixed_synthetic_log_and_utf16(self):
        text="\n".join("QA fake prefix "+row for row in reference_ledger())
        self.assertEqual(compare_log(text),15)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"synthetic-parser-only.log"
            p.write_text(text,encoding="utf-16")
            self.assertEqual(compare_log(read_log(p)),15)

    def test_rejects_incomplete_duplicate_reordered_or_altered_ledger(self):
        lines=reference_ledger()
        bad=(lines[:-1],lines+[lines[1]],lines[:2]+lines[3:],
             lines[:1]+[lines[2],lines[1]]+lines[3:],
             [row.replace("weak_impulse","qualifies") for row in lines])
        for changed in bad:
            with self.assertRaises(ValueError):
                compare_log("\n".join(changed))
        with self.assertRaises(ValueError):
            compare_log("RAS_LEDGER_SMOKE_BLOCKED_OUTSIDE_TESTER")

    def test_native_harness_uses_actual_pure_signal_and_same_case_ids(self):
        source=(ROOT/"smoke/NativeLedgerSmoke.mq5").read_text()
        self.assertIn('#include "../src/include/Signal.mqh"',source)
        self.assertIn("EvaluateE003(h,d,noon,s,reason)",source)
        self.assertEqual(re.findall(r'Run\("(S[0-9]+_[A-Z_0-9]+)"',source),
                         [case[0] for case in CASES])

    def test_nontrading_source_safety_guard_static(self):
        source=(ROOT/"smoke/NativeLedgerSmoke.mq5").read_text()
        pure=(ROOT/"src/include/Signal.mqh").read_text()
        self.assertEqual(re.findall(r'^#include\s+(.+)$',source,flags=re.M),
                         ['"../src/include/Signal.mqh"'])
        self.assertNotRegex(source+pure,r'\b(?:OrderSend\w*|OrderCheck|OrderCalc\w*|CTrade|Position\w*|AccountInfo\w*|WebRequest|Socket\w*|CopyRates|CopyTicks\w*|FileOpen|FileWrite|SendMail|SendNotification|ExpertRemove)\s*\(')
        self.assertNotIn("CTrade",source+pure)
        self.assertIn("if(!MQLInfoInteger(MQL_TESTER))",source)
        self.assertLess(source.index("if(!MQLInfoInteger(MQL_TESTER))"),
                        source.index('Print("RAS_LEDGER_SMOKE|BEGIN|v1")'))
        self.assertIn("void OnTick() { }",source)

    def test_mql_clock_mirror_exact_boundaries_documented(self):
        # Session.mqh also contains account guard, so it must not be included.
        source=(ROOT/"smoke/NativeLedgerSmoke.mq5").read_text()
        native=(ROOT/"src/include/Session.mqh").read_text()
        self.assertIn("server-offset*60",source)
        self.assertIn("server-offset_mins*60",native)
        self.assertIn("seconds>=14*3600 && seconds<15*3600",source)
        self.assertIn("seconds>=14*3600 && seconds<15*3600",native)
        self.assertNotIn('include/Session.mqh"',source)


if __name__=="__main__":
    unittest.main()
