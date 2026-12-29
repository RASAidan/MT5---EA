"""Independent Python reference for the non-trading synthetic MQL ledger smoke."""
from dataclasses import dataclass
from datetime import datetime,timezone
from pathlib import Path
import argparse
import math

DAY=int(datetime(2023,1,3,tzinfo=timezone.utc).timestamp())
PREFIX="RAS_LEDGER_SMOKE|"
NA="NA"


@dataclass
class Bar:
    time: int
    op: float
    hi: float
    lo: float
    cl: float


def bar(t,op,cl):
    return Bar(t,op,max(op,cl)+.5,min(op,cl)-.5,cl)


def make_bars(noon,trend,impulse,variant):
    h=[bar(noon+(i-241)*3600,100+trend*min(i,240)/8,100+trend*min(i,240)/8)
       for i in range(243)]
    anchor=h[240].cl
    h[241]=bar(noon,anchor,anchor)
    h[242]=bar(noon+3600,anchor,anchor+impulse)
    d=[Bar(noon-(21-i)*86400,100,102,98,100) for i in range(21)]
    if variant=="gap":
        for b in h[:242]: b.time-=3600
    if variant=="duplicate_bar": h[241].time=h[240].time
    if variant=="unclosed_daily": d[20].time=noon
    if variant=="missing_history": h=h[:242]
    if variant=="zero_range":
        for b in d: b.hi=b.lo=100
    return h,d


def valid(b):
    return b.time>0 and b.op>0 and b.cl>0 and b.lo>0 and b.hi>=max(b.op,b.cl) and b.lo<=min(b.op,b.cl)


def tr(b,prev):
    return max(b.hi-b.lo,abs(b.hi-prev),abs(b.lo-prev))


def evaluate(h,d,noon):
    if len(h)!=243 or len(d)!=21:
        return "missing_history",0,NA,NA
    if any(not valid(b) or (i and b.time<=h[i-1].time) for i,b in enumerate(h)):
        return "invalid_h1",0,NA,NA
    if any(not valid(b) or (i and b.time<=d[i-1].time) for i,b in enumerate(d)):
        return "invalid_d1",0,NA,NA
    if [b.time for b in h[-3:]] != [noon-3600,noon,noon+3600]:
        return "missing_session_bars",0,NA,NA
    if d[20].time+86400>noon:
        return "unclosed_daily",0,NA,NA
    atr=sum(tr(d[i],d[i-1].cl)/20 for i in range(1,21))
    hourly=sum(tr(h[i],h[i-1].cl)/14 for i in range(229,243))
    impulse=h[242].cl-h[241].op
    slow=math.log(h[240].cl/h[0].cl)
    metrics=(str(round(impulse*1000)),str(round(atr*1000)))
    if atr<=0 or hourly<=0: return "zero_range",0,*metrics
    if abs(impulse)<.25*atr: return "weak_impulse",0,*metrics
    if impulse*slow<=0: return "trend_mismatch",0,*metrics
    return "qualifies",1 if impulse>0 else -1,*metrics


CASES=[
    ("S01_THRESHOLD_EQUAL",DAY+14*3600,0,1,1.0,""),
    ("S02_THRESHOLD_BELOW",DAY+14*3600,0,1,.875,""),
    ("S03_SHORT_EQUAL",DAY+14*3600,0,-1,-1.0,""),
    ("S04_TREND_MISMATCH",DAY+14*3600,0,1,-1.0,""),
    ("S05_GAP",DAY+14*3600,0,1,1.0,"gap"),
    ("S06_DUPLICATE_BAR",DAY+14*3600,0,1,1.0,"duplicate_bar"),
    ("S07_UNCLOSED_DAILY",DAY+14*3600,0,1,1.0,"unclosed_daily"),
    ("S08_MISSING_HISTORY",DAY+14*3600,0,1,1.0,"missing_history"),
    ("S09_OFFSET_120",DAY+16*3600,120,1,1.0,""),
    ("S10_WRONG_OFFSET",DAY+17*3600,120,1,1.0,""),
    ("S11_INVALID_OFFSET",DAY+14*3600,9999,1,1.0,""),
    ("S12_BEFORE_WINDOW",DAY+14*3600-1,0,1,1.0,""),
    ("S01_THRESHOLD_EQUAL",DAY+14*3600,0,1,1.0,""),
    ("S14_GAP_NO_BACKFILL",DAY+15*3600+1,0,1,1.0,""),
    ("S15_ZERO_DAILY_RANGE",DAY+14*3600,0,1,1.0,"zero_range"),
]


def reference_ledger():
    result=[PREFIX+"BEGIN|v1"]
    seen=set()
    for idx,(key,server,offset,trend,impulse,variant) in enumerate(CASES,1):
        valid_offset=-840<=offset<=840 and offset%60==0
        utc=server-offset*60 if valid_offset else None
        stamp=str(utc) if utc is not None else NA
        if key in seen:
            status,reason,side,im,atr="SKIP","duplicate_event",0,NA,NA
        elif not valid_offset:
            status,reason,side,im,atr="UNKNOWN","invalid_offset",0,NA,NA
        elif not 14*3600<=utc%86400<15*3600:
            status,reason,side,im,atr="SKIP","outside_window_no_backfill",0,NA,NA
        else:
            noon=utc-utc%86400+12*3600+offset*60
            reason,side,im,atr=evaluate(*make_bars(noon,trend,impulse,variant),noon)
            status="MATCH" if reason=="qualifies" else ("SKIP" if reason in ("weak_impulse","trend_mismatch") else "UNKNOWN")
        seen.add(key)
        result.append(f"{PREFIX}{idx:02d}|{key}|{stamp}|{status}|{reason}|{side}|{im}|{atr}")
    return result+[PREFIX+f"END|{len(CASES)}"]


def compare_log(text):
    """Strict ledger equality; no ignoring duplicates, gaps or extra rows."""
    observed=[]
    for line in text.splitlines():
        if PREFIX in line:
            observed.append(line[line.index(PREFIX):].strip())
    expected=reference_ledger()
    if observed!=expected:
        raise ValueError("missing, duplicate, reordered or mismatched native ledger")
    return len(CASES)


def read_log(path):
    raw=Path(path).read_bytes()
    if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--compare-log")
    args=p.parse_args(argv)
    if args.compare_log:
        print(f"ledger text matches reference: {compare_log(read_log(args.compare_log))} cases; provenance not verified")
    else:
        print("\n".join(reference_ledger()))


if __name__=="__main__":
    main()
