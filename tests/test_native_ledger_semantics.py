"""Extra synthetic discriminator fixtures; existing 15-row ledger remains frozen."""
import unittest

from research.native_ledger_smoke.reference import Bar, DAY, bar, evaluate, make_bars

NOON = DAY + 12 * 3600


class NativeLedgerSemanticDiscriminators(unittest.TestCase):
    def test_s16_impulse_uses_noon_open_not_noon_close(self):
        h, d = make_bars(NOON, 1, 1.0, "")
        anchor = h[240].cl
        # Noon opens +0.3 and closes at anchor; final close is anchor+1.0.
        # The actual impulse rounds to 700 milliunits; close-based mutation gives 1000.
        h[241] = bar(NOON, anchor + 0.3, anchor)
        self.assertEqual(evaluate(h, d, NOON), ("weak_impulse", 0, "700", "4000"))

    def test_s17_daily_true_range_uses_previous_close(self):
        h, d = make_bars(NOON, 1, 1.05, "")
        # Prior daily open differs but is not part of the next bar TR.
        # Correct ATR 4.0; previous-open mutation 4.4 and weak impulse.
        d[0] = Bar(d[0].time, 110, 110, 99, 100)
        self.assertEqual(evaluate(h, d, NOON), ("qualifies", 1, "1050", "4000"))

    def test_s18_hourly_true_range_uses_previous_close(self):
        h, d = make_bars(NOON, 1, 0, "")
        anchor = h[240].cl
        # All fourteen actual hourly TRs are zero. The preceding bar's
        # open differs from its close, so an open-based TR would be nonzero.
        for i in range(228, 243):
            h[i] = Bar(h[i].time, anchor, anchor, anchor, anchor)
        h[228] = Bar(h[228].time, anchor + 2, anchor + 2, anchor, anchor)
        self.assertEqual(evaluate(h, d, NOON), ("zero_range", 0, "0", "4000"))

    def test_s19_hourly_window_includes_last_completed_bar(self):
        h, d = make_bars(NOON, 1, 1.25, "")
        anchor = h[240].cl
        # Only the final included hourly bar has nonzero TR. A one-bar
        # left shift excludes it, giving zero_range rather than qualifies.
        for i in range(227, 242):
            h[i] = Bar(h[i].time, anchor, anchor, anchor, anchor)
        h[242] = Bar(h[242].time, anchor, anchor + 1.25, anchor, anchor + 1.25)
        self.assertEqual(evaluate(h, d, NOON), ("qualifies", 1, "1250", "4000"))


if __name__ == "__main__":
    unittest.main()
