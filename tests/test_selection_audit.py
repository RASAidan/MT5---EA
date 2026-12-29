from dataclasses import replace
import math
import unittest
from unittest.mock import patch

from research.selection_audit import max_t
from research.selection_audit.example import example,PREDECLARED_FLIP


class SelectionAdjustmentTests(unittest.TestCase):
    def setUp(self):
        self.schedule,self.family,self.rows=example()

    def test_predeclared_positive_naive_becomes_nonpositive_family(self):
        r=max_t.evaluate(self.schedule,self.family,self.rows)
        a=r["variants"][PREDECLARED_FLIP]
        self.assertEqual(r["weeks"],26)
        self.assertEqual(r["scheduled_opportunities"],102)
        self.assertEqual(set(r["weekly_opportunity_counts"]),{2,3,4,5,6})
        self.assertAlmostEqual(a["mean_net_opportunity_bps"],.4053669822186567)
        self.assertAlmostEqual(a["cluster_se_bps"],.19663735731176732)
        self.assertAlmostEqual(a["naive_one_sided_lower_bps"],.08300380503726928)
        self.assertAlmostEqual(a["family_one_sided_lower_bps"],-.09953648587234315)
        self.assertGreater(a["naive_one_sided_lower_bps"],0)
        self.assertLessEqual(a["family_one_sided_lower_bps"],0)
        self.assertFalse(r["promotion_allowed"])
        self.assertTrue(r["mechanics_only"])

    def test_common_calendar_resampling_identical_variants(self):
        a=[row for row in self.rows if row.variant=="A"]
        rows=[replace(row,variant=v) for v in self.family for row in a]
        r=max_t.evaluate(self.schedule,self.family,rows,replications=300)
        for v in self.family:
            stats=r["variants"][v]
            self.assertEqual(stats["naive_critical_t"],stats["family_critical_t"])
            self.assertEqual(stats["naive_one_sided_lower_bps"],stats["family_one_sided_lower_bps"])

    def test_reproducible_seed_and_input_order(self):
        r=max_t.evaluate(self.schedule,self.family,self.rows,replications=300)
        self.assertEqual(r,max_t.evaluate(list(reversed(self.schedule)),self.family,
                                           list(reversed(self.rows)),replications=300))
        self.assertNotEqual(r,max_t.evaluate(self.schedule,self.family,self.rows,
                                              replications=300,seed=999))

    def test_one_sided_not_absolute_max(self):
        self.assertEqual(max_t.one_sided_max([-9,-2,-1]),-1)
        self.assertEqual(max_t.one_sided_max([-10,2,3]),3)
        self.assertEqual(max_t.upper_quantile([4,1,2,3],.75),3)

    def test_no_fill_zero_and_cost_denominator_all_opportunities(self):
        r=max_t.evaluate(self.schedule,self.family,self.rows,replications=300)
        rows=[row for row in self.rows if row.variant=="A"]
        self.assertEqual(len(rows),102)
        self.assertEqual(sum(row.trace=="verified_no_fill" for row in rows),9)
        expected=math.fsum(row.gross_bps-row.cost_bps for row in rows)/102
        self.assertEqual(r["variants"]["A"]["verified_no_fill"],9)
        self.assertAlmostEqual(r["variants"]["A"]["mean_net_opportunity_bps"],expected)

    def test_missing_variant_or_opportunity_and_duplicate_rejected(self):
        for rows in (self.rows[:-1], [r for r in self.rows if r.variant!="C"],
                     self.rows+[self.rows[0]], self.rows+[replace(self.rows[0],key="NOT_SCHEDULED")]):
            with self.assertRaises(ValueError):
                max_t.evaluate(self.schedule,self.family,rows,replications=100)

    def test_incomplete_no_fill_and_invalid_cost_rejected(self):
        for row in (replace(self.rows[0],trace="incomplete",gross_bps=None,cost_bps=None),
                    replace(self.rows[0],trace="verified_no_fill",gross_bps=None,cost_bps=0),
                    replace(self.rows[0],trace="verified_no_fill",gross_bps=1,cost_bps=0),
                    replace(self.rows[0],trace="filled",gross_bps=1,cost_bps=-1),
                    replace(self.rows[0],trace="filled",gross_bps=float("nan"),cost_bps=0)):
            with self.assertRaises(ValueError):
                max_t.evaluate(self.schedule,self.family,[row]+self.rows[1:],replications=100)

    def test_zero_original_cluster_se_rejected(self):
        rows=[replace(r,trace="verified_no_fill",gross_bps=0,cost_bps=0)
              if r.variant=="B" else r for r in self.rows]
        with self.assertRaisesRegex(ValueError,"zero/undefined cluster SE"):
            max_t.evaluate(self.schedule,self.family,rows,replications=100)

    def test_zero_bootstrap_cluster_se_rejects_whole_family(self):
        original=max_t.cluster_mean_se
        calls=0
        def fail_bootstrap(blocks):
            nonlocal calls
            calls+=1
            if calls>len(self.family):
                raise ValueError("zero")
            return original(blocks)
        with patch.object(max_t,"cluster_mean_se",side_effect=fail_bootstrap):
            with self.assertRaisesRegex(ValueError,"zero/undefined bootstrap SE"):
                max_t.evaluate(self.schedule,self.family,self.rows,replications=100)

    def test_invalid_calendar_or_family_rejected(self):
        for schedule,family in ((self.schedule[:-1],self.family),
                                (self.schedule+[self.schedule[0]],self.family),
                                (self.schedule,("A","B","B")),
                                ([replace(self.schedule[0],week=(2021,99))]+self.schedule[1:],self.family)):
            with self.assertRaises(ValueError):
                max_t.evaluate(schedule,family,self.rows,replications=100)

    def test_too_few_weeks_fails_closed(self):
        schedule=self.schedule[:2]
        keys={x.key for x in schedule}
        with self.assertRaisesRegex(ValueError,"calendar weeks"):
            max_t.evaluate(schedule,self.family,[r for r in self.rows if r.key in keys],replications=100)


if __name__=="__main__":
    unittest.main()
