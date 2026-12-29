#ifndef E003_RISK_MQH
#define E003_RISK_MQH
double FloorLots(const double target,const double step)
{
   if(step<=0 || target<=0) return 0;
   return NormalizeDouble(MathFloor(target/step+1e-9)*step,8);
}
// Respect both the strategy cap and the broker's symbol-wide directional cap.
// Conservative 20% buffer on calculated stop loss; fees/gaps may exceed it.
bool SizeE003(const string symbol,const ENUM_ORDER_TYPE side,const double entry,const double stop,
             const double equity,const double free_margin,double &lots,double &risk,string &why)
{
   double minv=SymbolInfoDouble(symbol,SYMBOL_VOLUME_MIN), step=SymbolInfoDouble(symbol,SYMBOL_VOLUME_STEP);
   double maxv=SymbolInfoDouble(symbol,SYMBOL_VOLUME_MAX), lim=SymbolInfoDouble(symbol,SYMBOL_VOLUME_LIMIT);
   double one_loss=0;
   if(minv<=0 || step<=0 || maxv<minv || equity<=0 || free_margin<=0 ||
      !OrderCalcProfit(side,symbol,1.0,entry,stop,one_loss) || one_loss>=0)
   { why="risk_spec_or_profit_calc"; return false; }
   double cap=MathMin(maxv,0.02);
   if(lim>0) cap=MathMin(cap,lim);
   lots=FloorLots(MathMin(cap,equity*0.0025/(-one_loss*1.2)),step);
   if(lots<minv) { why="below_min_lot"; return false; }
   double margin=0,pnl=0;
   if(!OrderCalcProfit(side,symbol,lots,entry,stop,pnl) || pnl>=0 ||
      !OrderCalcMargin(side,symbol,lots,entry,margin) || margin<0 ||
      margin>free_margin*0.25 || -pnl*1.2>equity*0.0025+1e-8)
   { why="risk_or_margin_cap"; return false; }
   risk=-pnl; why="sized"; return true;
}
#endif
