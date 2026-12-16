"""Statistics. The unit of replication is the block, or the boot if there are several.

Windows taken in one boot share its memory layout, page placement and clock
state, so they are not independent. Treating them as if they were gives
intervals that are far too narrow. Intervals here resample boots first, then
blocks within a boot.
"""
import math

import numpy as np
from scipy import stats

MIN_BOOTS = 5  # with fewer boots, between-boot variation cannot be estimated


def cluster_means(values, boots):
    """One value per independent unit: boots if there are enough, else blocks."""
    values, boots = np.asarray(values, float), np.asarray(boots)
    ok = np.isfinite(values)
    values, boots = values[ok], boots[ok]
    ids = np.unique(boots)
    if len(ids) >= MIN_BOOTS:
        return np.array([values[boots == b].mean() for b in ids])
    return values


def ci(values, boots, level=0.95, draws=4000, seed=20261210):
    """(mean, lo, hi): hierarchical percentile bootstrap."""
    values, boots = np.asarray(values, float), np.asarray(boots)
    ok = np.isfinite(values)
    values, boots = values[ok], boots[ok]
    if len(values) < 2:
        m = float(values[0]) if len(values) else math.nan
        return m, math.nan, math.nan
    rng = np.random.default_rng(seed)
    groups = [values[boots == b] for b in np.unique(boots)]
    if len(groups) >= MIN_BOOTS:
        means = np.empty(draws)
        for i in range(draws):
            pick = rng.integers(0, len(groups), len(groups))
            means[i] = np.mean([rng.choice(groups[j], len(groups[j])).mean() for j in pick])
        centre = np.mean([g.mean() for g in groups])
    else:
        means = rng.choice(values, (draws, len(values))).mean(axis=1)
        centre = values.mean()
    a = (1 - level) / 2
    return float(centre), float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def ci_diff(a, boots_a, b, boots_b, level=0.95, draws=4000, seed=20261210):
    """(mean(a) - mean(b), lo, hi) for two independent sets of boots.

    The same hierarchy as `ci`: boots are resampled where each side has
    MIN_BOOTS of them, otherwise blocks (a within-boot interval).
    """
    rng = np.random.default_rng(seed)

    def resample(values, boots):
        values, boots = np.asarray(values, float), np.asarray(boots)
        ok = np.isfinite(values)
        values, boots = values[ok], boots[ok]
        if len(values) < 2:
            return np.nan, np.full(draws, np.nan)
        groups = [values[boots == u] for u in np.unique(boots)]
        if len(groups) < MIN_BOOTS:
            return values.mean(), rng.choice(values, (draws, len(values))).mean(axis=1)
        # each group's resampled mean, for every draw, then a resample of the groups
        means = np.array([rng.choice(g, (draws, len(g))).mean(axis=1) for g in groups])
        pick = rng.integers(0, len(groups), (len(groups), draws))
        return np.mean([g.mean() for g in groups]), np.take_along_axis(means, pick, 0).mean(axis=0)

    (ma, da), (mb, db) = resample(a, boots_a), resample(b, boots_b)
    q = (1 - level) / 2
    return float(ma - mb), float(np.quantile(da - db, q)), float(np.quantile(da - db, 1 - q))


def tost(values, boots, margin):
    """Two one-sided tests that |mean| < margin. -> (p, n). Small p: equivalent."""
    x = cluster_means(values, boots)
    n = len(x)
    if n < 3:
        return math.nan, n
    m, se = x.mean(), x.std(ddof=1) / math.sqrt(n)
    if se == 0:
        return (0.0 if abs(m) < margin else 1.0), n
    return float(max(stats.t.sf((m + margin) / se, n - 1),
                     stats.t.cdf((m - margin) / se, n - 1))), n


def tost_two(a, b, margin):
    """Welch TOST that |mean(a) - mean(b)| < margin. -> (difference, p)"""
    a, b = (np.asarray(v, float)[np.isfinite(np.asarray(v, float))] for v in (a, b))
    if min(len(a), len(b)) < 3:
        return math.nan, math.nan
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    d, se = a.mean() - b.mean(), math.sqrt(va + vb)
    if se == 0:
        return d, 0.0 if abs(d) < margin else 1.0
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    return float(d), float(max(stats.t.sf((d + margin) / se, df), stats.t.cdf((d - margin) / se, df)))


def holm(pvalues, alpha=0.05):
    """Holm's step-down correction -> list of bool (significant), NaN -> False."""
    p = np.asarray(pvalues, float)
    out = [False] * len(p)
    order = [i for i in np.argsort(p) if np.isfinite(p[i])]
    for rank, i in enumerate(order):
        if p[i] > alpha / (len(order) - rank):
            break
        out[i] = True
    return out


def blocks_needed(sd, margin, alpha=0.05, power=0.8):
    """Blocks for a TOST at `margin` to succeed with `power` if the true effect is 0."""
    if not (sd > 0):
        return math.nan
    z = stats.norm.ppf(1 - alpha) + stats.norm.ppf(1 - (1 - power) / 2)
    return math.ceil((z * sd / margin) ** 2)
