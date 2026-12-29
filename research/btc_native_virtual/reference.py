"""Pure offline reference for BTC E003 observed-bar and virtual-outcome gates."""
from dataclasses import dataclass
from decimal import Decimal
import math

BOUNDARY=10000
GAP=30000
ENTRY=14*3600*1000
EXIT=20*3600*1000


@dataclass
class Aggregate:
    period_ms:int
    keep:int
    current:dict|None=None
    completed:list|None=None

    def __post_init__(self):
        if self.completed is None: self.completed=[]

    def feed(self,raw,bid):
        start=raw-raw%self.period_ms
        a=self.current
        if a is None or start!=a["start"]:
            if a is not None:
                complete=(not a["bad"] and start==a["start"]+self.period_ms
                          and a["first"]-a["start"]<=BOUNDARY
                          and a["start"]+self.period_ms-a["last"]<=BOUNDARY)
                if not complete: self.completed.clear()
                else:
                    self.completed.append((a["start"],a["op"],a["hi"],a["lo"],a["cl"]))
                    self.completed=self.completed[-self.keep:]
            self.current={"start":start,"first":raw,"last":raw,"op":bid,"hi":bid,"lo":bid,"cl":bid,
                          "bad":raw-start>BOUNDARY}
            return
        if raw<a["last"] or raw-a["last"]>GAP:a["bad"]=True
        a["last"]=raw;a["hi"]=max(a["hi"],bid);a["lo"]=min(a["lo"],bid);a["cl"]=bid


def guard(*,enabled,clock,tester,synthetic,connected,mode,demo_enabled):
    return enabled and clock and ((tester and synthetic) or
           (not tester and connected and mode=="demo" and demo_enabled))


def eligible(h_count,d_count,event_ms,day_bad=False,claimed=False):
    return (not day_bad and not claimed and h_count==243 and d_count==21
            and ENTRY<=event_ms<=ENTRY+BOUNDARY)


def virtual_exit(side,entry,bid,ask,event_ms,stop,*,gap=False,cost=None):
    if gap or bid<=0 or ask<bid or side not in (-1,1) or entry<=0:
        return "UNKNOWN",None,None
    if event_ms>EXIT+BOUNDARY:
        return "UNKNOWN",None,None
    if (side>0 and bid<=stop) or (side<0 and ask>=stop):
        reason="observed_virtual_stop"
    elif EXIT<=event_ms<=EXIT+BOUNDARY:
        reason="fixed_20UTC_observed_quote"
    else:
        return "OPEN",None,None
    px=bid if side>0 else ask
    gross=Decimal(10000)*side*(px-entry)/entry
    return reason,gross,None if cost is None else gross-cost

def finite_slow_ratio(previous,current):
    if not all(math.isfinite(x) and x>0 for x in (previous,current)):
        return False
    ratio=current/previous
    return math.isfinite(ratio) and ratio>0


def finite_signal_fields(impulse,slow,daily_atr,hourly_atr):
    return all(math.isfinite(x) for x in (impulse,slow,daily_atr,hourly_atr)) and daily_atr>0 and hourly_atr>0


def virtual_stop_price(entry,atr,tick,side):
    if (not all(math.isfinite(x) and x>0 for x in (entry,atr,tick)) or side not in (-1,1)):
        return None
    raw=entry-side*atr
    if not math.isfinite(raw) or raw<=0:
        return None
    ticks=raw/tick
    if not math.isfinite(ticks) or not 0<ticks<=2**53-1:
        return None
    stop=(math.floor(ticks) if side>0 else math.ceil(ticks))*tick
    return stop if math.isfinite(stop) and stop>0 else None
