#property strict
#property version "1.001"
#property description "BTC E003 prospective price-only virtual research; rejected/inconclusive"
#include "../src/include/Signal.mqh" // actual frozen pure signal only
input bool InpEnableResearch=false;
input bool InpEnableDemoForward=false;
input string InpExactSymbol="";
input bool InpClockMappingAttested=false;
input int InpServerUtcOffsetMinutes=9999;
input double InpVirtualLots=0.01;
input bool InpUseHypotheticalCost=false;
input double InpExtraRoundTripCostBps=5.0;

const string BUILD="BTC-E003-VIRTUAL-0.0.1";
const long BOUNDARY_MS=10000,MAX_GAP_MS=30000;
const int ENTRY_SECOND=14*3600,ENTRY_END=15*3600,EXIT_SECOND=20*3600;
struct Aggregate
{
   bool active,bad;
   long start_ms,first_ms,last_ms;
   double op,hi,lo,cl;
   long count;
};
Aggregate ah,ad,am;
MqlRates h1_history[],d1_history[],m15[];
int journal=INVALID_HANDLE,digits=0;
double tick_size=0;
bool io_ok=true,decision_done=false,outcome_done=false,virtual_open=false,day_bad=false;
long day=-1,last_raw=-1,receipt_lo=0,receipt_hi=0,mono_lo=0,mono_hi=0;
double last_bid=0,last_ask=0,entry_price=0,stop_price=0,impulse=0,slow=0,daily_atr=0,hourly_atr=0;
int side=0;
string run_id="";

bool Allowed(string &reason)
{
   if(!InpEnableResearch) { reason="explicit_research_enable_required"; return false; }
   if(MQLInfoInteger(MQL_TESTER))
   {
      long custom=0;
      if(_Symbol!="BTC_SYNTH_QA_ONLY" || !SymbolInfoInteger(_Symbol,SYMBOL_CUSTOM,custom) || custom==0)
      { reason="synthetic_BTC_tester_only"; return false; }
      reason="synthetic_tester"; return true;
   }
   if(!InpEnableDemoForward) { reason="explicit_demo_enable_required"; return false; }
   ResetLastError();
   bool connected=(bool)TerminalInfoInteger(TERMINAL_CONNECTED);
   if(GetLastError()!=0 || !connected) { reason="connection_unverified"; return false; }
   ResetLastError();
   long mode=AccountInfoInteger(ACCOUNT_TRADE_MODE); // only mode, never account identity/finances
   if(GetLastError()!=0 || mode!=ACCOUNT_TRADE_MODE_DEMO) { reason="not_verified_demo"; return false; }
   reason="connected_demo_virtual_only"; return true;
}
string N(const long x) { return IntegerToString(x); }
string P(const double x) { return x>0?DoubleToString(x,digits):""; }
bool SafeSymbol(const string s)
{
   if(StringLen(s)<1 || StringLen(s)>31 || StringFind(s,"BTC")!=0) return false;
   for(int i=0;i<StringLen(s);i++)
   {
      ushort c=StringGetCharacter(s,i);
      if(!((c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='#'||c=='_'||c=='.'||c=='-')) return false;
   }
   return true;
}
string SessionKey()
{
   return BUILD+"|"+_Symbol+"|"+N(day)+"|offset="+IntegerToString(InpServerUtcOffsetMinutes)+
          "|lot="+DoubleToString(InpVirtualLots,8)+"|cost="+(InpUseHypotheticalCost?"scenario":"unknown")+
          "|extra="+DoubleToString(InpExtraRoundTripCostBps,8);
}
void Panel(const string reason)
{
   Comment("BTC E003 | PRICE ONLY | VIRTUAL ONLY\n",reason,
           "\nComplete contiguous M15: ",ArraySize(m15),"/4 (diagnostic)",
           "\nComplete broker H1: ",ArraySize(h1_history),"/243 | D1: ",ArraySize(d1_history),"/21",
           "\nNo history requests, external flow or orders. E003 rejected/inconclusive.");
}
bool Log(const string event,const string status,const string reason,const long utc_ms=0,const long raw=0,
         const double bid=0,const double ask=0,const double exit_price=0,const string gross="",const string net="")
{
   Panel(status+" | "+reason);
   string why;
   if(journal==INVALID_HANDLE || !io_ok || !Allowed(why)) { io_ok=false; return false; }
   ResetLastError();
   if(FileWrite(journal,event,status,reason,BUILD,run_id,SessionKey(),_Symbol,N(day),
                utc_ms>0?N(utc_ms):"",raw>0?N(raw):"",
                raw>0&&!MQLInfoInteger(MQL_TESTER)?N(receipt_lo):"",raw>0&&!MQLInfoInteger(MQL_TESTER)?N(receipt_hi):"",
                raw>0?N(mono_lo):"",raw>0?N(mono_hi):"",ArraySize(m15),ArraySize(h1_history),ArraySize(d1_history),
                DoubleToString(impulse,8),DoubleToString(slow,8),DoubleToString(daily_atr,8),DoubleToString(hourly_atr,8),
                side,P(bid),P(ask),DoubleToString(InpVirtualLots,8),P(entry_price),P(stop_price),P(exit_price),
                gross,net,InpUseHypotheticalCost?"hypothetical_only":"actual_cost_unknown",
                DoubleToString(InpExtraRoundTripCostBps,8),MQLInfoInteger(MQL_TESTER)?"synthetic_tester":"demo_virtual")==0)
   { io_ok=false; return false; }
   ResetLastError();FileFlush(journal);
   if(GetLastError()!=0) { io_ok=false; return false; }
   return true;
}
bool OpenLedger()
{
   FolderCreate("RAS_BTC_VIRTUAL");
   string stem=StringFormat("RAS_BTC_VIRTUAL\\btc_%I64d_%I64u",(long)TimeLocal(),GetTickCount64());
   string file=stem+".csv";
   for(int i=1;FileIsExist(file)&&i<=100;i++) file=stem+"_"+IntegerToString(i)+".csv";
   if(FileIsExist(file)) return false;
   run_id=file;
   journal=FileOpen(file,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(journal==INVALID_HANDLE) return false;
   if(FileWrite(journal,"event","status","reason","build_id","run_id","session_key","symbol","utc_day_epoch",
                "vendor_utc_assumed_ms","vendor_raw_ms","receipt_utc_lo_ms_demo","receipt_utc_hi_exclusive_ms_demo",
                "monotonic_lo_ms","monotonic_hi_ms","complete_m15_diagnostic","complete_h1","complete_d1",
                "impulse","slow_log_return","daily_atr","hourly_atr","side","bid","ask","virtual_lots",
                "virtual_entry","virtual_stop","virtual_exit","gross_quote_side_bps","net_hypothetical_bps_or_blank",
                "cost_basis","hypothetical_extra_cost_bps","mode")==0)
   {FileClose(journal);journal=INVALID_HANDLE;return false;}
   ResetLastError();FileFlush(journal);
   if(GetLastError()!=0){FileClose(journal);journal=INVALID_HANDLE;return false;}
   Print("BTC E003 virtual ledger: ",file);
   return true;
}
bool ClaimDay()
{
   if(MQLInfoInteger(MQL_TESTER)) return true;
   string why; if(!Allowed(why)) return false;
   string path="RAS_BTC_VIRTUAL\\claim_"+_Symbol+"_"+N(day)+".txt";
   if(FileIsExist(path)) return false;
   int f=FileOpen(path,FILE_WRITE|FILE_TXT|FILE_ANSI);
   if(f==INVALID_HANDLE) return false;
   bool ok=FileWriteString(f,SessionKey()+"|"+run_id+"\n")>0;
   ResetLastError();FileFlush(f);if(GetLastError()!=0)ok=false;
   FileClose(f);return ok;
}
bool LotValid()
{
   double a=0,b=0,s=0;
   if(!SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN,a)||!SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX,b)||
      !SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP,s)||!MathIsValidNumber(a)||!MathIsValidNumber(b)||
      !MathIsValidNumber(s)||a<=0||b<a||s<=0||InpVirtualLots<a||InpVirtualLots>b) return false;
   double n=InpVirtualLots/s;
   return MathIsValidNumber(n) && n<=9007199254740991.0 && MathAbs(n-MathRound(n))<1e-8;
}
bool PushBar(MqlRates &out[],const MqlRates &bar,const int keep)
{
   int n=ArraySize(out);
   if(n<keep)
   {
      if(ArrayResize(out,n+1)!=n+1) { ArrayResize(out,0); return false; }
      out[n]=bar;
   }
   else
   {
      for(int i=0;i<keep-1;i++) out[i]=out[i+1];
      out[keep-1]=bar;
   }
   return true;
}
void BeginAgg(Aggregate &a,const long start,const long raw,const double bid)
{
   ZeroMemory(a);
   a.active=true;a.start_ms=start;a.first_ms=raw;a.last_ms=raw;
   a.op=bid;a.hi=bid;a.lo=bid;a.cl=bid;a.count=1;
   a.bad=(raw-start>BOUNDARY_MS);
}
void Feed(Aggregate &a,MqlRates &out[],const int period,const int keep,const long raw,const double bid)
{
   long span=(long)period*1000;
   long start=raw-raw%span; // broker wall-clock H1/D1 boundaries, not UTC D1
   if(!a.active){BeginAgg(a,start,raw,bid);return;}
   if(start!=a.start_ms)
   {
      bool complete=!a.bad && start==a.start_ms+span && a.first_ms-a.start_ms<=BOUNDARY_MS &&
                    a.start_ms+span-a.last_ms<=BOUNDARY_MS;
      if(!complete) ArrayResize(out,0); // conservative contiguous observed-block reset
      else
      {
         MqlRates b;ZeroMemory(b);
         b.time=(datetime)(a.start_ms/1000); b.open=a.op;b.high=a.hi;b.low=a.lo;b.close=a.cl;b.tick_volume=a.count;
         if(!PushBar(out,b,keep)) io_ok=false;
      }
      BeginAgg(a,start,raw,bid);return;
   }
   if(raw-a.last_ms>MAX_GAP_MS)a.bad=true;
   a.hi=MathMax(a.hi,bid);a.lo=MathMin(a.lo,bid);a.cl=bid;a.last_ms=raw;a.count++;
}
void InvalidateCoverage()
{
   ah.bad=true;ad.bad=true;am.bad=true;day_bad=true;
}
void ResetDay(const long next)
{
   if(day>=0&&!outcome_done)
   {
      if(virtual_open)Log("virtual_exit","UNKNOWN","unresolved_day_rollover");
      Log("scheduled_outcome","UNKNOWN","incomplete_calendar_slot");
   }
   long old=day;
   if(old>=0)
   {
      int count=0;
      for(long missed=old+86400;missed<next&&count<31;missed+=86400,count++)
      { day=missed;side=0;entry_price=0;stop_price=0;Log("scheduled_outcome","UNKNOWN","no_observed_calendar_slot"); }
      if(count>=31)Log("coverage","UNKNOWN","calendar_gap_log_bound");
   }
   day=next;decision_done=false;outcome_done=false;virtual_open=false;day_bad=false;
   side=0;entry_price=0;stop_price=0;impulse=0;slow=0;daily_atr=0;hourly_atr=0;
   Panel("waiting for 14:00 UTC and complete observed broker H1/D1");
}
void Unknown(const string why,const long utc,const MqlTick &tick)
{
   virtual_open=false;outcome_done=true;Log("scheduled_outcome","UNKNOWN",why,utc,tick.time_msc);
}
void Decide(const long utc,const MqlTick &tick)
{
   decision_done=true;
   if(!ClaimDay()){Unknown("duplicate_or_unverified_day_claim",utc,tick);return;}
   if(utc>=(day+ENTRY_END)*1000){Unknown("entry_window_missed_no_backfill",utc,tick);return;}
   if(utc-(day+ENTRY_SECOND)*1000>BOUNDARY_MS)
   {Unknown("prospective_entry_boundary_gap",utc,tick);return;}
   if(day_bad||ArraySize(h1_history)!=243||ArraySize(d1_history)!=21)
   {Unknown("incomplete_prospective_H1_D1_warmup",utc,tick);return;}
   // Guard extreme finite inputs before the frozen log-return calculation.
   double slow_ratio=h1_history[240].close/h1_history[0].close;
   if(!MathIsValidNumber(slow_ratio)||slow_ratio<=0)
   {Unknown("nonfinite_or_zero_slow_ratio",utc,tick);return;}
   datetime noon=(datetime)(day+12*3600+(long)InpServerUtcOffsetMinutes*60);
   E003Signal signal;ZeroMemory(signal);
   string why="";
   bool match=EvaluateE003(h1_history,d1_history,noon,signal,why);
   if(!MathIsValidNumber(signal.impulse)||!MathIsValidNumber(signal.slow)||
      !MathIsValidNumber(signal.daily_atr)||!MathIsValidNumber(signal.hourly_atr)||
      ((match||why=="weak_impulse"||why=="trend_mismatch")&&(signal.daily_atr<=0||signal.hourly_atr<=0))||
      (match&&signal.side!=1&&signal.side!=-1))
   {Unknown("invalid_frozen_signal_output",utc,tick);return;}
   impulse=signal.impulse;slow=signal.slow;daily_atr=signal.daily_atr;hourly_atr=signal.hourly_atr;
   if(!match)
   {
      if(why=="weak_impulse"||why=="trend_mismatch")
      {outcome_done=true;Log("scheduled_outcome","VERIFIED_NO_SIGNAL",why,utc,tick.time_msc,tick.bid,tick.ask,0,"0","0");}
      else Unknown(why,utc,tick);
      return;
   }
   side=signal.side;
   if(tick.ask-tick.bid>0.10*hourly_atr){Unknown("qualifies_but_wide_spread",utc,tick);return;}
   if(!LotValid()){Unknown("qualifies_but_virtual_lot_invalid",utc,tick);return;}
   entry_price=side>0?tick.ask:tick.bid;
   double raw_stop=entry_price-side*hourly_atr;
   if(!MathIsValidNumber(raw_stop)||raw_stop<=0)
   {Unknown("nonfinite_or_nonpositive_virtual_stop",utc,tick);return;}
   double stop_ticks=raw_stop/tick_size;
   // Limit integer tick conversion to exact binary64 integer range.
   if(!MathIsValidNumber(stop_ticks)||stop_ticks<=0||stop_ticks>9007199254740991.0)
   {Unknown("unrepresentable_virtual_stop_ticks",utc,tick);return;}
   double rounded_stop=(side>0?MathFloor(stop_ticks):MathCeil(stop_ticks))*tick_size;
   if(!MathIsValidNumber(rounded_stop)||rounded_stop<=0)
   {Unknown("nonfinite_rounded_virtual_stop",utc,tick);return;}
   stop_price=NormalizeDouble(rounded_stop,digits);
   long stops_level=0; double point=0;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,stops_level)||stops_level<0||
      !SymbolInfoDouble(_Symbol,SYMBOL_POINT,point)||!MathIsValidNumber(point)||point<=0||
      !MathIsValidNumber(stop_price)||stop_price<=0||!MathIsValidNumber(stops_level*point)||
      (side>0?tick.bid-stop_price:stop_price-tick.ask)<stops_level*point||
      (side>0?stop_price>=tick.bid:stop_price<=tick.ask))
   {Unknown("invalid_virtual_stop",utc,tick);return;}
   virtual_open=Log("virtual_entry","VIRTUAL_ONLY","frozen_E003_qualifies",utc,tick.time_msc,tick.bid,tick.ask);
}
void FinishVirtual(const long utc,const MqlTick &tick,const string reason)
{
   virtual_open=false;outcome_done=true;
   double px=side>0?tick.bid:tick.ask;
   double relative=(px-entry_price)/entry_price;
   if(!MathIsValidNumber(relative)) {Log("scheduled_outcome","UNKNOWN","nonfinite_virtual_return",utc,tick.time_msc);return;}
   double gross=10000.0*side*relative;
   double net=gross-InpExtraRoundTripCostBps;
   if(!MathIsValidNumber(gross)||(InpUseHypotheticalCost&&!MathIsValidNumber(net)))
   {Log("scheduled_outcome","UNKNOWN","nonfinite_virtual_return",utc,tick.time_msc);return;}
   Log("scheduled_outcome","VIRTUAL_ONLY",reason,utc,tick.time_msc,tick.bid,tick.ask,px,
       DoubleToString(gross,8),InpUseHypotheticalCost?DoubleToString(net,8):"");
}
int OnInit()
{
   string why;
   if(!InpEnableResearch||!SafeSymbol(InpExactSymbol)||InpExactSymbol!=_Symbol||!InpClockMappingAttested||
      InpServerUtcOffsetMinutes<-840||InpServerUtcOffsetMinutes>840||InpServerUtcOffsetMinutes%60!=0||
      (MQLInfoInteger(MQL_TESTER)&&InpServerUtcOffsetMinutes!=0)||!MathIsValidNumber(InpVirtualLots)||InpVirtualLots<=0||
      !MathIsValidNumber(InpExtraRoundTripCostBps)||InpExtraRoundTripCostBps<0||InpExtraRoundTripCostBps>100)
   {Print("BTC virtual research explicit symbol/clock/permission required");return INIT_PARAMETERS_INCORRECT;}
   if(!Allowed(why)){Print("BTC virtual blocked: ",why);return INIT_FAILED;}
   long selected=0,dg=0;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_SELECT,selected)||selected==0||
      !SymbolInfoInteger(_Symbol,SYMBOL_DIGITS,dg)||dg<0||dg>8||
      !SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,tick_size)||!MathIsValidNumber(tick_size)||tick_size<=0)
      return INIT_FAILED;
   digits=(int)dg;
   if(!Allowed(why)||!OpenLedger())return INIT_FAILED;
   if(!Log("start","RESEARCH_ONLY",why)){FileClose(journal);journal=INVALID_HANDLE;return INIT_FAILED;}
   Panel("waiting for 243 contiguous completed broker H1 and 21 D1; no signals until valid");
   return INIT_SUCCEEDED;
}
void OnTick()
{
   string why;
   if(!io_ok||!Allowed(why)){InvalidateCoverage();Panel("UNKNOWN | guard blocked");return;}
   MqlTick tick;
   receipt_lo=MQLInfoInteger(MQL_TESTER)?0:(long)TimeGMT()*1000;
   mono_lo=(long)GetTickCount64();
   bool got=SymbolInfoTick(_Symbol,tick);
   mono_hi=(long)GetTickCount64();
   receipt_hi=MQLInfoInteger(MQL_TESTER)?0:(long)TimeGMT()*1000+1000;
   if(!got||!Allowed(why)){InvalidateCoverage();return;}
   if(tick.time_msc<=0||(long)tick.time!=tick.time_msc/1000||!MathIsValidNumber(tick.bid)||
      !MathIsValidNumber(tick.ask)||tick.bid<=0||tick.ask<tick.bid)
   {InvalidateCoverage();return;}
   long utc=tick.time_msc-(long)InpServerUtcOffsetMinutes*60000;
   if(utc<=0||(last_raw>=0&&tick.time_msc<last_raw)){InvalidateCoverage();return;}
   if(tick.time_msc==last_raw)
   {
      if(tick.bid!=last_bid||tick.ask!=last_ask){InvalidateCoverage();Log("quality","UNKNOWN","same_vendor_ms_changed_quote",utc,tick.time_msc);}
      return;
   }
   long previous=last_raw;last_raw=tick.time_msc;last_bid=tick.bid;last_ask=tick.ask;
   if(!MQLInfoInteger(MQL_TESTER)&&(receipt_lo<=0||receipt_hi<=receipt_lo||mono_hi<mono_lo||
      MathAbs((double)(receipt_hi-1000-receipt_lo-(mono_hi-mono_lo)))>2000||
      receipt_lo-utc>5000||receipt_hi<=utc)){InvalidateCoverage();return;}
   long sec=utc/1000,next=sec-sec%86400;
   if(next!=day)ResetDay(next);
   if(virtual_open&&previous>=0&&tick.time_msc-previous>MAX_GAP_MS)day_bad=true;
   int oldh=ArraySize(h1_history),oldd=ArraySize(d1_history);
   Feed(am,m15,900,4,tick.time_msc,tick.bid);
   Feed(ah,h1_history,3600,243,tick.time_msc,tick.bid);
   Feed(ad,d1_history,86400,21,tick.time_msc,tick.bid);
   if(oldh!=ArraySize(h1_history)||oldd!=ArraySize(d1_history))Panel("observed warmup; gaps reset contiguous history");
   long tod=sec-day;
   if(tod>=ENTRY_SECOND&&!decision_done)Decide(utc,tick);
   if(virtual_open)
   {
      if(day_bad){Unknown("virtual_holding_gap_or_clock_unknown",utc,tick);return;}
      if(tod>=EXIT_SECOND&&utc-(day+EXIT_SECOND)*1000>BOUNDARY_MS)
      {Unknown("time_exit_gap_no_backfill",utc,tick);return;}
      if((side>0&&tick.bid<=stop_price)||(side<0&&tick.ask>=stop_price))
      {FinishVirtual(utc,tick,"observed_virtual_stop");return;}
      if(tod>=EXIT_SECOND)FinishVirtual(utc,tick,"fixed_20UTC_observed_quote");
   }
}
void OnDeinit(const int reason)
{
   if(day>=0&&!outcome_done)
   {
      outcome_done=true;virtual_open=false;
      if(!Log("scheduled_outcome","UNKNOWN","detached_incomplete_calendar_slot"))
         Print("BTC scheduled outcome unavailable; reconcile external master schedule");
   }
   if(journal!=INVALID_HANDLE){Log("stop","RESEARCH_ONLY","owner_stop_or_deinit");FileClose(journal);journal=INVALID_HANDLE;}
   Comment("");
}
