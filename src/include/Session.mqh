#ifndef E003_SESSION_MQH
#define E003_SESSION_MQH
datetime UtcFromServer(const datetime server,const int offset_mins) { return server-offset_mins*60; }
datetime UtcDay(const datetime utc) { return utc-(utc%86400); }
bool WithinEntryWindow(const datetime utc)
{
   int seconds=(int)(utc%86400);
   // First eligible tick in the decision hour; no entry catch-up after outage.
   return seconds>=14*3600 && seconds<15*3600;
}
bool CanExecute(const bool enable_demo)
{
   if(MQLInfoInteger(MQL_TESTER)) return true;
   return enable_demo && AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO &&
          AccountInfoInteger(ACCOUNT_MARGIN_MODE)==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
}
#endif
