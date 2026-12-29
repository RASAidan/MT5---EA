'''Deterministic fabricated custom-symbol quotes, no terminal/network/account I/O.'''
from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext, Context, ROUND_HALF_EVEN
from pathlib import Path
from hashlib import sha256
import csv
import io
import json

from .reference import Observed, Quote, decision, finalize, good

SYMBOL = "XAU_SYNTH_QA_ONLY"
SOURCE_COMMIT = "6f382da142769f8449a65eb70e39fa319a766611"
SCHEMA = "XAU_VIRTUAL_OBSERVED_FABRICATED_V1"
START = date(2023, 1, 2)
OPEN = 13*3600
ENTRY = 13*3600 + 45*60
EXIT = 14*3600 + 45*60
DAY = 86400
BASE = 100000  # integer .01 quote ticks; synthetic value, not market price
SPREAD = 2
PROFILES = ("main", "entry_gap", "exit_gap")
D=Decimal
CONTEXT=Context(prec=48,rounding=ROUND_HALF_EVEN)
PROPERTIES = {"symbol":SYMBOL,"custom":True,"selected":True,"chart_mode":"BID",
    "digits":2,"point":"0.01","trade_tick_size":"0.01",
    "volume_min":"0.01","volume_step":"0.01","volume_max":"1.00",
    "currency_profit":"USD","currency_margin":"USD","currency_base":"XAU",
    "contract_size":"100","fictional_only":True,
    "session_quote":"Mon-Fri 00:00-24:00 synthetic","session_trade":"disabled_if_supported"}
INPUTS = {"InpEnableResearch":True,"InpEnableDemoForward":False,
    "InpExactSymbol":SYMBOL,"InpClockMappingAttested":True,
    "InpVendorUtcOffsetMinutes":0,"InpVirtualLots":"0.01",
    "InpUseHypotheticalCost":False,"InpExtraRoundTripCostBps":"5.0",
    "InpMaxEntrySpreadBps":"10.0"}

@dataclass(frozen=True)
class Tick:
    sec:int
    bid:int
    ask:int

def weekday_dates(n):
    day=START
    while n:
        if day.weekday()<5:
            yield day
            n-=1
        day+=timedelta(days=1)

def plans(profile):
    if profile not in PROFILES: raise ValueError("unregistered fabricated profile")
    after=("long","short","inside","equality","holding_gap") if profile=="main" else (profile,)
    return ["warmup"]*20+list(after)

def cents(x):
    return f"{x//100}.{x%100:02d}"

def decimal_price(x):
    return D(cents(x))

def utc_day(d):
    return int(datetime(d.year,d.month,d.day,tzinfo=timezone.utc).timestamp())

def create_day(d,kind):
    start=utc_day(d)
    half_width=50 if kind=="short" else 100
    hi,lo=BASE+half_width,BASE-half_width
    side=-1 if kind=="short" else 1 if kind in ("long","holding_gap","entry_gap","exit_gap") else 0
    signal=hi+25 if side>0 else lo-25 if side<0 else hi if kind=="equality" else BASE
    entry=signal+side*5
    eventual_exit=entry+side*50
    rows=[]
    for slot in range(7):
        for j in range(90):
            offset=OPEN+slot*900+j*10
            if kind=="holding_gap" and slot==4 and j in (10,11,12):
                continue  # 40s between observations inside a hold slot
            if kind=="entry_gap" and slot==3 and j==0:
                continue
            if kind=="entry_gap" and slot==3 and j==1:
                offset+=1  # first entry receipt +11s, also invalid slot boundary
            center=BASE if slot<2 else signal if slot==2 else entry
            bid=center+(j%2)
            if j==0 or j==89: bid=center
            if j==88 or (kind=="holding_gap" and slot==4 and j==13): bid=center-1
            if slot<2 and j==10: bid=hi
            if slot<2 and j==20: bid=lo
            # Keep the initial quote and end-of-slot quotes deterministic.
            # Distinct quote changes across equal-price slot boundaries.
            rows.append(Tick(start+offset,bid,bid+SPREAD+(1 if j==89 else 0)))
    exit_sec=start+EXIT+(15 if kind=="exit_gap" else 0)
    rows.append(Tick(exit_sec,eventual_exit,eventual_exit+SPREAD))
    return rows,{"date":d.isoformat(),"day_epoch":start,"kind":kind,
                 "side":side,"hi":cents(hi),"lo":cents(lo),"signal_close":cents(signal),
                 "entry_bid":cents(entry),"entry_ask":cents(entry+SPREAD),
                 "exit_bid":cents(eventual_exit),"exit_ask":cents(eventual_exit+SPREAD)}

def quote(t,base):
    return Quote((t.sec-base)*1000,decimal_price(t.bid),decimal_price(t.ask))

def bars_and_quotes(rows,base):
    bars=[]
    for i in range(7):
        lo=base+OPEN+i*900
        v=[t for t in rows if lo<=t.sec<lo+900]
        if not v: raise ValueError("fabricated slot absent")
        gap=any(b.sec-a.sec>30 for a,b in zip(v,v[1:]))
        bars.append(Observed((v[0].sec-base)*1000,(v[-1].sec-base)*1000,
            decimal_price(v[0].bid),decimal_price(max(t.bid for t in v)),
            decimal_price(min(t.bid for t in v)),decimal_price(v[-1].bid),gap))
    entry=next(t for t in rows if t.sec>=base+ENTRY)
    exit=next(t for t in rows if t.sec>=base+EXIT)
    return bars,quote(entry,base),quote(exit,base)

def norm(x):
    return None if x is None else format(x.quantize(D("0.00000001")),"f")

def build(profile):
    prior=[]; all_ticks=[]; scheduled=[]
    with localcontext(CONTEXT):
        for kind,d in zip(plans(profile),weekday_dates(len(plans(profile)))):
            rows,ctx=create_day(d,kind)
            base=ctx["day_epoch"]
            bars,entry,exit=bars_and_quotes(rows,base)
            dec=decision(bars[:3],prior,entry)
            outcome=finalize(bars,dec,exit)
            complete=all(good(b,i) for i,b in enumerate(bars))
            if complete:
                if dec.get("width",D(0))>0: prior=(prior+[dec["width"]])[-20:]
            else:
                prior=[]
            expected={
                "warmup":"WARMUP","long":"VIRTUAL_ONLY","short":"VIRTUAL_ONLY",
                "inside":"VERIFIED_NO_SIGNAL","equality":"VERIFIED_NO_SIGNAL",
                "holding_gap":"UNKNOWN","entry_gap":"UNKNOWN","exit_gap":"UNKNOWN"
            }[kind]
            if outcome["state"]!=expected:
                raise AssertionError((kind,outcome))
            decision_event,decision_status,decision_reason=(
                ("decision","WARMUP","raw_signal_only_no_virtual_fill") if kind=="warmup" else
                ("decision","PROVISIONAL_SKIP","no_strict_breakout") if kind in ("inside","equality") else
                ("decision","UNKNOWN","entry_gap_no_backfill") if kind=="entry_gap" else
                ("virtual_entry","VIRTUAL_ONLY","next_observed_quote"))
            reason={"warmup":"no_eligible_virtual_fill","long":"fixed_horizon_gross_only_actual_cost_unknown",
                    "short":"fixed_horizon_gross_only_actual_cost_unknown","inside":"complete_schedule_no_breakout",
                    "equality":"complete_schedule_no_breakout","holding_gap":"incomplete_seven_bar_schedule",
                    "entry_gap":"incomplete_seven_bar_schedule","exit_gap":"exit_gap_no_backfill"}[kind]
            scheduled.append({**ctx,"entry_bid":format(entry.bid,".2f"),"entry_ask":format(entry.ask,".2f"),
                "exit_bid":format(exit.bid,".2f"),"exit_ask":format(exit.ask,".2f"),
                "virtual_entry":format(dec["entry"],".2f") if "entry" in dec else None,
                "virtual_exit":format(exit.bid if dec["side"]>0 else exit.ask,".2f") if outcome["state"]=="VIRTUAL_ONLY" else None,
                "decision_event":decision_event,"decision_status":decision_status,
                "decision_reason":decision_reason,"scheduled_status":expected,"scheduled_reason":reason,
                "decision_ms":base*1000+entry.utc_ms,"outcome_ms":base*1000+exit.utc_ms,
                "bucket":dec.get("bucket","UNKNOWN"),"width_bps":norm(dec.get("width")),
                "prior_width_count_after":len(prior),"valid_slot_count":sum(good(b,i) for i,b in enumerate(bars)),
                "gross_bps_after_bidask":norm(outcome["gross"]),"net_bps_hypothetical":norm(outcome["net"]),
                "requires_unknown_exit_event":kind in ("holding_gap","exit_gap")})
            all_ticks.extend(rows)
    return all_ticks,scheduled

def serialize_ticks(ticks):
    o=io.StringIO(newline="")
    w=csv.writer(o,delimiter="\t",lineterminator="\n")
    w.writerow(["<DATE>","<TIME>","<BID>","<ASK>","<LAST>","<VOLUME>"])
    for t in ticks:
        ts=datetime.fromtimestamp(t.sec,timezone.utc)
        w.writerow([ts.strftime("%Y.%m.%d"),ts.strftime("%H:%M:%S")+".000",cents(t.bid),cents(t.ask),"0.00",0])
    return o.getvalue().encode("ascii")

def serialize_m1(ticks):
    o=io.StringIO(newline="")
    w=csv.writer(o,delimiter="\t",lineterminator="\n")
    w.writerow(["<DATE>","<TIME>","<OPEN>","<HIGH>","<LOW>","<CLOSE>","<TICKVOL>","<VOL>","<SPREAD>"])
    minutes={}
    for t in ticks: minutes.setdefault(t.sec//60,[]).append(t)
    for minute,rows in minutes.items():
        ts=datetime.fromtimestamp(minute*60,timezone.utc)
        w.writerow([ts.strftime("%Y.%m.%d"),ts.strftime("%H:%M:%S"),cents(rows[0].bid),
                    cents(max(t.bid for t in rows)),cents(min(t.bid for t in rows)),cents(rows[-1].bid),len(rows),0,min(t.ask-t.bid for t in rows)])
    return o.getvalue().encode("ascii")

def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode("ascii")

def artifacts(profile):
    ticks,scheduled=build(profile)
    payload={"fabricated_ticks.tsv":serialize_ticks(ticks),"fabricated_m1.tsv":serialize_m1(ticks),
             "expected_observer_schedule.json":canonical(scheduled)}
    manifest={"schema":SCHEMA,"fabricated_only":True,"source_commit":SOURCE_COMMIT,"profile":profile,
              "symbol_properties":PROPERTIES,"observer_inputs":INPUTS,"timestamps":"UTC, zero vendor offset",
              "test_from_inclusive":scheduled[0]["date"],"test_to_exclusive":(date.fromisoformat(scheduled[-1]["date"])+timedelta(days=1)).isoformat(),
              "weekday_schedule_count":len(scheduled),"tick_rows":len(ticks),"m1_rows":len(payload["fabricated_m1.tsv"].splitlines())-1,
              "files":{k:{"sha256":sha256(v).hexdigest(),"bytes":len(v)} for k,v in payload.items()},
              "native_execution_status":"NOT_RUN; approval and isolated no-login environment separately required"}
    payload["manifest.json"]=canonical(manifest)
    return payload

def write_new(output,profile):
    dest=Path(output).resolve()
    if any(part.lower() in ("metaquotes","terminal","metatrader","bases","mql5") for part in dest.parts):
        raise ValueError("refuse terminal or platform data paths")
    payload=artifacts(profile)
    dest.mkdir(exist_ok=False)
    for name,data in payload.items():
        (dest/name).write_bytes(data)
    return dest

def main(argv=None):
    p=ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=PROFILES,required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--fabricated-only",action="store_true",required=True)
    args=p.parse_args(argv)
    print(write_new(args.output,args.profile))

if __name__=="__main__":
    main()
