#!/usr/bin/env python3
"""Recompute a session's headline numbers from its raw CSVs, independently.

    python3 scripts/recompute.py results/main [--published]

Written from README sections 3 and 4, and deliberately importing nothing from
metaprof, so that a mistake in metaprof/analysis cannot hide here. It reads the
session and writes nothing. --published compares with the numbers the README
quotes for results/main and exits with status 1 if one differs by more than
rounding. The first part checks the raw rows themselves.
"""
import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

COV = ("l1d_misses", "llc_refs", "branch_misses")
FIT_MAX = 5_000_000
# key: (published value, half a unit in its last published digit)
PUBLISHED = {
    "attempts": (10014, 0), "rejected": (85, 0), "lost_cells": (1, 0),
    "nmi_slope": (1.006, 5e-4), "nmi_offset_ns": (187, .5),
    "stopwatch_max_diff_pt": (.133, 5e-4),
    **{f"rate_{c}_{n}": (v, t) for c, row in {
        "c5K": (99.72, 95.25, 97.32), "c10K": (67.14, 62.89, 64.33), "c100K": (11.42, 9.83, 10.26),
        "c1M": (1.58, 1.23, 1.32), "c2M": (.86, .63, .68), "c20M": (.09, .07, .07)}.items()
       for n, v, t in zip(("slowdown", "taken", "predicted"), row, (.005,) * 3)},
    "model_k0": (4671, .5), "model_k1": (3124, .5), "model_x0": (4061, .5), "model_x1": (1930, .5),
    "model_m": (94.5, .05), "model_h": (4217, .5), "model_r0": (1e-4, 1e-9),
    "lopo_proposed": (3.8, .05), "lopo_constant": (8.9, .05), "lopo_linear": (25.8, .05),
    "lopo_power": (12.3, .05),
    "lopo_none": (7.4, .05), "lopo_l1d_misses": (5.7, .05), "lopo_llc_refs": (3.8, .05),
    "lopo_branch_misses": (8.3, .05),
    "selfsample_c5000_cycles": (95.26, .005), "selfsample_c5000_user": (64.14, .005),
    "selfsample_c5000_user_predicted": (64.31, .005),
    "frame_cost_0": (100.2, .05), "frame_cost_512": (108.4, .05),
    "uncounted_share_d1": (44.2, .05), "uncounted_share_d120": (74.4, .05),
    "heldout_error": (4.5, .05), "heldout_error_with_old_xz": (6.2, .05),
    "fixed_F": (.275, 5e-4),
    **{f"svc_{s}_{hz}_{n}": (v, .005) for s, row in {
        "nginx": (.54, .37, 2.00, 1.26, 8.31, 5.00), "redis": (.56, .38, 2.12, 1.31, 7.34, 5.17),
        "postgres": (1.19, .34, 2.39, .96, 7.32, 3.52), "goapi": (.72, .35, 2.08, .96, 6.31, 3.40),
        "javaapi": (1.00, .35, 2.02, .98, 5.47, 3.42)}.items()
       for (hz, n), v in zip(((h, n) for h in (99, 999, 4999) for n in ("loss", "predicted")), row)},
    **{f"ghes_{w}_{c}_{g}_{n}": (v, t) for (w, c), row in {
        ("d4", "c100K"): (11.38, 8.05, 5545, 2462, 4703, 4651),
        ("d4", "c500K"): (3.02, 2.01, 6813, 2668, 5362, 5251),
        ("d4", "c20M"): (.09, .06, 7436, 3275, 5977, 5930),
        ("d64", "c100K"): (16.41, 13.26, 5574, 2487, 10702, 10653),
        ("d64", "c500K"): (4.29, 3.29, 6824, 2696, 11643, 11530)}.items()
       for (n, g, t), v in zip(((n, g, t) for n, t in (("slowdown", .005), ("k", .5), ("x", .5))
                                for g in ("on", "off")), row)},
    # bootstrap ends: allow for another random stream
    "boots9_mean": (11.38, .005), "boots9_lo": (11.33, .01), "boots9_hi": (11.43, .01),
}


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def load(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def mean(v):
    v = [x for x in v if math.isfinite(x)]
    return sum(v) / len(v) if v else math.nan


# ---------------------------------------------------------------- raw checks

def raw_checks(data, out):
    """Everything that can be checked row by row, against the rules of README section 3."""
    print("== Raw data ==")
    total = bad = lost = 0
    for name, rows in data.items():
        n_bad = sum(r["valid"] != "1" for r in rows)
        last = {}
        for r in rows:
            last[r["gid"], r["config"]] = r
        n_lost = sum(r["valid"] != "1" for r in last.values())
        total, bad, lost = total + len(rows), bad + n_bad, lost + n_lost
        cfgs = defaultdict(set)
        for r in rows:
            cfgs[r["gid"]].add(r["config"])
        sizes = Counter(len(v) for v in cfgs.values())
        pos = defaultdict(list)
        for (_, c), r in last.items():
            pos[c].append(int(r["order"]))
        # chi-square of config x position against uniform. Each group is a permutation,
        # which inflates the plain statistic by k / (k - 1)
        k = max(map(len, cfgs.values()))
        counts = np.array([[v.count(i) for i in range(k)] for v in pos.values() if len(v) >= k])
        p = math.nan
        if len(counts):
            from scipy import stats
            e = counts.sum(1, keepdims=True) / k
            chi = ((counts - e) ** 2 / e).sum() * (k - 1) / k
            p = stats.chi2.sf(chi, (len(counts) - 1) * (k - 1) or 1)
        print(f"  {name:11s} rows {len(rows):5d}  groups {len(cfgs):4d}  blocks "
              f"{len({(r['boot_id'], r['block']) for r in rows}):3d}  boots "
              f"{len({r['boot_id'] for r in rows}):2d}  rejected {n_bad:3d}  lost {n_lost}  "
              f"configs/group {dict(sizes)}  order p={p:.2f}")
        problems = Counter()
        seen = set()
        for r in rows:
            key = r["gid"], r["config"], r["attempt"]
            problems["duplicate row"] += key in seen
            seen.add(key)
            problems["attempt > 3"] += int(r["attempt"]) > 3
            for c in ("instr_u", "cycles_u", "cycles_k", "window_ns", "rps", "seconds", "tool_cycles"):
                if c in r and r[c] != "":
                    problems[f"{c} not positive"] += not (num(r[c]) > 0 or c == "tool_cycles")
            if r["valid"] != "1":
                problems["rejected without a reason"] += not r["reason"]
                continue
            if name in ("services", "loadcurve", "scope"):
                problems["no throughput"] += not num(r["rps"]) > 0
                problems["failed requests kept"] += num(r["errors"]) > 0
            elif "seconds" in r and r["seconds"] != "":
                pass
            else:
                problems["window without counts"] += not (num(r["instr_u"]) > 0 and num(r["cycles_u"]) > 0)
                problems["window not 5 s +- 1%"] += abs(num(r["window_ns"]) / 5e9 - 1) > .01
            if r["tool"] != "none" and r["config"] != "attach":
                problems["lost samples kept"] += num(r["lost"]) > 0
                problems["throttled run kept"] += num(r["throttled"]) > 0
                per, fs, rec = num(r["period"]), num(r["file_samples"]), num(r["rec_s"])
                problems["no samples kept"] += not fs > 0
                if per > 0 and r["cycles_u"] and not r.get("seconds"):
                    cyc = num(r["cycles_u"]) + (0 if r["event"].endswith(":u") else num(r["cycles_k"]))
                    want = cyc / per / (num(r["window_ns"]) / 1e9) * rec
                    if want >= 20:
                        problems["outside 90-110% kept"] += not .9 <= fs / want <= 1.1
        for what, n in problems.items():
            if n:
                print(f"      ! {n} x {what}")
        base = defaultdict(set)
        for r in rows:
            base[r["gid"]].add(r["config"])
        miss = sum(not {"none", "none2"} <= v for v in base.values())
        if miss:
            print(f"      ! {miss} groups without both baseline and placebo")
    print(f"  total {total} attempts, {bad} rejected, {lost} cells lost")
    out.update(attempts=total, rejected=bad, lost_cells=lost)


def service_checks(data):
    """Same offered load for every config of a block; was it reached?"""
    for name in ("services", "loadcurve"):
        offered, reached = defaultdict(set), []
        for r in data.get(name, []):
            if r["valid"] == "1" and r["load"] != "sat":
                offered[r["workload"], r["load"]].add(round(num(r["offered_rps"]), 2))
                reached.append(num(r["rps"]) / num(r["offered_rps"]))
        if reached:
            print(f"  {name}: one offered rate per service and load: "
                  f"{all(len(v) == 1 for v in offered.values())}; achieved/offered "
                  f"{min(reached):.3f} to {max(reached):.3f}")


# ---------------------------------------------------------------- pairing

def windows(rows):
    """README 3: every valid window against the `none` window of its own group."""
    base = {r["gid"]: r for r in rows if r["config"] == "none" and r["valid"] == "1"}
    out = []
    for r in rows:
        b = base.get(r["gid"])
        if r["valid"] != "1" or r["config"] == "none" or b is None:
            continue
        t, t0 = num(r["window_ns"]), num(b["window_ns"])
        speed = (num(r["instr_u"]) / t) / (num(b["instr_u"]) / t0)
        total = (num(b["cycles_u"]) + num(b["cycles_k"])) / t0
        u, k = num(r["cycles_u"]) / t, num(r["cycles_k"]) / t
        own = num(b["cycles_k"]) / t0 * speed         # its own kernel work shrinks with it
        seen, hidden = k - own, total - u - k
        per, f = num(r["period"]), num(r["freq"])
        if per > 0:
            n = (u if r["event"].endswith(":u") else u + k) / per if per < 1e12 else math.nan
        else:
            n = num(r["file_samples"]) / num(r["rec_s"]) / 1e9 if r["file_samples"] else math.nan
        out.append(dict(r, slowdown=1 - speed, taken=(seen + hidden) / total, hidden=hidden / total,
                        k=seen / n, x=hidden / n, hz=n * 1e9, ghz=total, per=per, f=f,
                        d=num(r["depth"])))
    return out


def pick(rows, **kw):
    return [r for r in rows if all(r[c] == v for c, v in kw.items())]


def cov_rates(data):
    """Events per cycle of each program, from all its unprofiled runs."""
    acc = defaultdict(lambda: defaultdict(list))
    for rows in data.values():
        for r in rows:
            if r["valid"] == "1" and r["config"] in ("none", "none2"):
                cyc = num(r["cycles"]) if num(r.get("rps")) > 0 else num(r["cycles_u"]) + num(r["cycles_k"])
                for c in COV:
                    acc[r["workload"]][c].append(num(r[c]) / cyc)
    return {w: {c: mean(v) for c, v in d.items()} for w, d in acc.items()}


# ---------------------------------------------------------------- the model

def fit(pts, cov):
    """Least squares on relative errors: a grid over h and r0, linear in the rest."""
    c, d, k, x = (np.array([p[n] for p in pts], float) for n in ("c", "d", "k", "x"))
    r = np.array([p["r"][cov] if cov else 0. for p in pts])
    best = None
    for r0 in ([0, 1e-6, 3e-6, 1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2] if cov else [1.]):
        for h in np.geomspace(1, 1e7, 57):
            g = c * (r + r0) / (c * (r + r0) + h)
            A = np.column_stack([np.ones_like(g), g]) / k[:, None]
            B = np.column_stack([np.ones_like(g), g, d]) / x[:, None]
            pk = np.linalg.lstsq(A, np.ones_like(k), rcond=None)[0]
            px = np.linalg.lstsq(B, np.ones_like(x), rcond=None)[0]
            e = ((A @ pk - 1) ** 2).sum() + ((B @ px - 1) ** 2).sum()
            if best is None or e < best[0] - 1e-12:
                best = e, h, r0, *pk, *px
    _, h, r0, k0, k1, x0, x1, m = best
    return dict(h=h, r0=r0, k0=k0, k1=k1, x0=x0, x1=x1, m=m, cov=cov)


def kx(M, c, d, r):
    e = c * ((r[M["cov"]] if M["cov"] else 0) + M["r0"])
    g = e / (e + M["h"])
    return M["k0"] + M["k1"] * g, M["x0"] + M["x1"] * g + M["m"] * d


def taken(M, c, d, r):
    k, x = kx(M, c, d, r)
    return min(1, (k + x) / (c + x))


def choose(pts):
    """The covariate with the least leave-one-program-out error on these points."""
    err = {}
    for cov in (None,) + COV:
        e = []
        for prog in sorted({p["w"] for p in pts}):
            M = fit([p for p in pts if p["w"] != prog], cov)
            e += [abs(taken(M, p["c"], p["d"], p["r"]) / p["y"] - 1) for p in pts if p["w"] == prog]
        err[cov] = 100 * float(np.mean(e))
    return min(err, key=err.get), err


def rivals():
    def constant(tr):
        k = np.mean([p["k"] for p in tr])
        b = np.polyfit([p["d"] for p in tr], [p["x"] for p in tr], 1)
        return lambda p: min(1, (k + np.polyval(b, p["d"])) / (p["c"] + np.polyval(b, p["d"])))

    def linear(tr):
        y = np.array([p["y"] for p in tr])
        A = np.array([[1 / p["c"], p["d"] / p["c"]] for p in tr]) / y[:, None]
        b = np.linalg.lstsq(A, np.ones_like(y), rcond=None)[0]
        return lambda p: (b[0] + b[1] * p["d"]) / p["c"]

    def power(tr):
        A = np.array([[1, -math.log(p["c"]), math.log1p(p["d"])] for p in tr])
        b = np.linalg.lstsq(A, np.log([p["y"] for p in tr]), rcond=None)[0]
        return lambda p: math.exp(b @ [1, -math.log(p["c"]), math.log1p(p["d"])])
    return dict(constant=constant, linear=linear, power=power)


def model(W, rates, out, quick):
    pts = []
    for exp, keep in (("rate", lambda r: True),
                      ("depth", lambda r: num(r["pad"]) == 0 and r["config"] == "c100K")):
        cells = defaultdict(list)
        for r in W.get(exp, []):
            if r["per"] > 0 and r["per"] <= FIT_MAX and keep(r) and r["ghes"] != "off" and r["mitigations"] != "off":
                cells[r["workload"], r["per"]].append(r)
        for (w, c), g in cells.items():
            pts.append(dict(w=w, c=c, d=g[0]["d"], r=rates[w], y=mean(r["taken"] for r in g),
                            **{n: mean(r[n] for r in g) for n in "kx"}))
    if len(pts) < 10:
        return None
    cov, err = choose(pts)
    M = fit(pts, cov)
    out.update({f"model_{n}": M[n] for n in ("k0", "k1", "x0", "x1", "m", "h", "r0")})
    out.update({f"lopo_{c or 'none'}": v for c, v in err.items()})
    print(f"  model: covariate {cov}; {len(pts)} points, {len({p['w'] for p in pts})} programs")
    if quick:
        return M
    progs = sorted({p["w"] for p in pts})
    folds = [([p for p in pts if p["w"] != w], [p for p in pts if p["w"] == w]) for w in progs]
    e, picked = [], Counter()
    for tr, te in folds:
        c, _ = choose(tr)          # the left-out program has no say in the covariate
        picked[c] += 1
        m = fit(tr, c)
        e += [abs(taken(m, p["c"], p["d"], p["r"]) / p["y"] - 1) for p in te]
    out["lopo_proposed"] = 100 * float(np.mean(e))
    print(f"  covariate chosen inside the folds: {dict(picked)}")
    for name, build in rivals().items():
        e = []
        for tr, te in folds:
            f = build(tr)
            e += [abs(f(p) / p["y"] - 1) for p in te]
        out[f"lopo_{name}"] = 100 * float(np.mean(e))
    return M


# ---------------------------------------------------------------- the numbers

def boot_ci(rows, col, draws=4000):
    by = defaultdict(list)
    for r in rows:
        by[r["boot_id"]].append(r[col])
    g, rng = [np.array(v) for v in by.values()], np.random.default_rng(7)
    means = [np.mean([rng.choice(g[j], len(g[j])).mean() for j in rng.integers(0, len(g), len(g))])
             for _ in range(draws)]
    return float(np.mean([v.mean() for v in g])), *map(float, np.percentile(means, [2.5, 97.5]))


def usual_rate(rows):
    """The extra rule for runs without a window: at least 80% of the config's usual sample rate."""
    med = defaultdict(list)
    for r in rows:
        if r["valid"] == "1" and num(r["rec_s"]) > 0:
            med[r["workload"], r["load"], r["config"]].append(num(r["file_samples"]) / num(r["rec_s"]))
    keep = []
    for r in rows:
        v = med.get((r["workload"], r["load"], r["config"]))
        if v and r["valid"] == "1" and num(r["file_samples"]) / num(r["rec_s"]) < .8 * np.median(v):
            continue
        keep.append(r)
    return keep, len(rows) - len(keep)


def numbers(data, out, quick):
    W = {n: windows(rows) for n, rows in data.items()
         if n not in ("stopwatch", "heldout", "heldout_fp", "services", "loadcurve", "scope")}
    rates = cov_rates(data)

    traced = [r for r in W.get("nmi", []) if r["nmi_ns_mean"]]
    fits = []
    for b in sorted({(r["boot_id"], r["block"]) for r in traced}):
        g = [r for r in traced if (r["boot_id"], r["block"]) == b]
        if len(g) >= 3:
            fits.append(np.polyfit([r["x"] / r["ghz"] for r in g], [num(r["nmi_ns_mean"]) for r in g], 1))
    if fits:
        out["nmi_slope"], out["nmi_offset_ns"] = map(float, np.mean(fits, axis=0))

    M = model(W, rates, out, quick)

    for r in {r["config"] for r in pick(W.get("rate", []), workload="chase_d4_1024k")} - {"none2"}:
        g = pick(W["rate"], workload="chase_d4_1024k", config=r)
        out[f"rate_{r}_slowdown"] = 100 * mean(v["slowdown"] for v in g)
        out[f"rate_{r}_taken"] = 100 * mean(v["taken"] for v in g)
        if M:
            out[f"rate_{r}_predicted"] = 100 * taken(M, g[0]["per"], 4, rates["chase_d4_1024k"])

    if "stopwatch" in data:
        rows, dropped = usual_rate(data["stopwatch"])
        base = {r["gid"]: num(r["seconds"]) for r in rows if r["config"] == "none" and r["valid"] == "1"}
        diffs = {}
        for w in ("chase_d4_1024k", "chase_d64_1024k"):
            for c in ("c20M", "c2M", "c1M", "c500K", "c100K"):
                clock = [1 - base[r["gid"]] / num(r["seconds"]) for r in pick(rows, workload=w, config=c, valid="1")]
                counters = [r["slowdown"] for e in ("rate", "replicate", "nmi")
                            for r in pick(W.get(e, []), workload=w, config=c, ghes="on", mitigations="on")]
                if clock and counters:
                    diffs[w, c] = 100 * (mean(clock) - mean(counters))
        out["stopwatch_max_diff_pt"] = max(map(abs, diffs.values()))
        print(f"  stopwatch: {dropped} runs under 80% of their usual rate; clock - counters (points): "
              + ", ".join(f"{w.split('_')[1]} {c} {v:+.3f}" for (w, c), v in diffs.items()))

    for c in sorted({r["per"] for r in W.get("selfsample", []) if r["per"] > 0}):
        a = [r for r in W["selfsample"] if r["per"] == c and r["event"] == "cycles"]
        b = [r for r in W["selfsample"] if r["per"] == c and r["event"] == "cycles:u"]
        s = mean(r["k"] for r in a) + mean(r["x"] for r in a)
        out[f"selfsample_c{c:.0f}_cycles"] = 100 * mean(r["taken"] for r in a)
        out[f"selfsample_c{c:.0f}_user"] = 100 * mean(r["taken"] for r in b)
        out[f"selfsample_c{c:.0f}_user_predicted"] = 100 * s / (c + s)

    for pad in ("0", "512"):
        g = [r for r in W.get("depth", []) if r["pad"] == pad and r["config"] == "c100K"]
        if g:
            out[f"frame_cost_{pad}"] = float(np.polyfit([r["d"] for r in g], [r["x"] for r in g], 1)[0])
            for d in (1, 120):
                if pad == "0":
                    out[f"uncounted_share_d{d}"] = 100 * mean(r["hidden"] / r["taken"] for r in g if r["d"] == d)

    offset = mean(num(r["mean_depth"]) - num(r["depth"]) for r in data.get("stopwatch", [])
                  if r["valid"] == "1" and r["mean_depth"])
    offset = offset if math.isfinite(offset) else 3.
    print(f"  frames perf records beyond the workload's own depth: {offset:.2f}")

    if "heldout" in data and M:
        rows, dropped = usual_rate(data["heldout"])
        base = {r["gid"]: r for r in rows if r["config"] == "none" and r["valid"] == "1"}
        cells = defaultdict(list)
        for r in rows:
            b = base.get(r["gid"])
            if r["valid"] == "1" and num(r["period"]) > 0 and b:
                t, t0 = num(r["seconds"]), num(b["seconds"])
                ghz = (num(b["cycles_u"]) + num(b["cycles_k"])) / t0
                cells[r["workload"], num(r["period"])].append(
                    (1 - (num(r["cycles_u"]) + num(b["cycles_k"])) / (t * ghz), num(r["mean_depth"])))
        err = {}
        for (w, c), g in cells.items():
            got = mean(v for v, _ in g)
            err[w, c] = abs(taken(M, c, max(0, mean(d for _, d in g) - offset), rates[w]) - got), got
        new = [v for (w, _), v in err.items() if w != "xz"]
        out["heldout_error"] = 100 * sum(e for e, _ in new) / sum(g for _, g in new)
        out["heldout_error_with_old_xz"] = 100 * sum(e for e, _ in err.values()) / sum(g for _, g in err.values())
        print(f"  heldout: {dropped} runs under 80% of their usual rate")

    fixed = math.nan
    if W.get("freqmode"):
        by = defaultdict(dict)
        for r in W["freqmode"]:
            by[r["gid"]][r["config"]] = r
        fixed = mean(g["perf_10"]["taken"] - g["c21M"]["taken"] * g["perf_10"]["hz"] / g["c21M"]["hz"]
                     for g in by.values() if {"perf_10", "c21M"} <= set(g))
        out["fixed_F"] = 100 * fixed

    if "services" in data and M:
        rows, dropped = usual_rate(data["services"])
        print(f"  services: {dropped} runs under 80% of their usual rate")
        base = {r["gid"]: num(r["rps"]) for r in rows if r["config"] == "none" and r["valid"] == "1"}
        for s in sorted({r["workload"] for r in rows}):
            d = mean(num(r["mean_depth"]) for r in pick(rows, workload=s, valid="1")) - offset
            for hz in (99, 999, 4999):
                g = pick(rows, workload=s, load="sat", config=f"perf_{hz}", valid="1")
                f = mean(v["ghz"] for v in W["rate"]) * 1e9
                k, x = kx(M, f / hz, max(0, d), rates[s])
                out[f"svc_{s}_{hz}_loss"] = 100 * mean(1 - num(r["rps"]) / base[r["gid"]] for r in g if r["gid"] in base)
                out[f"svc_{s}_{hz}_predicted"] = 100 * (hz * (k + x) / f + (fixed if fixed == fixed else 0))

    rep = W.get("replicate", [])
    for w, n in (("chase_d4_1024k", "d4"), ("chase_d64_1024k", "d64")):
        for c in ("c100K", "c500K", "c20M"):
            for ghes in ("on", "off"):
                g = pick(rep, workload=w, config=c, ghes=ghes, mitigations="on")
                if g:
                    out[f"ghes_{n}_{c}_{ghes}_slowdown"] = 100 * mean(r["slowdown"] for r in g)
                    out[f"ghes_{n}_{c}_{ghes}_k"] = mean(r["k"] for r in g)
                    out[f"ghes_{n}_{c}_{ghes}_x"] = mean(r["x"] for r in g)
    g = pick(rep, workload="chase_d4_1024k", config="c100K", ghes="on", mitigations="on")
    if len({r["boot_id"] for r in g}) >= 5:
        for n, v in zip(("mean", "lo", "hi"), boot_ci(g, "slowdown")):
            out[f"boots9_{n}"] = 100 * v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session")
    ap.add_argument("--published", action="store_true", help="compare with the README's numbers for results/main")
    ap.add_argument("--quick", action="store_true", help="skip the slow nested cross-validation")
    a = ap.parse_args()
    root = Path(a.session)
    data = {p.stem: load(p) for p in sorted(root.glob("*.csv"))}
    if not data:
        sys.exit(f"no CSV files in {root}")
    out = {}
    raw_checks(data, out)
    service_checks(data)
    print("== Recomputed ==")
    numbers(data, out, a.quick)
    wrong = 0
    for key, v in out.items():
        line = f"  {key:36s} {v:14.6g}"
        if a.published and key in PUBLISHED:
            want, tol = PUBLISHED[key]
            ok = abs(v - want) <= tol * (1 + 1e-6) + 1e-12
            wrong += not ok
            line += f"   published {want:<10g} {'ok' if ok else 'DIFFERS'}"
        print(line)
    if a.published:
        missing = [k for k in PUBLISHED if k not in out]
        print(f"\n{wrong} of {len(PUBLISHED)} published numbers differ by more than rounding"
              + (f"; not recomputed: {', '.join(missing)}" if missing else ""))
        sys.exit(bool(wrong or missing))


if __name__ == "__main__":
    main()
