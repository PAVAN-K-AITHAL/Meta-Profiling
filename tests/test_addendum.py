"""The experiments of analysis-plan-v1.1, and the bugs AUDIT.md found (class Regressions)."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np
import pandas as pd

from metaprof import backend, config, experiments, ftrace, perfstat, profilers, runner, simulate, system
from metaprof.analysis import addendum as A
from metaprof.analysis import model as M
from metaprof.analysis import stats as S
from metaprof.analysis.report import Report
from metaprof.profilers import perf_c


def simulated(root, name, blocks):
    """A simulated session holding {experiment: blocks}."""
    with mock.patch.object(config, "RESULTS", Path(root)), mock.patch("builtins.print"):
        cfg = config.load()
        s = runner.Session(name, cfg, simulated=True)
        b = simulate.SimBackend(cfg, s)
        for e, n in blocks.items():
            runner.simulate(experiments.EXPERIMENTS[e], s, b, n)
    return s


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class Regressions(unittest.TestCase):
    """One test per code bug in AUDIT.md."""

    def test_stack_depth_covers_the_whole_run(self):
        """It was read from the first 200,000 lines: for the services, their warm-up."""
        shallow, deep = "ip\n\n" * 100_000, "ip\nip\nip\n\n" * 100_000
        proc = SimpleNamespace(stdout=io.StringIO(shallow + deep), wait=lambda *a, **k: 0)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(profilers.subprocess, "Popen", return_value=proc):
            self.assertAlmostEqual(profilers.Profiler(perf_c(100_000), 6, 7, d).mean_depth(), 2.0)

    def fixed_work(self, samples):
        """One fixed-work run of 10^10 cycles at a period of 100K, with a fake profiler and ruler."""
        be = object.__new__(backend.RealBackend)
        be.c, be.m = {"workload": 6, "ruler": 14}, {"settle_s": 0}
        quality = {"rec_s": 5.0, "file_samples": samples, "lost": 0, "throttled": 0}
        be._profiler = lambda *a: SimpleNamespace(start=lambda: None, stop=lambda: dict(quality), mean_depth=lambda: 4)
        counts = {"window_ns": 5e9, "instructions:u": 9e9, "cycles:u": 9e9, "cycles:k": 1e9}
        ruler = SimpleNamespace(returncode=0, finish=lambda: counts)
        ruler.start = lambda: ruler
        with mock.patch.object(perfstat, "cpu_ruler", return_value=ruler), \
                mock.patch.object(perfstat, "covariates", return_value={}), \
                mock.patch.object(backend.time, "clock_gettime", return_value=0.0, create=True), \
                mock.patch.object(backend.time, "CLOCK_MONOTONIC_RAW", 4, create=True):
            return be._timed(perf_c(100_000), ["taskset", "-c", "6", "true"])

    def test_heldout_programs_obey_the_sample_count_rule(self):
        """They recorded no expected count, so a run that stopped sampling early passed as valid."""
        row, reason = self.fixed_work(100_000)
        self.assertEqual((row["expected_samples"], row["sample_ratio"], reason), (100_000, 1.0, ""))
        self.assertIn("0.50x", self.fixed_work(50_000)[1])

    def test_every_row_names_the_code_that_wrote_it(self):
        """state_<boot>.json is written once per boot, and one boot ran two versions of the code."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, "RESULTS", Path(d)), \
                mock.patch("builtins.print"):
            s = runner.Session("sim-code", config.load(), simulated=True)
            b = simulate.SimBackend(s.cfg, s)
            s.code = "aaa"
            runner.run(experiments.EXPERIMENTS["nmi"], s, b, blocks=1)
            s.code = "bbb+"
            runner.run(experiments.EXPERIMENTS["nmi"], s, b, blocks=2)
            seen = {(r["block"], r["code"]) for r in rows(s.dir / "nmi.csv")}
        self.assertEqual(seen, {("0", "aaa"), ("1", "bbb+")})

    def test_queue_uses_the_real_load(self):
        """nginx saturated 9% above its calibrated capacity, so its '90%' was 83%."""
        with tempfile.TemporaryDirectory() as d:
            s = simulated(d, "sim-load", {"services": 3})
            path = s.dir / "services.csv"
            df = pd.read_csv(path)
            nginx = df.workload == "nginx"
            nominal = Report(s.dir).true_load("nginx", 80)
            df.loc[nginx & (df.load == "sat"), "rps"] *= 1.1
            df.to_csv(path, index=False)
            r = Report(s.dir)
            self.assertAlmostEqual(nominal, 0.8, delta=0.01)
            self.assertAlmostEqual(r.true_load("nginx", 80), nominal / 1.1, places=6)
            self.assertAlmostEqual(r.true_load("redis", 80), 0.8, delta=0.01)
            self.assertEqual(r.true_load("absent", 70), 0.7)  # no data: the nominal load


class Parsers(unittest.TestCase):
    def test_function_profile(self):
        text = ("  Function                               Hit    Time            Avg             s^2\n"
                "  --------                               ---    ----            ---             ---\n"
                "  perf_event_task_tick                  1250    2500.000 us     2.000 us        0.1 us\n")
        stats = ftrace.parse(text)
        self.assertEqual(stats["perf_event_task_tick"], (1250, 2.5e6))
        row = ftrace.columns(stats, ["perf_event_task_tick", "inlined_away"], 5)
        self.assertEqual(row, {"tick_fn_hz": 250, "tick_fn_ns": 2000})

    def test_function_profile_without_times(self):
        self.assertEqual(ftrace.parse("  Function  Hit\n  --------  ---\n  f    7\n")["f"], (7, None))

    def test_timer_interrupts(self):
        x86 = "           CPU0       CPU6\n  0:   5   0  IO-APIC   2-edge  timer\nLOC:   100   200   Local timer interrupts\n"
        self.assertEqual(system.parse_interrupts(x86, 6, "LOC"), 200)
        arm = "           CPU0       CPU1\n 11:   300   400   GICv3  30 Level  arch_timer\n"
        self.assertEqual(system.parse_interrupts(arm, 1, "arch_timer"), 400)
        self.assertIsNone(system.parse_interrupts(x86, 3, "LOC"))
        self.assertIsNone(system.parse_interrupts(x86, 6, "absent"))

    def test_new_kernel_messages(self):
        self.assertEqual(system.new_log_lines(["a", "b"], ["a", "b", "c"]), ["c"])
        self.assertEqual(system.new_log_lines(["a", "b"], ["a", "b"]), [])
        self.assertEqual(system.new_log_lines(["a"], ["x", "y"]), ["x", "y"])  # the buffer has wrapped

    def test_boot_kinds(self):
        self.assertEqual(system.variant_name("on", "on"), "default")
        self.assertEqual(system.variant_name("on", "on", "on"), "nohz-full")
        self.assertEqual(system.variant_name("off", "off"), "mitigations-off+ghes-off")

    def test_bookkeeping_records_and_wakeups(self):
        s = profilers.parse_record_stats("TOTAL events: 9\nSAMPLE events: 1\nMMAP events: 1\nMMAP2 events: 2\n"
                                         "COMM events: 3\nFORK events: 4\nEXIT events: 5\n")
        self.assertEqual((s["side_mmap"], s["side_comm"], s["side_fork"], s["side_switch"]), (3, 3, 9, 0))
        self.assertEqual(profilers.parse_wakeups("[ perf record: Woken up 12 times to write data ]"), 12)
        self.assertEqual(profilers.parse_wakeups(""), "")

    def test_switch_rates(self):
        counts = {"window_ns": 2e9, "context-switches": 100, "cpu-migrations": 4}
        self.assertEqual(perfstat.switches(counts), {"ctx_switches": 50, "migrations": 2})
        self.assertEqual(perfstat.switches({"window_ns": 2e9}), {})

    def test_per_task_command(self):
        cfg = next(c for c in experiments.EXPERIMENTS["scope"].configs if c.scope == "task")
        with tempfile.TemporaryDirectory() as d:
            argv = profilers.Profiler(cfg, "1-2", 7, d, pids=(11, 12)).argv()
            self.assertEqual(argv[argv.index("-p") + 1], "11,12")
            self.assertNotIn("-C", argv)
            self.assertNotIn("--no-inherit", argv)
            with self.assertRaises(profilers.ProfilerError):
                profilers.Profiler(cfg, "1-2", 7, d)


class Skipping(unittest.TestCase):
    def test_missing_features_are_named(self):
        cfg = config.load()
        with mock.patch.object(config, "FP_BIN", Path("nowhere")):
            self.assertIn("xz", system.missing(experiments.EXPERIMENTS["heldout_fp"], cfg)["*"])
        with mock.patch.object(ftrace, "traceable", return_value=[]):
            out = system.missing(experiments.EXPERIMENTS["tick"], cfg)
        self.assertTrue(out and all(n.endswith("_traced") for n in out))

    def test_the_report_gives_the_reason(self):
        with tempfile.TemporaryDirectory() as d:
            s = simulated(d, "sim-skip", {"gaps": 2})
            s.skip("heldout_fp", {"*": "no builds"})
            r = Report(s.dir)
            r.build()
            text = (s.dir / "report.md").read_text(encoding="utf-8")
            self.assertIn("*Skipped on this machine: `heldout_fp`: no builds.*", text)
            self.assertNotIn("Not run yet: `heldout_fp`", text)
            s.skip("heldout_fp", {})  # it ran in the end
            self.assertEqual(json.loads((s.dir / "skipped.json").read_text()), {})


class Methods(unittest.TestCase):
    def test_families(self):
        fam = [M.family({"program": p}) for p in ("chase_d1_1024k", "chase_d120_1024k", "chase_d4_128k")]
        self.assertEqual(fam, ["chase_1024k", "chase_1024k", "chase_128k"])

    def test_no_family_is_in_its_own_training_set(self):
        points = [{"program": p} for p in ("a_d1_1k", "a_d2_1k", "b_d4_1k", "c_d4_1k")]
        folds = list(M._folds(points, M.family))
        self.assertEqual([n for n, _, _ in folds], ["a_1k", "b_1k", "c_1k"])
        for name, train, test in folds:
            self.assertNotIn(name, {M.family(p) for p in train})
            self.assertEqual(len(train) + len(test), 4)

    def test_allen_cunneen(self):
        """Exact for one server (Pollaczek-Khinchine) and for exponential service (M/M/c)."""
        self.assertAlmostEqual(M.mmc_response(0.5, 1, scv=0), 1.5)  # M/D/1 at 50%: waits half a service
        self.assertEqual(M.mmc_response(0.7, 2, scv=1), M.mmc_response(0.7, 2))
        self.assertAlmostEqual(M.latency_inflation(0, 0.8, 2, 3.0), 1)

    def test_scv_of_a_lognormal(self):
        x = np.random.default_rng(4).lognormal(0, 0.5, 200_000)
        est = M.lognormal_scv(np.quantile(x, 0.5), np.quantile(x, 0.9))
        self.assertAlmostEqual(est, x.var() / x.mean() ** 2, delta=0.02)

    def test_difference_interval_covers_the_truth(self):
        rng, hits = np.random.default_rng(5), 0
        boots = np.repeat(np.arange(10), 5)
        for _ in range(150):
            a, b = (np.repeat(rng.normal(m, 1, 10), 5) + rng.normal(0, 0.2, 50) for m in (3, 1))
            _, lo, hi = S.ci_diff(a, boots, b, boots, draws=400)
            hits += lo <= 2 <= hi
        self.assertGreater(hits / 150, 0.85)

    def test_covariate_is_judged_on_services_it_has_not_seen(self):
        cells = [dict(svc=s, switches=n, gap=2e-6 * n) for s, n in (("a", 1e3), ("b", 5e3), ("c", 9e3))]
        before, after, slope = A.covariate_test(cells)
        self.assertAlmostEqual(before, 0.01)
        self.assertAlmostEqual(after, 0)
        self.assertAlmostEqual(slope, 2e-6)
        unrelated = [dict(svc=s, switches=n, gap=g) for s, n, g in
                     (("a", 1e3, 0.01), ("b", 5e3, -0.01), ("c", 9e3, 0.01))]
        before, after, _ = A.covariate_test(unrelated)
        self.assertGreater(after, before / 2)
        self.assertIsNone(A.covariate_test(cells[:2]))


class Truths(unittest.TestCase):
    """The new sections recover what the simulator put in, with the model from another session."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = simulated(cls.tmp.name, "sim-base", {"rate": 4, "depth": 4})
        new = simulated(cls.tmp.name, "sim-new", {"mitigations": 2, "tick": 2, "scope": 8, "heldout_fp": 20, "gaps": 30})
        cls.base, cls.new = base.dir, new.dir
        cls.before = {p.name: p.read_bytes() for p in cls.base.iterdir() if p.is_file()}
        cls.r = Report(cls.new, cls.base)
        cls.r.build()
        cls.text = (cls.new / "report.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_other_session_is_only_read(self):
        self.assertEqual(self.before, {p.name: p.read_bytes() for p in self.base.iterdir() if p.is_file()})
        self.assertFalse((self.new / "model.json").exists())
        self.assertIn("from session `sim-base`", self.text)

    def test_boot_kinds(self):
        d = self.r.s.get("mitigations", config="c100K")
        k, x = (d.groupby("variant")[c].mean() for c in ("k", "x"))
        self.assertAlmostEqual((k["default"] - k["ghes-off"]) / simulate.GHES_K, 1, delta=0.05)
        self.assertAlmostEqual((x["default"] - x["mitigations-off"]) / simulate.ENTRY_X, 1, delta=0.15)
        self.assertEqual(d.groupby("variant").boot_id.nunique().to_dict(),
                         {"default": 5, "ghes-off": 5, "mitigations-off": 5})

    def test_fixed_cost_survives_nohz_full(self):
        d = self.r.s.get("tick")
        for kind, extra in (("default", 0), ("nohz-full", simulate.TICK_COST * (simulate.TICK_HZ - 1) / simulate.GHZ / 1e9)):
            for f, (est, _) in A.beyond(d[d.variant == kind], A.TICK_PAIRS).items():
                self.assertAlmostEqual(est.mean() / (simulate.FREQ_FIXED + extra), 1, delta=0.05, msg=(kind, f))

    def test_switch_costs(self):
        cells = A.scope_cells(self.r)
        for kind, cost in simulate.SWITCH_COST.items():
            _, _, slope = A.covariate_test([c for c in cells if c["scope"] == kind])
            self.assertAlmostEqual(slope * simulate.GHZ * 1e9 / cost, 1, delta=0.35, msg=kind)

    def test_frames_of_real_programs(self):
        for c in A.heldout_fp_cells(self.r):
            if c["period"] == 100_000:
                self.assertAlmostEqual(c["pred"] / c["got"], 1, delta=0.05)
                self.assertLess(c["flat"], c["pred"])
        self.assertEqual(len(self.r.checks), 4)  # the only confirmatory checks of the addendum

    def test_warnings_are_tied_to_the_rejected_runs(self):
        self.assertRegex(self.text, r"\| \*\*rejected\*\* \| \d+ \| 100% \| 100% \|")
        self.assertRegex(self.text, r"\| valid \| \d+ \| 0% \| 0% \|")
        self.assertNotIn("this mechanism cannot be why", self.text.replace("\n", " "))

    def test_hardened_runs_cannot_warn(self):
        df = self.r.s.raw["gaps"].assign(perf_cpu_pct=0)
        r = SimpleNamespace(lines=[], add=lambda *a: r.lines.extend(a), table=lambda *a: None)
        A.diagnostics(r, df)
        self.assertIn("cannot be why a run stopped", " ".join(r.lines))

    def test_new_sections_are_marked_exploratory(self):
        for n in (17, 18, 19):
            self.assertRegex(self.text, rf"## {n}\. .*\(exploratory\)")


if __name__ == "__main__":
    unittest.main()
