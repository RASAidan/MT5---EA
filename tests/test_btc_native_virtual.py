from decimal import Decimal as D
from pathlib import Path
import unittest
from research.btc_native_virtual.reference import Aggregate,guard,eligible,virtual_exit,ENTRY,EXIT,BOUNDARY,finite_slow_ratio,finite_signal_fields,virtual_stop_price

ROOT=Path(__file__).resolve().parents[1]


class BTCVirtualTests(unittest.TestCase):
    def test_frozen_warmup_required_no_substitute(self):
        self.assertFalse(eligible(242,21,ENTRY))
        self.assertFalse(eligible(243,20,ENTRY))
        self.assertFalse(eligible(4,21,ENTRY)) # M15 diagnostic not H1 substitute
        self.assertTrue(eligible(243,21,ENTRY))
        self.assertFalse(eligible(243,21,ENTRY,day_bad=True))
        self.assertFalse(eligible(243,21,ENTRY,claimed=True))

    def test_prospective_aggregate_complete_and_gap_reset(self):
        a=Aggregate(60000,3) # scaled synthetic unit fixture uses same gap/boundary checks
        for t in (0,20000,40000,59000,60000): a.feed(t,D("100"))
        self.assertEqual(len(a.completed),1)
        for t in (80000,100000,119000,120000): a.feed(t,D("101"))
        self.assertEqual(len(a.completed),2)
        a.feed(165000,D("102")) # >30s gap
        a.feed(179000,D("102"))
        a.feed(180000,D("102"))
        self.assertEqual(a.completed,[])

    def test_start_midbar_or_missing_bucket_resets(self):
        a=Aggregate(60000,3)
        for t in (15000,40000,59000,60000):a.feed(t,D("100"))
        self.assertEqual(a.completed,[])
        for t in (80000,100000,119000,120000):a.feed(t,D("100"))
        self.assertEqual(len(a.completed),1)
        a.feed(240000,D("100"))
        self.assertEqual(a.completed,[])

    def test_demo_test_only_guard(self):
        base=dict(enabled=True,clock=True,tester=False,synthetic=False,connected=True,mode="demo",demo_enabled=True)
        self.assertTrue(guard(**base))
        for c in (dict(enabled=False),dict(clock=False),dict(mode="real"),dict(mode="contest"),
                  dict(mode=None),dict(connected=False),dict(demo_enabled=False),dict(tester=True)):
            self.assertFalse(guard(**{**base,**c}))
        self.assertTrue(guard(**{**base,"tester":True,"synthetic":True,"mode":"real"}))

    def test_entry_boundary_and_no_backfill(self):
        self.assertFalse(eligible(243,21,ENTRY-1))
        self.assertTrue(eligible(243,21,ENTRY+BOUNDARY))
        self.assertFalse(eligible(243,21,ENTRY+BOUNDARY+1))
        self.assertFalse(eligible(243,21,15*3600*1000))

    def test_long_short_stop_quote_side_and_cost_unknown(self):
        r=virtual_exit(1,D("100.1"),D("99"),D("99.1"),ENTRY+1000,D("99.5"))
        self.assertEqual(r[0],"observed_virtual_stop")
        self.assertLess(r[1],0);self.assertIsNone(r[2])
        s=virtual_exit(-1,D("100"),D("100.9"),D("101"),ENTRY+1000,D("100.5"),cost=D(5))
        self.assertEqual(s[0],"observed_virtual_stop");self.assertLess(s[1],0);self.assertEqual(s[2],s[1]-5)

    def test_fixed_exit_gap_unknown_no_pseudo_fill(self):
        r=virtual_exit(1,D("100"),D("101"),D("101.1"),EXIT,D("98"))
        self.assertEqual(r[0],"fixed_20UTC_observed_quote")
        self.assertEqual(virtual_exit(1,D("100"),D("101"),D("101.1"),EXIT+BOUNDARY+1,D("98"))[0],"UNKNOWN")
        self.assertEqual(virtual_exit(1,D("100"),D("99"),D("99.1"),ENTRY+1000,D("99.5"),gap=True)[0],"UNKNOWN")

    def test_extreme_finite_inputs_fail_closed_before_signal_or_stop(self):
        # Individually finite positive fields can overflow/underflow a quotient or sum.
        self.assertFalse(finite_slow_ratio(1e-308,1e308))
        self.assertFalse(finite_slow_ratio(1e308,1e-308))
        self.assertTrue(finite_slow_ratio(100.,110.))
        self.assertFalse(finite_signal_fields(1.,float("inf"),2.,3.))
        self.assertFalse(finite_signal_fields(float("nan"),1.,2.,3.))
        self.assertFalse(finite_signal_fields(1.,1.,0.,3.))
        self.assertTrue(finite_signal_fields(1.,1.,2.,3.))
        self.assertIsNone(virtual_stop_price(1e308,1e308,1e-308,-1))
        self.assertIsNone(virtual_stop_price(1e308,1.,1e-308,1))
        self.assertIsNone(virtual_stop_price(100.,100.,.01,1))
        self.assertAlmostEqual(virtual_stop_price(100.,1.004,.01,1),98.99)
        self.assertAlmostEqual(virtual_stop_price(100.,1.004,.01,-1),101.01)

    def test_native_exact_pure_signal_and_no_order_history_network(self):
        s=(ROOT/"strategy_btc/BTC_E003Virtual.mq5").read_text()
        self.assertIn('#include "../src/include/Signal.mqh"',s)
        self.assertIn("EvaluateE003(h1_history,d1_history,noon,signal,why)",s)
        self.assertIn("invalid_frozen_signal_output",s)
        self.assertIn("unrepresentable_virtual_stop_ticks",s)
        self.assertIn("nonfinite_or_zero_slow_ratio",s)
        self.assertIn("ArraySize(h1_history)!=243||ArraySize(d1_history)!=21",s)
        self.assertIn("Feed(am,m15,900,4",s)
        self.assertIn("Feed(ad,d1_history,86400,21",s)
        self.assertIn("tick.ask-tick.bid>0.10*hourly_atr",s)
        self.assertIn("ACCOUNT_TRADE_MODE_DEMO",s)
        self.assertIn("BTC_SYNTH_QA_ONLY",s)
        self.assertIn("InpUseHypotheticalCost=false",s)
        self.assertNotRegex(s,r'\b(?:OrderSend\w*|OrderCalc\w*|OrderCheck|CTrade|Position\w*|CopyRates|CopyTicks\w*|History\w*|WebRequest|Socket\w*|SymbolSelect|ExpertRemove)\s*\(')
        self.assertNotIn("ACCOUNT_LOGIN",s)
        self.assertNotIn("ACCOUNT_BALANCE",s)
        self.assertNotIn("ACCOUNT_EQUITY",s)


if __name__=="__main__":
    unittest.main()
