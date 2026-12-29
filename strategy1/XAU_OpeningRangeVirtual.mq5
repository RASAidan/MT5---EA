#property strict
#property version "1.001"
#property description "Strategy 1 XAU opening-range research, virtual fills ONLY"
input bool InpEnableResearch=false;
input bool InpEnableDemoForward=false;
input string InpExactSymbol="";
input bool InpClockMappingAttested=false;
input int InpVendorUtcOffsetMinutes=9999;
input double InpVirtualLots=0.01;
input bool InpUseHypotheticalCost=false; // actual fees/funding UNKNOWN
input double InpExtraRoundTripCostBps=5.0; // optional scenario only
input double InpMaxEntrySpreadBps=10.0;

const int ENTRY_SECOND=13*3600+45*60;
const int OPEN_SECOND=13*3600;
const int EXIT_SECOND=14*3600+45*60;
const long BOUNDARY_MS=10000;
const long MAX_GAP_MS=30000;
const int WARMUP=20;

struct ObservedBar { bool seen; long first_ms,last_ms; double op,hi,lo,cl; bool gap; };
ObservedBar bars[7];
double prior_widths[20];
int width_count=0;
long day=-1,last_raw=-1;
double last_bid=0,last_ask=0;
long quote_wall_lo=0,quote_wall_hi=0,quote_mono_lo=0,quote_mono_hi=0;
bool day_bad=false,decision_done=false,outcome_done=false,virtual_open=false,io_ok=true,first_tick=true;
string decision_state="unknown";
const string BUILD_ID="S1-XAU-VIRTUAL-0.0.1";
string run_id="";
int virtual_side=0;
double virtual_entry=0,range_hi=0,range_lo=0,signal_close=0,width=0;
string vol_bucket="UNKNOWN", last_status="waiting";
int journal=INVALID_HANDLE,digits=0;
bool lot_ok=false;

bool Allowed(string &why)
{
   if(!InpEnableResearch) { why="research_enable_required"; return false; }
   if(MQLInfoInteger(MQL_TESTER))
   {
      long custom=0;
      if(_Symbol!="XAU_SYNTH_QA_ONLY" || !SymbolInfoInteger(_Symbol,SYMBOL_CUSTOM,custom) || custom==0)
      { why="tester_synthetic_symbol_required"; return false; }
      why="synthetic_tester"; return true;
   }
   if(!InpEnableDemoForward) { why="demo_enable_required"; return false; }
   ResetLastError();
   bool connected=(bool)TerminalInfoInteger(TERMINAL_CONNECTED);
   if(GetLastError()!=0 || !connected) { why="connection_unknown"; return false; }
   ResetLastError();
   long mode=AccountInfoInteger(ACCOUNT_TRADE_MODE); // mode only, no identity or finances
   if(GetLastError()!=0 || mode!=ACCOUNT_TRADE_MODE_DEMO) { why="not_verified_demo"; return false; }
   why="connected_demo_virtual_only"; return true;
}
string N(const long x) { return IntegerToString(x); }
string P(const double x) { return x>0?DoubleToString(x,digits):""; }
bool SafeSymbol(const string s)
{
   if(StringLen(s)<1 || StringLen(s)>31) return false;
   for(int i=0;i<StringLen(s);i++)
   {
      ushort c=StringGetCharacter(s,i);
      if(!((c>='A' && c<='Z') || (c>='a' && c<='z') ||
           (c>='0' && c<='9') || c=='#' || c=='_' || c=='.' || c=='-')) return false;
   }
   return true;
}
string SessionKey()
{
   return BUILD_ID+"|"+_Symbol+"|"+N(day)+"|utc="+IntegerToString(InpVendorUtcOffsetMinutes)+
          "|lot="+DoubleToString(InpVirtualLots,8)+"|hypcost="+(InpUseHypotheticalCost?"yes":"no")+
          "|cost="+DoubleToString(InpExtraRoundTripCostBps,8)+"|spreadcap="+DoubleToString(InpMaxEntrySpreadBps,8);
}
bool Weekday(const long d)
{
   MqlDateTime t;
   return TimeToStruct((datetime)d,t) && t.day_of_week!=0 && t.day_of_week!=6;
}
bool ClaimDemoDay()
{
   // Tester runs are separate experiments. A single owner-operated demo
   // terminal uses a persistent day claim; no cross-terminal atomic mutex.
   if(MQLInfoInteger(MQL_TESTER)) return true;
   string guard; if(!Allowed(guard)) return false;
   string path="RAS_XAU_VIRTUAL\\claim_"+_Symbol+"_"+N(day)+".txt";
   if(FileIsExist(path)) return false;
   int f=FileOpen(path,FILE_WRITE|FILE_TXT|FILE_ANSI);
   if(f==INVALID_HANDLE) return false;
   bool ok=FileWriteString(f,SessionKey()+"|"+run_id+"\n")>0;
   ResetLastError(); FileFlush(f);
   if(GetLastError()!=0) ok=false;
   FileClose(f);
   return ok;
}
void Panel(const string text)
{
   last_status=text;
   Comment("STRATEGY 1 | XAU OR | VIRTUAL ONLY\n",text,
           "\nObserved range warmup: ",width_count,"/",WARMUP,
           "\nNo orders. Quote snapshots may be incomplete.");
}
bool WriteLedger(const string event,const string status,const string reason,
                 const long utc_ms,const long raw_ms,const double bid=0,const double ask=0,
                 const double exit_price=0,const string gross="",const string net="")
{
   Panel(status+" | "+reason);
   if(journal==INVALID_HANDLE || !io_ok) return false;
   string guard; if(!Allowed(guard)) { io_ok=false; Panel("UNKNOWN | "+guard); return false; }
   ResetLastError();
   if(FileWrite(journal,event,status,reason,BUILD_ID,run_id,SessionKey(),_Symbol,N(day),utc_ms>0?N(utc_ms):"",
                raw_ms>0?N(raw_ms):"",raw_ms>0 && !MQLInfoInteger(MQL_TESTER)?N(quote_wall_lo):"",
                raw_ms>0 && !MQLInfoInteger(MQL_TESTER)?N(quote_wall_hi):"",
                raw_ms>0?N(quote_mono_lo):"",raw_ms>0?N(quote_mono_hi):"",vol_bucket,width>0?DoubleToString(width,8):"",
                P(range_hi),P(range_lo),P(signal_close),virtual_side,
                P(bid),P(ask),lot_ok?DoubleToString(InpVirtualLots,8):"",
                P(virtual_entry),P(exit_price),gross,net,DoubleToString(InpExtraRoundTripCostBps,8),
                DoubleToString(InpMaxEntrySpreadBps,8),InpVendorUtcOffsetMinutes,width_count,InpUseHypotheticalCost?"hypothetical_only":"actual_cost_unknown",
                MQLInfoInteger(MQL_TESTER)?"synthetic_tester":"demo_virtual")==0)
   { io_ok=false; Panel("UNKNOWN | local ledger write failed"); return false; }
   ResetLastError(); FileFlush(journal);
   if(GetLastError()!=0) { io_ok=false; Panel("UNKNOWN | local ledger flush failed"); return false; }
   return true;
}
bool OpenLedger()
{
   FolderCreate("RAS_XAU_VIRTUAL");
   string stem=StringFormat("RAS_XAU_VIRTUAL\\session_%I64d_%I64u",(long)TimeLocal(),GetTickCount64());
   string file=stem+".csv";
   for(int i=1;FileIsExist(file) && i<=100;i++) file=stem+"_"+IntegerToString(i)+".csv";
   if(FileIsExist(file)) return false;
   run_id=file;
   journal=FileOpen(file,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(journal==INVALID_HANDLE) return false;
   if(FileWrite(journal,"event","status","reason","build_id","run_id","session_key","symbol","utc_day_epoch","vendor_utc_assumed_ms","vendor_raw_ms",
                "local_receipt_utc_lo_ms_demo_only","local_receipt_utc_hi_exclusive_ms_demo_only","monotonic_lo_ms","monotonic_hi_ms","volatility_bucket","range_width_bps",
                "opening_high","opening_low","signal_close","side","bid","ask","virtual_lots",
                "virtual_entry","virtual_exit","gross_bps_after_bidask","net_bps_hypothetical_scenario_or_blank",
                "extra_cost_bps_scenario","entry_spread_cap_bps","vendor_utc_offset_minutes","observed_width_count","cost_basis","mode")==0)
   { FileClose(journal); journal=INVALID_HANDLE; return false; }
   ResetLastError(); FileFlush(journal);
   if(GetLastError()!=0) { FileClose(journal); journal=INVALID_HANDLE; return false; }
   Print("Strategy1 local virtual ledger: ",file);
   return true;
}
bool LotSpecValid()
{
   double minv=0,maxv=0,step=0;
   if(!SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN,minv) || !SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX,maxv) ||
      !SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP,step) || !MathIsValidNumber(minv) ||
      !MathIsValidNumber(maxv) || !MathIsValidNumber(step) || minv<=0 || maxv<minv || step<=0 ||
      !MathIsValidNumber(InpVirtualLots) || InpVirtualLots<minv || InpVirtualLots>maxv) return false;
   double n=InpVirtualLots/step;
   return MathAbs(n-MathRound(n))<1e-8;
}
void ResetDay(const long next)
{
   if(virtual_open) WriteLedger("virtual_exit","UNKNOWN","unresolved_day_rollover",0,0);
   long old=day;
   if(old>=0)
   {
      if(Weekday(old) && !outcome_done)
      {
         width_count=0;
         WriteLedger("scheduled_outcome","UNKNOWN","calendar_slot_not_completely_observed",0,0);
      }
      int gaps=0;
      for(long missing=old+86400;missing<next && gaps<31;missing+=86400)
      {
         if(!Weekday(missing)) continue;
         day=missing; width_count=0; gaps++;
         virtual_side=0; virtual_entry=0; width=0;range_hi=0;range_lo=0;signal_close=0;vol_bucket="UNKNOWN";
         WriteLedger("scheduled_outcome","UNKNOWN","no_ticks_for_calendar_slot",0,0);
      }
      if(gaps>=31) WriteLedger("coverage","UNKNOWN","calendar_gap_log_bound",0,0);
   }
   day=next; day_bad=false; decision_done=false; outcome_done=false; decision_state="unknown"; virtual_open=false; virtual_side=0;
   virtual_entry=0; range_hi=0; range_lo=0; signal_close=0; width=0; vol_bucket="UNKNOWN";
   for(int i=0;i<7;i++) ZeroMemory(bars[i]);
   Panel("waiting for observed 13:00 UTC range");
}
double MedianPrior()
{
   if(width_count<WARMUP) return 0;
   double temp[20];
   for(int i=0;i<WARMUP;i++) temp[i]=prior_widths[i];
   ArraySort(temp);
   return (temp[9]+temp[10])/2.0;
}
void AddWidth(const double w)
{
   if(width_count<WARMUP) { prior_widths[width_count]=w; width_count++; }
   else { for(int i=0;i<WARMUP-1;i++) prior_widths[i]=prior_widths[i+1]; prior_widths[WARMUP-1]=w; }
}
bool GoodBar(const int i)
{
   long start=(day+OPEN_SECOND+i*900)*1000,end=start+900000;
   return bars[i].seen && !bars[i].gap && bars[i].first_ms>=start &&
          bars[i].first_ms-start<=BOUNDARY_MS && bars[i].last_ms<end &&
          end-bars[i].last_ms<=BOUNDARY_MS;
}
void ObserveBar(const int i,const long utc_ms,const double bid)
{
   if(!bars[i].seen)
   {
      bars[i].seen=true; bars[i].first_ms=utc_ms; bars[i].op=bid;
      bars[i].hi=bid; bars[i].lo=bid;
   }
   else
   {
      if(utc_ms-bars[i].last_ms>MAX_GAP_MS) bars[i].gap=true;
      bars[i].hi=MathMax(bars[i].hi,bid); bars[i].lo=MathMin(bars[i].lo,bid);
   }
   bars[i].cl=bid; bars[i].last_ms=utc_ms;
}
void Decide(const long utc_ms,const MqlTick &tick)
{
   decision_done=true;
   if(!ClaimDemoDay()) { width_count=0; WriteLedger("decision","UNKNOWN","duplicate_or_unverified_day_claim",utc_ms,tick.time_msc); return; }
   if(day_bad || !GoodBar(0) || !GoodBar(1) || !GoodBar(2))
   { width_count=0; WriteLedger("decision","UNKNOWN","incomplete_observed_bars_or_gap",utc_ms,tick.time_msc); return; }
   range_hi=MathMax(bars[0].hi,bars[1].hi);
   range_lo=MathMin(bars[0].lo,bars[1].lo);
   signal_close=bars[2].cl;
   width=10000.0*(range_hi-range_lo)/bars[0].op;
   if(!MathIsValidNumber(width) || width<=0)
   { WriteLedger("decision","UNKNOWN","invalid_range_width",utc_ms,tick.time_msc); return; }
   bool trained=(width_count>=WARMUP);
   if(trained) vol_bucket=width>=MedianPrior()?"high":"low";
   // Current width NOT included in its own median; append only at complete session finalization.
   virtual_side=signal_close>range_hi?1:(signal_close<range_lo?-1:0);
   if(!trained)
   { decision_state="warmup"; WriteLedger("decision","WARMUP","raw_signal_only_no_virtual_fill",utc_ms,tick.time_msc,tick.bid,tick.ask); return; }
   if(virtual_side==0)
   { decision_state="no_signal"; WriteLedger("decision","PROVISIONAL_SKIP","no_strict_breakout",utc_ms,tick.time_msc,tick.bid,tick.ask); return; }
   if(utc_ms-(day+ENTRY_SECOND)*1000>BOUNDARY_MS)
   { WriteLedger("decision","UNKNOWN","entry_gap_no_backfill",utc_ms,tick.time_msc); return; }
   if(!lot_ok || !LotSpecValid())
   { WriteLedger("decision","UNKNOWN","virtual_lot_spec_unverified",utc_ms,tick.time_msc); return; }
   double spread_bps=10000.0*(tick.ask-tick.bid)/((tick.ask+tick.bid)/2.0);
   if(!MathIsValidNumber(spread_bps) || spread_bps>InpMaxEntrySpreadBps)
   { decision_state="entry_blocked"; WriteLedger("decision","SKIP","entry_spread_cap",utc_ms,tick.time_msc,tick.bid,tick.ask); return; }
   string why;
   if(!Allowed(why)) { day_bad=true; Panel("UNKNOWN | "+why); return; }
   // Virtual quote-side entry, never sends anything to broker.
   virtual_entry=virtual_side>0?tick.ask:tick.bid;
   virtual_open=WriteLedger("virtual_entry","VIRTUAL_ONLY","next_observed_quote",utc_ms,tick.time_msc,tick.bid,tick.ask);
   if(virtual_open) decision_state="virtual_open";
}
void FinalizeSession(const long utc_ms,const MqlTick &tick)
{
   outcome_done=true;
   bool complete=!day_bad;
   for(int i=0;i<7;i++) if(!GoodBar(i)) complete=false;
   if(!complete)
   {
      width_count=0;
      if(virtual_open) { virtual_open=false; WriteLedger("virtual_exit","UNKNOWN","incomplete_seven_bar_schedule",utc_ms,tick.time_msc); }
      WriteLedger("scheduled_outcome","UNKNOWN","incomplete_seven_bar_schedule",utc_ms,tick.time_msc);
      return;
   }
   if(width>0) AddWidth(width); // preceding complete observed session, not current signal data
   if(decision_state=="no_signal")
   {
      WriteLedger("scheduled_outcome","VERIFIED_NO_SIGNAL","complete_schedule_no_breakout",utc_ms,tick.time_msc,0,0,0,"0","0");
      return;
   }
   if(!virtual_open)
   {
      WriteLedger("scheduled_outcome",decision_state=="warmup"?"WARMUP":"UNKNOWN","no_eligible_virtual_fill",utc_ms,tick.time_msc);
      return;
   }
   virtual_open=false;
   if(utc_ms-(day+EXIT_SECOND)*1000>BOUNDARY_MS)
   {
      WriteLedger("virtual_exit","UNKNOWN","exit_gap_no_backfill",utc_ms,tick.time_msc);
      WriteLedger("scheduled_outcome","UNKNOWN","exit_gap_no_backfill",utc_ms,tick.time_msc);
      return;
   }
   double exit_price=virtual_side>0?tick.bid:tick.ask;
   double gross=10000.0*virtual_side*(exit_price-virtual_entry)/virtual_entry;
   double scenario_net=gross-InpExtraRoundTripCostBps;
   if(!MathIsValidNumber(gross) || (InpUseHypotheticalCost && !MathIsValidNumber(scenario_net)))
   { WriteLedger("scheduled_outcome","UNKNOWN","nonfinite_virtual_return",utc_ms,tick.time_msc); return; }
   string net=InpUseHypotheticalCost?DoubleToString(scenario_net,8):"";
   WriteLedger("scheduled_outcome","VIRTUAL_ONLY",InpUseHypotheticalCost?"fixed_horizon_hypothetical_extra_cost":"fixed_horizon_gross_only_actual_cost_unknown",utc_ms,tick.time_msc,
               tick.bid,tick.ask,exit_price,DoubleToString(gross,8),net);
}
int OnInit()
{
   string why;
   if(!InpEnableResearch || !SafeSymbol(InpExactSymbol) || InpExactSymbol!=_Symbol ||
      (StringFind(_Symbol,"XAU")!=0 && StringFind(_Symbol,"GOLD")!=0) ||
      !InpClockMappingAttested || InpVendorUtcOffsetMinutes<-840 || InpVendorUtcOffsetMinutes>840 ||
      (MQLInfoInteger(MQL_TESTER) && InpVendorUtcOffsetMinutes!=0) ||
      !MathIsValidNumber(InpVirtualLots) || InpVirtualLots<=0 ||
      !MathIsValidNumber(InpExtraRoundTripCostBps) || InpExtraRoundTripCostBps<0 ||
      InpExtraRoundTripCostBps>100 || !MathIsValidNumber(InpMaxEntrySpreadBps) ||
      InpMaxEntrySpreadBps<=0 || InpMaxEntrySpreadBps>100)
   { Print("Strategy1 explicit exact symbol/clock/research inputs required"); return INIT_PARAMETERS_INCORRECT; }
   if(!Allowed(why)) { Print("Strategy1 blocked: ",why); return INIT_FAILED; }
   long d=0,selected=0;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_SELECT,selected) || selected==0 ||
      !SymbolInfoInteger(_Symbol,SYMBOL_DIGITS,d) || d<0 || d>8) return INIT_FAILED;
   digits=(int)d; lot_ok=LotSpecValid();
   if(!Allowed(why) || !OpenLedger()) return INIT_FAILED;
   if(!WriteLedger("start","RESEARCH_ONLY",why,0,0))
   { FileClose(journal);journal=INVALID_HANDLE;return INIT_FAILED; }
   Panel("waiting; 20 observed valid sessions before virtual fills");
   return INIT_SUCCEEDED;
}
void OnTick()
{
   string why;
   if(!io_ok || !Allowed(why)) { day_bad=true; Panel("UNKNOWN | research guard or ledger blocked"); return; }
   MqlTick tick;
   quote_wall_lo=MQLInfoInteger(MQL_TESTER)?0:(long)TimeGMT()*1000;
   quote_mono_lo=(long)GetTickCount64();
   bool got=SymbolInfoTick(_Symbol,tick);
   quote_mono_hi=(long)GetTickCount64();
   quote_wall_hi=MQLInfoInteger(MQL_TESTER)?0:(long)TimeGMT()*1000+1000;
   if(!got) { day_bad=true; return; }
   if(!Allowed(why)) { day_bad=true; Panel("UNKNOWN | mode changed"); return; }
   if(tick.time_msc<=0 || (long)tick.time!=tick.time_msc/1000 ||
      !MathIsValidNumber(tick.bid) || !MathIsValidNumber(tick.ask) || tick.bid<=0 || tick.ask<tick.bid)
   { day_bad=true; return; }
   long utc_ms=tick.time_msc-(long)InpVendorUtcOffsetMinutes*60000;
   if(utc_ms<=0 || (last_raw>=0 && tick.time_msc<last_raw)) { day_bad=true; return; }
   if(last_raw==tick.time_msc)
   {
      if(tick.bid!=last_bid || tick.ask!=last_ask)
      { day_bad=true; WriteLedger("quality","UNKNOWN","same_vendor_ms_changed_quote",utc_ms,tick.time_msc); }
      return; // repeated snapshot not a proven new tick
   }
   long previous_raw=last_raw;
   last_raw=tick.time_msc; last_bid=tick.bid; last_ask=tick.ask;
   if(!MQLInfoInteger(MQL_TESTER))
   {
      // Local UTC is a second-granularity bracket, not verified broker clock.
      if(quote_wall_lo<=0 || quote_wall_hi<=quote_wall_lo || quote_mono_hi<quote_mono_lo ||
         MathAbs((double)(quote_wall_hi-1000-quote_wall_lo-(quote_mono_hi-quote_mono_lo)))>2000 ||
         quote_wall_lo-utc_ms>5000 || quote_wall_hi<=utc_ms) { day_bad=true; return; }
   }
   long utc_sec=utc_ms/1000,next_day=utc_sec-(utc_sec%86400);
   if(day!=next_day) ResetDay(next_day);
   if(virtual_open && previous_raw>=0 && tick.time_msc-previous_raw>MAX_GAP_MS) day_bad=true;
   MqlDateTime date;
   if(!TimeToStruct((datetime)utc_sec,date) || date.day_of_week==0 || date.day_of_week==6) return;
   long sec=utc_sec-day;
   if(first_tick)
   {
      first_tick=false;
      if(utc_ms>(day+OPEN_SECOND)*1000 && sec<ENTRY_SECOND) day_bad=true;
   }
   if(sec>=OPEN_SECOND && sec<EXIT_SECOND)
      ObserveBar((int)((sec-OPEN_SECOND)/900),utc_ms,tick.bid);
   if(sec>=ENTRY_SECOND && !decision_done) Decide(utc_ms,tick);
   if(sec>=EXIT_SECOND && !outcome_done) FinalizeSession(utc_ms,tick);
}
void OnDeinit(const int reason)
{
   if(virtual_open) { virtual_open=false; WriteLedger("virtual_exit","UNKNOWN","detached_unresolved",0,0); }
   if(day>=0 && Weekday(day) && !outcome_done)
   {
      outcome_done=true;
      if(!WriteLedger("scheduled_outcome","UNKNOWN","detached_incomplete_calendar_slot",0,0))
         Print("Strategy1 scheduled outcome unavailable; reconcile external master schedule");
   }
   if(journal!=INVALID_HANDLE)
   {
      WriteLedger("stop","RESEARCH_ONLY","owner_stop_or_deinit",0,0);
      FileClose(journal);journal=INVALID_HANDLE;
   }
   Comment("");
}
