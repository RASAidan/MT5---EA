"""Generate/validate synthetic M1 custom-symbol CSV; never starts MetaTrader.

Only exact allowlisted fixture names and 2022/2023 smoke dates are accepted.
No network, market data, credentials or broker interactions.
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

from .qa_profiles import PROFILES, EXPECTED, profile_spec, qa_close_ticks

UTC = timezone.utc
MINUTE = timedelta(minutes=1)
SCHEMA = ("date","time","open","high","low","close","tickvol","volume","spread")
GENERATOR = "ras.synthetic-m1.v1"
SPECS = {
    "BTC_SYNTH_QA_ONLY": {"digits":2,"point":"0.01","tick_size":"0.01","spread_points":10,
                           "base_ticks":123450,"contract_units":1},
    "XAU_SYNTH_QA_ONLY": {"digits":2,"point":"0.01","tick_size":"0.01","spread_points":3,
                           "base_ticks":23450,"contract_units":100},
}


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def plan(symbol, year):
    if not isinstance(symbol,str) or symbol not in SPECS or type(year) is not int or year not in (2022,2023):
        raise ValueError("only allowlisted synthetic names and 2022/2023 smoke years")
    start=datetime(year-1,1,1,tzinfo=UTC)
    test_start=datetime(year,1,1,tzinfo=UTC)
    end=datetime(year,1,4,tzinfo=UTC) # exclusive
    gap=(datetime(year,1,2,14,tzinfo=UTC),datetime(year,1,2,15,tzinfo=UTC))
    return start,test_start,end,gap


def fixture_spec(symbol,year,profile="baseline"):
    start,test_start,_,_=plan(symbol,year)
    return profile_spec(SPECS[symbol],profile,int((test_start-start).total_seconds()//60))


def meta(symbol,year,profile="baseline"):
    start,test_start,end,(ga,gb)=plan(symbol,year)
    spec=fixture_spec(symbol,year,profile)
    count=int((end-start).total_seconds()//60)-int((gb-ga).total_seconds()//60)
    m = {
        "manifest_version":1,"generator":GENERATOR,"synthetic_only":True,
        "symbol":symbol,"smoke_year":year,"csv_name":symbol+".csv",
        "schema":list(SCHEMA),"separator":",","header_rows":1,
        "timestamp_basis":"UTC synthetic; server UTC offset 0; no DST",
        "bar_period":"M1","price_basis":"synthetic bid","spread_unit":"integer symbol points",
        "range":{"start_inclusive":iso(start),"end_exclusive":iso(end),
                 "test_start_inclusive":iso(test_start),"test_end_exclusive":iso(end),
                 "previous_calendar_year_start":iso(start),
                 "warmup_end_exclusive":iso(test_start)},
        "warmup_requirement":"full preceding calendar year of synthetic M1; not broker history",
        "planned_gaps":[{"start_inclusive":iso(ga),"end_exclusive":iso(gb),
                         "reason":"deliberate synthetic decision-hour gap; no backfill"}],
        "session_assumption":"24h/7d synthetic quote/trade sessions; not real BTC or XAU schedule",
        "spec":dict(spec,chart_mode="bid",currency_profit="USD",currency_margin="USD",
                    volume_min="0.01",volume_step="0.01",volume_max="1.00",
                    margin_model="synthetic CFD; review isolated custom symbol specification"),
        "expected_rows":count,
        "test_kind":"generated-ticks smoke only; no profitability or fill claims",
    }
    if profile != "baseline":
        day, path = EXPECTED[profile]
        m.update(profile=profile, generator="ras.synthetic-m1.qa.v2",
                 expected_gate_date=f"{year}-01-{day:02d}",
                 expected_shadow_path=path)
    return m


def price_ticks(i,base):
    # Integer-only deterministic shape, not fitted to any historical price.
    cycle=i%1440
    triangular=cycle if cycle<720 else 1440-cycle
    return base+i//240+triangular//8+((i*37+11)%19)-9


def price_format(ticks):
    return f"{ticks//100}.{ticks%100:02d}"


def bar_ticks(i,spec):
    def price(j):
        if "qa_profile" in spec:
            return qa_close_ticks(j,spec)
        return price_ticks(j,spec["base_ticks"])
    close=price(i)
    op=price(i-1)
    high=max(op,close)+2+(i%3)
    low=min(op,close)-2-(i%4)
    return op,high,low,close


def row_at(t,i,spec):
    op,high,low,close=bar_ticks(i,spec)
    return (t.strftime("%Y.%m.%d"),t.strftime("%H:%M"),price_format(op),price_format(high),
            price_format(low),price_format(close),str(5+i%11),"0",str(spec["spread_points"]))


def expected_rows(symbol,year,profile="baseline"):
    start,_,end,(ga,gb)=plan(symbol,year)
    spec=fixture_spec(symbol,year,profile)
    t=start
    i=0
    while t<end:
        if not ga<=t<gb:
            yield row_at(t,i,spec)
        t+=MINUTE
        i+=1


def checksum(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda:f.read(1024*1024),b""):
            h.update(part)
    return h.hexdigest()


def ticks_from_price(s):
    if len(s.split("."))!=2:
        raise ValueError("price not fixed-point")
    a,b=s.split(".")
    if not a.isdigit() or len(b)!=2 or not b.isdigit():
        raise ValueError("price not a 0.01 tick")
    value=int(a)*100+int(b)
    if value<=0:
        raise ValueError("nonpositive price")
    return value


def validate_bar(row,spread_points):
    if len(row)!=len(SCHEMA):
        raise ValueError("M1 schema mismatch")
    try:
        t=datetime.fromisoformat(row[0].replace(".","-")+"T"+row[1]).replace(tzinfo=UTC)
    except ValueError as exc:
        raise ValueError("M1 timestamp invalid") from exc
    if (row[0],row[1])!=(t.strftime("%Y.%m.%d"),t.strftime("%H:%M")):
        raise ValueError("M1 timestamp not canonical")
    op,hi,lo,cl=map(ticks_from_price,row[2:6])
    if lo>min(op,cl) or hi<max(op,cl) or lo>hi:
        raise ValueError("OHLC ordering invalid")
    if not all(v.isdigit() for v in row[6:]) or int(row[6])<=0 or int(row[7])!=0:
        raise ValueError("tick volume/volume invalid")
    if int(row[8])!=spread_points:
        raise ValueError("spread points mismatch")
    return t


def validate_rows(rows,expected,spread_points):
    """Stream exact deterministic rows, checking schema/order and no unknown gaps."""
    last=None
    count=0
    expected=iter(expected)
    for row in rows:
        t=validate_bar(row,spread_points)
        if last is not None and t<=last:
            raise ValueError("duplicate or nonmonotonic M1 timestamp")
        last=t
        target=next(expected,None)
        if target is None or tuple(row)!=tuple(target):
            raise ValueError("noncanonical synthetic row, timestamp, gap or range")
        count+=1
    if next(expected,None) is not None:
        raise ValueError("truncated fixture/range or unreported gap")
    return count


def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON manifest field: "+key)
        result[key]=value
    return result


def _canonical(obj):
    # json serialization distinguishes True/1/1.0; dict equality does not.
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)


def validate(directory):
    root=Path(directory)
    manifest_path=root/"manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("missing/nonlocal manifest")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"),object_pairs_hook=_unique_object)
    if not isinstance(manifest,dict):
        raise ValueError("manifest must be object")
    symbol,year=manifest.get("symbol"),manifest.get("smoke_year")
    profile=manifest.get("profile","baseline")
    expected=meta(symbol,year,profile) # rejects unknown or real symbol names
    digest=manifest.get("sha256")
    if (not isinstance(digest,str) or len(digest)!=64
            or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("invalid checksum")
    if _canonical(manifest)!=_canonical({**expected,"sha256":digest}):
        raise ValueError("unverified/tampered manifest")
    path=root/expected["csv_name"] # never trust path from manifest
    if path.is_symlink() or not path.is_file() or checksum(path)!=digest:
        raise ValueError("missing/nonlocal CSV or checksum mismatch")
    with path.open("r",encoding="ascii",newline="") as f:
        reader=csv.reader(f)
        if tuple(next(reader,()))!=SCHEMA:
            raise ValueError("M1 header mismatch")
        count=validate_rows(reader,expected_rows(symbol,year,profile),expected["spec"]["spread_points"])
    if count!=expected["expected_rows"]:
        raise ValueError("unexpected exact row count")
    return manifest


def template_text(verified):
    """Pure formatter; does not write or launch anything."""
    symbol=verified["symbol"]
    year=verified["smoke_year"]
    plan(symbol,year)
    return f"""; INERT TEMPLATE. MANUAL isolated offline profile only.
; Import and revalidate synthetic symbol. Review specs and EA separately.
; Disable all but ONE local agent manually; no remote/cloud/optimization.
; A connected terminal or active broker profile is prohibited.
[Experts]
AllowLiveTrading=0
AllowDllImport=0
[Tester]
Expert=__REVIEWED_TESTER_ONLY_EX5__
ExpertParameters=__REVIEWED_TESTER_ONLY_SET__
Symbol={symbol}
Period=H1
FromDate={year}.01.01
ToDate={year}.01.04
Model=0
ExecutionMode=0
Optimization=0
ForwardMode=0
UseLocal=1
UseRemote=0
UseCloud=0
Visual=0
Deposit=10000
Currency=USD
Leverage=1:100
Report=__UNIQUE_ISOLATED_LOCAL_REPORT__
ReplaceReport=0
ShutdownTerminal=0
"""

def _write_templates(root):
    """Never emit a config until fixture has been fully revalidated."""
    verified=validate(root)
    with (root/"tester.ini.template").open("x",encoding="ascii") as f:
        f.write(template_text(verified))
    with (root/"e003.set.template").open("x",encoding="ascii") as f:
        f.write("InpEnableDemoForward=false\nInpServerUtcOffsetMinutes=0\n")
    return verified


def generate(directory,symbol,year,profile="baseline"):
    m=meta(symbol,year,profile) # validate before any write
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=False)
    path=root/m["csv_name"]
    with path.open("x",encoding="ascii",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(SCHEMA)
        w.writerows(expected_rows(symbol,year,profile))
    m["sha256"]=checksum(path)
    (root/"manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\n",encoding="ascii")
    return _write_templates(root)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    g=sub.add_parser("generate")
    g.add_argument("--symbol",choices=tuple(SPECS),required=True)
    g.add_argument("--year",type=int,choices=(2022,2023),required=True)
    g.add_argument("--output",required=True)
    g.add_argument("--profile",choices=PROFILES,default="baseline")
    v=sub.add_parser("validate")
    v.add_argument("--directory",required=True)
    args=p.parse_args(argv)
    result=generate(args.output,args.symbol,args.year,args.profile) if args.cmd=="generate" else validate(args.directory)
    print(json.dumps({"verified":True,"symbol":result["symbol"],"rows":result["expected_rows"],
                      "range":result["range"],"sha256":result["sha256"],
                      "kind":result["test_kind"]},indent=2))


if __name__=="__main__":
    main()
