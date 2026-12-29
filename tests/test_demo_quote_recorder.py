from dataclasses import replace
from pathlib import Path
from decimal import Decimal
import unittest

from research.demo_quote_recorder.reference import FakeAdapter,Observer,Quote

ROOT=Path(__file__).resolve().parents[1]
BASE=1672754400000


def q(mono=2000,raw=BASE,bid="100.01",ask="100.04",wall=BASE):
    return Quote(raw,raw//1000,bid,ask,wall,wall+1000,mono,mono+10,6)


def observer(a,**kw):
    return Observer(a,"BTC_SYNTH","GOLD_SYNTH",enabled=True,**kw)


class QuoteObserverTests(unittest.TestCase):
    def test_demo_existing_connected_guard_no_quote(self):
        for bad in (FakeAdapter(mode="real"),FakeAdapter(mode="contest"),FakeAdapter(mode=None),
                    FakeAdapter(connected=False),FakeAdapter(existing=False)):
            o=observer(bad)
            self.assertFalse(o.start())
            self.assertFalse(o.cycle())
            self.assertFalse(any(isinstance(x,tuple) and x[0]=="current_quote" for x in bad.calls))
            self.assertEqual(o.rows,[])

    def test_exact_symbols_preselected_and_explicit_configuration(self):
        a=FakeAdapter(selected={"BTC_SYNTH":Decimal(".01")})
        self.assertFalse(observer(a).start())
        a=FakeAdapter()
        self.assertFalse(Observer(a,"BTC_SYNTH","GOLD_SYNTH").start())
        self.assertFalse(observer(a,max_polls=121).start())
        self.assertFalse(observer(a,offset=120).start()) # unattested mapping cannot guess

    def test_dual_poll_unknown_vendor_mapping_exact_decimal(self):
        a=FakeAdapter([q(),q(mono=2010,bid="200.02",ask="200.09")])
        o=observer(a,max_polls=1)
        self.assertTrue(o.start())
        self.assertTrue(o.cycle())
        rows=[r for r in o.rows if r["event"]=="poll"]
        self.assertEqual([r["symbol"] for r in rows],["BTC_SYNTH","GOLD_SYNTH"])
        self.assertEqual([r["spread_points"] for r in rows],[3,7])
        self.assertEqual(rows[0]["bid"],"100.01")
        self.assertIsNone(rows[0]["vendor_utc_assumed_ms"])
        self.assertIsNone(rows[0]["age_lo_ms"])
        self.assertIn("vendor_utc_unknown_age_unknown",rows[0]["status"])
        self.assertEqual(o.rows[-1]["status"],"bounded_poll_limit")

    def test_demo_change_after_quote_discard(self):
        a=FakeAdapter([q(),q()])
        o=observer(a)
        self.assertTrue(o.start())
        a.change_after_quote="real"
        self.assertFalse(o.cycle())
        self.assertFalse(any(r["event"]=="poll" for r in o.rows))
        self.assertEqual(o.rows[-1]["status"],"account_or_connection_unverified")

    def test_repeated_snapshot_stale_and_gap(self):
        a=FakeAdapter([q(),q(mono=2010),q(mono=9000,wall=BASE+7000),
                       q(mono=9010,wall=BASE+7000)])
        o=observer(a,attested=True,offset=0)
        self.assertTrue(o.start())
        self.assertTrue(o.cycle())
        self.assertTrue(o.cycle())
        rows=[r for r in o.rows if r["event"]=="poll"]
        self.assertIn("fresh_snapshot",rows[0]["status"])
        self.assertIn("duplicate_snapshot",rows[2]["status"])
        self.assertIn("poll_gap",rows[2]["status"])
        self.assertIn("stale",rows[2]["status"])

    def test_malformed_crossed_point_lattice_and_clock(self):
        for bad in (q(bid="100.05",ask="100.01"),q(bid="NaN"),
                    q(bid="100.001"),replace(q(),vendor_sec=1),
                    replace(q(),mono_hi_ms=1)):
            a=FakeAdapter([bad])
            o=observer(a)
            self.assertTrue(o.start())
            self.assertFalse(o.cycle())
            self.assertFalse(any(r["event"]=="poll" for r in o.rows))

    def test_wall_time_bound_before_and_after_quote(self):
        a=FakeAdapter([q(mono=121100)])
        o=observer(a)
        self.assertTrue(o.start())
        self.assertFalse(o.cycle())
        self.assertEqual(o.rows[-1]["status"],"bounded_elapsed_limit")
        self.assertFalse(any(r["event"]=="poll" for r in o.rows))
        a=FakeAdapter([q()])
        o=observer(a)
        self.assertTrue(o.start())
        a.mono=121000
        self.assertFalse(o.cycle())
        self.assertFalse(any(isinstance(x,tuple) and x[0]=="current_quote" for x in a.calls))

    def test_connection_failure_and_manual_stop(self):
        a=FakeAdapter([q()])
        o=observer(a)
        self.assertTrue(o.start())
        a.connected=False
        self.assertFalse(o.cycle())
        self.assertFalse(any(isinstance(x,tuple) and x[0]=="current_quote" for x in a.calls))
        a=FakeAdapter([q()])
        o=observer(a)
        self.assertTrue(o.start())
        self.assertFalse(o.stop("owner_stop"))
        self.assertFalse(o.cycle())

    def test_native_source_no_order_history_network_identity_or_launch(self):
        s=(ROOT/"observer/DemoQuoteObserver.mq5").read_text()
        self.assertNotRegex(s,r'\b(?:OrderSend\w*|OrderCalc\w*|OrderCheck|Position\w*|History\w*|CopyTicks\w*|CopyRates|CTrade|WebRequest|Socket\w*|SymbolSelect|ExpertRemove)\s*\(')
        self.assertNotIn("ACCOUNT_LOGIN",s)
        self.assertNotIn("ACCOUNT_BALANCE",s)
        self.assertNotIn("ACCOUNT_EQUITY",s)
        self.assertNotIn("FILE_COMMON",s)
        self.assertIn("ACCOUNT_TRADE_MODE_DEMO",s)
        self.assertIn("TERMINAL_CONNECTED",s)
        self.assertIn("SymbolInfoTick(s.symbol,tick)",s)
        self.assertIn("MAX_RUN_MS=120000",s)
        self.assertIn("InpMaxPolls>120",s)
        self.assertIn("vendor_utc_unknown_age_unknown",s)
        self.assertIn("void OnTick() { }",s)
        sample=s[s.index("bool Sample(QuoteState"):s.index("void OnTimer()")]
        self.assertLess(sample.index("DemoReady(why)"),sample.index("SymbolInfoTick("))
        self.assertGreater(sample.rindex("DemoReady(why)"),sample.index("SymbolInfoTick("))


if __name__=="__main__":
    unittest.main()
