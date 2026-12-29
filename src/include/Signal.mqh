#ifndef E003_SIGNAL_MQH
#define E003_SIGNAL_MQH
struct E003Signal
{
   datetime utc_day;
   double impulse, slow, daily_atr, hourly_atr;
   int side;
};
bool ValidBar(const MqlRates &b)
{
   return b.time>0 && b.open>0 && b.close>0 && b.low>0 && b.high>=MathMax(b.open,b.close) && b.low<=MathMin(b.open,b.close);
}
double TR(const MqlRates &bar,const double previous_close)
{
   return MathMax(bar.high-bar.low,MathMax(MathAbs(bar.high-previous_close),MathAbs(bar.low-previous_close)));
}
// Inputs oldest first; 241 H1 bars end at 12:00 UTC, followed by 12/13 UTC;
// 21 D1 bars end no later than noon. All price data are closed at decision.
bool EvaluateE003(const MqlRates &h[],const MqlRates &d[],const datetime noon_server,E003Signal &s,string &why)
{
   if(ArraySize(h)!=243 || ArraySize(d)!=21) { why="missing_history"; return false; }
   for(int i=0;i<243;i++)
      if(!ValidBar(h[i]) || (i>0 && h[i].time<=h[i-1].time)) { why="invalid_h1"; return false; }
   for(int i=0;i<21;i++)
      if(!ValidBar(d[i]) || (i>0 && d[i].time<=d[i-1].time)) { why="invalid_d1"; return false; }
   if(h[240].time!=noon_server-3600 || h[241].time!=noon_server || h[242].time!=noon_server+3600)
   { why="missing_session_bars"; return false; }
   if(d[20].time+86400>noon_server) { why="unclosed_daily"; return false; }
   s.daily_atr=0; s.hourly_atr=0;
   for(int i=1;i<=20;i++) s.daily_atr+=TR(d[i],d[i-1].close)/20.0;
   // At 14:00, 14-bar TR mean lagged to before the impulse.
   for(int i=227;i<=240;i++) s.hourly_atr+=TR(h[i],h[i-1].close)/14.0;
   s.impulse=MathLog(h[242].close/h[240].close);
   s.slow=MathLog(h[240].close/h[0].close);
   s.side=0;
   if(s.daily_atr<=0 || s.hourly_atr<=0) { why="zero_range"; return false; }
   if(MathAbs(s.impulse)<0.25*s.daily_atr/h[240].close) { why="weak_impulse"; return false; }
   if(s.impulse*s.slow<=0) { why="trend_mismatch"; return false; }
   s.side=(s.impulse>0)?1:-1;
   why="qualifies"; return true;
}
#endif
