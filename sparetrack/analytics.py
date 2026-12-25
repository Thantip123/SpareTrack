"""Transparent, read-only inventory analytics. No purchasing or stock mutations."""
from datetime import datetime, timedelta
from decimal import Decimal
import math
import pandas as pd

def complete_months(tx, now=None):
    now=pd.Timestamp(now or datetime.now())
    current=now.to_period("M")
    months=pd.period_range(current-3,current-1,freq="M")
    dates=pd.to_datetime(tx["withdraw_date"],errors="coerce") if not tx.empty else pd.Series(dtype="datetime64[ns]")
    # Conservative coverage: discard first observed (possibly partial) month.
    observed=dates[dates<now]
    covered=not observed.empty and observed.min().to_period("M")<months[0]
    return months,dates,covered

def inventory_analytics(parts,tx,lead_days=14,now=None):
    if not isinstance(lead_days,int) or not 1<=lead_days<=365:
        raise ValueError("Lead time must be 1–365 days.")
    now=pd.Timestamp(now or datetime.now())
    months,dates,covered=complete_months(tx,now)
    recent=tx.loc[(dates>=now-timedelta(days=365))&(dates<=now)] if not tx.empty else tx
    usages=recent.groupby("item_no")["total_price"].sum().to_dict() if not recent.empty else {}
    results=[]
    for row in parts.to_dict("records"):
        sku=row["item_no"]; balance=int(row["balance"]); minimum=int(row["min_stock"]); maximum=int(row["max_stock"])
        counts=[]
        if covered:
            sku_tx=tx.loc[tx["item_no"]==sku]
            sku_dates=dates.loc[sku_tx.index]
            counts=[int(sku_tx.loc[sku_dates.dt.to_period("M")==m,"quantity"].sum()) for m in months]
        sku_covered=covered and not sku_dates.dropna().empty and sku_dates.dropna().min().to_period("M")<months[0]
        forecast=sum(counts)/3 if sku_covered and sum(x>0 for x in counts)>=2 else None
        point=minimum if forecast is None else minimum+math.ceil(forecast*lead_days/30)
        target=maximum or max(minimum,point+math.ceil((forecast or 0)))
        qty=max(0,target-balance) if balance<=point else 0
        flag="Review max < reorder point" if maximum and maximum<point else ("Reorder" if qty else ("Review min/max" if balance==0 and target==0 else "OK"))
        results.append({"sku":sku,"description":row["descriptions"],"balance":balance,"min":minimum,"max":maximum,
                        "usage_value":round(float(usages.get(sku,0)),2),"forecast":forecast,"reorder_point":point,
                        "suggested_qty":qty,"status":flag,"months":counts})
    results.sort(key=lambda r:(-r["usage_value"],r["sku"]))
    total=sum(Decimal(str(r["usage_value"])) for r in results)
    cumulative=Decimal(0)
    for r in results:
        val=Decimal(str(r["usage_value"]))
        if not val or not total:
            r["abc"]="N/A";r["share"]=0.
        else:
            share=val/total
            prior=cumulative/total
            r["abc"]="A" if prior<Decimal(".8") else ("B" if prior<Decimal(".95") else "C")
            r["share"]=float(share)*100
            cumulative+=val
    return results
