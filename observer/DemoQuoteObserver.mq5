#property strict
#property version "1.001"
#property description "v0.01 read-only prospective DEMO quote observer; no trading"
input bool InpEnableDemoObserver=false;
input string InpBTCExactSymbol="";
input string InpGoldExactSymbol="";
input int InpVendorUtcOffsetMinutes=9999; // unknown sentinel, raw timestamps only
input bool InpClockMappingAttested=false; // true only if independently established
input int InpMaxPolls=120; // 1-second timer, both symbols, bounded

const long MAX_RUN_MS=120000;
const long MAX_AGE_MS=5000;
const long MAX_POLL_GAP_MS=2500;
const long CLOCK_JUMP_TOLERANCE_MS=2000;
int journal=INVALID_HANDLE,polls=0;
bool running=false,io_ok=true;
long run_start_mono=-1;
struct QuoteState
{
   string symbol;
   int digits;
   double point;
   string tick_size,contract_size;
   long previous_mono,previous_wall,previous_vendor,previous_bid,previous_ask;
};
QuoteState states[2];

bool DemoReady(string &why)
{
   if(MQLInfoInteger(MQL_TESTER) || MQLInfoInteger(MQL_OPTIMIZATION))
   { why="tester_or_optimization_not_prospective"; return false; }
   ResetLastError();
   bool connected=(bool)TerminalInfoInteger(TERMINAL_CONNECTED);
   if(GetLastError()!=0 || !connected)
   { why="connection_unverified_or_lost"; return false; }
   ResetLastError();
   long mode=AccountInfoInteger(ACCOUNT_TRADE_MODE); // mode ONLY
   if(GetLastError()!=0 || mode!=ACCOUNT_TRADE_MODE_DEMO)
   { why="account_mode_not_verified_demo"; return false; }
   why="demo_connected"; return true;
}
void Flag(string &s,const string flag) { s+=(s==""?"":";")+flag; }
string Num(const long v) { return IntegerToString(v); }
bool ExactSelected(const string symbol)
{
   long selected=0,exists=0;
   return symbol!="" && SymbolInfoInteger(symbol,SYMBOL_EXIST,exists) && exists!=0 &&
          SymbolInfoInteger(symbol,SYMBOL_SELECT,selected) && selected!=0;
}
bool InitState(QuoteState &s,const string symbol)
{
   long d=0;
   double p=0;
   if(!ExactSelected(symbol) || !SymbolInfoInteger(symbol,SYMBOL_DIGITS,d) || d<0 || d>8 ||
      !SymbolInfoDouble(symbol,SYMBOL_POINT,p) || !MathIsValidNumber(p) || p<=0 ||
      MathAbs(p-MathPow(10.0,-d))>p*1e-9) return false;
   s.symbol=symbol; s.digits=(int)d; s.point=p;
   double tick_size=0,contract_size=0;
   s.tick_size=(SymbolInfoDouble(symbol,SYMBOL_TRADE_TICK_SIZE,tick_size) && MathIsValidNumber(tick_size) && tick_size>0)?DoubleToString(tick_size,8):"UNKNOWN";
   s.contract_size=(SymbolInfoDouble(symbol,SYMBOL_TRADE_CONTRACT_SIZE,contract_size) && MathIsValidNumber(contract_size) && contract_size>0)?DoubleToString(contract_size,8):"UNKNOWN";
   s.previous_mono=-1; s.previous_wall=-1; s.previous_vendor=-1; s.previous_bid=-1; s.previous_ask=-1;
   return true;
}
bool WriteRow(const string event,const string status,const string symbol,
              const long wall_lo,const long wall_hi,const long mono_lo,const long mono_hi,
              const string vendor_raw="",const string vendor_utc="",const string bid="",
              const string ask="",const string spread="",const string age_lo="",
              const string age_hi="",const string gap="",const string tick_flags="")
{
   if(journal==INVALID_HANDLE || !io_ok) return false;
   ResetLastError();
   if(FileWrite(journal,event,status,symbol,Num(wall_lo),Num(wall_hi),Num(mono_lo),Num(mono_hi),
                vendor_raw,vendor_utc,bid,ask,spread,age_lo,age_hi,gap,tick_flags)==0)
   { io_ok=false; Print("QuoteObserver local write failed"); return false; }
   ResetLastError(); FileFlush(journal);
   if(GetLastError()!=0) { io_ok=false; Print("QuoteObserver local flush failed"); return false; }
   return true;
}
bool StatusRow(const string event,const string status,const string symbol="")
{
   long wall=(long)TimeGMT()*1000,mono=(long)GetTickCount64();
   return WriteRow(event,status,symbol,wall,wall+1000,mono,mono);
}
void StopObserver(const string why)
{
   if(!running && journal==INVALID_HANDLE) return;
   running=false; EventKillTimer();
   if(journal!=INVALID_HANDLE)
   {
      StatusRow("stop",why);
      FileClose(journal); journal=INVALID_HANDLE;
   }
   Print("QuoteObserver stopped: ",why);
}
bool OpenPrivateJournal()
{
   string dir="RAS_QuoteObserver";
   FolderCreate(dir); // MQL5 Files sandbox only
   string stem=StringFormat("%s\\observer_%I64d_%I64u",dir,(long)TimeGMT(),GetTickCount64());
   string base=stem;
   for(int i=1;(FileIsExist(base+".csv") || FileIsExist(base+".manifest.csv")) && i<=100;i++)
      base=stem+"_"+IntegerToString(i);
   if(FileIsExist(base+".csv") || FileIsExist(base+".manifest.csv")) return false;
   int m=FileOpen(base+".manifest.csv",FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(m==INVALID_HANDLE) return false;
   bool ok=FileWrite(m,"key","value")>0;
   ok=ok && FileWrite(m,"schema","RAS-quote-observer-v0.01")>0;
   ok=ok && FileWrite(m,"btc_exact_symbol",states[0].symbol)>0;
   ok=ok && FileWrite(m,"gold_exact_symbol",states[1].symbol)>0;
   ok=ok && FileWrite(m,"mode","demo_only_read_only")>0;
   ok=ok && FileWrite(m,"timestamp_units","vendor raw ms; assumed vendor UTC ms if attested; receipt UTC [lo,hi) ms; monotonic bracket ms")>0;
   ok=ok && FileWrite(m,"vendor_utc_offset_minutes",InpClockMappingAttested?IntegerToString(InpVendorUtcOffsetMinutes):"UNKNOWN")>0;
   ok=ok && FileWrite(m,"clock_evidence",InpClockMappingAttested?"operator-attested mapping; local TimeGMT seconds, accuracy unverified":"vendor UTC mapping UNKNOWN; age unavailable")>0;
   for(int i=0;i<2;i++)
   {
      ok=ok && FileWrite(m,states[i].symbol+"_digits",states[i].digits)>0;
      ok=ok && FileWrite(m,states[i].symbol+"_point",DoubleToString(states[i].point,states[i].digits))>0;
      ok=ok && FileWrite(m,states[i].symbol+"_tick_size",states[i].tick_size)>0;
      ok=ok && FileWrite(m,states[i].symbol+"_contract_size",states[i].contract_size)>0;
   }
   ok=ok && FileWrite(m,"spread_unit","integer symbol points")>0;
   ok=ok && FileWrite(m,"sampling","1-second timer sequential snapshots; not complete tick stream; callbacks may coalesce/lag")>0;
   ok=ok && FileWrite(m,"max_polls",InpMaxPolls)>0;
   ok=ok && FileWrite(m,"max_elapsed_monotonic_ms",MAX_RUN_MS)>0;
   ok=ok && FileWrite(m,"max_age_ms",MAX_AGE_MS)>0;
   ok=ok && FileWrite(m,"gap_threshold_ms",MAX_POLL_GAP_MS)>0;
   ok=ok && FileWrite(m,"fees_swap_funding","UNKNOWN; not observed")>0;
   ok=ok && FileWrite(m,"privacy","local MQL5 Files only; no account identifiers or financial data; do not publish")>0;
   ResetLastError(); FileFlush(m);
   if(GetLastError()!=0) ok=false;
   FileClose(m);
   if(!ok) return false;
   journal=FileOpen(base+".csv",FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(journal==INVALID_HANDLE) return false;
   if(FileWrite(journal,"event","status","symbol","receipt_utc_lo_ms","receipt_utc_hi_exclusive_ms","monotonic_lo_ms","monotonic_hi_ms",
                "vendor_raw_ms","vendor_utc_assumed_ms","bid","ask","spread_points","age_lo_ms","age_hi_exclusive_ms","poll_gap_ms","tick_flags")==0)
   { FileClose(journal); journal=INVALID_HANDLE; return false; }
   ResetLastError(); FileFlush(journal);
   if(GetLastError()!=0) { FileClose(journal); journal=INVALID_HANDLE; return false; }
   Print("QuoteObserver local journal: ",base);
   return true;
}

int OnInit()
{
   string why;
   if(!InpEnableDemoObserver || InpBTCExactSymbol=="" || InpGoldExactSymbol=="" ||
      InpBTCExactSymbol==InpGoldExactSymbol || (_Symbol!=InpBTCExactSymbol && _Symbol!=InpGoldExactSymbol) ||
      StringFind(InpBTCExactSymbol,"BTC")!=0 ||
      (StringFind(InpGoldExactSymbol,"GOLD")!=0 && StringFind(InpGoldExactSymbol,"XAU")!=0) ||
      (InpClockMappingAttested && (InpVendorUtcOffsetMinutes<-840 || InpVendorUtcOffsetMinutes>840)) ||
      (!InpClockMappingAttested && InpVendorUtcOffsetMinutes!=9999) ||
      InpMaxPolls<1 || InpMaxPolls>120)
   { Print("QuoteObserver explicit configuration required"); return INIT_PARAMETERS_INCORRECT; }
   if(!DemoReady(why)) { Print("QuoteObserver blocked: ",why); return INIT_FAILED; }
   if(!InitState(states[0],InpBTCExactSymbol) || !InitState(states[1],InpGoldExactSymbol))
   { Print("QuoteObserver exact symbol not preselected or point/digits unverified"); return INIT_FAILED; }
   if(!DemoReady(why) || !OpenPrivateJournal()) return INIT_FAILED;
   run_start_mono=(long)GetTickCount64();
   running=true;
   if(!StatusRow("start","demo_snapshot_only") || !EventSetTimer(1))
   { StopObserver("start_or_timer_failed"); return INIT_FAILED; }
   return INIT_SUCCEEDED;
}

bool RunExpired()
{
   long now=(long)GetTickCount64();
   return run_start_mono<0 || now<run_start_mono || now-run_start_mono>=MAX_RUN_MS;
}
bool Sample(QuoteState &s)
{
   if(RunExpired()) { StopObserver("bounded_elapsed_limit"); return false; }
   string why;
   if(!DemoReady(why)) { StopObserver(why); return false; }
   if(!ExactSelected(s.symbol)) { StopObserver("exact_symbol_no_longer_selected"); return false; }
   long d=0; double p=0;
   if(!SymbolInfoInteger(s.symbol,SYMBOL_DIGITS,d) || !SymbolInfoDouble(s.symbol,SYMBOL_POINT,p) ||
      d!=s.digits || !MathIsValidNumber(p) || p!=s.point)
   { StopObserver("symbol_spec_changed"); return false; }
   if(!DemoReady(why)) { StopObserver(why); return false; }
   if(RunExpired()) { StopObserver("bounded_elapsed_limit"); return false; }
   MqlTick tick;
   long wall_lo=(long)TimeGMT()*1000,mono_lo=(long)GetTickCount64();
   ResetLastError();
   bool got=SymbolInfoTick(s.symbol,tick); // current quote only
   int quote_error=GetLastError();
   long mono_hi=(long)GetTickCount64(),wall_hi=(long)TimeGMT()*1000+1000;
   // Discard quote if account or connection changes during call.
   if(!DemoReady(why)) { StopObserver(why); return false; }
   if(RunExpired()) { StopObserver("bounded_elapsed_limit"); return false; }
   if(!got || quote_error!=0)
   { StatusRow("poll","quote_unavailable",s.symbol); StopObserver("quote_unavailable"); return false; }
   long gap=s.previous_mono<0?0:mono_lo-s.previous_mono;
   if(wall_lo<=0 || wall_hi<=wall_lo || mono_lo<0 || mono_hi<mono_lo ||
      MathAbs((double)(wall_hi-1000-wall_lo-(mono_hi-mono_lo)))>CLOCK_JUMP_TOLERANCE_MS ||
      (s.previous_mono>=0 && (gap<0 || wall_lo<s.previous_wall ||
      MathAbs((double)(wall_lo-s.previous_wall-gap))>CLOCK_JUMP_TOLERANCE_MS)))
   { StatusRow("poll","local_clock_untrusted",s.symbol); StopObserver("local_clock_untrusted"); return false; }
   s.previous_wall=wall_lo; s.previous_mono=mono_lo;
   if(tick.time_msc<=0 || (long)tick.time!=tick.time_msc/1000 ||
      !MathIsValidNumber(tick.bid) || !MathIsValidNumber(tick.ask) ||
      tick.bid<=0 || tick.ask<tick.bid || tick.ask/s.point>9007199254740991.0)
   { StatusRow("poll","malformed_quote",s.symbol); StopObserver("malformed_quote"); return false; }
   long bp=(long)MathRound(tick.bid/s.point),ap=(long)MathRound(tick.ask/s.point);
   if(bp<=0 || ap<bp || MathAbs(tick.bid-bp*s.point)>s.point*1e-6 || MathAbs(tick.ask-ap*s.point)>s.point*1e-6)
   { StatusRow("poll","invalid_point_lattice",s.symbol); StopObserver("invalid_point_lattice"); return false; }
   if(s.previous_vendor>=0 && tick.time_msc<s.previous_vendor)
   { StatusRow("poll","vendor_timestamp_backward",s.symbol); StopObserver("vendor_timestamp_backward"); return false; }
   string status="",vendor_string="",age_lo_string="",age_hi_string="";
   if(gap>MAX_POLL_GAP_MS) Flag(status,"poll_gap");
   if(s.previous_vendor==tick.time_msc && s.previous_bid==bp && s.previous_ask==ap) Flag(status,"duplicate_snapshot");
   else if(s.previous_vendor==tick.time_msc) Flag(status,"same_vendor_ms_changed_quote");
   if(InpClockMappingAttested)
   {
      long vendor=tick.time_msc-(long)InpVendorUtcOffsetMinutes*60000;
      long age_lo=wall_lo-vendor,age_hi=wall_hi-vendor;
      if(vendor<=0 || age_hi<=0)
      { StatusRow("poll","vendor_clock_untrusted",s.symbol); StopObserver("vendor_clock_untrusted"); return false; }
      vendor_string=Num(vendor); age_lo_string=Num(age_lo); age_hi_string=Num(age_hi);
      if(age_lo>MAX_AGE_MS) Flag(status,"stale");
      else if(age_lo<0 || age_hi>MAX_AGE_MS) Flag(status,"age_uncertain");
   }
   else Flag(status,"vendor_utc_unknown_age_unknown");
   if(status=="") status="fresh_snapshot";
   if(RunExpired()) { StopObserver("bounded_elapsed_limit"); return false; }
   if(!DemoReady(why)) { StopObserver(why); return false; }
   s.previous_vendor=tick.time_msc; s.previous_bid=bp; s.previous_ask=ap;
   if(!WriteRow("poll",status,s.symbol,wall_lo,wall_hi,mono_lo,mono_hi,Num(tick.time_msc),vendor_string,
                DoubleToString(tick.bid,s.digits),DoubleToString(tick.ask,s.digits),Num(ap-bp),
                age_lo_string,age_hi_string,Num(gap),Num((long)tick.flags)))
   { StopObserver("journal_io_failure"); return false; }
   return true;
}
void OnTimer()
{
   if(!running) return;
   if(RunExpired()) { StopObserver("bounded_elapsed_limit"); return; }
   if(!Sample(states[0]) || !running || !Sample(states[1])) return;
   polls++;
   if(polls>=InpMaxPolls) StopObserver("bounded_poll_limit");
}
void OnDeinit(const int reason) { StopObserver("owner_stop_or_deinit"); }
void OnTick() { }
