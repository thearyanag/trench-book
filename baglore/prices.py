from bisect import bisect_right
from math import ceil, floor

from .common import dec


class Prices:
    def __init__(self, series):
        self.series = series

    def get(self, key, pool=None):
        series = self.series.get(key, [])
        if isinstance(series, dict):
            series = [series]
        if pool:
            series = [s for s in series if s.get("pool") == pool]
        # Never silently switch execution pools or use another token orientation.
        if len(series) != 1:
            return None
        s = series[0]
        if s.get("token", key) != key:
            return None
        bars = sorted({int(b[0]): [int(b[0]), *[dec(x) for x in b[1:]]] for b in s["bars"]}.values())
        return {**s, "bars": bars, "interval": int(s["interval"])}

    def at(self, key, at, pool=None):
        s = self.get(key, pool)
        if not s:
            return None
        closed = [b for b in s["bars"] if b[0] + s["interval"] <= at]
        if not closed or at-(closed[-1][0]+s["interval"]) >= s["interval"]:
            return None
        return closed[-1][4]

    def window(self, key, start, end, pool=None):
        s = self.get(key, pool)
        if not s or end <= start:
            return None
        interval = s["interval"]
        effective_start, effective_end = ceil(start/interval)*interval, floor(end/interval)*interval
        if effective_end <= effective_start:
            return None
        bars = [b for b in s["bars"] if effective_start <= b[0] and b[0]+interval <= effective_end]
        expected = (effective_end-effective_start)//interval
        if len(bars) != expected:
            return None
        # A flash print spanning >100x inside one candle is not a reliable viral
        # hindsight story. Preserve the raw series, but omit the comparison.
        if any(min(b[1:5]) <= 0 or b[2] < max(b[1],b[4]) or b[3] > min(b[1],b[4])
               or b[2]/b[3] > 100 for b in bars):
            return None
        if sum((b[5] for b in bars),dec(0))<=0:return None
        return {"high": max(b[2] for b in bars), "low": min(b[3] for b in bars), "close": bars[-1][4],
                "from": effective_start, "to": effective_end, "interval": interval, "candles": len(bars),
                "requested_from": start, "requested_to": end}
