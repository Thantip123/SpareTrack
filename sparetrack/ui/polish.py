"""Pure presentation helpers; no writes or database access."""
from datetime import datetime, timedelta
from decimal import Decimal
import pandas as pd
from ..database import numeric, ValidationError

PERIODS = ("All time", "This month", "Last 30 days", "Last 90 days")

def allocate_widths(minimums, weights, available):
    """Keep readable minimums; distribute extra viewport width to text columns."""
    widths = dict(minimums)
    extra = max(0, int(available) - sum(widths.values()))
    total = sum(weights.get(k, 1) for k in widths)
    if not widths or not extra or not total:
        return widths
    for k in widths:
        widths[k] += extra * weights.get(k, 1) // total
    last = next(reversed(widths))
    widths[last] += max(0, int(available) - sum(widths.values()))
    return widths

def sort_key(value, numeric_column=False):
    if numeric_column:
        try:
            number = Decimal(str(value).replace(",", ""))
            if number.is_finite():
                return (0, number)
        except Exception:
            pass
        return (1, str(value).casefold())
    return (0, str(value).casefold())

def period_transactions(df, period, now=None):
    if df.empty or period == "All time":
        return df
    now = now or datetime.now()
    if period == "This month":
        start = now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    elif period in ("Last 30 days","Last 90 days"):
        start = now - timedelta(days=int(period.split()[1]))
    else:
        raise ValueError("Unknown period")
    dates = pd.to_datetime(df["withdraw_date"],errors="coerce")
    return df.loc[(dates >= start) & (dates <= now)]

def withdrawal_preview(balance, quantity, price):
    """Use the same numeric rules as the atomic withdrawal; no mutation."""
    q = numeric(quantity, True)
    p = numeric(price)
    if q <= 0:
        raise ValidationError("Enter a positive quantity.")
    if q > balance:
        raise ValidationError("Insufficient stock.")
    total = Decimal(str(p)) * q
    return {"quantity":q,"price":p,"before":int(balance),"after":int(balance)-q,"total":total}
