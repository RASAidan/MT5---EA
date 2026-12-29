"""Synthetic QA for E003 risk, session and ledger; no MT5 import or market data.

Reference arithmetic uses hypothetical USD linear contracts, not XM specifications.
The source checks are static guardrails, not proof of MT5 runtime behavior.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
import math

ROOT = Path(__file__).resolve().parents[1]
EA = (ROOT / "src/E003SessionImpulse.mq5").read_text()
RISK_SOURCE = (ROOT / "src/include/Risk.mqh").read_text()
SESSION_SOURCE = (ROOT / "src/include/Session.mqh").read_text()
RECON_SOURCE = (ROOT / "src/include/Reconcile.mqh").read_text()
UTC = timezone.utc


@dataclass(frozen=True)
class Contract:
    units: float
    min_lot: float
    step: float
    max_lot: float
    volume_limit: float
    margin_per_lot: float
    tick_size: float


# Illustrative conventions only; never use these as broker specifications.
BTC = Contract(1, .01, .01, 100, 0, 1000, .01)
XAU = Contract(100, .01, .01, 50, 0, 4000, .01)


def stop_price(entry, distance, side, tick_size):
    raw = entry - side * distance
    ticks = (math.floor(raw/tick_size) if side > 0 else math.ceil(raw/tick_size))
    return round(ticks*tick_size, 8)


def size(contract, equity, free_margin, entry, stop, side):
    """Replicate linear synthetic OrderCalcProfit/Margin; no broker calls."""
    loss_per_lot = side * (entry-stop) * contract.units
    if (contract.min_lot <= 0 or contract.step <= 0 or contract.max_lot < contract.min_lot
            or equity <= 0 or free_margin <= 0 or loss_per_lot <= 0):
        return None, "risk_spec_or_profit_calc"
    cap = min(contract.max_lot, .02)
    if contract.volume_limit > 0:
        cap = min(cap, contract.volume_limit)
    q = min(cap, equity*.0025/(loss_per_lot*1.2))
    q = round(math.floor(q/contract.step+1e-9)*contract.step, 8)
    if q < contract.min_lot:
        return None, "below_min_lot"
    risk = q*loss_per_lot
    if q*contract.margin_per_lot > free_margin*.25 or risk*1.2 > equity*.0025+1e-8:
        return None, "risk_or_margin_cap"
    return (q, risk), "sized"


def utc_from_server(server, offset):
    if abs(offset) > 840 or offset % 60:
        raise ValueError("explicit whole-hour offset required")
    return server-timedelta(minutes=offset)


def eligible_entry(utc):
    return 14 <= utc.hour < 15


def due_exit(open_utc, now_utc):
    return now_utc >= open_utc.replace(hour=20, minute=0, second=0, microsecond=0)


def guard(tester=False, enable_demo=False, mode="real", hedge=False):
    return tester or (enable_demo and mode == "demo" and hedge)


@dataclass(frozen=True)
class Deal:
    ticket: int
    position: int
    entry: bool
    net_pnl: float
    units: float
    volume: float
    side: int
    price: float
    stop: float | None


def reconcile(deals):
    """Offline reference for position R, exact deal-ID dedup, fail-closed.

    Missing stops/entry risk, conflicting duplicate IDs, unrealized partial
    exits and position mismatch are not silently represented as completed R.
    """
    found = {}
    for deal in deals:
        if deal.ticket in found and found[deal.ticket] != deal:
            raise ValueError("conflicting duplicate deal")
        found[deal.ticket] = deal
    if not found or len({d.position for d in found.values()}) != 1:
        return None
    entries = [d for d in found.values() if d.entry]
    exits = [d for d in found.values() if not d.entry]
    risks = [d.side*(d.price-d.stop)*d.units*d.volume
             for d in entries if d.stop is not None]
    if len(risks) != len(entries) or not risks or min(risks) <= 0:
        return None
    if not entries or not exits or any(d.stop != entries[0].stop for d in entries+exits):
        return None
    if not math.isclose(sum(d.volume for d in entries), sum(d.volume for d in exits)):
        return None
    return sum(d.net_pnl for d in found.values())/sum(risks)


class ContractQA(unittest.TestCase):
    def test_btc_long_and_short_equal_risk(self):
        for side in (-1, 1):
            self.assertEqual(size(BTC, 10000, 1000, 40000, 40000-side*500, side),
                             ((.02, 10.0), "sized"))

    def test_gold_contract_multiplier_and_floor(self):
        for side in (-1, 1):
            self.assertEqual(size(XAU, 10000, 1000, 2600, 2600-side*20, side),
                             ((.01, 20.0), "sized"))

    def test_skip_if_small_account_cannot_trade_minimum(self):
        self.assertEqual(size(XAU, 1000, 1000, 2600, 2580, 1)[1], "below_min_lot")
        self.assertEqual(size(BTC, 1000, 1000, 40000, 39500, 1)[1], "below_min_lot")

    def test_margin_cap_and_wrong_side_stop(self):
        self.assertEqual(size(XAU, 10000, 100, 2600, 2580, 1)[1], "risk_or_margin_cap")
        self.assertEqual(size(BTC, 10000, 1000, 40000, 40100, 1)[1], "risk_spec_or_profit_calc")

    def test_tick_rounds_outward_and_volume_cap(self):
        self.assertEqual(stop_price(2600.03, .013, 1, .01), 2600.01)
        self.assertEqual(stop_price(2600.03, .013, -1, .01), 2600.05)
        restricted = Contract(1, .01, .01, 100, .01, 1000, .01)
        self.assertEqual(size(restricted, 10000, 1000, 40000, 39500, 1)[0], (.01, 5.0))
        self.assertIn("OrderCalcProfit", RISK_SOURCE)
        self.assertIn("OrderCalcMargin", RISK_SOURCE)
        self.assertIn("equity*0.0025", RISK_SOURCE)


class ClockAndGuardQA(unittest.TestCase):
    def test_utc_offset_and_decision_boundary(self):
        # Synthetic date before the sealed data holdout.
        server = datetime(2023, 2, 1, 16, 0, tzinfo=UTC)
        self.assertTrue(eligible_entry(utc_from_server(server, 120)))
        self.assertFalse(eligible_entry(utc_from_server(server, 180)))
        self.assertFalse(eligible_entry(utc_from_server(server+timedelta(hours=1), 120)))
        self.assertFalse(eligible_entry(utc_from_server(server-timedelta(seconds=1), 120)))

    def test_dst_segments_and_rollover(self):
        before = datetime(2023, 1, 1, 16, tzinfo=UTC)
        after = datetime(2023, 7, 1, 17, tzinfo=UTC)
        self.assertEqual(utc_from_server(before, 120).hour, 14)
        self.assertEqual(utc_from_server(after, 180).hour, 14)
        self.assertEqual(utc_from_server(after, 120).hour, 15)  # wrong fixed offset misses signal
        midnight = datetime(2023, 7, 2, 1, tzinfo=UTC)
        self.assertEqual(utc_from_server(midnight, 180).date().day, 1)
        for offset in (9999, 100, 900):
            with self.assertRaises(ValueError):
                utc_from_server(before, offset)
        self.assertIn("InpServerUtcOffsetMinutes=9999", EA)

    def test_time_exit_recovery_after_market_closure(self):
        opened = datetime(2023, 1, 6, 14, tzinfo=UTC)
        self.assertFalse(due_exit(opened, opened.replace(hour=19, minute=59, second=59)))
        self.assertTrue(due_exit(opened, opened.replace(hour=20)))
        self.assertTrue(due_exit(opened, opened+timedelta(days=3)))
        self.assertIn("now-last_close_attempt>=60", EA)

    def test_guard_truth_table_and_source_gate(self):
        for mode in ("real", "contest", "demo"):
            for enable in (False, True):
                for hedge in (False, True):
                    self.assertEqual(guard(False, enable, mode, hedge),
                                     mode == "demo" and enable and hedge)
                    self.assertTrue(guard(True, enable, mode, hedge))
        self.assertIn("InpEnableDemoForward=false", EA)
        self.assertIn("ACCOUNT_TRADE_MODE_DEMO", SESSION_SOURCE)
        self.assertIn("ACCOUNT_MARGIN_MODE_RETAIL_HEDGING", SESSION_SOURCE)
        self.assertIn("if(!CanExecute(InpEnableDemoForward)) return;", EA)
        self.assertIn("if(!CanExecute(InpEnableDemoForward) || SymbolOccupied() || !ledger_io_ok)", EA)
        self.assertIn("now-last_close_attempt>=60 && CanExecute(InpEnableDemoForward)", EA)
        self.assertIn("PositionSelectByTicket(ticket)", EA)
        self.assertIn("(ulong)PositionGetInteger(POSITION_MAGIC)==MAGIC", EA)

    def test_restart_and_same_day_entry_guards(self):
        self.assertIn("attempted_day==day", EA)
        self.assertIn("!MQLInfoInteger(MQL_TESTER) && WithinEntryWindow", EA)
        self.assertIn("if(!HistorySelect(start,TimeCurrent())) return true;", EA)
        self.assertIn("HistoryDealGetInteger(deal,DEAL_ENTRY)==DEAL_ENTRY_IN", EA)
        self.assertIn('SymbolOccupied() || EnteredToday(day)', EA)


class ReconciliationQA(unittest.TestCase):
    def setUp(self):
        # One synthetic BTC buy, two fills; entry commissions explicitly included.
        self.a = Deal(1, 10, True, -.02, 1, .01, 1, 40000, 39500)
        self.b = Deal(2, 10, True, -.02, 1, .01, 1, 40020, 39500)
        self.c = Deal(3, 10, False, 14.90, 1, .02, -1, 40755, 39500)

    def test_partial_fill_actual_risk_not_requested_risk(self):
        # 5 + 5.2 actual risk; 14.86 net dollars; aggregate by position.
        self.assertAlmostEqual(reconcile([self.a,self.b,self.c]), 14.86/10.2)
        # Replay order does not change offline reconstruction.
        self.assertAlmostEqual(reconcile([self.c,self.b,self.a]), 14.86/10.2)

    def test_duplicate_deal_replayed_once(self):
        self.assertAlmostEqual(reconcile([self.a,self.b,self.b,self.c,self.c]), 14.86/10.2)
        conflicting = Deal(2, 10, True, -.04, 1, .01, 1, 40100, 39500)
        with self.assertRaises(ValueError):
            reconcile([self.a,self.b,conflicting,self.c])

    def test_replayed_history_and_actual_stop_required_in_source(self):
        self.assertIn("if(ContainsId(seen,d)) continue;", EA)
        self.assertIn("if(ContainsId(logged_deals,d)) continue;", EA)
        self.assertIn("AddId(pending_deals,tx.deal)", EA)
        self.assertIn("if(!HistoryDealSelect(d))", EA)
        self.assertIn("AddId(unresolved,d)", EA)
        self.assertIn("if(!discovered)", EA)
        self.assertIn("if(!resolved)", EA)
        self.assertIn("HistoryDealGetDouble(d,DEAL_PROFIT,profit)", EA)
        self.assertIn("HistoryDealGetDouble(d,DEAL_SL,sl)", EA)
        self.assertNotIn("e==DEAL_ENTRY_OUT_BY", EA)
        self.assertIn("OpenPositionStopMatches", EA)
        self.assertIn("POSITION_SL,actual_stop", RECON_SOURCE)
        self.assertIn("s.exit_stop_missing", EA)
        self.assertIn("GetTickCount64()", EA)
        self.assertIn("FileIsExist(file)", EA)
        self.assertIn("s.valid_history && s.owns_entry", RECON_SOURCE)
        self.assertIn("s.in_volume-s.out_volume", RECON_SOURCE)
        self.assertIn("POSITION_IDENTIFIER", RECON_SOURCE)
    def test_completed_snapshot_does_not_emit_partial_r(self):
        self.assertIn("last_position_state[index]!=state", EA)
        self.assertIn("complete?net/s.risk:0,complete", EA)
        self.assertIn("!ReconcileOne(i,now,discovered && resolved)", EA)
        self.assertIn("history_incomplete_reject_report", EA)
        self.assertIn("if(!ledger_healthy || !ledger_io_ok)", EA)
        self.assertIn("position_complete[i]=false", EA)

    def test_partial_exits_and_unverified_stop(self):
        one = Deal(3, 10, False, 7.45, 1, .01, -1, 40755, 39500)
        two = Deal(4, 10, False, 7.45, 1, .01, -1, 40755, 39500)
        self.assertIsNone(reconcile([self.a,self.b,one]))
        self.assertAlmostEqual(reconcile([self.a,self.b,one,two]), 14.86/10.2)
        missing = Deal(4, 10, False, 7.45, 1, .01, -1, 40755, None)
        changed = Deal(4, 10, False, 7.45, 1, .01, -1, 40755, 39400)
        self.assertIsNone(reconcile([self.a,self.b,one,missing]))
        self.assertIsNone(reconcile([self.a,self.b,one,changed]))

    def test_restart_without_entry_loses_r_and_partial_exit_incomplete(self):
        self.assertIsNone(reconcile([self.c]))
        self.assertIsNone(reconcile([self.a,self.c]))
        self.assertIsNone(reconcile([self.a,self.b]))
        no_stop = Deal(2, 10, True, -.02, 1, .01, 1, 40020, None)
        self.assertIsNone(reconcile([self.a,no_stop,self.c]))
        self.assertIn("risk_missing", EA)
        self.assertIn("history_ready && CompleteR(s,closed", EA)
        self.assertIn("HistoryDealGetDouble(d,DEAL_SL,sl)", EA)


if __name__ == "__main__":
    unittest.main()
