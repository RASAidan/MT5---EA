from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
import unittest

from research.xau_native_virtual.reference import (
    Observed,Quote,guard,decision,finalize,OPEN,ENTRY,EXIT,BAR,BOUNDARY)

ROOT=Path(__file__).resolve().parents[1]


def bars(close="102"):
    # First range high=101, low=99; width=200bps.
    result=[Observed(OPEN+i*BAR,OPEN+(i+1)*BAR-1000,D("100"),D("101"),D("99"),D("100"))
            for i in range(7)]
    result[2]=replace(result[2],hi=max(D("101"),D(close)),lo=min(D("99"),D(close)),close=D(close))
    return result

PRIOR=[D("200")]*20
ENTRY_Q=Quote(ENTRY,D("100"),D("100.02"))
EXIT_Q=Quote(EXIT,D("101"),D("101.02"))


class NativeVirtualTests(unittest.TestCase):
    def test_explicit_demo_or_synthetic_tester_guard(self):
        base=dict(enabled=True,tester=False,synthetic=False,connected=True,mode="demo",demo_enabled=True,clock_attested=True)
        self.assertTrue(guard(**base))
        for change in (dict(enabled=False),dict(mode="real"),dict(mode="contest"),dict(mode=None),
                       dict(connected=False),dict(demo_enabled=False),dict(clock_attested=False),dict(tester=True)):
            self.assertFalse(guard(**{**base,**change}))
        self.assertTrue(guard(**{**base,"tester":True,"synthetic":True,"mode":"real"}))

    def test_strict_equality_inside_and_seven_bar_zero(self):
        for close in ("101","99","100"):
            b=bars(close)
            dec=decision(b[:3],PRIOR,ENTRY_Q)
            self.assertEqual(dec["state"],"NO_SIGNAL")
            self.assertEqual(finalize(b,dec,None)["gross"],D(0))
            self.assertIsNone(finalize(b[:-1],dec,None)["gross"])

    def test_warmup_prior_median_equality_high(self):
        b=bars()
        self.assertEqual(decision(b[:3],PRIOR[:-1],ENTRY_Q)["state"],"WARMUP")
        self.assertEqual(decision(b[:3],PRIOR,ENTRY_Q)["bucket"],"high")
        self.assertEqual(decision(b[:3],[D("201")]*20,ENTRY_Q)["bucket"],"low")

    def test_long_short_quote_sides_and_unknown_cost(self):
        b=bars()
        long=decision(b[:3],PRIOR,ENTRY_Q)
        self.assertEqual(long["entry"],D("100.02"))
        result=finalize(b,long,EXIT_Q)
        self.assertGreater(result["gross"],0)
        self.assertIsNone(result["net"])
        self.assertEqual(finalize(b,long,EXIT_Q,D(5))["net"],result["gross"]-D(5))
        s=bars("98")
        short=decision(s[:3],PRIOR,ENTRY_Q)
        self.assertEqual(short["entry"],D("100"))
        self.assertLess(finalize(s,short,EXIT_Q)["gross"],0)

    def test_fixed_exit_not_delayed_entry_plus_hour(self):
        b=bars()
        dec=decision(b[:3],PRIOR,replace(ENTRY_Q,utc_ms=ENTRY+BOUNDARY))
        self.assertEqual(dec["state"],"VIRTUAL_OPEN")
        self.assertEqual(finalize(b,dec,EXIT_Q)["state"],"VIRTUAL_ONLY")
        self.assertEqual(finalize(b,dec,replace(EXIT_Q,utc_ms=EXIT+BOUNDARY+1))["state"],"UNKNOWN")

    def test_startup_missing_gap_duplicate_and_no_pseudo_fill(self):
        b=bars()
        for change in ({"startup_midbar":True},{"duplicate_claim":True}):
            self.assertEqual(decision(b[:3],PRIOR,ENTRY_Q,**change)["state"],"UNKNOWN")
        self.assertEqual(decision(b[:2],PRIOR,ENTRY_Q)["state"],"UNKNOWN")
        bad=[replace(b[0],gap=True)]+b[1:]
        self.assertEqual(decision(bad[:3],PRIOR,ENTRY_Q)["state"],"UNKNOWN")
        self.assertEqual(decision(b[:3],PRIOR,replace(ENTRY_Q,utc_ms=ENTRY+BOUNDARY+1))["state"],"UNKNOWN")
        dec=decision(b[:3],PRIOR,ENTRY_Q)
        holding=b[:5]+[replace(b[5],gap=True)]+b[6:]
        self.assertIsNone(finalize(holding,dec,EXIT_Q)["gross"])

    def test_virtual_lot_and_entry_spread_cap(self):
        b=bars()
        self.assertEqual(decision(b[:3],PRIOR,ENTRY_Q,min_lot=D(".1"))["state"],"UNKNOWN")
        self.assertEqual(decision(b[:3],PRIOR,ENTRY_Q,virtual_lot=D(".015"))["state"],"UNKNOWN")
        self.assertEqual(decision(b[:3],PRIOR,replace(ENTRY_Q,ask=D("101")))["state"],"UNKNOWN")

    def test_native_static_no_trading_history_identity_or_network(self):
        s=(ROOT/"strategy1/XAU_OpeningRangeVirtual.mq5").read_text()
        self.assertNotRegex(s,r'\b(?:OrderSend\w*|OrderCheck|OrderCalc\w*|CTrade|Position\w*|CopyRates|CopyTicks\w*|History\w*|WebRequest|Socket\w*|SymbolSelect|ExpertRemove)\s*\(')
        self.assertNotIn("ACCOUNT_LOGIN",s)
        self.assertNotIn("ACCOUNT_BALANCE",s)
        self.assertIn("ACCOUNT_TRADE_MODE_DEMO",s)
        self.assertIn("XAU_SYNTH_QA_ONLY",s)
        self.assertIn("ObservedBar bars[7]",s)
        self.assertIn("ClaimDemoDay()",s)
        self.assertIn("VERIFIED_NO_SIGNAL",s)
        self.assertIn("detached_incomplete_calendar_slot",s)
        self.assertIn("same_vendor_ms_changed_quote",s)
        self.assertIn("!MathIsValidNumber(gross)",s)
        self.assertIn('InpUseHypotheticalCost=false',s)
        self.assertIn('SymbolInfoTick(_Symbol,tick)',s)


if __name__=="__main__":
    unittest.main()
