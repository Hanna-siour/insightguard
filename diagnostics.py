"""Reference-period attribution. No forecast residual is allocated here."""

from functools import lru_cache
from itertools import permutations
from math import prod, log, isclose
from pathlib import Path
import pandas as pd
from scipy.stats import fisher_exact, false_discovery_control

FACTORS = ("buyers", "frequency", "aov")


@lru_cache
def source():
    root = Path(__file__).parent / "data"
    return pd.read_csv(root / "orders.csv", parse_dates=["date"]), pd.read_csv(
        root / "daily.csv", parse_dates=["date"]
    ).set_index("date")


def decompose(a, b):
    """Exact Shapley and logarithmic mean Divisia contributions in BRL."""
    phi = dict.fromkeys(FACTORS, 0.0)
    for path in permutations(FACTORS):
        current = {k: a[k] for k in FACTORS}
        for k in path:
            prior = prod(current.values())
            current[k] = b[k]
            phi[k] += (prod(current.values()) - prior) / 6
    delta = b["gmv"] - a["gmv"]
    if not isclose(sum(phi.values()), delta, abs_tol=1e-6):
        raise ValueError("Factor identity failed")
    if min(a["gmv"], b["gmv"]) <= 0:
        return phi, None
    scale = delta / log(b["gmv"] / a["gmv"]) if delta else a["gmv"]
    return phi, {k: scale * log(b[k] / a[k]) for k in FACTORS}


def metrics(df):
    n = len(df)
    u = df.buyer.nunique()
    g = float(df.gmv.sum())
    return dict(
        orders=n,
        buyers=u,
        gmv=g,
        frequency=n / u if u else 0.0,
        aov=g / n if n else 0.0,
    )


def compare(first, last, dimension, independent=True):
    """Compare disjoint partitions. Test changes in order share, not revenue."""
    a, b = metrics(first), metrics(last)
    phi, logs = decompose(a, b)

    def grouped(df):
        keys = (
            df[dimension.split("+")].agg(" / ".join, axis=1)
            if len(df)
            else pd.Series(dtype=str)
        )
        return df.groupby(keys).gmv.agg(["sum", "size"]).to_dict("index")

    x, y = map(grouped, [first, last])
    rows = []
    p = []
    within = mix = 0.0
    sign = b["aov"] - a["aov"]
    reversal = len(x) >= 2 and x.keys() == y.keys()
    for name in sorted(x.keys() | y.keys()):
        g, n = (x.get(name) or dict(sum=0, size=0)).values()
        h, m = (y.get(name) or dict(sum=0, size=0)).values()
        w0 = n / max(1, a["orders"])
        w1 = m / max(1, b["orders"])
        m0 = g / n if n else h / m
        m1 = h / m if m else m0
        within += (w0 + w1) * (m1 - m0) / 2
        mix += (m0 + m1) * (w1 - w0) / 2
        reversal &= min(n, m) >= 5 and (m1 - m0) * sign < -1e-10
        rows.append(
            dict(
                name=name,
                n0=n,
                n1=m,
                change=h - g,
                relative=(h - g) / g if g and n >= 5 else None,
                q=None,
                eligible=n >= 5,
                w0=w0,
                w1=w1,
                m0=m0,
                m1=m1,
            )
        )
        if independent and min(a["orders"], b["orders"]):
            p.append(fisher_exact([[n, a["orders"] - n], [m, b["orders"] - m]]).pvalue)
    if p:
        for r, q in zip(rows, false_discovery_control(p)):
            r["q"] = float(q)
    if not isclose(within + mix, sign, abs_tol=1e-6):
        raise ValueError("Mix mismatch")
    direction = 1 if b["gmv"] < a["gmv"] else -1
    rows.sort(key=lambda r: (not r["eligible"], direction * r["change"]))
    return dict(
        before=a,
        after=b,
        dimension=dimension,
        shapley=phi,
        log=logs,
        segments=rows,
        within=within,
        mix=mix,
        reversal=bool(reversal),
    )


def investigate(start, end, lag, dimension):
    """Use inclusive dates, suppress share tests for overlapping windows."""
    orders, daily = source()
    s, t = map(pd.Timestamp, [start, end])
    r, u = s - pd.Timedelta(days=lag), t - pd.Timedelta(days=lag)
    if r < daily.index.min() or t > daily.index.max() or s > t or lag <= 0:
        raise ValueError("Invalid comparison window")
    flags = set(daily.loc[r:u, "quality"]) | set(daily.loc[s:t, "quality"])
    out = compare(
        orders[orders.date.between(r, u)],
        orders[orders.date.between(s, t)],
        dimension,
        u < s,
    )
    return dict(
        out,
        start=start,
        end=end,
        ref_start=str(r.date()),
        ref_end=str(u.date()),
        quality=next(k for k in ("Critical", "Warning", "OK") if k in flags),
    )


def demo():
    """Artificial basket mix in which both group means rise while overall AOV falls."""

    def sample(n, offset):
        return pd.DataFrame(
            dict(
                buyer=range(100),
                kind=["Premium"] * n + ["Basic"] * (100 - n),
                gmv=[200 + offset] * n + [50 + offset] * (100 - n),
            )
        )

    return dict(
        compare(sample(80, 0), sample(20, 10), "kind"),
        quality="OK",
        start="B",
        end="B",
        ref_start="A",
        ref_end="A",
    )
