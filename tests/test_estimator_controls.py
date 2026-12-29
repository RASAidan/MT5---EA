from dataclasses import replace
from fractions import Fraction
from datetime import timedelta
import unittest

from research.estimator_controls.harness import (
    WORLD_SEED, COOLDOWN, PLANT, exact_moments, master_schedule, make_world,
    records_for, score_world, run_controls, unsafe_leak_diagnostic, wilson95,
)


class EstimatorControls(unittest.TestCase):
    def test_exact_enumerated_world_expectations_and_variance(self):
        a=exact_moments("null"); b=exact_moments("planted"); f=exact_moments("future_leak")
        self.assertEqual((a["candidate"],a["control"],a["delta"]),
                         (Fraction(-1,2),Fraction(-1,2),0))
        self.assertEqual((b["candidate"],b["control"],b["delta"]),
                         (Fraction(1,2),Fraction(-1,2),1))
        self.assertEqual((f["candidate"],f["control"],f["delta"]),
                         (Fraction(3,2),Fraction(-1,2),2))
        self.assertEqual(a["variance"],Fraction(17,2))
        self.assertEqual(b["variance"],Fraction(17,2))
        self.assertEqual(f["variance"],Fraction(9,2))

    def test_master_schedule_independent_of_world_and_signal_masks(self):
        schedule=master_schedule()
        self.assertEqual(schedule,master_schedule())
        self.assertEqual(len(schedule.raw_slots),462)
        self.assertEqual(len(schedule.opportunities),154)
        self.assertEqual(len(set(o.oid for o in schedule.opportunities)),154)
        for a,b in zip(schedule.opportunities,schedule.opportunities[1:]):
            self.assertGreaterEqual(b.raw_m15-a.raw_m15,COOLDOWN)
            self.assertGreaterEqual(b.decision,a.end)
        self.assertEqual(len({o.decision.isocalendar().week for o in schedule.opportunities}),26)
        for name in ("null","planted","future_leak"):
            for seed in (WORLD_SEED,WORLD_SEED+10007):
                world=make_world(name,seed,schedule)
                self.assertEqual(tuple(r.slot for r in world.rows),schedule.opportunities)
                self.assertEqual(world.schedule_digest,schedule.digest)

    def test_all_skip_keeps_entire_master_denominator(self):
        schedule=master_schedule()
        w=make_world("null",WORLD_SEED,schedule)
        changed=replace(w,rows=tuple(replace(r,candidate=replace(r.candidate,selected=False),
                                            control=replace(r.control,selected=False)) for r in w.rows))
        records=records_for(changed,schedule)
        self.assertEqual(len(records),154)
        self.assertTrue(all(r.candidate.trace==r.control.trace=="verified_skip" for r in records))
        result=score_world(changed,schedule,16)
        self.assertEqual(result["opportunities"],154)
        self.assertEqual(result["paired_mean_net_opportunity_bps"],0)
        self.assertEqual(result["weekly_block_bootstrap_95"],[0,0])

    def test_winners_only_or_retrospective_cooldown_rejected(self):
        schedule=master_schedule(); w=make_world("null",WORLD_SEED,schedule)
        selected_only=tuple(r for r in w.rows if r.candidate.selected)
        self.assertLess(len(selected_only),154)
        with self.assertRaisesRegex(ValueError,"manifest"):
            score_world(replace(w,rows=selected_only),schedule,16)
        forged=replace(schedule,opportunities=schedule.opportunities[:-1])
        with self.assertRaisesRegex(ValueError,"manifest"):
            records_for(w,forged)

    def test_exact_realized_planted_shift_scaled_by_all_scheduled_count(self):
        schedule=master_schedule()
        a=make_world("null",WORLD_SEED,schedule); b=make_world("planted",WORLD_SEED,schedule)
        self.assertEqual(a.rows,b.rows)
        base=score_world(a,schedule,16); planted=score_world(b,schedule,16)
        elected=sum(r.candidate.selected for r in a.rows)
        self.assertAlmostEqual(planted["paired_mean_net_opportunity_bps"]-
                               base["paired_mean_net_opportunity_bps"],
                               PLANT*elected/len(a.rows),places=12)
        row=base["cohort_pnl"]["synthetic_world"]
        self.assertAlmostEqual(base["paired_mean_net_opportunity_bps"],
            (row["candidate_known_pnl"]-row["control_known_pnl"])/len(a.rows),places=12)
        self.assertEqual(row["candidate_executed"]+row["candidate_skip"],154)

    def test_future_only_bait_and_mislabeled_late_provenance_rejected(self):
        schedule=master_schedule(); w=make_world("future_leak",WORLD_SEED,schedule)
        with self.assertRaisesRegex(ValueError,"noncausal selector"):
            score_world(w,schedule,16)
        late=make_world("null",WORLD_SEED,schedule); r=late.rows[0]
        bad=replace(r,candidate=replace(r.candidate,available_utc=r.slot.decision+timedelta(microseconds=1)))
        with self.assertRaisesRegex(ValueError,"noncausal selector"):
            score_world(replace(late,rows=(bad,)+late.rows[1:]),schedule,16)
        bad=replace(r,candidate=replace(r.candidate,provenance="FUTURE_ONLY_BAIT"))
        with self.assertRaisesRegex(ValueError,"noncausal selector"):
            score_world(replace(late,rows=(bad,)+late.rows[1:]),schedule,16)
        self.assertIsInstance(unsafe_leak_diagnostic(w),float)
        with self.assertRaises(ValueError):
            unsafe_leak_diagnostic(late)

    def test_small_fixed_replication_diagnostics_not_single_path_claim(self):
        report=run_controls(16,64)
        self.assertTrue(report["synthetic_only"])
        self.assertEqual(report["scheduled_count"],154)
        for name in ("null","planted"):
            r=report["worlds"][name]
            # Broad ensemble check around exact MC error, not a guarantee
            # or a claim that any single null path must be negative.
            self.assertLess(abs(r["bias_over_exact_mc_se"]),4)
            self.assertLessEqual(r["covered_paths"],16)
            self.assertEqual(r["empirical_coverage"],r["covered_paths"]/16)
            lo,hi=r["coverage_mc_wilson_95"]
            self.assertLessEqual(lo,r["empirical_coverage"])
            self.assertGreaterEqual(hi,r["empirical_coverage"])
            self.assertLessEqual(r["positive_paths"]+r["negative_paths"],16)
        leak=report["worlds"]["future_leak"]
        self.assertEqual(leak["blocked_paths"],16)
        self.assertIsNone(leak["approved_estimate"])
        self.assertLess(abs(leak["unsafe_bias_bps"])/leak["exact_unsafe_mc_se_bps"],4)

    def test_invalid_diagnostic_budget_and_coverage_counts(self):
        with self.assertRaises(ValueError):
            run_controls(0,64)
        with self.assertRaises(ValueError):
            run_controls(4,2001)
        with self.assertRaises(ValueError):
            wilson95(5,4)


if __name__=="__main__":
    unittest.main()
