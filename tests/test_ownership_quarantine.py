from dataclasses import replace
import unittest

from research.ownership_audit.model import (
    Decision, Evidence, ManualReview, OwnershipAuditor, QuarantineStore, Snapshot, SyntheticRace)


def evidence(record="d1", origin="terminal-A/instance-1", magic=30003003,
             request="req-A", symbol="BTC_synthetic"):
    return Evidence(record,"pos-"+record,symbol,magic,origin,request)


def auditor(store=None):
    return OwnershipAuditor("terminal-A/instance-1","BTC_synthetic",30003003,
                            frozenset({"req-A"}),store or QuarantineStore())


def snapshot(seq=1, **kwargs):
    return replace(Snapshot(seq,"demo",True,1,1),**kwargs)


class OwnershipTests(unittest.TestCase):
    def test_interleaved_two_check_then_act_receipts(self):
        broker=SyntheticRace()
        _, clear_a=broker.check()
        _, clear_b=broker.check()
        self.assertTrue(clear_a and clear_b)
        first=evidence("a")
        foreign=evidence("b",origin="terminal-B/instance-2",request="req-B")
        self.assertTrue(broker.simulate_receipt_from_stale_check(clear_a,first))
        self.assertTrue(broker.simulate_receipt_from_stale_check(clear_b,foreign))
        self.assertEqual(len(broker.synthetic_records),2)
        desk=auditor()
        decision=desk.preflight(snapshot(3,terminal_count=2,instance_count=2,
                                         positions=tuple(broker.synthetic_records),deals=(foreign,)))
        self.assertEqual(decision,Decision.QUARANTINE)
        self.assertIn("foreign_or_unattributed_active_record",desk.store.reasons)
        self.assertIn("topology_not_exclusive_or_unknown",desk.store.reasons)

    def test_external_record_between_occupancy_check_and_receipt(self):
        broker=SyntheticRace()
        _,clear=broker.check()
        foreign=evidence("foreign",origin=None,request=None,magic=0)
        broker.inject_external_record(foreign)
        self.assertTrue(broker.simulate_receipt_from_stale_check(clear,evidence("own")))
        desk=auditor()
        self.assertEqual(desk.preflight(snapshot(2,positions=tuple(broker.synthetic_records))),
                         Decision.QUARANTINE)
        self.assertEqual(len(broker.synthetic_records),2) # no autonomous close

    def test_same_magic_different_instance_or_missing_provenance(self):
        for record in (evidence(origin="terminal-B",request="req-B"),
                       evidence(origin=None,request=None),evidence(request="unknown")):
            desk=auditor()
            self.assertEqual(desk.preflight(snapshot(deals=(record,))),Decision.QUARANTINE)
            self.assertIn("unreviewed_foreign_or_unattributed_deal",desk.store.reasons)

    def test_known_own_evidence_occupied_and_exact_duplicate_id(self):
        desk=auditor()
        own=evidence()
        self.assertEqual(desk.preflight(snapshot(positions=(own,),deals=(own,own))),Decision.OCCUPIED)
        self.assertEqual(desk.preflight(snapshot(2,deals=(own,))),Decision.READY)
        self.assertEqual(len(desk.store.observed_deals),1)

    def test_conflicting_deal_id_latches_even_if_flat(self):
        desk=auditor()
        own=evidence()
        desk.preflight(snapshot(deals=(own,)))
        changed=replace(own,position_id="changed")
        self.assertEqual(desk.preflight(snapshot(2,deals=(changed,))),Decision.QUARANTINE)
        self.assertIn("conflicting_deal_id",desk.store.reasons)
        self.assertFalse(desk.manual_release(snapshot(3,deals=(changed,)),ManualReview(3,frozenset(),True)))
        self.assertFalse(desk.manual_release(snapshot(4),ManualReview(4,frozenset(),True)))

    def test_unreviewed_cross_symbol_record_quarantines_dedicated_account(self):
        desk=auditor()
        foreign=evidence(symbol="XAU_synthetic")
        self.assertEqual(desk.preflight(snapshot(positions=(foreign,))),Decision.QUARANTINE)

    def test_incomplete_unknown_topology_and_wrong_account_mode(self):
        for s in (snapshot(complete=False),snapshot(reconciled=False),snapshot(pending_ids=("x",)),
                  snapshot(terminal_count=None),snapshot(instance_count=None),
                  snapshot(account_mode="real"),snapshot(account_mode="contest"),
                  snapshot(dedicated_demo=False)):
            self.assertEqual(auditor().preflight(s),Decision.QUARANTINE)

    def test_fresh_manual_release_only_after_reconciled_flat_review(self):
        desk=auditor()
        foreign=evidence("f",origin=None,request=None)
        self.assertEqual(desk.preflight(snapshot(1,deals=(foreign,))),Decision.QUARANTINE)
        self.assertEqual(desk.preflight(snapshot(2)),Decision.QUARANTINE) # never auto release
        self.assertFalse(desk.manual_release(snapshot(2),ManualReview(2,frozenset({"f"}),True)))
        self.assertFalse(desk.manual_release(snapshot(3,positions=(evidence("own"),)),
                                             ManualReview(3,frozenset({"f"}),True)))
        self.assertFalse(desk.manual_release(snapshot(4),ManualReview(4,frozenset(),True)))
        self.assertFalse(desk.manual_release(snapshot(5),ManualReview(5,frozenset({"f"}),False)))
        self.assertFalse(desk.manual_release(snapshot(6,pending_ids=("unknown",)),
                                             ManualReview(6,frozenset({"f"}),True)))
        self.assertTrue(desk.manual_release(snapshot(7),ManualReview(7,frozenset({"f"}),True)))
        self.assertEqual(desk.preflight(snapshot(8,deals=(foreign,))),Decision.READY)
        self.assertEqual(desk.preflight(snapshot(9,deals=(evidence("new",origin=None,request=None),))),
                         Decision.QUARANTINE)

    def test_restart_preserves_quarantine_and_reviewed_foreign_ids(self):
        store=QuarantineStore()
        desk=auditor(store)
        foreign=evidence("f",origin="terminal-B",request="req-B")
        self.assertEqual(desk.preflight(snapshot(1,deals=(foreign,))),Decision.QUARANTINE)
        restarted=auditor(store)
        self.assertEqual(restarted.preflight(snapshot(2)),Decision.QUARANTINE)
        self.assertTrue(restarted.manual_release(snapshot(3),ManualReview(3,frozenset({"f"}),True)))
        self.assertEqual(auditor(store).preflight(snapshot(4,deals=(foreign,))),Decision.READY)

    def test_foreign_pending_order_and_stale_snapshot(self):
        desk=auditor()
        foreign=evidence("pending",magic=0,origin=None,request=None)
        self.assertEqual(desk.preflight(snapshot(1,orders=(foreign,))),Decision.QUARANTINE)
        self.assertFalse(desk.manual_release(snapshot(2,orders=(foreign,)),
                                             ManualReview(2,frozenset(),True)))
        self.assertTrue(desk.manual_release(snapshot(3),ManualReview(3,frozenset(),True)))
        self.assertEqual(desk.preflight(snapshot(3)),Decision.QUARANTINE)
        self.assertIn("stale_snapshot",desk.store.reasons)


if __name__=="__main__":
    unittest.main()
