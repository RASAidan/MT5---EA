#property strict
#property version "1.000"
#property description "Non-trading tester-only synthetic ledger smoke"
// Only the pure frozen E003 signal module is included. No trading adapter.
#include "../src/include/Signal.mqh"

const datetime DAY=D'2023.01.03 00:00:00';
string seen[];
int ledger_index=0;

bool SeenEvent(const string id)
{
   for(int i=0;i<ArraySize(seen);i++) if(seen[i]==id) return true;
   int n=ArraySize(seen);
   if(ArrayResize(seen,n+1)!=n+1) return true; // fail closed
   seen[n]=id;
   return false;
}
bool OffsetValid(const int offset)
{
   return offset>=-840 && offset<=840 && offset%60==0;
}
bool EntryWindow(const datetime utc)
{
   int seconds=(int)(utc%86400);
   return seconds>=14*3600 && seconds<15*3600;
}
void Emit(const string id,const string utc,const string status,const string reason,
          const int side,const string impulse,const string daily_atr)
{
   ledger_index++;
   PrintFormat("RAS_LEDGER_SMOKE|%02d|%s|%s|%s|%s|%d|%s|%s",
               ledger_index,id,utc,status,reason,side,impulse,daily_atr);
}
void Bar(MqlRates &b,const datetime t,const double op,const double cl)
{
   ZeroMemory(b);
   b.time=t;
   b.open=op;
   b.close=cl;
   b.high=MathMax(op,cl)+0.5;
   b.low=MathMin(op,cl)-0.5;
   b.tick_volume=10;
}
void MakeBars(MqlRates &h[],MqlRates &d[],const datetime noon,
              const int trend,const double impulse,const string variant)
{
   ArrayResize(h,243);
   ArrayResize(d,21);
   for(int i=0;i<243;i++)
   {
      double price=100.0+trend*MathMin(i,240)/8.0;
      Bar(h[i],noon+(i-241)*3600,price,price);
   }
   double anchor=h[240].close;
   Bar(h[241],noon,anchor,anchor);
   Bar(h[242],noon+3600,anchor,anchor+impulse);
   for(int i=0;i<21;i++)
   {
      Bar(d[i],noon-(21-i)*86400,100,100);
      d[i].high=102;
      d[i].low=98;
   }
   if(variant=="gap")
      for(int i=0;i<=241;i++) h[i].time-=3600;
   if(variant=="duplicate_bar") h[241].time=h[240].time;
   if(variant=="unclosed_daily") d[20].time=noon;
   if(variant=="missing_history") ArrayResize(h,242);
   if(variant=="zero_range")
      for(int i=0;i<21;i++) { d[i].high=100; d[i].low=100; }
}
void Run(const string id,const datetime server,const int offset,const int trend,
         const double impulse,const string variant="")
{
   bool valid=OffsetValid(offset);
   datetime utc=(valid?server-offset*60:0);
   string stamp=valid?IntegerToString((long)utc):"NA";
   if(SeenEvent(id)) { Emit(id,stamp,"SKIP","duplicate_event",0,"NA","NA"); return; }
   if(!valid) { Emit(id,stamp,"UNKNOWN","invalid_offset",0,"NA","NA"); return; }
   if(!EntryWindow(utc)) { Emit(id,stamp,"SKIP","outside_window_no_backfill",0,"NA","NA"); return; }
   datetime noon=utc-(utc%86400)+12*3600+offset*60;
   MqlRates h[],d[];
   MakeBars(h,d,noon,trend,impulse,variant);
   E003Signal s;
   ZeroMemory(s);
   string reason="";
   bool qualifies=EvaluateE003(h,d,noon,s,reason);
   bool observed=(reason=="qualifies" || reason=="weak_impulse" ||
                  reason=="trend_mismatch" || reason=="zero_range");
   string im=observed?IntegerToString((long)MathRound(s.impulse*1000.0)):"NA";
   string atr=observed?IntegerToString((long)MathRound(s.daily_atr*1000.0)):"NA";
   string status=qualifies?"MATCH":((reason=="weak_impulse" || reason=="trend_mismatch")?"SKIP":"UNKNOWN");
   Emit(id,stamp,status,reason,qualifies?s.side:0,im,atr);
}
int OnInit()
{
   if(!MQLInfoInteger(MQL_TESTER))
   {
      Print("RAS_LEDGER_SMOKE_BLOCKED_OUTSIDE_TESTER");
      return INIT_FAILED;
   }
   Print("RAS_LEDGER_SMOKE|BEGIN|v1");
   Run("S01_THRESHOLD_EQUAL",DAY+14*3600,0,1,1.0);
   Run("S02_THRESHOLD_BELOW",DAY+14*3600,0,1,0.875);
   Run("S03_SHORT_EQUAL",DAY+14*3600,0,-1,-1.0);
   Run("S04_TREND_MISMATCH",DAY+14*3600,0,1,-1.0);
   Run("S05_GAP",DAY+14*3600,0,1,1.0,"gap");
   Run("S06_DUPLICATE_BAR",DAY+14*3600,0,1,1.0,"duplicate_bar");
   Run("S07_UNCLOSED_DAILY",DAY+14*3600,0,1,1.0,"unclosed_daily");
   Run("S08_MISSING_HISTORY",DAY+14*3600,0,1,1.0,"missing_history");
   Run("S09_OFFSET_120",DAY+16*3600,120,1,1.0);
   Run("S10_WRONG_OFFSET",DAY+17*3600,120,1,1.0);
   Run("S11_INVALID_OFFSET",DAY+14*3600,9999,1,1.0);
   Run("S12_BEFORE_WINDOW",DAY+14*3600-1,0,1,1.0);
   Run("S01_THRESHOLD_EQUAL",DAY+14*3600,0,1,1.0);
   Run("S14_GAP_NO_BACKFILL",DAY+15*3600+1,0,1,1.0);
   Run("S15_ZERO_DAILY_RANGE",DAY+14*3600,0,1,1.0,"zero_range");
   PrintFormat("RAS_LEDGER_SMOKE|END|%d",ledger_index);
   return INIT_SUCCEEDED;
}
void OnTick() { } // no action on any tick
