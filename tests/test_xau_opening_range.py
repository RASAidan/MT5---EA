from dataclasses import replace
from datetime import timedelta,timezone
import random
import unittest

from research.xau_opening_range.fixture import (
    synthetic_sessions,signal,slots,evaluate,matched_draw,SEED,NULL_SEED)


class OpeningRangeTests(unittest.TestCase):
    def test_causal_signal_same_before_future_mutation(self):
        data=synthetic_sessions()
        s=data[30]
        original=signal(s.bars[:3])
        future=tuple(replace(b,cl=b.cl+1,hi=max(b.hi,b.cl+1)) for b in s.bars[3:])
        changed=replace(s,bars=s.bars[:3]+future)
        self.assertEqual(signal(changed.bars[:3]),original)
        with self.assertRaises(ValueError):
            signal(changed.bars)

    def test_engineered_control_does_not_change_signals_or_buckets(self):
        a=slots(synthetic_sessions())
        b=slots(synthetic_sessions(engineered=True))
        self.assertEqual([(x.day,x.side,x.bucket) for x in a],[(x.day,x.side,x.bucket) for x in b])
        self.assertEqual(len(a),240)
        self.assertEqual(sum(x.side!=0 for x in a),90)

    def test_matched_draw_counts_side_bucket_and_no_duplicate_sessions(self):
        all_slots=slots(synthetic_sessions())
        selected=[x for x in all_slots if x.side]
        group={b:[s for s in all_slots if s.bucket==b] for b in ("low","high")}
        sides={b:[s.side for s in selected if s.bucket==b] for b in ("low","high")}
        pairs=matched_draw(group,sides,random.Random(NULL_SEED))
        self.assertEqual(len(pairs),len(selected))
        self.assertEqual(len({s.day for s,d in pairs}),len(pairs))
        for bucket in ("low","high"):
            for side in (-1,1):
                self.assertEqual(sum(s.bucket==bucket and d==side for s,d in pairs),
                                 sum(s.bucket==bucket and s.side==side for s in selected))

    def test_no_drift_cost_and_opportunity_denominator(self):
        r=evaluate(synthetic_sessions(seed=SEED))
        self.assertEqual(r["signals"],90)
        self.assertEqual(r["verified_no_signal_slots"],150)
        self.assertAlmostEqual(r["candidate_mean_gross_bps_per_signal"],2.274126006555437)
        base=r["cost_sensitivity_bps"]["5"]
        stress=r["cost_sensitivity_bps"]["10"]
        self.assertAlmostEqual(base["candidate_mean_net_bps_per_signal"],-2.725873993444563)
        self.assertAlmostEqual(base["candidate_mean_net_bps_per_scheduled_slot"],-1.0222027475417113)
        self.assertAlmostEqual(stress["candidate_mean_net_bps_per_signal"],base["candidate_mean_net_bps_per_signal"]-5)
        self.assertFalse(r["promotion_allowed"])

    def test_engineered_positive_control_detects_known_artificial_drift(self):
        r=evaluate(synthetic_sessions(engineered=True))
        self.assertAlmostEqual(r["candidate_mean_gross_bps_per_signal"],14.276340190397052)
        self.assertGreater(r["cost_sensitivity_bps"]["10"]["candidate_mean_net_bps_per_signal"],0)
        self.assertFalse(r["promotion_allowed"])

    def test_missing_or_untrusted_session_rejected(self):
        data=synthetic_sessions()
        with self.assertRaises(ValueError):
            evaluate(data[:-1])
        bad=replace(data[30],bars=data[30].bars[:-1])
        with self.assertRaises(ValueError):
            evaluate(data[:30]+[bad]+data[31:])
        bad_bar=replace(data[30].bars[0],start=data[30].bars[0].start.astimezone(timezone(timedelta(hours=1))))
        bad=replace(data[30],bars=(bad_bar,)+data[30].bars[1:])
        with self.assertRaises(ValueError):
            evaluate(data[:30]+[bad]+data[31:])

    def test_reproducible_fixed_seed(self):
        self.assertEqual(evaluate(synthetic_sessions()),evaluate(synthetic_sessions()))


if __name__=="__main__":
    unittest.main()
