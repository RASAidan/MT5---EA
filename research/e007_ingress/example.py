"""Synthetic examples for E007 provisional feature arithmetic."""
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
import json
from .fixture import (Ingress,Batch,Coverage,OFIBin,Liquidation,BASELINE,FIVE,FIFTEEN,GRACE,UNIT)

START=datetime(2023,3,26,14,0,tzinfo=timezone.utc)


def build(start=START,target="50",ofi_second=3.0,bankruptcy="12345",target_empty=False,
          omit_coverage_index=None,constant_baseline=False):
    q=Ingress()
    for i in range(BASELINE):
        b=start-(BASELINE-i)*FIVE
        t=b+timedelta(minutes=2)
        if i!=omit_coverage_index:
            q.add_coverage(Coverage(b,b+FIVE,b+FIVE+timedelta(seconds=1),"BYBIT_SYNTH","COMPLETE"))
            size="2" if constant_baseline else str(1+i%3)
            q.add_batch(Batch(t+timedelta(milliseconds=500),"BYBIT_SYNTH",UNIT,
                              (Liquidation(t,"Sell",size,bankruptcy),)))
    q.add_coverage(Coverage(start,start+FIVE,start+FIVE+timedelta(seconds=1),"BYBIT_SYNTH","COMPLETE"))
    if not target_empty:
        t=start+timedelta(minutes=1)
        exact=Liquidation(t,"Sell",target,bankruptcy)
        # Legitimately identical records in one delivered batch are not deduped.
        q.add_batch(Batch(t+timedelta(milliseconds=500),"BYBIT_SYNTH",UNIT,
                          (exact,exact,Liquidation(t,"Buy","500",bankruptcy))))
    a=start+FIVE
    b=start+2*FIVE
    q.add_ofi(OFIBin(a,a+FIVE,a+FIVE+timedelta(seconds=1),"COINBASE_SYNTH",
                     100,109,True,UNIT,2.0,4.0))
    q.add_ofi(OFIBin(b,b+FIVE,b+FIVE+timedelta(seconds=1),"COINBASE_SYNTH",
                     110,119,True,UNIT,ofi_second,6.0))
    return q


if __name__=="__main__":
    cutoff=START+FIFTEEN+GRACE
    examples={"positive":build(),"negative_ofi":build(ofi_second=-3.0),
              "missing":build(omit_coverage_index=11),"verified_zero":build(target_empty=True)}
    print(json.dumps({k:asdict(v.finalize(START,cutoff)) for k,v in examples.items()},
                     default=str,sort_keys=True,indent=2))
