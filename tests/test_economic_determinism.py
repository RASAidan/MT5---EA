"""Independent synthetic regression tests for Decimal-context isolation."""
from dataclasses import replace
from decimal import (Decimal as D, Inexact, Rounded, ROUND_CEILING, ROUND_DOWN,
                     ROUND_UP, getcontext, localcontext)
import unittest
from test_economic_label import case, run


class EconomicDeterminismQA(unittest.TestCase):
    def precise_case(self):
        c = case()
        op = c[0].opportunities[0]
        quotes = c[2][op.oid]
        quotes[0] = replace(quotes[0], bid="99.1234567890", ask="101.1234567890")
        quotes[1] = replace(quotes[1], bid="105.9876543210", ask="107.9876543210")
        return c, replace(c[4], quantity_base="2.123456789")

    def test_net_and_stress_exact_across_ambient_contexts(self):
        c, cost = self.precise_case()
        expected = run(c, cost=cost)
        self.assertEqual(expected.status, "SYNTHETIC_COMPLETE")
        self.assertEqual(expected.primary_total_usd["JOINT"], D("9.8289132723624447480"))
        self.assertEqual(expected.stress_total_usd["JOINT"], D("4.0202712998624447480"))
        for prec in (8, 12, 28, 60):
            for rounding in (ROUND_DOWN, ROUND_UP, ROUND_CEILING):
                with self.subTest(prec=prec, rounding=rounding):
                    with localcontext() as ctx:
                        ctx.prec = prec
                        ctx.rounding = rounding
                        self.assertEqual(run(c, cost=cost), expected)

    def test_caller_traps_flags_and_context_unchanged(self):
        c, cost = self.precise_case()
        with localcontext() as ctx:
            ctx.prec = 8
            ctx.Emax = 3
            ctx.Emin = -3
            ctx.traps[Inexact] = True
            ctx.traps[Rounded] = True
            ctx.clear_flags()
            before = ctx.copy()
            r = run(c, cost=cost)
            self.assertEqual(r.status, "SYNTHETIC_COMPLETE")
            self.assertEqual(getcontext().prec, before.prec)
            self.assertEqual(getcontext().Emax, before.Emax)
            self.assertEqual(getcontext().Emin, before.Emin)
            self.assertEqual(getcontext().rounding, before.rounding)
            self.assertEqual(dict(getcontext().traps), dict(before.traps))
            self.assertEqual(dict(getcontext().flags), dict(before.flags))

    def test_excess_input_precision_and_exponents_fail_closed(self):
        c = case()
        for qty in ("1.123456789012345678901", "1E-11", "1E11", "NaN"):
            with self.subTest(qty=qty):
                r = run(c, cost=replace(c[4], quantity_base=qty))
                self.assertEqual(r.status, "PRIMARY_BLOCKED")
                self.assertIsNone(r.primary_total_usd)
        for fee in ("0E-999999999", "0E+999999999", "0E-30"):
            with self.subTest(fee=fee):
                r = run(c, cost=replace(c[4], entry_fee_usd=fee))
                self.assertEqual(r.status, "PRIMARY_BLOCKED")
                self.assertIsNone(r.primary_total_usd)

    def test_valid_zero_quantum_does_not_pollute_exact_results(self):
        c = case()
        a = run(c, cost=replace(c[4], entry_fee_usd="0"))
        b = run(c, cost=replace(c[4], entry_fee_usd="0E-29"))
        self.assertEqual(a, b)
        self.assertEqual(a.status, "SYNTHETIC_COMPLETE")

if __name__ == "__main__":
    unittest.main()
