"""The cost model.

In a window of W cycles a profiler takes N samples. Each costs k cycles of
kernel work the counters see and x cycles inside the interrupt handler, where
they are off. The program keeps the rest: U = W - (k + x) N.

A period-c counter on `cycles` overflows every c *counted* cycles, user and
kernel, so N = (W - xN) / c. Solving gives the share of the CPU taken:

    cycles     (k + x) / (c + x)          the profiler samples its own kernel work
    cycles:u   (k + x) / (c + k + x)      it does not, so there is no cliff
    F Hz       F (k + x) / f_cpu

The first form reaches 100% as c falls to k: the saturation cliff.

k and x rise with the gap between samples, because the handler's code and data
fall out of the caches: g(c) = c / (c + h). x also grows with stack depth d:

    k = k0 + k1 g(c)        x = x0 + x1 g(c) + m d
"""
import math
from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class CostModel:
    k0: float
    k1: float
    x0: float
    x1: float
    m: float        # cycles per unwound frame
    h: float        # period at which a sample is half cold
    ghz: float

    def kx(self, period, depth):
        g = period / (period + self.h)
        return self.k0 + self.k1 * g, self.x0 + self.x1 * g + self.m * depth

    def stolen(self, depth, period=0, freq=0, event="cycles"):
        """Fraction of the profiled CPU that profiling takes."""
        period = period or self.ghz * 1e9 / freq
        k, x = self.kx(period, depth)
        if freq:
            f = freq * (k + x) / (self.ghz * 1e9)
        elif event.endswith(":u"):
            f = (k + x) / (period + k + x)
        else:
            f = (k + x) / (period + x)
        return min(f, 1.0)

    def max_rate(self, budget, depth):
        """Highest sampling rate (Hz) whose predicted cost is within `budget`."""
        lo, hi = 1.0, self.ghz * 1e9 / 1000
        for _ in range(80):
            mid = math.sqrt(lo * hi)
            lo, hi = (mid, hi) if self.stolen(depth, freq=mid) <= budget else (lo, mid)
        return lo

    def as_dict(self):
        return asdict(self)


def fit(points, ghz):
    """Fit to rows with period, depth, k, x. h by grid search, the rest linearly."""
    c = np.array([p["period"] for p in points], float)
    d = np.array([p["depth"] for p in points], float)
    k = np.array([p["k"] for p in points], float)
    x = np.array([p["x"] for p in points], float)
    best = None
    for h in np.geomspace(3e4, 1e7, 120):
        g, one = c / (c + h), np.ones_like(c)
        ak, ax = np.column_stack([one, g]), np.column_stack([one, g, d])
        # divide by the observation: minimise relative, not absolute, error
        pk = np.linalg.lstsq(ak / k[:, None], one, rcond=None)[0]
        px = np.linalg.lstsq(ax / x[:, None], one, rcond=None)[0]
        err = np.sum((ak @ pk / k - 1) ** 2) + np.sum((ax @ px / x - 1) ** 2)
        if best is None or err < best[0]:
            best = (err, h, pk, px)
    _, h, pk, px = best
    return CostModel(pk[0], pk[1], px[0], px[1], px[2], float(h), ghz)


# -- competitors: what the model has to beat ---------------------------------

def _constant(points, ghz):
    """Same law, but k and x do not change with the period (no warm/cold term)."""
    k = np.mean([p["k"] for p in points])
    d = np.array([p["depth"] for p in points], float)
    x = np.array([p["x"] for p in points], float)
    a = np.column_stack([np.ones_like(d), d])
    b = np.linalg.lstsq(a, x, rcond=None)[0]
    return CostModel(k, 0.0, b[0], 0.0, b[1], 1.0, ghz)


class _Linear:
    """The folk model: a fixed cost per sample times the requested rate."""

    def __init__(self, points):
        c = np.array([p["period"] for p in points], float)
        d = np.array([p["depth"] for p in points], float)
        y = np.array([p["stolen"] for p in points], float)
        a = np.column_stack([1 / c, d / c])
        self.b = np.linalg.lstsq(a / y[:, None], np.ones_like(y), rcond=None)[0]

    def stolen(self, depth, period):
        return (self.b[0] + self.b[1] * depth) / period


class _Power:
    """log(cost) linear in log(rate) and log(depth)."""

    def __init__(self, points):
        a = np.array([[1, -math.log(p["period"]), math.log1p(p["depth"])] for p in points])
        self.b = np.linalg.lstsq(a, np.log([p["stolen"] for p in points]), rcond=None)[0]

    def stolen(self, depth, period):
        return math.exp(self.b @ [1, -math.log(period), math.log1p(depth)])


CANDIDATES = {
    "proposed (warm/cold)": fit,
    "constant per-sample cost": _constant,
    "linear in requested rate": lambda p, ghz: _Linear(p),
    "power law": lambda p, ghz: _Power(p),
}


def cross_validate(points, ghz):
    """Leave one (period, depth) point out -> {model: (MAPE %, MAE in points)}."""
    out = {}
    for name, build in CANDIDATES.items():
        rel, absolute = [], []
        for i, p in enumerate(points):
            m = build(points[:i] + points[i + 1:], ghz)
            e = m.stolen(p["depth"], period=p["period"]) - p["stolen"]
            rel.append(abs(e / p["stolen"]))
            absolute.append(abs(e))
        out[name] = (100 * float(np.mean(rel)), 100 * float(np.mean(absolute)))
    return out


# -- from stolen CPU time to latency -----------------------------------------

def mmc_response(rho, servers, service=1.0):
    """Mean response time of an M/M/c queue at utilisation rho."""
    if rho >= 1:
        return math.inf
    a = rho * servers
    tail = a**servers / math.factorial(servers) / (1 - rho)
    wait = tail / (sum(a**i / math.factorial(i) for i in range(servers)) + tail)
    return service * (1 + wait / (servers * (1 - rho)))


def latency_inflation(stolen, rho, servers):
    """Predicted mean-latency ratio when profiling takes `stolen` of each CPU.

    Service times stretch by 1/(1 - stolen), and utilisation rises with them,
    so the effect grows with load.
    """
    s = 1 / (1 - stolen)
    return mmc_response(rho * s, servers, s) / mmc_response(rho, servers)
