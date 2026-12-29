import unittest
from dataclasses import replace
from research import synthetic_impulse_control as s

class SyntheticImpulseTests(unittest.TestCase):
    def setUp(self):
        self.slots = s.make_world(0)
        self.event = self.slots[0]

    def test_exact_null_and_plant(self):
        expected = {(0,"base"):(-248,-302,.84375),(0,"stress"):(-696,-750,.84375),
                    (8,"base"):(264,-302,8.84375),(8,"stress"):(-184,-750,8.84375)}
        for (delta,name), want in expected.items():
            result = s.score(s.make_world(delta),s.COSTS[name])
            self.assertEqual((result["event_total_net_bp"],result["control_total_net_bp"],result["paired_mean_delta_bp"]),want)
            self.assertEqual(result["pairs"],64)

    def test_planted_delta_exact_each_event(self):
        for n,p in zip(s.make_world(0),s.make_world(8)):
            self.assertEqual((n.pair_id,n.decision_sec,n.direction,n.event,n.volatility_bucket),
                             (p.pair_id,p.decision_sec,p.direction,p.event,p.volatility_bucket))
            for cost in s.COSTS.values():
                self.assertEqual(s.label(p,cost)-s.label(n,cost),8 if n.arm=="event" else 0)

    def test_future_or_impossible_event_clock(self):
        t=self.event.decision_sec
        for e in (replace(self.event.event,receipt_sec=t+1),
                  replace(self.event.event,event_sec=t-1,receipt_sec=t-2),
                  replace(self.event.event,baseline_end_sec=t-4),
                  replace(self.event.event,event_sec=t-s.MAX_EVENT_AGE-1,baseline_end_sec=t-s.MAX_EVENT_AGE-2)):
            self.assertIsNone(s.label(replace(self.event,event=e),s.COSTS["base"]))

    def test_wrong_impulse_sign_or_threshold(self):
        for z in (-30,25,10,0):
            self.assertEqual(s.classify(replace(self.event,event=replace(self.event.event,impulse_z_tenths=z))),"UNKNOWN")

    def test_unknown_tape_blocks_pair(self):
        broken=(replace(self.event,complete_through_cutoff=False),)+self.slots[1:]
        with self.assertRaisesRegex(ValueError,"unknown outcome"):
            s.score(broken,s.COSTS["base"])

    def test_first_quote_and_gap_not_double_counted(self):
        slot=self.event
        entry=s.first_quote(slot.quotes,slot.decision_sec)
        exit_q=s.first_quote(slot.quotes,entry.receipt_sec+s.HOLD)
        self.assertEqual(entry.receipt_sec,slot.decision_sec+3)
        self.assertEqual(exit_q.receipt_sec,entry.receipt_sec+s.HOLD+3)
        self.assertEqual(entry.mid_units,s.MID+2)
        raw=slot.direction*(exit_q.mid_units-entry.mid_units)
        self.assertEqual(s.label(slot,s.COSTS["base"]),raw-3)
        self.assertEqual(s.label(slot,s.COSTS["stress"]),raw-10)

    def test_cached_first_or_late_quote_never_replaced(self):
        slot=self.event
        q=list(slot.quotes)
        q[1]=replace(q[1],vendor_sec=slot.decision_sec-1)
        self.assertIsNone(s.label(replace(slot,quotes=tuple(q)),s.COSTS["base"]))
        q=list(slot.quotes)
        q[1]=replace(q[1],vendor_sec=slot.decision_sec+6,receipt_sec=slot.decision_sec+6)
        self.assertIsNone(s.label(replace(slot,quotes=tuple(q)),s.COSTS["base"]))

    def test_impossible_or_duplicate_receipt(self):
        q=list(self.event.quotes)
        q[1]=replace(q[1],vendor_sec=q[1].receipt_sec+1)
        self.assertIsNone(s.label(replace(self.event,quotes=tuple(q)),s.COSTS["base"]))
        q=list(self.event.quotes)
        q[2]=replace(q[2],receipt_sec=q[1].receipt_sec,vendor_sec=q[1].receipt_sec)
        self.assertIsNone(s.label(replace(self.event,quotes=tuple(q)),s.COSTS["base"]))

    def test_pair_matching_nonoverlap_and_schedule(self):
        control=self.slots[1]
        for bad in (replace(control,volatility_bucket="unmatched"),replace(control,direction=-control.direction),
                    replace(control,pair_id=1000),replace(control,decision_sec=self.event.decision_sec)):
            with self.assertRaises(ValueError):
                s.score((self.event,bad)+self.slots[2:],s.COSTS["base"])
        with self.assertRaisesRegex(ValueError,"incomplete"):
            s.score(self.slots[:-2],s.COSTS["base"])

if __name__=="__main__":
    unittest.main()
