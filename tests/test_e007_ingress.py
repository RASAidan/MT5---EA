from dataclasses import replace
from datetime import timedelta,timezone
import unittest

from research.e007_ingress.fixture import (
    Ingress,Batch,Liquidation,Coverage,OFIBin,FIVE,FIFTEEN,GRACE,UNIT,opportunity_id,floor_m15)
from research.e007_ingress.example import build,START

CUTOFF=START+FIFTEEN+GRACE


class E007IngressTests(unittest.TestCase):
    def test_positive_exact_sum_duplicate_rows_and_causal_z(self):
        result=build().finalize(START,CUTOFF)
        self.assertEqual(result.status,"PROPOSED_MATCH")
        self.assertEqual(result.short_size,100)
        self.assertEqual(result.short_records,2)
        self.assertEqual(result.ofi,(.5,.5))
        self.assertGreater(result.z,2.5)
        self.assertEqual(result.opportunity_id,opportunity_id(START))

    def test_negative_ofi_and_low_z_are_complete_skip(self):
        self.assertEqual(build(ofi_second=-3).finalize(START,CUTOFF).status,"SKIP")
        result=build(target="1").finalize(START,CUTOFF)
        self.assertEqual(result.status,"SKIP")
        self.assertEqual(result.short_size,2)

    def test_bankruptcy_price_not_execution_or_notional(self):
        a=build(bankruptcy="1").finalize(START,CUTOFF)
        b=build(bankruptcy="999999").finalize(START,CUTOFF)
        self.assertEqual((a.short_size,a.z),(b.short_size,b.z))

    def test_verified_empty_is_zero_unknown_missing_is_not_zero(self):
        zero=build(target_empty=True).finalize(START,CUTOFF)
        self.assertEqual((zero.status,zero.short_size,zero.short_records),("SKIP",0,0))
        missing=build(omit_coverage_index=11).finalize(START,CUTOFF)
        self.assertEqual(missing.status,"UNKNOWN")
        self.assertIsNone(missing.short_size)
        self.assertIn("coverage",missing.reason)

    def test_identical_records_across_batches_are_ambiguous_not_deduped(self):
        q=build()
        batch=q.batches[-1]
        q.add_batch(replace(batch,receipt_utc=batch.receipt_utc+timedelta(milliseconds=100)))
        self.assertEqual(len(q.batches[-1].records),3)
        self.assertEqual(len(q.batches[-2].records),3)
        result=q.finalize(START,CUTOFF)
        self.assertEqual(result.status,"UNKNOWN")
        self.assertIn("transport_duplicate_ambiguity",result.reason)

    def test_constant_baseline_is_unknown_not_infinite_z(self):
        result=build(constant_baseline=True).finalize(START,CUTOFF)
        self.assertEqual(result.status,"UNKNOWN")
        self.assertIn("baseline_sd",result.reason)

    def test_pending_cutoff_and_late_after_finalize_immutable(self):
        q=build()
        self.assertEqual(q.finalize(START,CUTOFF-timedelta(microseconds=1)).status,"PENDING")
        before=q.finalize(START,CUTOFF)
        old=Liquidation(START+timedelta(minutes=1,seconds=1),"Sell","9999","1")
        q.add_batch(Batch(CUTOFF+timedelta(seconds=1),"BYBIT_SYNTH",UNIT,(old,)))
        self.assertEqual(q.finalize(START,CUTOFF+timedelta(seconds=5)),before)
        self.assertEqual(len(q.late_audit),1)
        self.assertTrue(any(reason=="late_after_finalize" for _,reason in q.incidents))
        nxt=START+FIFTEEN
        self.assertIn("late_after_finalize",q.finalize(nxt,nxt+FIFTEEN+GRACE).reason)

    def test_late_received_before_final_after_own_bin_cutoff_unknown(self):
        q=build()
        old=Liquidation(START+FIVE-timedelta(milliseconds=500),"Sell","1","1")
        q.add_batch(Batch(START+FIVE+timedelta(seconds=3),"BYBIT_SYNTH",UNIT,(old,)))
        self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")

    def test_asof_filter_excludes_receipt_after_cutoff_even_if_called_later(self):
        q=build()
        old=Liquidation(START+timedelta(minutes=1,seconds=2),"Sell","9999","1")
        q.add_batch(Batch(CUTOFF+timedelta(seconds=1),"BYBIT_SYNTH",UNIT,(old,)))
        result=q.finalize(START,CUTOFF+timedelta(seconds=10))
        self.assertEqual((result.status,result.short_size),("PROPOSED_MATCH",100))

    def test_unknown_size_units_and_invalid_clock(self):
        q=build()
        t=START+timedelta(minutes=1,seconds=3)
        q.add_batch(Batch(t+timedelta(milliseconds=500),"BYBIT_SYNTH","unknown",
                          (Liquidation(t,"Sell","1","1"),)))
        self.assertIn("unknown_size_units",q.finalize(START,CUTOFF).reason)
        q=build()
        q.add_batch(Batch(t,"BYBIT_SYNTH",UNIT,(Liquidation(t+timedelta(seconds=1),"Sell","1","1"),)))
        self.assertIn("invalid_event_receive_clock",q.finalize(START,CUTOFF).reason)

    def test_coverage_connection_break(self):
        q=build()
        q.coverage[0]=replace(q.coverage[0],connection="RECONNECT_SYNTH")
        self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")

    def test_ofi_missing_sequence_gap_invalid_normalization(self):
        for mode in ("missing","gap","connection","normalize","stale"):
            q=build()
            if mode=="missing":
                q.ofi.pop()
            else:
                b=q.ofi.pop()
                change={"gap":{"sequence_first":111},"connection":{"connection":"RECONNECT"},
                        "normalize":{"signed_activity":200},"stale":{"receipt_utc":CUTOFF+timedelta(seconds=1)}}[mode]
                q.add_ofi(replace(b,**change))
            self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")

    def test_exact_final_receipt_cutoff_inclusive(self):
        q=build()
        last=q.ofi.pop()
        q.add_ofi(replace(last,receipt_utc=CUTOFF))
        self.assertEqual(q.finalize(START,CUTOFF).status,"PROPOSED_MATCH")
        q=build()
        last=q.ofi.pop()
        q.add_ofi(replace(last,receipt_utc=CUTOFF+timedelta(microseconds=1)))
        self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")

    def test_fixed_first_event_window_excludes_later_bucket(self):
        q=build()
        t=START+FIVE # exact half-open boundary; not first 5m
        q.add_batch(Batch(t+timedelta(milliseconds=500),"BYBIT_SYNTH",UNIT,
                          (Liquidation(t,"Sell","9999","1"),)))
        self.assertEqual(q.finalize(START,CUTOFF).short_size,100)

    def test_utc_alignment_dst_irrelevant_and_opportunity_ids(self):
        self.assertEqual(floor_m15(START+timedelta(minutes=14,seconds=59)),START)
        self.assertEqual(opportunity_id(START+timedelta(minutes=4)),opportunity_id(START))
        self.assertNotEqual(opportunity_id(START+FIFTEEN),opportunity_id(START))
        with self.assertRaises(ValueError):
            opportunity_id(START.astimezone(timezone(timedelta(hours=2))))
        autumn=START.replace(month=10,day=29)
        self.assertEqual(build(start=autumn).finalize(autumn,autumn+FIFTEEN+GRACE).short_size,100)

    def test_unknown_coverage_state_and_duplicate_coverage(self):
        q=build()
        q.coverage[0]=replace(q.coverage[0],state="UNKNOWN")
        self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")
        q=build()
        q.add_coverage(q.coverage[-1])
        self.assertEqual(q.finalize(START,CUTOFF).status,"UNKNOWN")


if __name__=="__main__":
    unittest.main()
