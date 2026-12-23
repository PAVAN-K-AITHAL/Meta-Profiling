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

k and x rise as the handler's code and data are evicted between samples. How
fast that happens depends on the program: in the pilot, a program that barely
touches memory kept the handler warm at every rate. Eviction is taken to
grow with the program's rate r of one cache or branch event (per cycle, measured
without a profiler) plus a background rate r0, over the c cycles between samples:

    g = c (r + r0) / (c (r + r0) + h)
    k = k0 + k1 g        x = x0 + x1 g + m d        (d: stack depth)

Which event is r is chosen by cross-validation on the programs used for
fitting; with no event (r = 0, r0 = 1), g = c / (c + h).
"""
import math
import re
from dataclasses import asdict, dataclass

import numpy as np

# Candidate covariates: CSV column -> description
COVARIATES = {None: "none", "l1d_misses": "L1D replacements",
              "llc_refs": "L2 misses (L3 references)", "branch_misses": "branch misses"}
# The perf events behind them. The kernel maps these generic names to other
# hardware events on AMD, so there the label names the event, not its meaning.
EVENTS = {"l1d_misses": "L1-dcache-load-misses", "llc_refs": "cache-references",
          "branch_misses": "branch-misses"}


def covariate_label(c, amd=False):
    """Name of a covariate for the report; the Intel meanings above do not hold on AMD."""
    if c is None or not amd or c == "branch_misses":
        return COVARIATES[c]
    return f"{EVENTS[c]} (AMD mapping)"
H_GRID = np.geomspace(1, 1e7, 57)
R0_GRID = np.array([0, 1e-6, 3e-6, 1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2])


@dataclass
class CostModel:
    k0: float
    k1: float
    x0: float
    x1: float
    m: float        # cycles per unwound frame
    h: float
    r0: float
    covariate: str  # column of the eviction rate, or "" for none
    ghz: float

    def g(self, period, rate=0.0):
        r = (rate if self.covariate else 0.0) + self.r0
        return period * r / (period * r + self.h)

    def kx(self, period, depth, rate=0.0):
        g = self.g(period, rate)
        return self.k0 + self.k1 * g, self.x0 + self.x1 * g + self.m * depth

    def stolen(self, depth, period=0, freq=0, event="cycles", rate=0.0):
        """Fraction of the profiled CPU that profiling takes.

        rate: the program's covariate events per cycle. Unknown: use
        `bounds` for the range between a warm and a cold handler.
        """
        period = period or self.ghz * 1e9 / freq
        k, x = self.kx(period, depth, rate)
        if freq:
            f = freq * (k + x) / (self.ghz * 1e9)
        elif event.endswith(":u"):
            f = (k + x) / (period + k + x)
        else:
            f = (k + x) / (period + x)
        return min(f, 1.0)

    def bounds(self, depth, freq):
        """(warm, cold): the cost if the handler always hit, or always missed, the caches."""
        warm = freq * (self.k0 + self.x0 + self.m * depth) / (self.ghz * 1e9)
        cold = freq * (self.k0 + self.k1 + self.x0 + self.x1 + self.m * depth) / (self.ghz * 1e9)
        return min(warm, 1.0), min(cold, 1.0)

    def max_rate(self, budget, depth, rate=None):
        """Highest sampling rate (Hz) within `budget`. rate=None: assume a cold handler."""
        def cost(f):
            return self.bounds(depth, f)[1] if rate is None else self.stolen(depth, freq=f, rate=rate)
        lo, hi = 1.0, self.ghz * 1e9 / 1000
        for _ in range(80):
            mid = math.sqrt(lo * hi)
            lo, hi = (mid, hi) if cost(mid) <= budget else (lo, mid)
        return lo

    def as_dict(self):
        return asdict(self)


def _arrays(points, cov):
    c = np.array([p["period"] for p in points], float)
    d = np.array([p["depth"] for p in points], float)
    k = np.array([p["k"] for p in points], float)
    x = np.array([p["x"] for p in points], float)
    r = np.array([p["rates"].get(cov, np.nan) if cov else 0.0 for p in points], float)
    return c, d, k, x, r


def fit(points, ghz, cov=None):
    """Least relative error over h and r0 (grid), the rest linear."""
    c, d, k, x, r = _arrays(points, cov)
    if cov and not np.isfinite(r).all():
        return None
    best = None
    for r0 in (R0_GRID if cov else [1.0]):
        # every h at once: g has one row per grid value
        g = c * (r + r0) / (c * (r + r0) + H_GRID[:, None])
        one = np.ones_like(g)
        # divide by the observation: minimise relative, not absolute, error
        pk, ek = _lstsq(np.stack([one, g], -1), k)
        px, ex = _lstsq(np.stack([one, g, np.broadcast_to(d, g.shape)], -1), x)
        i = int(np.argmin(ek + ex))
        if best is None or ek[i] + ex[i] < best[0]:
            best = (ek[i] + ex[i], H_GRID[i], r0, pk[i], px[i])
    _, h, r0, pk, px = best
    return CostModel(*map(float, pk), *map(float, px), float(h), float(r0), cov or "", ghz)


def _lstsq(a, y):
    """Batched least relative error: a (grid, n, p), y (n,) -> (coefficients, error) per grid row."""
    a = a / y[:, None]
    ata = np.einsum("gnp,gnq->gpq", a, a) + 1e-12 * np.eye(a.shape[-1])
    beta = np.linalg.solve(ata, a.sum(axis=1)[..., None])[..., 0]
    err = ((np.einsum("gnp,gp->gn", a, beta) - 1) ** 2).sum(axis=1)
    return beta, err


def predict(model, p):
    return model.stolen(p["depth"], period=p["period"], rate=p["rates"].get(model.covariate, 0.0)
                        if model.covariate else 0.0)


def program(p):
    return p["program"]


def family(p):
    """Programs that differ only in stack depth are one family: chase_d8_1024k -> chase_1024k.

    They run the same loop on the same memory, so leaving out one of them
    still leaves its twins in the training set.
    """
    return re.sub(r"_d\d+", "", p["program"])


def _folds(points, key=program):
    """Leave one program (or family) out: all its rates and depths at once."""
    for name in sorted({key(p) for p in points}):
        yield name, [p for p in points if key(p) != name], [p for p in points if key(p) == name]


def select(points, ghz, key=program):
    """The proposed model: covariate chosen by leave-one-out over `key`, then refitted."""
    scores = {}
    for cov in COVARIATES:
        errs = []
        for _, train, test in _folds(points, key):
            m = fit(train, ghz, cov)
            if m is None:
                break
            errs += [abs(predict(m, p) / p["stolen"] - 1) for p in test]
        else:
            scores[cov] = np.mean(errs)
    cov = min(scores, key=scores.get)
    return fit(points, ghz, cov), scores


# -- competitors: what the model has to beat ---------------------------------

def _constant(points, ghz):
    """k and x do not change with the period or the program (x still grows with depth)."""
    k = np.mean([p["k"] for p in points])
    d = np.array([p["depth"] for p in points], float)
    x = np.array([p["x"] for p in points], float)
    b = np.linalg.lstsq(np.column_stack([np.ones_like(d), d]), x, rcond=None)[0]
    return CostModel(k, 0.0, b[0], 0.0, b[1], 1.0, 1.0, "", ghz)


class _Linear:
    """The folk model: a fixed cost per sample times the requested rate."""

    def __init__(self, points):
        c = np.array([p["period"] for p in points], float)
        d = np.array([p["depth"] for p in points], float)
        y = np.array([p["stolen"] for p in points], float)
        a = np.column_stack([1 / c, d / c])
        self.b = np.linalg.lstsq(a / y[:, None], np.ones_like(y), rcond=None)[0]
        self.covariate = ""

    def stolen(self, depth, period, rate=0.0):
        return (self.b[0] + self.b[1] * depth) / period


class _Power:
    """log(cost) linear in log(rate) and log(depth)."""

    def __init__(self, points):
        a = np.array([[1, -math.log(p["period"]), math.log1p(p["depth"])] for p in points])
        self.b = np.linalg.lstsq(a, np.log([p["stolen"] for p in points]), rcond=None)[0]
        self.covariate = ""

    def stolen(self, depth, period, rate=0.0):
        return math.exp(self.b @ [1, -math.log(period), math.log1p(depth)])


PROPOSED = "proposed (covariate chosen inside each fold)"
RIVALS = {
    "constant per-sample cost": _constant,
    "linear in requested rate": lambda p, ghz: _Linear(p),
    "power law": lambda p, ghz: _Power(p),
}


def cross_validate(points, ghz, key=program):
    """Leave one program out -> {model: (MAPE %, MAE in points, worst program MAPE %)}.

    key=family leaves out every program of a family at once.

    For the proposed model the covariate is selected again inside every fold,
    from the training programs only, so the held-out program never influences
    its own prediction. Fixed-covariate variants are shown for information.
    """
    builders = {PROPOSED: lambda p, ghz: select(p, ghz, key)[0], **RIVALS}
    builders.update({f"  with {desc} only": (lambda cov: lambda p, ghz: fit(p, ghz, cov))(cov)
                     for cov, desc in COVARIATES.items()})
    out = {}
    for name, build in builders.items():
        rel, absolute, worst = [], [], []
        for _, train, test in _folds(points, key):
            m = build(train, ghz)
            if m is None:
                break
            e = [predict(m, p) - p["stolen"] for p in test]
            r = [abs(v / p["stolen"]) for v, p in zip(e, test)]
            rel += r
            absolute += map(abs, e)
            worst.append(np.mean(r))
        else:
            out[name] = (100 * float(np.mean(rel)), 100 * float(np.mean(absolute)),
                         100 * float(max(worst)))
    return out


def family_errors(points, ghz):
    """Leave one family out -> [(family, cells, error, cells at depths the training set
    covers, their error)], errors as mean relative errors.

    If every other family has the same stack depth, the cost per frame cannot
    be estimated from them, and cells at other depths are extrapolations.
    """
    out = []
    for name, train, test in _folds(points, family):
        m = select(train, ghz, family)[0]
        depths = [p["depth"] for p in train]
        err = [(abs(predict(m, p) / p["stolen"] - 1), min(depths) <= p["depth"] <= max(depths))
               for p in test]
        inside = [e for e, covered in err if covered]
        out.append((name, len(err), float(np.mean([e for e, _ in err])), len(inside),
                    float(np.mean(inside)) if inside else math.nan))
    return out


PARAMETERS = ("k0", "k1", "x0", "x1", "m", "h", "r0")


def bootstrap(points, ghz, cov, draws=400, seed=20261210):
    """How well the data pin the parameters down -> array (draws, 7), columns PARAMETERS.

    Blocks are resampled within each experiment, the same blocks for all its
    cells, because the cells of a block were measured side by side. The
    covariate stays the chosen one. Each point needs `blocks`: {block: (k, x)}.
    """
    rng = np.random.default_rng(seed)
    parts = []
    for exp in sorted({p["exp"] for p in points}):
        cells = [i for i, p in enumerate(points) if p["exp"] == exp]
        units = sorted({b for i in cells for b in points[i]["blocks"]})
        v = np.array([[points[i]["blocks"].get(b, (np.nan, np.nan)) for b in units] for i in cells])
        parts.append((cells, np.nan_to_num(v), np.isfinite(v[..., 0])))
    out = []
    for _ in range(draws):
        new = [dict(p) for p in points]
        for cells, v, ok in parts:
            w = ok * rng.multinomial(ok.shape[1], np.full(ok.shape[1], 1 / ok.shape[1]))
            if (w.sum(axis=1) == 0).any():
                break  # a cell lost every block in this draw
            mean = (v * w[..., None]).sum(axis=1) / w.sum(axis=1)[:, None]
            for i, (k, x) in zip(cells, mean):
                new[i].update(k=k, x=x)
        else:
            m = fit(new, ghz, cov)
            out.append([getattr(m, name) for name in PARAMETERS])
    return np.array(out)


def correlations(draws):
    """Correlation matrix of bootstrap draws; h and r0, searched on a log grid, as logs."""
    d = draws.copy()
    for name in ("h", "r0"):
        i = PARAMETERS.index(name)
        d[:, i] = np.log10(np.maximum(d[:, i], 1e-9))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.corrcoef(d, rowvar=False)  # NaN where a parameter never moved


# -- from stolen CPU time to latency -----------------------------------------

def lognormal_scv(p50, p90):
    """Squared coefficient of variation of a lognormal with these quantiles."""
    return math.exp((math.log(p90 / p50) / 1.2815515655446004) ** 2) - 1


def mmc_response(rho, servers, service=1.0, scv=1.0):
    """Mean response time of an M/M/c queue at utilisation rho.

    scv, the squared coefficient of variation of the service time, turns it
    into the Allen-Cunneen approximation for M/G/c: the M/M/c wait is scaled
    by (1 + scv) / 2, where the 1 is that of Poisson arrivals.
    """
    if rho >= 1:
        return math.inf
    a = rho * servers
    tail = a**servers / math.factorial(servers) / (1 - rho)
    wait = tail / (sum(a**i / math.factorial(i) for i in range(servers)) + tail)
    return service * (1 + (1 + scv) / 2 * wait / (servers * (1 - rho)))


def latency_inflation(stolen, rho, servers, scv=1.0):
    """Predicted mean-latency ratio when profiling takes `stolen` of each CPU.

    Service times stretch by 1/(1 - stolen), and utilisation rises with them,
    so the effect grows with load.
    """
    s = 1 / (1 - stolen)
    return mmc_response(rho * s, servers, s, scv) / mmc_response(rho, servers, scv=scv)
