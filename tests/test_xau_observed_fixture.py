'''Offline fabricated quote lattice tests; no MetaTrader.'''
import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from research.xau_native_virtual.observed_fixture import (
    PROFILES, SYMBOL, OPEN, ENTRY, EXIT, PROPERTIES, INPUTS, artifacts, build, write_new)

class FabricatedObservedFixtureTests(unittest.TestCase):
    def test_main_exact_warmup_and_outcomes(self):
        ticks,rows=build("main")
        self.assertEqual(len(rows),25)
        self.assertEqual(len(ticks),15772)
        self.assertTrue(all(x["scheduled_status"]=="WARMUP" for x in rows[:20]))
        self.assertEqual([x["prior_width_count_after"] for x in rows[:20]],list(range(1,21)))
        self.assertEqual([x["kind"] for x in rows[20:]],["long","short","inside","equality","holding_gap"])
        self.assertEqual([x["scheduled_status"] for x in rows[20:]],
                         ["VIRTUAL_ONLY","VIRTUAL_ONLY","VERIFIED_NO_SIGNAL","VERIFIED_NO_SIGNAL","UNKNOWN"])
        self.assertEqual([x["gross_bps_after_bidask"] for x in rows[20:]],
                         ["4.79367235","4.80384307","0.00000000","0.00000000",None])
        self.assertEqual([x["bucket"] for x in rows[20:24]],["high","low","high","high"])
        self.assertEqual(rows[23]["signal_close"],rows[23]["hi"])
        self.assertEqual(rows[24]["prior_width_count_after"],0)
        self.assertTrue(rows[24]["requires_unknown_exit_event"])

    def test_gap_profiles_independent_warmup_and_boundaries(self):
        for p,expected_count in (("entry_gap",13250),("exit_gap",13251)):
            ticks,rows=build(p); r=rows[-1]
            self.assertEqual(len(ticks),expected_count)
            self.assertEqual(len(rows),21)
            self.assertEqual(rows[19]["prior_width_count_after"],20)
            self.assertEqual(r["scheduled_status"],"UNKNOWN")
            self.assertIsNone(r["gross_bps_after_bidask"])
            if p=="entry_gap":
                self.assertEqual(r["decision_ms"]-(r["day_epoch"]+ENTRY)*1000,11000)
                self.assertEqual(r["valid_slot_count"],6)
                self.assertEqual(r["prior_width_count_after"],0)
            else:
                self.assertEqual(r["outcome_ms"]-(r["day_epoch"]+EXIT)*1000,15000)
                self.assertEqual(r["valid_slot_count"],7)
                self.assertEqual(r["prior_width_count_after"],20)

    def test_quote_spacing_and_integer_lattice(self):
        for profile in PROFILES:
            ticks,rows=build(profile)
            self.assertEqual(len({t.sec for t in ticks}),len(ticks))
            self.assertTrue(all(a.sec<b.sec for a,b in zip(ticks,ticks[1:])))
            self.assertTrue(all(type(t.bid) is int and t.bid>0 and t.ask-t.bid in (2,3) for t in ticks))
            for row in rows:
                d=row["day_epoch"]
                day=[t for t in ticks if d<=t.sec<d+86400]
                self.assertEqual(day[0].sec,d+OPEN)
                self.assertTrue(all((a.bid,a.ask)!=(b.bid,b.ask) for a,b in zip(day,day[1:])))
                gaps=[b.sec-a.sec for a,b in zip(day,day[1:])]
                self.assertEqual(max(gaps),40 if row["kind"]=="holding_gap" else 21 if row["kind"]=="entry_gap" else 25 if row["kind"]=="exit_gap" else 10)
                for i in range(7):
                    lo=d+OPEN+i*900
                    q=[t for t in day if lo<=t.sec<lo+900]
                    self.assertEqual(q[-1].sec,lo+890)
                    expected_first=11 if row["kind"]=="entry_gap" and i==3 else 0
                    self.assertEqual(q[0].sec,lo+expected_first)

    def test_m1_matches_tick_quote_aggregation_and_hashes(self):
        for profile in PROFILES:
            payload=artifacts(profile)
            self.assertEqual(payload,artifacts(profile))
            m=json.loads(payload["manifest.json"])
            self.assertTrue(m["fabricated_only"])
            self.assertEqual(m["symbol_properties"]["symbol"],SYMBOL)
            self.assertEqual(PROPERTIES["point"],"0.01")
            self.assertFalse(INPUTS["InpEnableDemoForward"])
            self.assertEqual(INPUTS["InpVendorUtcOffsetMinutes"],0)
            for fn,meta in m["files"].items():
                self.assertEqual(hashlib.sha256(payload[fn]).hexdigest(),meta["sha256"])
                self.assertEqual(len(payload[fn]),meta["bytes"])
            ticks=list(csv.DictReader(io.StringIO(payload["fabricated_ticks.tsv"].decode()),delimiter="\t"))
            bars=list(csv.DictReader(io.StringIO(payload["fabricated_m1.tsv"].decode()),delimiter="\t"))
            buckets={}
            for row in ticks:
                buckets.setdefault((row["<DATE>"],row["<TIME>"][:5]),[]).append(row)
            self.assertEqual(len(bars),len(buckets))
            self.assertEqual(len(bars),m["m1_rows"])
            for b in bars:
                q=buckets[(b["<DATE>"],b["<TIME>"][:5])]
                v=[Decimal(t["<BID>"]) for t in q]
                self.assertEqual([Decimal(b[k]) for k in ("<OPEN>","<HIGH>","<LOW>","<CLOSE>")],
                                 [v[0],max(v),min(v),v[-1]])
                self.assertEqual(int(b["<TICKVOL>"]),len(q))
                self.assertEqual(int(b["<SPREAD>"]),min(int((Decimal(t["<ASK>"])-Decimal(t["<BID>"]))*100) for t in q))

    def test_fresh_output_only_and_terminal_path_rejected(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"fabricated"
            write_new(p,"main")
            self.assertEqual(set(x.name for x in p.iterdir()),set(artifacts("main")))
            with self.assertRaises(FileExistsError): write_new(p,"main")
            with self.assertRaises(ValueError): write_new(Path(t)/"MetaQuotes"/"bad","main")
            with self.assertRaises(ValueError): artifacts("BTCUSD")
if __name__=="__main__":
    unittest.main()
