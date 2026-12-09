"""Statistics used by the analysis (no dependencies beyond numpy/scipy)."""
import math

import numpy as np
from scipy import stats

_rng = np.random.default_rng(20270101)


def boot_ci(x, func=np.mean, level=0.95, B=10000):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return (float("nan"), float("nan"))
    idx = _rng.integers(0, len(x), (B, len(x)))
    vals = func(x[idx], axis=1)
    a = (1 - level) / 2 * 100
    return tuple(np.percentile(vals, [a, 100 - a]))


def boot_ratio_ci(num, den, level=0.95, B=10000):
    """CI of mean(num)/mean(den) for paired arrays (ratio of means)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    idx = _rng.integers(0, len(num), (B, len(num)))
    r = num[idx].mean(1) / den[idx].mean(1)
    a = (1 - level) / 2 * 100
    return tuple(np.percentile(r, [a, 100 - a]))


def tost_one_sample(x, delta, alpha=0.05):
    """Two one-sided tests that mean(x) lies inside (-delta, +delta).

    Returns (p, ci_lo, ci_hi): p = max of the two one-sided p-values and the
    100(1-2 alpha)% CI. Equivalence is declared when p < alpha, which happens
    exactly when the CI lies inside the margin.
    """
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 3:
        return float("nan"), float("nan"), float("nan")
    m, se = x.mean(), x.std(ddof=1) / math.sqrt(n)
    if se == 0:
        return (0.0 if abs(m) < delta else 1.0), m, m
    p_low = stats.t.sf((m + delta) / se, n - 1)
    p_high = stats.t.cdf((m - delta) / se, n - 1)
    tc = stats.t.ppf(1 - alpha, n - 1)
    return max(p_low, p_high), m - tc * se, m + tc * se


def tost_two_sample(a, b, delta_frac, alpha=0.05):
    """Welch TOST that mean(b) - mean(a) lies inside +/- delta_frac * mean(a).

    Returns (p, ci_lo_pct, ci_hi_pct): CI as % of mean(a).
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or len(b) < 3:
        return float("nan"), float("nan"), float("nan")
    d = b.mean() - a.mean()
    delta = delta_frac * a.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = math.sqrt(va + vb)
    if se == 0:
        return (0.0 if abs(d) < delta else 1.0), d, d
    dfw = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    p = max(stats.t.sf((d + delta) / se, dfw), stats.t.cdf((d - delta) / se, dfw))
    tc = stats.t.ppf(1 - alpha, dfw)
    return p, (d - tc * se) / a.mean() * 100, (d + tc * se) / a.mean() * 100


def welch_anova(groups):
    """Welch's heteroscedastic one-way ANOVA. Returns (F, df1, df2, p)."""
    groups = [np.asarray(g, float) for g in groups if len(g) >= 2]
    k = len(groups)
    if k < 2:
        return (float("nan"),) * 4
    n = np.array([len(g) for g in groups], float)
    m = np.array([g.mean() for g in groups])
    v = np.array([g.var(ddof=1) for g in groups])
    v[v == 0] = 1e-12
    w = n / v
    W = w.sum()
    mw = (w * m).sum() / W
    A = (w * (m - mw) ** 2).sum() / (k - 1)
    tmp = ((1 - w / W) ** 2 / (n - 1)).sum()
    B = 1 + 2 * (k - 2) / (k ** 2 - 1) * tmp
    F = A / B
    df2 = (k ** 2 - 1) / (3 * tmp)
    return F, k - 1, df2, stats.f.sf(F, k - 1, df2)


def lack_of_fit(x, y):
    """Pure-error lack-of-fit F test of a straight line y ~ x with replicates.

    Returns (R2_linear, F, df1, df2, p).
    """
    x, y = np.asarray(x, float), np.asarray(y, float)
    levels = np.unique(x)
    k, n = len(levels), len(y)
    if k < 3:
        return (float("nan"),) * 5
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    rss = ((y - X @ beta) ** 2).sum()
    sspe = sum(((y[x == lv] - y[x == lv].mean()) ** 2).sum() for lv in levels)
    r2 = 1 - rss / ((y - y.mean()) ** 2).sum()
    df1, df2 = k - 2, n - k
    F = ((rss - sspe) / df1) / (sspe / df2) if sspe > 0 else float("inf")
    return r2, F, df1, df2, stats.f.sf(F, df1, df2)


def holm(pvals, alpha=0.05):
    """Holm step-down. Returns list of booleans (reject) in the input order."""
    p = np.asarray(pvals, float)
    order = np.argsort(np.where(np.isfinite(p), p, np.inf))
    reject = np.zeros(len(p), bool)
    m = np.isfinite(p).sum()
    for rank, i in enumerate(order):
        if not np.isfinite(p[i]) or p[i] >= alpha / (m - rank):
            break
        reject[i] = True
    return reject.tolist()


def wilcoxon_p(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 5 or np.all(x == 0):
        return float("nan")
    return stats.wilcoxon(x).pvalue
