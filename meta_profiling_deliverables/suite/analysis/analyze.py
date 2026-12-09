#!/usr/bin/env python3
"""Analyse a results session: every *.jsonl in SESSION_DIR.

  python3 analysis/analyze.py results/<session>
  -> results/<session>/report.md, tables/*.csv, figures/*.pdf

Each section implements the pre-specified test for one hypothesis (see
README "Hypotheses and tests"). Only rows with status == "ok" are used:
windows with multiplexed counters, failed requests, or non-zero exit codes
are counted in the data-quality table and then excluded.
"""
import argparse
import glob
import json
import os
import sys
import traceback

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mp import stats as S  # noqa: E402

REF = "perf_c100k_g"          # reference config: perf record -e cycles -c 100000 -g
JULY = "perf_c100k_g_k"       # July campaign: cycles:k
JULY_CYCLES_PER_S = 2.1688e6 / 5.0   # July bpftrace-ruler H1 mean, per second


# =========================================================================
# helpers
# =========================================================================

def load(session):
    rows = []
    for path in sorted(glob.glob(os.path.join(session, "*.jsonl"))):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    if not rows:
        raise SystemExit(f"no *.jsonl rows in {session}")
    return pd.DataFrame(rows)


def fnum(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    x = float(x)
    a = abs(x)
    if a >= 1e9:
        return f"{x/1e9:.{d}f} G"
    if a >= 1e6:
        return f"{x/1e6:.{d}f} M"
    if a >= 1e4:
        return f"{x/1e3:.{d}f} K"
    if a >= 100:
        return f"{x:.0f}"
    return f"{x:.{d}f}"


def fp(p):
    if p is None or not np.isfinite(p):
        return "-"
    return "<1e-15" if p < 1e-15 else f"{p:.2g}"


def fci(lo, hi, d=2, pct=False):
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return "-"
    s = "%" if pct else ""
    return f"[{lo:.{d}f}, {hi:.{d}f}]{s}"


class Report:
    def __init__(self, out_dir):
        self.lines, self.out_dir = [], out_dir
        os.makedirs(os.path.join(out_dir, "tables"), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "figures"), exist_ok=True)

    def h(self, text, level=2):
        self.lines += ["", "#" * level + " " + text, ""]

    def p(self, text=""):
        self.lines.append(text)

    def table(self, df, name=None):
        if df is None or df.empty:
            self.p("_no data_")
            return
        if self.lines and self.lines[-1] != "":
            self.lines.append("")
        cols = list(df.columns)
        self.lines.append("| " + " | ".join(map(str, cols)) + " |")
        self.lines.append("|" + "|".join("---" for _ in cols) + "|")
        for _, r in df.iterrows():
            self.lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
        self.lines.append("")
        if name:
            df.to_csv(os.path.join(self.out_dir, "tables", f"{name}.csv"), index=False)

    def save(self):
        path = os.path.join(self.out_dir, "report.md")
        with open(path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
        return path


def col(df, name):
    return df[name] if name in df.columns else pd.Series(np.nan, index=df.index)


def paired_vs_baseline(df, metric, by=("workload", "ruler"), base_profiler="none"):
    """% change of `metric` for every profiled trial vs the unprofiled trial
    of the same block and the same `by` keys (randomized complete blocks)."""
    if metric not in df.columns:
        return pd.DataFrame()
    keys = ["experiment", "block", *by]
    base = df[df.profiler == base_profiler][keys + [metric]].rename(columns={metric: "base"})
    x = df[df.profiler != base_profiler]
    m = x.merge(base, on=keys, how="inner")
    m = m[np.isfinite(m[metric]) & (m["base"] > 0)]
    m["pct"] = (m[metric] - m["base"]) / m["base"] * 100.0
    m["delta"] = m[metric] - m["base"]
    return m


def slowdown_table(pairs, margins=(1.0, 0.5)):
    rows = []
    for (w, p), g in pairs.groupby(["workload", "profiler"], sort=False):
        x = g["pct"].values
        lo, hi = S.boot_ci(x)
        r = {"workload": w, "profiler": p, "n": len(x), "_lo": lo, "_hi": hi,
             "mean %": f"{x.mean():+.3f}",
             "95% CI": fci(lo, hi, 3, True), "median %": f"{np.median(x):+.3f}"}
        for d in margins:
            pv, clo, chi = S.tost_one_sample(x, d)
            r[f"TOST p (+/-{d}%)"] = fp(pv)
            r["_p%.1f" % d] = pv
        r["_mean"] = x.mean()
        rows.append(r)
    t = pd.DataFrame(rows)
    if not t.empty:
        rej = S.holm(t["_p1.0"].values)
        t["negligible at 1% (Holm)"] = ["yes" if v else "no" for v in rej]
    return t


def public(t):
    return t[[c for c in t.columns if not c.startswith("_")]] if not t.empty else t


# palette (validated categorical set; see paper/scripts/make_figures.py)
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e6e6", "axes.axisbelow": True,
                         "pdf.fonttype": 42, "savefig.bbox": "tight"})
    return plt


# =========================================================================
# sections
# =========================================================================

def section_quality(R, raw):
    R.h("Data quality")
    rows = []
    for e, g in raw.groupby("experiment"):
        mux = (col(g, "wl_multiplexed").fillna("").astype(str).str.len() > 0) | \
              (col(g, "pr_multiplexed").fillna("").astype(str).str.len() > 0)
        thr = col(g, "throttled_sysctl").fillna(0).astype(float) > 0
        rows.append({"experiment": e, "rows": len(g), "ok": int((g.status == "ok").sum()),
                     "flagged": int((g.status == "flagged").sum()),
                     "error": int((g.status == "error").sum()),
                     "multiplexed windows": int(mux.sum()),
                     "kernel lowered sample rate": int(thr.sum())})
    R.table(pd.DataFrame(rows), "quality")
    errs = raw[raw.status == "error"]
    if not errs.empty:
        R.p("Most frequent errors:")
        for msg, n in col(errs, "error").value_counts().head(5).items():
            R.p(f"- ({n}x) `{str(msg)[:160]}`")


def section_e0(R, df):
    e0 = df[df.experiment == "E0"]
    if e0.empty:
        return
    R.h("E0 - Ruler audit")

    nf = e0[e0.part.isin(["noise_cpu", "noise_pid"])]
    if not nf.empty:
        R.h("Noise floor of the counting ruler (3 s, nothing to count)", 3)
        rows = []
        for part, g in nf.groupby("part"):
            for m in ("pr_cycles", "pr_instructions", "pr_context_switches"):
                if m in g:
                    x = g[m].dropna()
                    rows.append({"target": part, "metric": m[3:], "n": len(x),
                                 "mean": fnum(x.mean()), "p95": fnum(x.quantile(.95)),
                                 "max": fnum(x.max())})
        R.table(pd.DataFrame(rows), "e0_noise_floor")
        R.p("Any profiler-side difference smaller than the noise-floor p95 is below "
            "the ruler's resolution.")

    det = e0[(e0.part.str.contains("ruler_perturb")) & (e0.ruler == "perfstat")]
    if "wl_instructions_u" in det:
        R.h("Constant-work check (user instructions should not vary)", 3)
        rows = []
        for w, g in det.groupby("workload"):
            x = g["wl_instructions_u"].dropna()
            rows.append({"workload": w, "n": len(x), "mean": fnum(x.mean(), 4),
                         "CV %": f"{x.std(ddof=1)/x.mean()*100:.4f}"})
        R.table(pd.DataFrame(rows), "e0_determinism")

    rp = e0[e0.part.str.contains("ruler_perturb")]
    if not rp.empty and "app_elapsed_ns" in rp:
        R.h("Does the ruler slow the workload? (wall time vs. no ruler)", 3)
        base = rp[rp.ruler == "none"][["block", "workload", "app_elapsed_ns"]].rename(
            columns={"app_elapsed_ns": "base"})
        m = rp[rp.ruler != "none"].merge(base, on=["block", "workload"])
        m["pct"] = (m.app_elapsed_ns - m.base) / m.base * 100
        rows = []
        for (w, r), g in m.groupby(["workload", "ruler"]):
            x = g.pct.values
            lo, hi = S.boot_ci(x)
            pv, _, _ = S.tost_one_sample(x, 0.5)
            rows.append({"workload": w, "ruler": r, "n": len(x), "mean %": f"{x.mean():+.3f}",
                         "95% CI": fci(lo, hi, 3, True), "TOST p (+/-0.5%)": fp(pv)})
        R.table(pd.DataFrame(rows), "e0_ruler_perturbation")
        R.p("Expected: `perfstat` equivalent to no ruler; `perfstat+bpftrace` (the July "
            "ruler) measurably slower, because its overflow NMIs fire on every CPU.")

    cp = e0[e0.part.str.contains("coupling")]
    if not cp.empty and "prof_samples" in cp:
        R.h("Ruler-to-profiler coupling (samples delivered to perf record, cycles:k)", 3)
        a = cp[cp.ruler == "perfstat"][["block", "profiler", "prof_samples", "pr_cycles"]]
        b = cp[cp.ruler == "perfstat+bpftrace"][["block", "profiler", "prof_samples",
                                                 "pr_cycles"] + (["bt_cycles"] if "bt_cycles" in cp else [])]
        m = a.merge(b, on=["block", "profiler"], suffixes=("_clean", "_bt"))
        rows = []
        for p, g in m.groupby("profiler"):
            d = (g.prof_samples_bt - g.prof_samples_clean) / g.prof_samples_clean * 100
            lo, hi = S.boot_ci(d.values)
            r = {"profiler": p, "n": len(g), "samples (clean)": fnum(g.prof_samples_clean.mean()),
                 "samples (bpftrace armed)": fnum(g.prof_samples_bt.mean()),
                 "extra samples %": f"{d.mean():+.2f}", "95% CI": fci(lo, hi, 2, True),
                 "Wilcoxon p": fp(S.wilcoxon_p(d.values))}
            if "bt_cycles" in g:
                err = (g.bt_cycles - g.pr_cycles_bt) / g.pr_cycles_bt * 100
                r["bpftrace vs perf stat cycles, mean err %"] = f"{err.mean():+.1f}"
                r["bpftrace |err| p95 %"] = f"{err.abs().quantile(.95):.1f}"
            rows.append(r)
        R.table(pd.DataFrame(rows), "e0_coupling")


def section_h1(R, df):
    e1 = df[(df.experiment == "E1") & df.part.str.contains("H1")]
    if e1.empty:
        return
    R.h("E1/H1 - Is the profiler's absolute cost constant across workloads?")
    rows, groups, per_sample = [], {}, {}
    for cfg in (REF, JULY):
        g = e1[e1.profiler == cfg].copy()
        if g.empty:
            continue
        g["pr_cps"] = g.pr_cycles / g.pr_window_s
        g["per_sample"] = g.pr_cycles / g.prof_samples.replace(0, np.nan)
        for w, gg in g.groupby("workload"):
            x = gg.pr_cps.dropna().values
            lo, hi = S.boot_ci(x)
            rows.append({"config": cfg, "workload": w, "n": len(x),
                         "profiler cycles/s": fnum(x.mean()), "95% CI": f"[{fnum(lo)}, {fnum(hi)}]",
                         "samples/s": fnum((gg.prof_samples / gg.pr_window_s).mean()),
                         "cycles/sample": fnum(gg.per_sample.mean())})
            if cfg == REF:
                groups[w] = x
                per_sample[w] = gg.per_sample.dropna().values
    R.table(pd.DataFrame(rows), "h1_profiler_cost")
    if len(groups) >= 2:
        F, d1, d2, p = S.welch_anova(groups.values())
        Fs, _, _, ps = S.welch_anova(per_sample.values())
        R.p(f"Welch ANOVA, profiler cycles/s at `{REF}`: F({d1:.0f}, {d2:.1f}) = {F:.2f}, "
            f"p = {fp(p)}.  Per-sample cost: F = {Fs:.2f}, p = {fp(ps)}.")
        names = list(groups)
        prs = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                pv, lo, hi = S.tost_two_sample(groups[names[i]], groups[names[j]], 0.10)
                pvs, los, his = S.tost_two_sample(per_sample[names[i]], per_sample[names[j]], 0.10)
                prs.append({"pair": f"{names[i]} vs {names[j]}",
                            "cycles/s: 90% CI of diff": fci(lo, hi, 1, True), "TOST p": pv,
                            "cycles/sample: 90% CI": fci(los, his, 1, True), "TOST p (per sample)": pvs})
        t = pd.DataFrame(prs)
        t["equivalent +/-10% (Holm)"] = ["yes" if r else "no" for r in S.holm(t["TOST p"].values)]
        t["per-sample equivalent (Holm)"] = ["yes" if r else "no"
                                            for r in S.holm(t["TOST p (per sample)"].values)]
        t["TOST p"] = t["TOST p"].map(fp)
        t["TOST p (per sample)"] = t["TOST p (per sample)"].map(fp)
        R.table(t, "h1_pairwise_tost")
        all_eq = (t["equivalent +/-10% (Holm)"] == "yes").all()
        ps_eq = (t["per-sample equivalent (Holm)"] == "yes").all()
        R.p(f"**H1 verdict:** absolute cost equivalent (+/-10%) for every workload pair: "
            f"{'SUPPORTED' if all_eq else 'REJECTED'}. "
            f"Cost per delivered sample constant: {'SUPPORTED' if ps_eq else 'REJECTED'}.")


def section_h2(R, df, figs):
    e1 = df[df.experiment == "E1"]
    base = e1[(e1.profiler == "none") & (e1.workload == "ptrchase")]
    sweeps = {"period (-c)": e1[e1.part.str.contains("H2") & ~e1.part.str.contains("H2F")
                                 & (e1.workload == "ptrchase")],
              "frequency (-F)": e1[e1.part.str.contains("H2F")]}
    if all(s.empty for s in sweeps.values()):
        return
    R.h("E1/H2 - Does profiler cost scale linearly with sampling rate?")
    base_cps = (base.wl_cycles / base.wl_wall_s).mean() if not base.empty else 2.1e9
    plot = {}
    for label, s in sweeps.items():
        s = s[s.prof_mode.isin(["c", "F"])].copy()
        if s.empty:
            continue
        s["req_rate"] = np.where(s.prof_mode == "c", base_cps / s.prof_value, s.prof_value)
        s["deliv_rate"] = s.prof_samples / s.wl_wall_s
        s["pr_cps"] = s.pr_cycles / s.pr_window_s
        pairs = paired_vs_baseline(pd.concat([s, base]), "wl_cycles")
        rows = []
        for v, g in s.groupby("prof_value"):
            sl = pairs[pairs.prof_value == v]["pct"]
            lo, hi = S.boot_ci(g.pr_cps.values)
            rows.append({"setting": f"{'-c' if g.prof_mode.iloc[0]=='c' else '-F'} {int(v)}",
                         "requested samples/s": fnum(g.req_rate.mean()),
                         "delivered samples/s": fnum(g.deliv_rate.mean()),
                         "throttled %": f"{(g.prof_throttle.fillna(0) > 0).mean()*100:.0f}",
                         "profiler cycles/s": fnum(g.pr_cps.mean()), "95% CI": f"[{fnum(lo)}, {fnum(hi)}]",
                         "workload slowdown %": f"{sl.mean():+.3f}" if len(sl) else "-",
                         "_req": g.req_rate.mean(), "_cps": g.pr_cps.mean(),
                         "_del": g.deliv_rate.mean(), "_slow": sl.mean() if len(sl) else np.nan})
        t = pd.DataFrame(rows).sort_values("_req")
        R.h(f"Sweep over sampling {label}, workload ptrchase", 3)
        R.table(public(t), f"h2_{'period' if 'c)' in label else 'freq'}")
        r2, F, d1, d2, p = S.lack_of_fit(s.req_rate.values, s.pr_cps.values)
        ok = (t._req > 0) & (t._cps > 0)
        el = np.polyfit(np.log10(t._req[ok]), np.log10(t._cps[ok]), 1)[0] if ok.sum() >= 2 else np.nan
        d_ok = np.isfinite(s.deliv_rate) & np.isfinite(s.pr_cps)
        r2d = (np.corrcoef(s.deliv_rate[d_ok], s.pr_cps[d_ok])[0, 1] ** 2) if d_ok.sum() > 2 else np.nan
        R.p(f"Linear in requested rate: R^2 = {r2:.3f}; lack-of-fit F({d1}, {d2}) = {F:.1f}, "
            f"p = {fp(p)}. Elasticity (log-log slope) = {el:.2f}. "
            f"Linear in **delivered** samples/s: R^2 = {r2d:.3f}.")
        R.p(f"**H2 verdict ({label}):** linear scaling in the requested rate "
            f"{'REJECTED' if p < 0.05 else 'not rejected'}.")
        plot[label] = t
    figs["h2"] = plot


def section_h3(R, df):
    e1 = df[(df.experiment == "E1")]
    h3 = e1[e1.part.str.contains("H3") | (e1.profiler == "none")]
    if not (e1.part.str.contains("H3")).any():
        return
    R.h("E1/H3 - How much of the total cost is call-graph recording (-g)?")
    R.p("Total cost per window = extra workload cycles (vs. the unprofiled run in the "
        "same block) + profiler-process cycles. The July ruler saw only the second term.")
    rows = []
    for w in sorted(h3.workload.unique()):
        g = h3[h3.workload == w]
        base = g[g.profiler == "none"][["block", "wl_cycles"]].rename(columns={"wl_cycles": "b"})
        for off_id, on_id in (("perf_c100k", "perf_c100k_g"), ("perf_F99", "perf_F99_g")):
            off = g[g.profiler == off_id][["block", "wl_cycles", "pr_cycles"]]
            on = g[g.profiler == on_id][["block", "wl_cycles", "pr_cycles"]]
            m = off.merge(on, on="block", suffixes=("_off", "_on")).merge(base, on="block")
            if len(m) < 3:
                continue
            tot_on = (m.wl_cycles_on - m.b) + m.pr_cycles_on
            tot_off = (m.wl_cycles_off - m.b) + m.pr_cycles_off
            share = (tot_on.mean() - tot_off.mean()) / tot_on.mean() * 100
            lo, hi = S.boot_ratio_ci((tot_on - tot_off).values, tot_on.values)
            pr_share = (m.pr_cycles_on.mean() - m.pr_cycles_off.mean()) / m.pr_cycles_on.mean() * 100
            wl_part = ((m.wl_cycles_on - m.wl_cycles_off).mean()
                       / (tot_on.mean() - tot_off.mean()) * 100)
            rows.append({"workload": w, "rate": off_id.split("_")[1], "n": len(m),
                         "total with -g": fnum(tot_on.mean()), "total without": fnum(tot_off.mean()),
                         "-g share of total %": f"{share:.1f}", "95% CI": fci(lo * 100, hi * 100, 1, True),
                         "of which on workload CPU %": f"{wl_part:.0f}",
                         "-g share, profiler process only %": f"{pr_share:.1f}",
                         "Wilcoxon p": fp(S.wilcoxon_p((tot_on - tot_off).values)),
                         "_lo": lo * 100})
    t = pd.DataFrame(rows)
    R.table(public(t), "h3_callgraph_share")
    if not t.empty:
        prim = t[t.rate == "c100k"]
        sup = len(prim) > 0 and (prim._lo >= 50).all()
        R.p(f"**H3 verdict (primary cells, -c 100000):** -g is at least half of total cost "
            f"(95% CI lower bound >= 50% for every workload): "
            f"{'SUPPORTED' if sup else 'NOT SUPPORTED'}. The F99 cells are descriptive: at "
            f"99 samples/s the total cost is close to the run-to-run noise, so its share is "
            f"not estimable with a tight interval.")


def section_e2(R, df, figs):
    e2 = df[df.experiment == "E2"]
    if e2.empty:
        return
    R.h("E2 - Deployment configurations and eBPF profilers (H4 on synthetic workloads)")
    pairs = paired_vs_baseline(e2, "wl_task_clock_ms")
    t = slowdown_table(pairs)
    if t.empty:
        R.p("_no paired data_")
        return
    extra = []
    for (w, p), g in pairs.groupby(["workload", "profiler"], sort=False):
        samples = g.prof_samples.replace(0, np.nan)
        cyc_pairs = paired_vs_baseline(e2[(e2.workload == w) & e2.profiler.isin(["none", p])],
                                       "wl_cycles")
        wl_extra = cyc_pairs["delta"].mean() if not cyc_pairs.empty else np.nan
        extra.append({"workload": w, "profiler": p,
                      "samples": fnum(g.prof_samples.mean()),
                      "profiler cycles/s": fnum((g.pr_cycles / g.pr_window_s).mean()),
                      "total cycles/sample": fnum((wl_extra + g.pr_cycles.mean()) / samples.mean())})
    t = t.merge(pd.DataFrame(extra), on=["workload", "profiler"]).sort_values(
        ["workload", "profiler"], kind="stable")
    R.p("Workload slowdown = % change in the workload's CPU time (task-clock) for identical "
        "work, paired with the unprofiled run in the same block.")
    R.table(public(t), "e2_deployment")
    figs["e2"] = t


def section_e3(R, df, figs):
    e3 = df[df.experiment == "E3"].copy()
    if e3.empty:
        return
    R.h("E3/H4 - Go API: is profiling negligible for a production-style service?")
    e3["cyc_per_req"] = e3.wl_cycles / e3.wl_work
    out = []
    for metric, label in (("cyc_per_req", "API cycles/request"),
                          ("app_lat_p50_ms", "p50 latency"), ("app_lat_p99_ms", "p99 latency")):
        pairs = paired_vs_baseline(e3, metric, by=("workload", "ruler"))
        if pairs.empty:
            continue
        for (w, p), g in pairs.groupby(["workload", "profiler"], sort=False):
            x = g.pct.values
            lo, hi = S.boot_ci(x)
            pv, _, _ = S.tost_one_sample(x, 1.0) if metric == "cyc_per_req" else (np.nan,) * 3
            out.append({"load": w.replace("goapi_", ""), "profiler": p, "metric": label,
                        "n": len(x), "mean change %": f"{x.mean():+.3f}",
                        "95% CI": fci(lo, hi, 3, True), "TOST p (+/-1%)": fp(pv), "_p": pv})
    t = pd.DataFrame(out)
    if not t.empty:
        order = {"low": 0, "mid": 1, "sat": 2}
        t = t.assign(_o=t.load.map(order).fillna(9)).sort_values(
            ["metric", "_o", "profiler"], kind="stable").reset_index(drop=True)
        cyc = t["metric"] == "API cycles/request"
        rej = S.holm(t.loc[cyc, "_p"].values)
        t["negligible (Holm)"] = "-"
        t.loc[cyc, "negligible (Holm)"] = ["yes" if r else "no" for r in rej]
    R.table(public(t), "e3_goapi")
    prof = e3[e3.profiler != "none"]
    if not prof.empty:
        pc = (prof.groupby(["workload", "profiler"])
              .apply(lambda g: (g.pr_cycles / g.wl_work).mean(), include_groups=False)
              .reset_index(name="profiler cycles/request"))
        pc["profiler cycles/request"] = pc["profiler cycles/request"].map(fnum)
        R.p("Profiler-process cost per request (paid on the profiler's CPU):")
        R.table(pc, "e3_profiler_per_request")
    R.p("**H4 verdict:** read the `negligible (Holm)` column. A cell is negligible only "
        "if the 90% CI of the per-request cycle change lies inside +/-1%.")
    figs["e3"] = t


def section_e4(R, df):
    e4 = df[df.experiment == "E4"]
    if e4.empty:
        return
    R.h("E4 - Lifecycle cost of a 2-second profiling session")
    rows = []
    for (p, m), g in e4.groupby(["profiler", "target_mode"]):
        lo, hi = S.boot_ci(g.lc_cycles.dropna().values)
        rows.append({"profiler": p, "target": m, "n": len(g), "cycles": fnum(g.lc_cycles.mean()),
                     "95% CI": f"[{fnum(lo)}, {fnum(hi)}]",
                     "CPU time ms": fnum(col(g, "lc_task_clock_ms").mean()),
                     "wall s": f"{g.lc_wall_s.mean():.2f}",
                     "samples": fnum(col(g, "prof_samples").mean())})
    R.table(pd.DataFrame(rows), "e4_lifecycle")
    R.p("Subtract steady-state cost (E1/E2) x session length to isolate start-up and "
        "shutdown. System-wide (`all`) sessions pay /proc synthesis for every task.")


def section_e5(R, df):
    e5 = df[df.experiment == "E5"]
    if e5.empty:
        return
    R.h("E5 - Replication of the July lat_mem_rd campaign with the counting ruler")
    rows = []
    for p, g in e5[e5.profiler != "none"].groupby("profiler"):
        cps = (g.pr_cycles / g.pr_window_s).dropna()
        lo, hi = S.boot_ci(cps.values)
        rows.append({"profiler": p, "n": len(g), "profiler cycles/s": fnum(cps.mean()),
                     "95% CI": f"[{fnum(lo)}, {fnum(hi)}]",
                     "July (bpftrace ruler) cycles/s": fnum(JULY_CYCLES_PER_S) if p == JULY else "-"})
    R.table(pd.DataFrame(rows), "e5_replication")
    pairs = paired_vs_baseline(e5, "wl_cycles")
    if not pairs.empty:
        R.p("Workload-side change (invisible to the July ruler):")
        R.table(public(slowdown_table(pairs)), "e5_slowdown")


# =========================================================================
# figures
# =========================================================================

def figures(R, figs):
    plt = _plt()
    out = os.path.join(R.out_dir, "figures")
    if figs.get("h2"):
        fig, ax = plt.subplots(1, 3, figsize=(7.0, 2.0))
        for i, (label, t) in enumerate(figs["h2"].items()):
            c = C[i]
            ax[0].plot(t._req, t._cps / 1e6, "o-", color=c, label=label)
            ax[1].plot(t._req, t._del, "o-", color=c)
            ax[2].plot(t._del, t._slow, "o-", color=c)
        lim = max(max(t._req.max() for t in figs["h2"].values()), 1)
        ax[1].plot([1, lim], [1, lim], ls="--", color="#666666", lw=1)
        for a, xl, yl in ((ax[0], "requested samples/s", "profiler Mcycles/s"),
                          (ax[1], "requested samples/s", "delivered samples/s"),
                          (ax[2], "delivered samples/s", "workload slowdown %")):
            a.set_xscale("log")
            a.set_xlabel(xl)
            a.set_ylabel(yl)
        ax[1].set_yscale("log")
        ax[0].legend(frameon=False)
        fig.tight_layout()
        fig.savefig(os.path.join(out, "h2_scaling.pdf"))
        plt.close(fig)
    t = figs.get("e2")
    if t is not None and not t.empty:
        wls = list(dict.fromkeys(t.workload))
        profs = list(dict.fromkeys(t.profiler))
        fig, ax = plt.subplots(figsize=(3.6, 0.3 * len(profs) + 0.8))
        for i, w in enumerate(wls):
            s = t[t.workload == w].set_index("profiler").reindex(profs)
            y = np.arange(len(profs)) + (i - (len(wls) - 1) / 2) * 0.22
            ax.errorbar(s._mean.astype(float), y, xerr=[s._mean - s._lo, s._hi - s._mean],
                        fmt="o", color=C[i], label=w, ms=4, elinewidth=1, capsize=0)
        for d in (-1, 1):
            ax.axvline(d, ls="--", color="#191919", lw=0.8)
        ax.set_yticks(range(len(profs)))
        ax.set_yticklabels(profs)
        ax.set_xlabel("workload CPU-time change %")
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.18 - 0.3 / len(profs)),
                  ncol=len(wls))
        fig.savefig(os.path.join(out, "e2_slowdown.pdf"))
        plt.close(fig)


# =========================================================================

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--out", help="output dir (default: the session dir)")
    args = ap.parse_args()
    raw = load(args.session)
    R = Report(args.out or args.session)
    R.h("Meta-profiling results", 1)
    R.p(f"Session: `{os.path.abspath(args.session)}`  rows: {len(raw)}")
    if "simulated" in raw and raw["simulated"].fillna(0).any():
        R.p("")
        R.p("> **SIMULATED DATA (--dry-run).** These numbers come from a toy model and "
            "are not measurements. Do not report them.")
    for c in ("part", "profiler", "workload", "ruler"):
        if c in raw:
            raw[c] = raw[c].fillna("")
    df = raw[raw.status == "ok"].copy()
    figs = {}
    section_quality(R, raw)
    for fn in (section_e0, section_h1, section_h2, section_h3, section_e2, section_e3,
               section_e4, section_e5):
        try:
            if fn in (section_h2, section_e2, section_e3):
                fn(R, df, figs)
            else:
                fn(R, df)
        except Exception:  # one broken section must not hide the others
            R.p(f"\n**Section {fn.__name__} failed:**\n```\n{traceback.format_exc()}\n```")
            traceback.print_exc()
    try:
        figures(R, figs)
    except Exception:
        R.p(f"\n**Figure generation failed:**\n```\n{traceback.format_exc()}\n```")
    print(f"Report: {R.save()}")


if __name__ == "__main__":
    main()
