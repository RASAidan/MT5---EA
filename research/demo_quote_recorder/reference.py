"""Fake adapter reference only; no MetaTrader, sockets, credentials, or orders."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

MAX_RUN_MS=120000
MAX_AGE_MS=5000
GAP_MS=2500
UNKNOWN=9999


@dataclass(frozen=True)
class Quote:
    vendor_raw_ms: int
    vendor_sec: int
    bid: str
    ask: str
    utc_lo_ms: int
    utc_hi_ms: int
    mono_lo_ms: int
    mono_hi_ms: int
    flags: int=0


class FakeAdapter:
    """Explicit fake existing-terminal snapshots; no connect/launch method."""
    def __init__(self,quotes=None,mode="demo",connected=True,existing=True,selected=None):
        self.quotes=list(quotes or [])
        self.mode=mode
        self.connected=connected
        self.existing=existing
        self.selected=selected or {"BTC_SYNTH":Decimal(".01"),"GOLD_SYNTH":Decimal(".01")}
        self.mono=1000
        self.calls=[]
        self.change_after_quote=None

    def preflight(self):
        self.calls.append("preflight")
        return self.existing and self.connected and self.mode=="demo"

    def clock(self):
        self.calls.append("clock")
        return self.mono

    def exact_selected_point(self,symbol):
        self.calls.append(("selected",symbol))
        return self.selected.get(symbol)

    def current_quote(self,symbol):
        self.calls.append(("current_quote",symbol))
        if not self.quotes:
            return None
        q=self.quotes.pop(0)
        self.mono=q.mono_hi_ms
        if self.change_after_quote is not None:
            self.mode=self.change_after_quote
        return q


class Observer:
    """Synthetic behavioral contract; native runtime parity not yet verified."""
    def __init__(self,adapter,btc,gold,*,enabled=False,attested=False,offset=UNKNOWN,max_polls=120):
        self.a=adapter
        self.symbols=(btc,gold)
        self.enabled=enabled
        self.attested=attested
        self.offset=offset
        self.max_polls=max_polls
        self.rows=[]
        self.running=False
        self.polls=0
        self.previous={}
        self.points={}
        self.start_mono=None

    def start(self):
        btc,gold=self.symbols
        valid=(self.enabled and type(btc) is str and type(gold) is str
               and btc.startswith("BTC") and gold.startswith(("GOLD","XAU")) and btc!=gold
               and type(self.max_polls) is int and 1<=self.max_polls<=120
               and type(self.offset) is int and ((self.attested and -840<=self.offset<=840)
                                               or (not self.attested and self.offset==UNKNOWN)))
        if not valid or not self.a.preflight():
            return False
        for s in self.symbols:
            p=self.a.exact_selected_point(s)
            if not isinstance(p,Decimal) or not p.is_finite() or p<=0:
                return False
            self.points[s]=p
        if not self.a.preflight():
            return False
        self.start_mono=self.a.clock()
        self.running=True
        self.rows.append({"event":"start","status":"demo_snapshot_only"})
        return True

    def stop(self,reason):
        if self.running:
            self.rows.append({"event":"stop","status":reason})
        self.running=False
        return False

    def expired(self):
        t=self.a.clock()
        return t<self.start_mono or t-self.start_mono>=MAX_RUN_MS

    def sample(self,s):
        if self.expired(): return self.stop("bounded_elapsed_limit")
        if not self.a.preflight(): return self.stop("account_or_connection_unverified")
        if self.a.exact_selected_point(s)!=self.points[s]:
            return self.stop("exact_symbol_or_point_changed")
        q=self.a.current_quote(s)
        # Never persist quote sampled across a mode/connection change.
        if not self.a.preflight(): return self.stop("account_or_connection_unverified")
        if self.expired(): return self.stop("bounded_elapsed_limit")
        if q is None: return self.stop("quote_unavailable")
        times=(q.vendor_raw_ms,q.vendor_sec,q.utc_lo_ms,q.utc_hi_ms,q.mono_lo_ms,q.mono_hi_ms)
        if (not all(type(x) is int for x in times) or q.vendor_raw_ms<=0
                or q.vendor_sec!=q.vendor_raw_ms//1000 or q.utc_lo_ms<=0
                or q.utc_hi_ms<=q.utc_lo_ms or q.mono_lo_ms<0 or q.mono_hi_ms<q.mono_lo_ms
                or abs(q.utc_hi_ms-1000-q.utc_lo_ms-(q.mono_hi_ms-q.mono_lo_ms))>2000):
            return self.stop("malformed_quote_or_clock")
        try:
            bid,ask=Decimal(q.bid),Decimal(q.ask)
            p=self.points[s]
            if (not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid
                    or bid%p!=0 or ask%p!=0):
                return self.stop("malformed_quote_or_point")
        except (InvalidOperation,TypeError,ValueError):
            return self.stop("malformed_quote_or_point")
        prev=self.previous.get(s)
        flags=[]
        gap=0
        if prev:
            gap=q.mono_lo_ms-prev.mono_lo_ms
            if (gap<0 or q.utc_lo_ms<prev.utc_lo_ms
                    or abs(q.utc_lo_ms-prev.utc_lo_ms-gap)>2000):
                return self.stop("local_clock_untrusted")
            if q.vendor_raw_ms<prev.vendor_raw_ms:
                return self.stop("vendor_timestamp_backward")
            if gap>GAP_MS: flags.append("poll_gap")
            if q.vendor_raw_ms==prev.vendor_raw_ms:
                flags.append("duplicate_snapshot" if (q.bid,q.ask)==(prev.bid,prev.ask)
                             else "same_vendor_ms_changed_quote")
        vendor_utc=age_lo=age_hi=None
        if self.attested:
            vendor_utc=q.vendor_raw_ms-self.offset*60000
            age_lo=q.utc_lo_ms-vendor_utc
            age_hi=q.utc_hi_ms-vendor_utc
            if vendor_utc<=0 or age_hi<=0: return self.stop("vendor_clock_untrusted")
            if age_lo>MAX_AGE_MS: flags.append("stale")
            elif age_lo<0 or age_hi>MAX_AGE_MS: flags.append("age_uncertain")
        else:
            flags.append("vendor_utc_unknown_age_unknown")
        self.previous[s]=q
        self.rows.append({"event":"poll","symbol":s,"status":";".join(flags) or "fresh_snapshot",
                          "bid":str(bid),"ask":str(ask),"spread_points":int((ask-bid)/p),
                          "vendor_raw_ms":q.vendor_raw_ms,"vendor_utc_assumed_ms":vendor_utc,
                          "receipt_utc_lo_ms":q.utc_lo_ms,"receipt_utc_hi_ms":q.utc_hi_ms,
                          "monotonic_lo_ms":q.mono_lo_ms,"monotonic_hi_ms":q.mono_hi_ms,
                          "age_lo_ms":age_lo,"age_hi_ms":age_hi,"poll_gap_ms":gap,"tick_flags":q.flags})
        return True

    def cycle(self):
        if not self.running: return False
        for s in self.symbols:
            if not self.sample(s): return False
        self.polls+=1
        if self.polls>=self.max_polls:
            self.stop("bounded_poll_limit")
        return True
