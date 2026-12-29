#property strict
#property version "1.000"
#property description "E003 frozen research; tester default, opt-in hedging demo only"
#include <Trade/Trade.mqh>
#include "include/Signal.mqh"
#include "include/Risk.mqh"
#include "include/Session.mqh"

input bool InpEnableDemoForward=false;
input int InpServerUtcOffsetMinutes=9999;
const ulong MAGIC=30003003;
const string EXP="E003";
CTrade trade;
int ledger=INVALID_HANDLE;
datetime attempted_day=0;
datetime last_close_attempt=0;
double initial_risk=0;
double requested_stop=0, actual_risk=0;
bool actual_risk_complete=false;
ulong risk_position_id=0;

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
   FileWrite(ledger,EXP,_Symbol,event_name,UTC(server),reason,side,bid,ask,lots,price,stop,(risk>0?DoubleToString(risk,8):""),
             retcode,deal,position_id,profit,commission,swap,fee,(has_r?DoubleToString(pnl_r,8):""));
   FileFlush(ledger);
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
   string file=StringFormat("E003_%s_%s_%I64d.csv",_Symbol,MQLInfoInteger(MQL_TESTER)?"tester":"demo",(long)TimeLocal());
   ledger=FileOpen(file,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(ledger==INVALID_HANDLE) return INIT_FAILED;
   FileWrite(ledger,"experiment","symbol","event","utc","reason","side","bid","ask","lots","price",
             "stop","initial_risk_account_ccy","retcode","deal","position_id","profit","commission","swap","fee","deal_net_R");
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason) { if(ledger!=INVALID_HANDLE) FileClose(ledger); }

void OnTick()
{
   // Re-check mode at EVERY trading event, never trust init after account change.
   if(!CanExecute(InpEnableDemoForward)) return;
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol,tick) || tick.bid<=0 || tick.ask<tick.bid) return;
   datetime now=tick.time, utc=UtcFromServer(now,InpServerUtcOffsetMinutes), day=UtcDay(utc);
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
   if(!CanExecute(InpEnableDemoForward) || SymbolOccupied()) { Record("skip",now,"guard_or_occupied"); return; }
   initial_risk=risk;
   requested_stop=stop; actual_risk=0; risk_position_id=0; actual_risk_complete=true;
   bool sent=(s.side>0)?trade.Buy(lots,_Symbol,entry,stop,0,EXP):trade.Sell(lots,_Symbol,entry,stop,0,EXP);
   Record("entry_request",now,sent?"submitted_check_retcode":"entry_failed",s.side,tick.bid,tick.ask,
          lots,trade.ResultPrice(),stop,risk,trade.ResultRetcode());
}

void OnTradeTransaction(const MqlTradeTransaction &tx,const MqlTradeRequest &request,const MqlTradeResult &result)
{
   if(tx.type!=TRADE_TRANSACTION_DEAL_ADD || tx.deal==0 || !HistoryDealSelect(tx.deal)) return;
   if(HistoryDealGetString(tx.deal,DEAL_SYMBOL)!=_Symbol ||
      (ulong)HistoryDealGetInteger(tx.deal,DEAL_MAGIC)!=MAGIC) return;
   ulong id=(ulong)HistoryDealGetInteger(tx.deal,DEAL_POSITION_ID);
   long entry=HistoryDealGetInteger(tx.deal,DEAL_ENTRY);
   double profit=HistoryDealGetDouble(tx.deal,DEAL_PROFIT),commission=HistoryDealGetDouble(tx.deal,DEAL_COMMISSION);
   double swap=HistoryDealGetDouble(tx.deal,DEAL_SWAP),fee=HistoryDealGetDouble(tx.deal,DEAL_FEE);
   double pnl=profit+commission+swap+fee;
   if(entry==DEAL_ENTRY_IN)
   {
      if(risk_position_id!=0 && risk_position_id!=id) actual_risk_complete=false;
      risk_position_id=id;
      double p=0;
      ENUM_ORDER_TYPE fill_side=HistoryDealGetInteger(tx.deal,DEAL_TYPE)==DEAL_TYPE_BUY?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
      if(requested_stop>0 && OrderCalcProfit(fill_side,_Symbol,HistoryDealGetDouble(tx.deal,DEAL_VOLUME),
           HistoryDealGetDouble(tx.deal,DEAL_PRICE),requested_stop,p) && p<0)
         actual_risk+=-p;
      else actual_risk_complete=false;
   }
   bool has_r=(id==risk_position_id && actual_risk_complete && actual_risk>0);
   Record("deal",(datetime)HistoryDealGetInteger(tx.deal,DEAL_TIME),
          EnumToString((ENUM_DEAL_ENTRY)entry)+";"+EnumToString((ENUM_DEAL_REASON)HistoryDealGetInteger(tx.deal,DEAL_REASON))+(has_r?";risk_known":";risk_missing"),
          HistoryDealGetInteger(tx.deal,DEAL_TYPE)==DEAL_TYPE_BUY?1:-1,0,0,
          HistoryDealGetDouble(tx.deal,DEAL_VOLUME),HistoryDealGetDouble(tx.deal,DEAL_PRICE),0,
          has_r?actual_risk:0,0,tx.deal,id,profit,commission,swap,fee,has_r?pnl/actual_risk:0,has_r);
}
