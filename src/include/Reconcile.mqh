#ifndef E003_RECONCILE_MQH
#define E003_RECONCILE_MQH
// Reconstruction never places orders. Only complete balanced owned positions
// with actual entry stop values and readable history may receive position R.
struct ReconcileSummary
{
   int count;
   double in_volume,out_volume,risk,profit,commission,swap,fee;
   bool owns_entry,valid_risk,valid_history,foreign_entry,invalid_entry;
};
bool ContainsId(const ulong &ids[],const ulong id)
{
   for(int i=0;i<ArraySize(ids);i++) if(ids[i]==id) return true;
   return false;
}
void AddId(ulong &ids[],const ulong id)
{
   if(id==0 || ContainsId(ids,id)) return;
   int n=ArraySize(ids);
   if(ArrayResize(ids,n+1)==n+1) ids[n]=id;
}
bool ClosedOwnedPosition(const ulong id)
{
   if(id==0) return false;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      if(PositionGetTicket(i)==0) return false; // unknown position state
      if((ulong)PositionGetInteger(POSITION_IDENTIFIER)==id) return false;
   }
   for(int i=OrdersTotal()-1;i>=0;i--)
   {
      if(OrderGetTicket(i)==0) return false;
      if((ulong)OrderGetInteger(ORDER_POSITION_ID)==id) return false;
   }
   return true;
}
bool CompleteR(const ReconcileSummary &s,const bool closed,const double lot_step)
{
   return s.valid_history && s.owns_entry && !s.foreign_entry && !s.invalid_entry &&
          s.valid_risk && closed && s.count>1 && s.risk>0 && lot_step>0 &&
          s.in_volume>0 && s.out_volume>0 &&
          MathAbs(s.in_volume-s.out_volume)<MathMax(1e-10,lot_step*0.001);
}
#endif
