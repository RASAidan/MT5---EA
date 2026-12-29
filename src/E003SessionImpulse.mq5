#property strict
#property version "1.000"
#property description "E003 frozen research; tester default, opt-in hedging demo only"
#include <Trade/Trade.mqh>
#include "include/Signal.mqh"
#include "include/Risk.mqh"
#include "include/Session.mqh"
#include "include/Reconcile.mqh"

input bool InpEnableDemoForward=false;
input int InpServerUtcOffsetMinutes=9999;
const ulong MAGIC=30003003;
const string EXP="E003";
CTrade trade;
int ledger=INVALID_HANDLE;
datetime attempted_day=0;
datetime last_close_attempt=0;
double initial_risk=0;
ulong tracked_positions[],logged_deals[],pending_deals[];
string last_position_state[];
bool position_complete[];
datetime last_reconcile=0;
bool ledger_healthy=false;
bool ledger_io_ok=true;
string last_ledger_state="";

string UTC(const datetime server)
{
   return TimeToString(UtcFromServer(server,InpServerUtcOffsetMinutes),TIME_DATE|TIME_SECONDS);
}
void Record(string event_name,datetime server,string reason,int side=0,double bid=0,double ask=0,
            double lots=0,double price=0,double stop=0,double risk=0,uint retcode=0,
            ulong deal=0,ulong position_id=0,double profit=0,double commission=0,double swap=0,
            double fee=0,double pnl_r=0,bool has_r=false)
{
   if(ledger==INVALID_HANDLE) return;
   ResetLastError();
   if(FileWrite(ledger,EXP,_Symbol,event_name,UTC(server),reason,side,bid,ask,lots,price,stop,(risk>0?DoubleToString(risk,8):""),
             retcode,deal,position_id,profit,commission,swap,fee,(has_r?DoubleToString(pnl_r,8):""))==0) { ledger_io_ok=false; Print("E003 ledger write failed: ",GetLastError()); }
   ResetLastError(); FileFlush(ledger);
   if(GetLastError()!=0) { ledger_io_ok=false; Print("E003 ledger flush failed: ",GetLastError()); }
}
bool OwnPosition(ulong &ticket)
{
   ticket=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong candidate=PositionGetTicket(i);
      if(candidate>0 && PositionGetString(POSITION_SYMBOL)==_Symbol &&
         (ulong)PositionGetInteger(POSITION_MAGIC)==MAGIC)
      { ticket=candidate; return true; }
   }
   return false;
}
bool SymbolOccupied()
{
   for(int i=PositionsTotal()-1;i>=0;i--)
      if(PositionGetTicket(i)>0 && PositionGetString(POSITION_SYMBOL)==_Symbol) return true;
   for(int i=OrdersTotal()-1;i>=0;i--)
      if(OrderGetTicket(i)>0 && OrderGetString(ORDER_SYMBOL)==_Symbol) return true;
   return false;
}
bool EnteredToday(const datetime utc_day)
{
   datetime start=utc_day+InpServerUtcOffsetMinutes*60;
   if(!HistorySelect(start,TimeCurrent())) return true; // fail closed
   for(int i=HistoryDealsTotal()-1;i>=0;i--)
   {
      ulong deal=HistoryDealGetTicket(i);
      if(deal>0 && HistoryDealGetString(deal,DEAL_SYMBOL)==_Symbol &&
         (ulong)HistoryDealGetInteger(deal,DEAL_MAGIC)==MAGIC &&
         HistoryDealGetInteger(deal,DEAL_ENTRY)==DEAL_ENTRY_IN) return true;
   }
   return false;
}
bool LoadSignal(datetime server_noon,E003Signal &s,string &why)
{
   int before=iBarShift(_Symbol,PERIOD_H1,server_noon+3600,true);
   if(before<1) { why="missing_closed_impulse"; return false; }
   MqlRates h[],d[];
   if(CopyRates(_Symbol,PERIOD_H1,before,243,h)!=243) { why="insufficient_h1"; return false; }
   int ds=iBarShift(_Symbol,PERIOD_D1,server_noon,false);
   if(ds<0) { why="missing_daily"; return false; }
   if(CopyRates(_Symbol,PERIOD_D1,ds+1,21,d)!=21) { why="insufficient_daily"; return false; }
   return EvaluateE003(h,d,server_noon,s,why);
}
int OnInit()
{
   if(!CanExecute(InpEnableDemoForward)) { Print("E003: tester or explicit hedging demo required"); return INIT_FAILED; }
   if(InpServerUtcOffsetMinutes<-840 || InpServerUtcOffsetMinutes>840 || InpServerUtcOffsetMinutes%60!=0)
      return INIT_PARAMETERS_INCORRECT;
   // Avoid silently applying strategy to arbitrary instruments.
   if(StringFind(_Symbol,"BTC")!=0 && StringFind(_Symbol,"XAU")!=0 && StringFind(_Symbol,"GOLD")!=0)
      return INIT_PARAMETERS_INCORRECT;
   if(!MQLInfoInteger(MQL_TESTER) && WithinEntryWindow(UtcFromServer(TimeCurrent(),InpServerUtcOffsetMinutes)))
      attempted_day=UtcDay(UtcFromServer(TimeCurrent(),InpServerUtcOffsetMinutes));
   trade.SetExpertMagicNumber(MAGIC); trade.SetAsyncMode(false);
   if(!trade.SetTypeFillingBySymbol(_Symbol)) return INIT_FAILED;
   string stem=StringFormat("E003_%s_%s_%I64d_%I64u",_Symbol,MQLInfoInteger(MQL_TESTER)?"tester":"demo",(long)TimeLocal(),GetTickCount64());
   string file=stem+".csv";
   for(int i=1;FileIsExist(file) && i<=100;i++) file=stem+"_"+IntegerToString(i)+".csv";
   if(FileIsExist(file)) return INIT_FAILED;
   ledger=FileOpen(file,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(ledger==INVALID_HANDLE) return INIT_FAILED;
   if(FileWrite(ledger,"experiment","symbol","event","utc","reason","side","bid","ask","lots","price",
             "stop","initial_risk_account_ccy","retcode","deal","position_id","profit","commission","swap","fee","completed_position_R")==0)
   { FileClose(ledger); ledger=INVALID_HANDLE; return INIT_FAILED; }
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason)
{
   if(ledger!=INVALID_HANDLE)
   {
      if(CanExecute(InpEnableDemoForward)) ReconcileAll(TimeCurrent());
      FileClose(ledger);
   }
}

void OnTick()
{
   // Re-check mode at EVERY trading event, never trust init after account change.
   if(!CanExecute(InpEnableDemoForward)) return;
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol,tick) || tick.bid<=0 || tick.ask<tick.bid) return;
   datetime now=tick.time, utc=UtcFromServer(now,InpServerUtcOffsetMinutes), day=UtcDay(utc);
   if(now-last_reconcile>=60) ReconcileAll(now);
   ulong ticket;
   if(OwnPosition(ticket))
   {
      datetime open_utc=UtcFromServer((datetime)PositionGetInteger(POSITION_TIME),InpServerUtcOffsetMinutes);
      if(utc>=UtcDay(open_utc)+20*3600 && now-last_close_attempt>=60 && CanExecute(InpEnableDemoForward) &&
         PositionSelectByTicket(ticket) && PositionGetString(POSITION_SYMBOL)==_Symbol &&
         (ulong)PositionGetInteger(POSITION_MAGIC)==MAGIC)
      {
         last_close_attempt=now;
         bool sent=trade.PositionClose(ticket);
         Record("close_request",now,sent?"time_exit":"close_failed",0,tick.bid,tick.ask,
                0,trade.ResultPrice(),0,initial_risk,trade.ResultRetcode());
      }
      return;
   }
   if(!WithinEntryWindow(utc) || attempted_day==day) return;
   attempted_day=day;
   if(!ledger_healthy || !ledger_io_ok) { Record("skip",now,"ledger_incomplete"); return; }
   if(SymbolOccupied() || EnteredToday(day)) { Record("skip",now,"position_order_or_prior_entry"); return; }
   E003Signal s; string why;
   if(!LoadSignal(day+12*3600+InpServerUtcOffsetMinutes*60,s,why))
   { Record("skip",now,why); return; }
   Record("signal",now,StringFormat("qualifies;impulse=%.8f;slow=%.8f;DTR=%.8f;HTR=%.8f",
          s.impulse,s.slow,s.daily_atr,s.hourly_atr),s.side,tick.bid,tick.ask);
   if(tick.ask-tick.bid>s.hourly_atr*0.10) { Record("skip",now,"wide_spread",s.side,tick.bid,tick.ask); return; }
   ENUM_ORDER_TYPE side=(s.side>0)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double entry=(s.side>0)?tick.ask:tick.bid;
   double size_tick=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(size_tick<=0) { Record("skip",now,"invalid_tick_size"); return; }
   double raw=entry-s.side*s.hourly_atr;
   double stop=NormalizeDouble((s.side>0?MathFloor(raw/size_tick):MathCeil(raw/size_tick))*size_tick,_Digits);
   double min_dist=SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*_Point;
   if(stop<=0 || (s.side>0?tick.bid-stop:stop-tick.ask)<min_dist)
   { Record("skip",now,"broker_stop_distance"); return; }
   double lots=0,risk=0;
   if(!SizeE003(_Symbol,side,entry,stop,AccountInfoDouble(ACCOUNT_EQUITY),AccountInfoDouble(ACCOUNT_MARGIN_FREE),lots,risk,why))
   { Record("skip",now,why,s.side,tick.bid,tick.ask); return; }
   if(!CanExecute(InpEnableDemoForward) || SymbolOccupied() || !ledger_io_ok) { Record("skip",now,"guard_or_occupied"); return; }
   initial_risk=risk;
   // The requested stop is logged below, and actual risk is reconstructed from history DEAL_SL.
   bool sent=(s.side>0)?trade.Buy(lots,_Symbol,entry,stop,0,EXP):trade.Sell(lots,_Symbol,entry,stop,0,EXP);
   Record("entry_request",now,sent?"submitted_check_retcode":"entry_failed",s.side,tick.bid,tick.ask,
          lots,trade.ResultPrice(),stop,risk,trade.ResultRetcode());
}

// Tracking by position identifier (not ticket) survives position-ticket changes.
void TrackPosition(const ulong id)
{
   if(id==0 || ContainsId(tracked_positions,id)) return;
   int n=ArraySize(tracked_positions);
   if(ArrayResize(tracked_positions,n+1)!=n+1) return;
   if(ArrayResize(last_position_state,n+1)!=n+1 || ArrayResize(position_complete,n+1)!=n+1)
   {
      ArrayResize(tracked_positions,n);
      return;
   }
   tracked_positions[n]=id;
   last_position_state[n]="";
   position_complete[n]=false;
}
void FlagPosition(const ulong id)
{
   for(int i=0;i<ArraySize(tracked_positions);i++)
      if(tracked_positions[i]==id) { position_complete[i]=false; return; }
}
// Read-only recovery sweep. Previously closed positions older than two days
// after a restart require offline reconciliation from exported history/logs.
bool DiscoverRecent(const datetime now)
{
   if(!HistorySelect(now-2*86400,now)) return false;
   int n=HistoryDealsTotal();
   for(int i=0;i<n;i++)
   {
      ulong d=HistoryDealGetTicket(i);
      if(d==0) return false;
      if(HistoryDealGetString(d,DEAL_SYMBOL)!=_Symbol) continue;
      ulong id=(ulong)HistoryDealGetInteger(d,DEAL_POSITION_ID);
      if((ulong)HistoryDealGetInteger(d,DEAL_MAGIC)==MAGIC &&
         HistoryDealGetInteger(d,DEAL_ENTRY)==DEAL_ENTRY_IN)
      {
         if(id==0) return false;
         TrackPosition(id);
      }
      if(ContainsId(tracked_positions,id) && !ContainsId(logged_deals,d)) FlagPosition(id);
   }
   ulong ticket;
   if(OwnPosition(ticket)) TrackPosition((ulong)PositionGetInteger(POSITION_IDENTIFIER));
   return true;
}
bool ResolvePending()
{
   ulong unresolved[];
   for(int i=0;i<ArraySize(pending_deals);i++)
   {
      ulong d=pending_deals[i];
      if(!HistoryDealSelect(d))
      {
         AddId(unresolved,d);
         continue;
      }
      if(HistoryDealGetString(d,DEAL_SYMBOL)!=_Symbol) continue;
      ulong id=(ulong)HistoryDealGetInteger(d,DEAL_POSITION_ID);
      if(id==0) { AddId(unresolved,d); continue; }
      // Other-magic exit deals of already identified own positions also count.
      if((ulong)HistoryDealGetInteger(d,DEAL_MAGIC)==MAGIC || ContainsId(tracked_positions,id))
      {
         TrackPosition(id);
         FlagPosition(id);
      }
   }
   ArrayCopy(pending_deals,unresolved);
   ArrayResize(pending_deals,ArraySize(unresolved));
   return ArraySize(pending_deals)==0;
}
bool ReconcileOne(const int index,const datetime now,const bool history_ready)
{
   ulong id=tracked_positions[index];
   if(!HistorySelectByPosition(id))
   {
      if(last_position_state[index]!="history_missing")
      {
         Record("position_state",now,"history_missing",0,0,0,0,0,0,0,0,0,id);
         last_position_state[index]="history_missing";
      }
      return false;
   }
   ReconcileSummary s;
   ZeroMemory(s);
   s.valid_history=true; s.valid_risk=true;
   ulong seen[];
   int n=HistoryDealsTotal();
   double epsilon=MathMax(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP)*0.001,1e-10);
   double tick_size=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   // First pass: identify ownership and validate all deal IDs/entry risk.
   for(int i=0;i<n;i++)
   {
      ulong d=HistoryDealGetTicket(i);
      if(d==0) { s.valid_history=false; continue; }
      if(ContainsId(seen,d)) continue;
      AddId(seen,d);
      if((ulong)HistoryDealGetInteger(d,DEAL_POSITION_ID)!=id ||
         HistoryDealGetString(d,DEAL_SYMBOL)!=_Symbol) { s.valid_history=false; continue; }
      s.count++;
      long e=0,typ=0;
      double v=0,price=0,sl=0,p=0,profit=0,commission=0,swap=0,fee=0;
      if(!HistoryDealGetInteger(d,DEAL_ENTRY,e) || !HistoryDealGetInteger(d,DEAL_TYPE,typ) ||
         !HistoryDealGetDouble(d,DEAL_VOLUME,v) || !HistoryDealGetDouble(d,DEAL_PRICE,price) ||
         !HistoryDealGetDouble(d,DEAL_PROFIT,profit) || !HistoryDealGetDouble(d,DEAL_COMMISSION,commission) ||
         !HistoryDealGetDouble(d,DEAL_SWAP,swap) || !HistoryDealGetDouble(d,DEAL_FEE,fee))
      { s.valid_history=false; continue; }
      s.profit+=profit;
      s.commission+=commission;
      s.swap+=swap;
      s.fee+=fee;
      if(v<=0 || (typ!=DEAL_TYPE_BUY && typ!=DEAL_TYPE_SELL))
      {
         // Nontrade accounting associated with the position is included,
         // but unknown trade volume or unsupported event fails R closed.
         s.invalid_entry=true; continue;
      }
      if(e==DEAL_ENTRY_IN)
      {
         if((ulong)HistoryDealGetInteger(d,DEAL_MAGIC)==MAGIC) s.owns_entry=true;
         else s.foreign_entry=true;
         s.in_volume+=v;
         ENUM_ORDER_TYPE side=(typ==DEAL_TYPE_BUY)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
         if(!HistoryDealGetDouble(d,DEAL_SL,sl) || sl<=0 || price<=0 ||
            !OrderCalcProfit(side,_Symbol,v,price,sl,p) || p>=0)
            s.valid_risk=false;
         else
         {
            if(s.entry_stop==0) s.entry_stop=sl;
            else if(MathAbs(sl-s.entry_stop)>tick_size*0.1) s.valid_risk=false;
            s.risk+=-p;
         }
      }
      else if(e==DEAL_ENTRY_OUT)
      {
         s.out_volume+=v;
         // For exit deals DEAL_SL records the position stop at exit; missing
         // or changed stop cannot establish the original protected risk.
         if(!HistoryDealGetDouble(d,DEAL_SL,sl) || sl<=0) s.exit_stop_missing=true;
         else if(s.exit_stop==0) s.exit_stop=sl;
         else if(MathAbs(sl-s.exit_stop)>tick_size*0.1) s.exit_stop_missing=true;
      }
      else s.invalid_entry=true; // reversal/unsupported deal is not safe to attribute
   }
   if(!s.owns_entry || s.foreign_entry || s.invalid_entry || !s.valid_history)
   {
      if(last_position_state[index]!="ownership_or_history_missing")
      {
         Record("position_state",now,"ownership_or_history_missing",0,0,0,0,0,0,0,0,0,id);
         last_position_state[index]="ownership_or_history_missing";
      }
      return false;
   }
   // Raw deal rows are emitted once per unique ID in this ledger file.
   for(int i=0;i<ArraySize(seen);i++)
   {
      ulong d=seen[i];
      if(ContainsId(logged_deals,d)) continue;
      long e=HistoryDealGetInteger(d,DEAL_ENTRY);
      Record("deal",(datetime)HistoryDealGetInteger(d,DEAL_TIME),
             EnumToString((ENUM_DEAL_ENTRY)e)+";"+EnumToString((ENUM_DEAL_REASON)HistoryDealGetInteger(d,DEAL_REASON)),
             HistoryDealGetInteger(d,DEAL_TYPE)==DEAL_TYPE_BUY?1:-1,0,0,
             HistoryDealGetDouble(d,DEAL_VOLUME),HistoryDealGetDouble(d,DEAL_PRICE),
             HistoryDealGetDouble(d,DEAL_SL),0,0,d,id,
             HistoryDealGetDouble(d,DEAL_PROFIT),HistoryDealGetDouble(d,DEAL_COMMISSION),
             HistoryDealGetDouble(d,DEAL_SWAP),HistoryDealGetDouble(d,DEAL_FEE));
      AddId(logged_deals,d);
   }
   bool closed=ClosedOwnedPosition(id);
   if(tick_size<=0 || s.entry_stop<=0 ||
      (s.out_volume>0 && (s.exit_stop_missing || s.exit_stop<=0 || MathAbs(s.entry_stop-s.exit_stop)>tick_size*0.1)) ||
      (!closed && !OpenPositionStopMatches(id,s.entry_stop,tick_size)))
      s.valid_risk=false;
   bool complete=history_ready && CompleteR(s,closed,SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP));
   position_complete[index]=complete;
   string reason=complete?"complete":(!history_ready?"ledger_history_pending":(!s.valid_risk?"risk_missing":(closed?"closed_unbalanced":"open_or_pending")));
   double net=s.profit+s.commission+s.swap+s.fee;
   // Position snapshots are idempotent; revised state supersedes earlier rows.
   string state=StringFormat("%s;%d;%.8f;%.8f;%.8f;%.8f;%.8f;%.8f;%.8f;entry_order_sl=%.8f;exit_position_sl=%.8f",
                             reason,s.count,s.in_volume,s.out_volume,s.risk,s.profit,s.commission,s.swap,s.fee,s.entry_stop,s.exit_stop);
   if(last_position_state[index]!=state)
   {
      Record("position_state",now,state,0,0,0,s.in_volume,0,0,
             (s.valid_risk?s.risk:0),0,0,id,s.profit,s.commission,s.swap,s.fee,
             complete?net/s.risk:0,complete);
      last_position_state[index]=state;
   }
   return s.valid_risk && s.valid_history && (complete || (!closed && s.out_volume<=s.in_volume+epsilon));
}
void ReconcileAll(const datetime now)
{
   last_reconcile=now;
   bool discovered=DiscoverRecent(now);
   bool resolved=ResolvePending();
   bool good=discovered && resolved;
   if(!discovered) Record("ledger_error",now,"history_discovery_failed");
   if(!resolved) Record("ledger_error",now,"pending_deal_history_missing");
   for(int i=0;i<ArraySize(tracked_positions);i++)
      if((!position_complete[i] || !discovered || !resolved) && !ReconcileOne(i,now,discovered && resolved)) good=false;
   ledger_healthy=good && ledger_io_ok;
   string state=ledger_healthy?"history_healthy":"history_incomplete_reject_report";
   if(state!=last_ledger_state)
   { Record("ledger_state",now,state); last_ledger_state=state; }
}
void OnTradeTransaction(const MqlTradeTransaction &tx,const MqlTradeRequest &request,const MqlTradeResult &result)
{
   if(!CanExecute(InpEnableDemoForward)) return;
   if((tx.type!=TRADE_TRANSACTION_DEAL_ADD && tx.type!=TRADE_TRANSACTION_DEAL_UPDATE &&
       tx.type!=TRADE_TRANSACTION_DEAL_DELETE) || tx.deal==0) return;
   if(tx.symbol!="" && tx.symbol!=_Symbol) return;
   AddId(pending_deals,tx.deal);
   // Rebuild from history on the next tick; never rely on callback order.
   last_reconcile=0;
}
