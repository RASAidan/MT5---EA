from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal as D
import unittest

from research.economic_label.fixture import (
    ARMS, Cost, Coverage, Decision, NoFill, Quote, ENTRY_WAIT, HOLD,
    freeze_schedule, label, opportunity_id,
)

START=datetime(2023,3,26,14,0,tzinfo=timezone.utc)
SEC=timedelta(seconds=1)


def case(*, starts=(START,), gap=False, skip=(), two_quotes=False):
    schedule=freeze_schedule(starts,START-timedelta(days=1))
    decisions=[]; quote_sets={}; coverage=[]
    for o in schedule.opportunities:
        decisions.extend(Decision(o.oid,a,o.cutoff,"SKIP" if a in skip else "ENTER",
                                  "synthetic_decision_"+a) for a in ARMS)
        entry=o.cutoff+SEC
        exit_target=entry+HOLD
        when=exit_target+3*SEC if gap else exit_target
        e=Quote(o.oid+"-entry",1,entry,entry,"99","101")
        x=Quote(o.oid+"-exit",2,when,when,"92" if gap else "105","94" if gap else "107")
        rows=[e,x]
        if two_quotes:
            rows.append(Quote(o.oid+"-later",3,when+SEC,when+SEC,"110","112"))
        quote_sets[o.oid]=rows
        coverage.append(Coverage(o.oid,o.cutoff,o.latest_end,o.latest_end,
                                 "COMPLETE","synthetic_independent_coverage"))
    cost=Cost("2","0.30","0.20")
    return schedule, decisions, quote_sets, coverage,cost


def run(c, **overrides):
    s,ds,qs,cs,cost=c
    kwargs=dict(expected_schedule_digest=s.digest,decisions=ds,quotes_by_oid=qs,
                coverage=cs,cost=cost)
    kwargs.update(overrides)
    return label(s,**kwargs)


class EconomicLabelQA(unittest.TestCase):
    def test_id_compatible_with_ingress_and_schedule_digest(self):
        self.assertEqual(opportunity_id(START),"c5146841e90b9f2d96dd676f")
        s,*_=case()
        self.assertEqual(s.arms,ARMS)
        self.assertEqual(s,freeze_schedule((START,),s.frozen_at))
        self.assertEqual(run(case(),expected_schedule_digest="bad").status,"PRIMARY_BLOCKED")
        with self.assertRaises(ValueError):
            freeze_schedule((START,START+timedelta(minutes=15)),START-SEC)
        with self.assertRaises(ValueError):
            freeze_schedule((START,),START)
        with self.assertRaises(ValueError):
            opportunity_id(START+SEC)

    def test_bid_ask_exact_fees_no_double_spread(self):
        result=run(case())
        self.assertEqual(result.status,"SYNTHETIC_COMPLETE")
        self.assertEqual(len(result.labels),4)
        row=result.labels[0]
        self.assertEqual(row.state,"FILLED_SHADOW")
        self.assertEqual(row.entry_ask,D("101"))
        self.assertEqual(row.exit_bid,D("105"))
        self.assertEqual(row.round_trip_fees_usd,D(".50"))
        self.assertEqual(row.net_usd,D("7.50"))
        self.assertEqual(row.midpoint_net_usd_diagnostic,D("11.50"))
        self.assertEqual(row.midpoint_net_usd_diagnostic-row.net_usd,D("4.00"))
        self.assertEqual(row.stressed_entry,D("102.25"))
        self.assertEqual(row.stressed_exit,D("103.75"))
        self.assertEqual(row.stressed_fees_usd,D("1.00"))
        self.assertEqual(row.stressed_net_usd,D("2.00"))
        self.assertEqual(result.primary_total_usd["JOINT"],D("7.50"))

    def test_adverse_gap_first_observed_not_favorable_later(self):
        result=run(case(gap=True,two_quotes=True))
        row=result.labels[0]
        self.assertEqual(result.status,"SYNTHETIC_COMPLETE")
        self.assertEqual(row.exit_bid,D("92"))
        self.assertTrue(row.exit_quote_id.endswith("-exit"))
        self.assertEqual(row.exit_receipt_utc-row.entry_receipt_utc,HOLD+3*SEC)
        self.assertEqual(row.net_usd,D("-18.50"))
        self.assertEqual(row.stressed_net_usd,D("-24.00"))

    def test_cutoff_exact_and_pre_cutoff_event_excluded(self):
        c=case(); o=c[0].opportunities[0]; original=c[2][o.oid]
        original[:]=[
            Quote("exact",1,o.cutoff,o.cutoff,"1","2"),
            Quote("pre_event",2,o.cutoff-SEC,o.cutoff+SEC,"1","2"),
            replace(original[0],seq=3,receipt_utc=o.cutoff+2*SEC,event_utc=o.cutoff+2*SEC),
            replace(original[1],seq=4,receipt_utc=o.cutoff+2*SEC+HOLD,event_utc=o.cutoff+2*SEC+HOLD),
        ]
        result=run(c)
        self.assertEqual(result.status,"SYNTHETIC_COMPLETE")
        row=result.labels[0]
        self.assertTrue(row.entry_quote_id.endswith("-entry"))
        self.assertEqual(row.net_usd,D("7.50"))

    def test_entry_and_exit_receipt_boundaries_inclusive(self):
        c=case();o=c[0].opportunities[0];rows=c[2][o.oid]
        e=o.cutoff+ENTRY_WAIT; x=e+HOLD+ENTRY_WAIT
        rows[:]=[replace(rows[0],event_utc=e,receipt_utc=e),
                 replace(rows[1],event_utc=x,receipt_utc=x)]
        self.assertEqual(run(c).status,"SYNTHETIC_COMPLETE")
        rows[1]=replace(rows[1],event_utc=x+timedelta(microseconds=1),
                       receipt_utc=x+timedelta(microseconds=1))
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")

    def test_no_quote_unknown_even_verified_skip_or_nofill(self):
        c=case(skip=("L1S_ONLY",));o=c[0].opportunities[0]
        proof=NoFill(o.oid,"JOINT",o.oid+"-entry",o.cutoff+2*SEC,
                     "VERIFIED_REJECTED","synthetic_evidence","0","0")
        c[2][o.oid]=[]
        result=run(c,no_fills=(proof,))
        self.assertEqual(result.status,"PRIMARY_BLOCKED")
        self.assertEqual(len(result.labels),4)
        self.assertIsNone(result.primary_total_usd)
        self.assertTrue(all(x.state=="UNKNOWN" and x.net_usd is None for x in result.labels))

    def test_explicit_verified_zero_nofill_and_skip(self):
        c=case(skip=("L1S_ONLY",));o=c[0].opportunities[0]
        proof=NoFill(o.oid,"JOINT",o.oid+"-entry",o.cutoff+2*SEC,
                     "VERIFIED_REJECTED","synthetic_nofill_evidence","0","0")
        result=run(c,no_fills=(proof,))
        self.assertEqual(result.status,"SYNTHETIC_COMPLETE")
        rows={x.arm:x for x in result.labels}
        self.assertEqual(rows["JOINT"].state,"NO_FILL_VERIFIED_ZERO")
        self.assertEqual(rows["JOINT"].net_usd,D(0))
        self.assertEqual(rows["L1S_ONLY"].state,"SKIP_VERIFIED_ZERO")
        self.assertEqual(rows["L1S_ONLY"].net_usd,D(0))
        self.assertEqual(rows["OFI_ONLY"].state,"FILLED_SHADOW")
        self.assertEqual(result.primary_total_usd["JOINT"],D(0))
        self.assertEqual(result.primary_total_usd["OFI_ONLY"],D("7.50"))
        for bad in (replace(proof,fee_usd=".01"),replace(proof,filled_quantity=".01"),
                    replace(proof,receipt_utc=o.cutoff),replace(proof,quote_id="different"),
                    replace(proof,evidence_id="")):
            self.assertEqual(run(c,no_fills=(bad,)).status,"PRIMARY_BLOCKED")

    def test_missing_exit_or_unknown_coverage_blocks_primary(self):
        c=case();o=c[0].opportunities[0]
        c[2][o.oid].pop()
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")
        self.assertIsNone(run(c).stress_total_usd)
        c=case()
        c[3][0]=replace(c[3][0],state="UNKNOWN")
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")

    def test_future_stale_crossed_wrong_quote_block(self):
        for field in ("future","stale","crossed","symbol","seq","unit"):
            c=case();o=c[0].opportunities[0];q=c[2][o.oid][1]
            change={"future":{"event_utc":q.receipt_utc+timedelta(microseconds=1)},
                    "stale":{"event_utc":q.receipt_utc-3*SEC},
                    "crossed":{"bid":"108"},
                    "symbol":{"symbol":"BTCUSD"},
                    "seq":{"seq":4},"unit":{"units":"unknown"}}[field]
            c[2][o.oid][1]=replace(q,**change)
            self.assertEqual(run(c).status,"PRIMARY_BLOCKED",field)

    def test_missing_unknown_late_arm_preserved_primary_blocked(self):
        c=case();c[1].pop();r=run(c)
        self.assertEqual(len(r.labels),len(ARMS))
        self.assertEqual(r.status,"PRIMARY_BLOCKED")
        self.assertIsNone(r.primary_total_usd)
        c=case()
        c[1][0]=replace(c[1][0],receipt_utc=c[1][0].receipt_utc+SEC)
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")
        c=case();c[1][0]=replace(c[1][0],action="UNKNOWN")
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")

    def test_no_duplicate_or_unregistered_arm_rows(self):
        c=case();c[1].append(c[1][0])
        r=run(c)
        self.assertEqual(r.status,"PRIMARY_BLOCKED")
        self.assertEqual(len(r.labels),4)
        self.assertTrue(all(x.net_usd is None for x in r.labels))
        c=case();c[1][0]=replace(c[1][0],arm="CHERRY_PICKED")
        self.assertEqual(run(c).status,"PRIMARY_BLOCKED")

    def test_unknown_fee_wrong_currency_not_zero(self):
        c=case()
        self.assertEqual(run(c,cost=replace(c[4],state="UNKNOWN")).status,"PRIMARY_BLOCKED")
        self.assertEqual(run(c,cost=replace(c[4],currency="EUR")).status,"PRIMARY_BLOCKED")
        self.assertEqual(run(c,cost=replace(c[4],exit_fee_usd="NaN")).status,"PRIMARY_BLOCKED")
        self.assertEqual(run(c,cost=replace(c[4],entry_fee_usd="-1")).status,"PRIMARY_BLOCKED")

    def test_common_schedule_multi_opportunity_all_skip_rows(self):
        c=case(starts=(START,START+timedelta(minutes=45)),skip=("JOINT",))
        r=run(c)
        self.assertEqual(r.status,"SYNTHETIC_COMPLETE")
        self.assertEqual(len(r.labels),8)
        self.assertEqual(r.primary_total_usd["JOINT"],D(0))
        self.assertEqual(r.primary_total_usd["L1S_ONLY"],D("15.00"))
        c[2].pop(c[0].opportunities[1].oid)
        r=run(c)
        self.assertEqual(r.status,"PRIMARY_BLOCKED")
        self.assertEqual(len(r.labels),8)
        self.assertIsNone(r.primary_total_usd)
        self.assertTrue(all(x.net_usd is None for x in r.labels[4:]))


if __name__=="__main__":
    unittest.main()
