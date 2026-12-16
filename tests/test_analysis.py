"""Does the analysis give the right answer when the right answer is known?"""
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from metaprof import config, experiments, runner, simulate
from metaprof.analysis import model as M
from metaprof.analysis import stats as S
from metaprof.analysis.report import Report


class Statistics(unittest.TestCase):
    def test_tost_is_calibrated(self):
        """With the true effect exactly at the margin, it must confirm about 5% of the time."""
        rng = np.random.default_rng(1)
        hits = sum(S.tost(rng.normal(1, 1, 20), ["a"] * 20, 1)[0] < 0.05 for _ in range(1500))
        self.assertTrue(0.03 < hits / 1500 < 0.07, hits)

    def test_interval_covers_the_truth(self):
        """Boots differ: ignoring that would make the interval far too narrow."""
        rng, hits = np.random.default_rng(2), 0
        boots = np.repeat(np.arange(15), 5)
        for _ in range(200):
            x = np.repeat(rng.normal(0, 1, 15), 5) + rng.normal(0, 0.2, 75)
            _, lo, hi = S.ci(x, boots, draws=400)
            hits += lo <= 0 <= hi
        self.assertGreater(hits / 200, 0.88)

    def test_holm(self):
        self.assertEqual(S.holm([0.001, 0.03, 0.04]), [True, False, False])
        self.assertEqual(S.holm([0.01, 0.02, math.nan]), [True, True, False])

    def test_too_little_data_confirms_nothing(self):
        self.assertTrue(math.isnan(S.tost([0.1, 0.1], ["a", "a"], 1)[0]))
        self.assertEqual(S.holm([math.nan]), [False])


class Model(unittest.TestCase):
    MODEL = M.CostModel(4000, 2000, 2500, 1500, 100, 5000, 3e-4, "l1d_misses", 2.1)

    def test_fixed_point(self):
        """The closed form must satisfy the equation it was derived from."""
        c, d = 20_000, 10
        k, x = self.MODEL.kx(c, d, 0.02)
        n = 1.0
        for _ in range(500):  # N = (W - xN) / c, with W = 1
            n = 0.5 * n + 0.5 * (1 - x * n) / c
        self.assertAlmostEqual(self.MODEL.stolen(d, period=c, rate=0.02), (k + x) * n, places=6)

    def test_eviction(self):
        """A program that touches no memory keeps the handler warm; a busy one makes it cold."""
        warm, cold = self.MODEL.kx(1e6, 0, 0)[0], self.MODEL.kx(1e6, 0, 0.05)[0]
        self.assertLess(warm, 4000 + 2000 * 0.1)    # g = 300 / 5300
        self.assertGreater(cold, 4000 + 2000 * 0.9)  # g = 50300 / 55300

    def test_cliff_only_when_sampling_the_kernel(self):
        self.assertEqual(self.MODEL.stolen(10, period=3000), 1.0)
        self.assertLess(self.MODEL.stolen(10, period=3000, event="cycles:u"), 0.8)

    def test_budget_is_met(self):
        hz = self.MODEL.max_rate(0.01, 30, rate=0.02)
        self.assertAlmostEqual(self.MODEL.stolen(30, freq=hz, rate=0.02), 0.01, places=5)
        self.assertAlmostEqual(self.MODEL.bounds(30, self.MODEL.max_rate(0.01, 30))[1], 0.01, places=5)

    def test_queue(self):
        self.assertAlmostEqual(M.mmc_response(0.5, 1), 2)           # M/M/1: 1 / (1 - rho)
        self.assertAlmostEqual(M.mmc_response(0.5, 2), 4 / 3)       # M/M/2: 1 / (1 - rho^2)
        self.assertAlmostEqual(M.latency_inflation(0, 0.8, 2), 1)


class EndToEnd(unittest.TestCase):
    """Simulate a whole campaign, analyse it, and compare with the known truth."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        with mock.patch.object(config, "RESULTS", Path(cls.tmp.name)), mock.patch("builtins.print"):
            cls.cfg = config.load()
            cls.s = runner.Session("sim-test", cls.cfg, simulated=True)
            cls.backend = simulate.SimBackend(cls.cfg, cls.s)
            for e in experiments.find(["all"]):
                if e.name in ("mitigations", "tick"):  # several kinds of boot
                    runner.simulate(e, cls.s, cls.backend, blocks=3)
                else:
                    runner.run(e, cls.s, cls.backend, blocks=6)
            cls.r = Report(cls.s.dir)
            cls.r.build()
        cls.text = (cls.s.dir / "report.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_section_has_data(self):
        self.assertNotIn("Not run yet", self.text)
        self.assertIn("SIMULATED DATA", self.text)
        # every figure but `ghes`, which needs boots with GHES off; PDF and PNG
        for kind in ("pdf", "png"):
            self.assertEqual(len(list((self.s.dir / "figures").glob(f"*.{kind}"))), 14)

    def test_model_recovers_the_truth(self):
        m = json.loads((self.s.dir / "model.json").read_text())
        self.assertTrue(m["simulated"])
        self.assertEqual(m["covariate"], simulate.TRUE_COVARIATE)
        self.assertAlmostEqual(m["m"] / simulate.FRAME, 1, delta=0.03)
        self.assertAlmostEqual(m["k0"] / simulate.K0, 1, delta=0.03)
        self.assertAlmostEqual(m["k1"] / simulate.K1, 1, delta=0.1)
        self.assertAlmostEqual(m["x0"] / (simulate.X0 + simulate.UNWIND_BASE), 1, delta=0.03)

    def test_proposed_model_wins(self):
        self.assertIn("Decision rule: **met**", self.text)

    def test_handler_offset_is_recovered(self):
        self.assertRegex(self.text, r"offset: \*\*(19\d|20\d|21\d) ns\*\*")

    def test_kernel_heavy_program(self):
        """The syscall workload's own kernel time shrinks as it slows; k must not go negative."""
        d = self.r.s.get("memory", workload="syscall_d4_1k", config="c100K")
        k = simulate.K0 + simulate.K1 * self.r.model.g(1e5, self.r.rate("syscall_d4_1k"))
        self.assertAlmostEqual(d.k.mean() / k, 1, delta=0.05)

    def test_heldout_compares_cpu_taken(self):
        self.assertIn("| Program | Period | Stack depth (frames) | Slowdown | CPU taken |", self.text)
        self.assertIn("Prediction error, weighted by size: **", self.text)

    def test_rate_separates_l1_from_l2(self):
        """A working set that fits in L2: L1 misses without L3 references."""
        r = self.r.s.rates["chase_d4_128k"]
        self.assertGreater(r["l1d_misses"], 0.01)
        self.assertLess(r["llc_refs"], 1e-3)
        self.assertIn("chase_d4_128k", {p["program"] for p in self.r.points})

    def test_service_loss_is_split(self):
        """User + kernel + uncounted = the throughput loss, in the simulated proportions."""
        d = self.r.s.get("services", load="sat", config="perf_4999")
        parts = d.loss_user + d.loss_kernel + d.loss_uncounted
        self.assertLess((parts - d.throughput_loss).abs().max(), 1e-9)
        slow = d.throughput_loss * simulate.POLLUTION / (1 + simulate.POLLUTION)
        self.assertLess(abs(d.loss_user.mean() - slow.mean()), 0.003)  # throughput noise lands here
        cfg = next(c for c in experiments.EXPERIMENTS["services"].configs if c.name == "perf_4999")
        for svc, g in d.groupby("workload"):
            depth, rate = simulate.SERVICE[svc][1], simulate.rates(experiments.Workload(svc))
            _, k, x = simulate.truth(cfg, depth, rate[simulate.TRUE_COVARIATE])
            lost = simulate.stolen(cfg, depth, rate[simulate.TRUE_COVARIATE])
            unc = lost / (1 + simulate.POLLUTION) * x / (k + x)
            self.assertAlmostEqual(g.loss_uncounted.mean() / unc, 1, delta=0.03, msg=svc)
        self.assertGreater(d.ipc_loss.min(), 0)            # the same instructions, more cycles
        self.assertLess(abs(d.instr_increase.mean()), 0.01)
        none2 = self.r.s.get("services", load="sat", config="none2")
        self.assertLess(none2.loss_uncounted.abs().max(), 1e-3)
        self.assertIn("**Where the throughput goes.**", self.text)

    def test_placebo_shows_nothing(self):
        d = self.r.s.get("rate", config="none2")
        self.assertLess(abs(d.slowdown.mean()), 5e-4)

    def test_early_stops_were_retried(self):
        raw = self.r.s.raw["rate"]
        self.assertGreater((raw.valid == 0).sum(), 0)
        self.assertTrue((raw[raw.valid == 0].reason.str.contains("stopped early")).all())
        self.assertFalse((self.r.s.get("rate").valid == 0).any())

    def test_a_false_claim_is_rejected(self):
        """If the handler explained only 70% of the uncounted time, the check must fail."""
        with tempfile.TemporaryDirectory() as d, mock.patch("builtins.print"), \
                mock.patch.object(config, "RESULTS", Path(d)):
            s = runner.Session("sim-bad", self.cfg, simulated=True)
            b = simulate.SimBackend(self.cfg, s)
            b.trace_slope = 0.7
            runner.run(experiments.EXPERIMENTS["nmi"], s, b, blocks=10)
            r = Report(s.dir)
            r.build()
        self.assertEqual(len(r.checks), 1)
        self.assertFalse(any(S.holm([p for _, p, _ in r.checks])))

    def test_resume_repeats_nothing(self):
        path = self.s.dir / "nmi.csv"
        before = path.read_text()
        with mock.patch("builtins.print"):
            runner.run(experiments.EXPERIMENTS["nmi"], self.s, self.backend, blocks=6)
        self.assertEqual(before, path.read_text())

    def test_interrupted_group_is_repeated(self):
        path = Path(self.tmp.name) / "cut.csv"
        lines = (self.s.dir / "nmi.csv").read_text().splitlines()
        path.write_text("\n".join(lines[:-1]) + "\n")  # the last config never ran
        names = {c.name for c in experiments.EXPERIMENTS["nmi"].all_configs()}
        self.assertEqual(len(runner.finished(path, names)), 11)
        self.assertEqual(len(runner.finished(self.s.dir / "nmi.csv", names)), 12)

    def test_frequency_mode_fixed_cost_is_recovered(self):
        """-F takes FREQ_FIXED whatever its rate; every pair and -F 10 must find it."""
        self.assertAlmostEqual(self.r.fixed / simulate.FREQ_FIXED, 1, delta=0.05)
        for f, (v, _) in self.r._freq_estimates().items():
            self.assertAlmostEqual(np.mean(v) / simulate.FREQ_FIXED, 1, delta=0.1, msg=f)
        self.assertIn("| Predicted + fixed |", self.text)

    def test_rejected_runs_are_explained(self):
        """The simulator's early stops are long pauses; the report must say so."""
        self.assertIn("## 15. Runs that recorded too few samples", self.text)
        self.assertRegex(self.text, r"\| \*\*rejected\*\* \| paused \| \d+ \|")
        self.assertNotRegex(self.text, r"\| valid \| paused \|")

    def test_load_curve_spans_all_loads(self):
        d = self.r.s.get("loadcurve", config="perf_4999")
        self.assertEqual(set(d.load), {"30", "70", "90"})
        for load in ("30%", "50%", "70%", "80%", "90%"):
            self.assertIn(f"| nginx | {load} |", self.text)

    def test_old_csv_gets_new_columns(self):
        """The reboot campaign appends to CSVs written before the timing columns existed."""
        import csv
        with tempfile.TemporaryDirectory() as d, mock.patch("builtins.print"), \
                mock.patch.object(config, "RESULTS", Path(d)):
            s = runner.Session("sim-old", self.cfg, simulated=True)
            exp = experiments.EXPERIMENTS["replicate"]
            b = simulate.SimBackend(self.cfg, s)
            runner.run(exp, s, b, blocks=1)
            path = s.dir / "replicate.csv"
            old = [c for c in runner.FIELDS if c not in ("span_s", "max_gap_s", "gap_at_s")]
            with open(path, newline="") as f:
                rows = list(csv.DictReader(f))
            with open(path, "w", newline="") as f:  # as an older version wrote it
                out = csv.DictWriter(f, old, extrasaction="ignore")
                out.writeheader()
                out.writerows(rows)
            s.boot = "sim1"  # a later boot appends its own blocks
            runner.run(exp, s, b, blocks=1)
            with open(path, newline="") as f:
                new = list(csv.DictReader(f))
        self.assertEqual(len(new), 2 * len(rows))
        self.assertEqual([r["cycles_u"] for r in new[:len(rows)]], [r["cycles_u"] for r in rows])
        self.assertTrue(all(r["span_s"] == "" for r in new[:len(rows)]))
        self.assertTrue(any(r["span_s"] for r in new[len(rows):]))

    def test_real_and_simulated_never_mix(self):
        with mock.patch.object(config, "RESULTS", Path(self.tmp.name)), self.assertRaises(SystemExit):
            runner.Session("sim-test", self.cfg)


class PilotData(unittest.TestCase):
    """The pilot was recorded before the covariates had their own columns."""

    def test_old_csv_is_upgraded(self):
        from metaprof.analysis.data import Session
        path = config.ROOT / "results" / "pilot"
        if not (path / "rate.csv").exists():
            self.skipTest("no pilot data")
        s = Session(path)
        self.assertGreater(s.rates["chase_d4_1024k"]["l1d_misses"], 0.01)
        self.assertLess(s.rates["alu_d4_1k"]["l1d_misses"], 1e-4)
        self.assertEqual(set(s.raw["rate"].variant), {"default"})


if __name__ == "__main__":
    unittest.main()
