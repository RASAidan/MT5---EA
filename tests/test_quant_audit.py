from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from research.quant_audit.evaluator import Opportunity, evaluate, validate, weekly_bootstrap
from research.quant_audit.examples import executed, skipped, incomplete, examples


class ScheduledAuditTests(unittest.TestCase):
    def setUp(self):
        self.a=datetime(2023,1,2,14,tzinfo=timezone.utc)
        self.b=self.a+timedelta(days=7)

    def test_mean_R_positive_but_notional_negative(self):
        x,_=examples()
        result=evaluate(x,('A','B'))
        self.assertAlmostEqual(result["position_R_diagnostic_mean"]["candidate"],.5)
        self.assertAlmostEqual(result["executed_notional_bps_diagnostic_mean"]["candidate"],-40)
        self.assertAlmostEqual(result["paired_mean_net_opportunity_bps"],-40)
        self.assertEqual(result["cohort_pnl"]["BTC_synthetic"]["candidate_known_pnl"],-8)
        self.assertEqual(result["paired_scenario_sensitivity_bps"],[-40,-40])
        self.assertEqual(result["promotion"],"not_evaluated_no_promotions")

    def test_missingness_reverses_naive_estimate(self):
        _,x=examples()
        result=evaluate(x,('C','D'))
        self.assertEqual(result["opportunities"],2)
        self.assertEqual(result["fully_observed_pairs"],1)
        self.assertIsNone(result["paired_mean_net_opportunity_bps"])
        self.assertIsNone(result["weekly_block_bootstrap_95"])
        self.assertEqual(result["status"],"incomplete_trace_reject_inference")
        self.assertAlmostEqual(result["complete_case_diagnostic_only_bps"],20)
        self.assertEqual(result["paired_scenario_sensitivity_bps"],[-40,-5])
        self.assertEqual(result["cohort_pnl"]["BTC_synthetic"]["candidate_known_pnl"],2)
        self.assertEqual(result["cohort_pnl"]["BTC_synthetic"]["candidate_pnl_scenario_low"],-8)
        self.assertEqual(result["cohort_pnl"]["BTC_synthetic"]["candidate_pnl_scenario_high"],-1)

    def test_verified_skip_is_opportunity_zero_not_position_R(self):
        rows=[Opportunity("A",1000,skipped(self.a),executed(self.a,2,1,1)),
              Opportunity("B",1000,executed(self.b,3,1,1),skipped(self.b))]
        result=evaluate(rows,('A','B'))
        self.assertEqual(result["fully_observed_pairs"],2)
        self.assertEqual(result["position_R_diagnostic_mean"]["candidate"],2)
        self.assertEqual(result["paired_mean_net_opportunity_bps"],5)

    def test_missing_cost_and_unknown_skip_rejected(self):
        a=executed(self.a,1,0,1)
        for leg in (replace(a,cost=None),replace(skipped(self.a),cost=None),
                    replace(incomplete(self.a,-10,10),sensitivity_bps=None),
                    incomplete(self.a,-float("inf"),10)):
            with self.assertRaises(ValueError):
                validate([Opportunity("A",1000,leg,a)],("A",))

    def test_matching_and_nonoverlap(self):
        a=executed(self.a,1,0,1)
        r=Opportunity("A",1000,a,a)
        with self.assertRaises(ValueError):
            validate([r,r],('A','B'))
        with self.assertRaises(ValueError):
            validate([r,replace(r,key="B")],("A","B"))
        for control in (replace(a,eligible=False),replace(a,side="short"),
                        replace(a,volatility_bucket="high"),replace(a,start=self.b,end=self.b+timedelta(hours=2))):
            with self.assertRaises(ValueError):
                validate([replace(r,control=control)],("A",))

    def test_half_open_windows_and_cohorts(self):
        a=executed(self.a,1,0,1)
        next_leg=executed(a.end,1,0,1)
        gold=executed(self.a,-1,0,1,"XAU_synthetic")
        result=evaluate([Opportunity("A",1000,a,a),Opportunity("B",1000,next_leg,next_leg),
                         Opportunity("C",1000,gold,gold)],("A","B","C"))
        self.assertEqual(result["cohort_pnl"]["BTC_synthetic"]["opportunities"],2)
        self.assertEqual(result["cohort_pnl"]["XAU_synthetic"]["opportunities"],1)
        self.assertIsNone(result["weekly_block_bootstrap_95"])

    def test_bootstrap_reproducible_whole_weeks(self):
        rows=[((2023,1),10),((2023,1),30),((2023,2),-10)]
        first=weekly_bootstrap(rows)
        self.assertEqual(first,weekly_bootstrap(rows))
        self.assertEqual(first,[-10,20])
        self.assertIsNone(weekly_bootstrap(rows[:2]))

    def test_incomplete_both_arms_bounds_cross_extrema(self):
        a=incomplete(self.a,-50,20)
        b=incomplete(self.a,-10,40)
        result=evaluate([Opportunity("A",1000,a,b)],("A",))
        self.assertEqual(result["paired_scenario_sensitivity_bps"],[-90,30])
        self.assertIsNone(result["complete_case_diagnostic_only_bps"])

    def test_preregistered_schedule_detects_omitted_rows(self):
        x,_=examples()
        with self.assertRaises(ValueError):
            evaluate(x[:1],("A","B"))
        with self.assertRaises(ValueError):
            evaluate(x,("A",))
        with self.assertRaises(ValueError):
            evaluate(x,("A","A"))
        with self.assertRaises(ValueError):
            evaluate(x,())
    def test_utc_reference_notional_and_cost_checks(self):
        a=executed(self.a,2,1,1)
        for r in (Opportunity("A",0,a,a),Opportunity("A",1000,replace(a,cost=-1),a),
                  Opportunity("A",1000,replace(a,start=self.a.replace(tzinfo=None)),a)):
            with self.assertRaises(ValueError):
                evaluate([r],('A',))


if __name__=="__main__":
    unittest.main()
