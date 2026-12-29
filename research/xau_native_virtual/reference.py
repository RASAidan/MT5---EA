"""Pure offline state/edge-case reference for native virtual XAU extension."""
from dataclasses import dataclass
from decimal import Decimal
from statistics import median

OPEN=13*3600*1000
ENTRY=(13*3600+45*60)*1000
EXIT=(14*3600+45*60)*1000
BOUNDARY=10000
BAR=900000


@dataclass(frozen=True)
class Observed:
    first:int
    last:int
    op:Decimal
    hi:Decimal
    lo:Decimal
    close:Decimal
    gap:bool=False


@dataclass(frozen=True)
class Quote:
    utc_ms:int
    bid:Decimal
    ask:Decimal


def good(bar,index):
    start=OPEN+index*BAR
    end=start+BAR
    return (not bar.gap and start<=bar.first<=start+BOUNDARY
            and end-BOUNDARY<=bar.last<end
            and bar.op>0 and bar.lo>0 and bar.lo<=min(bar.op,bar.close)
            and max(bar.op,bar.close)<=bar.hi)


def guard(*,enabled,tester,synthetic,connected,mode,demo_enabled,clock_attested):
    return (enabled and clock_attested and
            ((tester and synthetic) or (not tester and connected and mode=="demo" and demo_enabled)))


def decision(first_three,prior,entry,*,startup_midbar=False,duplicate_claim=False,
             min_lot=Decimal(".01"),virtual_lot=Decimal(".01"),step=Decimal(".01"),
             spread_cap=Decimal("10")):
    if duplicate_claim or startup_midbar or len(first_three)!=3 or not all(good(b,i) for i,b in enumerate(first_three)):
        return {"state":"UNKNOWN","reason":"coverage_or_claim"}
    hi=max(b.hi for b in first_three[:2]);lo=min(b.lo for b in first_three[:2])
    close=first_three[2].close
    width=Decimal(10000)*(hi-lo)/first_three[0].op
    if width<=0:
        return {"state":"UNKNOWN","reason":"width"}
    side=1 if close>hi else -1 if close<lo else 0
    bucket="UNKNOWN" if len(prior)<20 else "high" if width>=median(prior[-20:]) else "low"
    out={"state":"WARMUP" if len(prior)<20 else "NO_SIGNAL" if side==0 else "VIRTUAL_OPEN",
         "side":side,"bucket":bucket,"width":width}
    if out["state"]!="VIRTUAL_OPEN": return out
    if entry is None or not ENTRY<=entry.utc_ms<=ENTRY+BOUNDARY:
        return {**out,"state":"UNKNOWN","reason":"entry_gap_no_backfill"}
    if (min_lot<=0 or step<=0 or virtual_lot<min_lot or virtual_lot%step!=0):
        return {**out,"state":"UNKNOWN","reason":"virtual_lot_spec"}
    if entry.bid<=0 or entry.ask<entry.bid:
        return {**out,"state":"UNKNOWN","reason":"quote"}
    spread=Decimal(10000)*(entry.ask-entry.bid)/((entry.ask+entry.bid)/2)
    if spread>spread_cap:
        return {**out,"state":"UNKNOWN","reason":"entry_spread_cap"}
    return {**out,"entry":entry.ask if side>0 else entry.bid}


def finalize(bars,dec,exit_quote,cost=None):
    if len(bars)!=7 or not all(good(b,i) for i,b in enumerate(bars)):
        return {"state":"UNKNOWN","gross":None,"net":None}
    if dec["state"]=="NO_SIGNAL":
        return {"state":"VERIFIED_NO_SIGNAL","gross":Decimal(0),"net":Decimal(0)}
    if dec["state"]!="VIRTUAL_OPEN" or exit_quote is None or not EXIT<=exit_quote.utc_ms<=EXIT+BOUNDARY:
        return {"state":"WARMUP" if dec["state"]=="WARMUP" else "UNKNOWN","gross":None,"net":None}
    if exit_quote.bid<=0 or exit_quote.ask<exit_quote.bid:
        return {"state":"UNKNOWN","gross":None,"net":None}
    px=exit_quote.bid if dec["side"]>0 else exit_quote.ask
    gross=Decimal(10000)*dec["side"]*(px-dec["entry"])/dec["entry"]
    return {"state":"VIRTUAL_ONLY","gross":gross,"net":None if cost is None else gross-cost}
