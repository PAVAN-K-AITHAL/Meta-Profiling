"""Parsers and validity rules: what decides whether a measurement counts."""
import tempfile
import unittest

from metaprof import config, nmitrace, perfstat, profilers
from metaprof.backend import expected_samples, invalid_reason
from metaprof.profilers import ATTACH, PLACEBO, perf_c, perf_f


class PerfStat(unittest.TestCase):
    GOOD = ("21029334512,,instructions:u,5004000000,100.00,1.2,insn per cycle\n"
            "9000000000,,cycles:u,5004000001,100.00,,\n")

    def test_counts_and_window(self):
        counts, ns, muxed = perfstat.parse(self.GOOD)
        self.assertEqual(counts["instructions:u"], 21029334512)
        self.assertEqual(ns["cycles:u"], 5004000001)
        self.assertEqual(muxed, [])

    def test_multiplexing_is_detected(self):
        self.assertTrue(perfstat.parse("1,,cycles:u,4000,79.90,,\n")[2])

    def test_uncounted_event_is_missing_not_zero(self):
        self.assertNotIn("x", perfstat.parse("<not counted>,,x,0,100.00,,\n")[0])

    def test_covariates(self):
        counts = {"cycles:u": 1, "cache-references": 7, "branch-misses": 3}
        self.assertEqual(perfstat.covariates(counts), {"llc_refs": 7, "branch_misses": 3})
        self.assertEqual(perfstat.EXTRA_EVENTS, list(perfstat.COVARIATES))

    def test_baseline_counts_fit_the_pmu(self):
        """Unprofiled windows count every covariate: 4 general-purpose counters at most."""
        r = perfstat.cpu_ruler(6, list(perfstat.COVARIATES), 5, 14)
        events = r.cmd[r.cmd.index("-e") + 1].split(",")
        fixed = {"instructions:u", "cycles:u", "ref-cycles"}
        self.assertLessEqual(len([e for e in events if e not in fixed]), 4)


class ProfilerCommands(unittest.TestCase):
    def argv(self, cfg, cpus="6"):
        return profilers.Profiler(cfg, cpus, 7, tempfile.mkdtemp()).argv()

    def test_perf_has_a_large_buffer(self):
        a = self.argv(perf_c(5000))
        self.assertEqual(a[a.index("-m") + 1], "1024")

    def test_bpftrace_samples_only_the_target_cpus(self):
        script = self.argv(profilers.ebpf("bpftrace", 99), "1-2")[-1]
        self.assertIn("/cpu == 1 || cpu == 2/", script)
        self.assertIn("print(@n)", script)
        self.assertNotIn("END", script)

    def test_bpftrace_count_is_the_last_printed(self):
        p = profilers.Profiler(profilers.ebpf("bpftrace", 99), "6", 7, tempfile.mkdtemp())
        p.log.write_text("Attaching 2 probes...\n@n: 40\n\n@n: 90\n\n")
        self.assertEqual(p._ebpf_stats()["file_samples"], 90)


class EbpfEnvironment(unittest.TestCase):
    TOOLS = {"ebpf_lib_dir": "/opt/x/lib", "ebpf_python_dir": "/opt/x/python"}

    def test_dirs_go_first(self):
        env = profilers.ebpf_env(self.TOOLS, {"PYTHONPATH": "/a", "HOME": "/root"})
        self.assertEqual(env["LD_LIBRARY_PATH"], "/opt/x/lib")
        self.assertEqual(env["PYTHONPATH"], "/opt/x/python:/a")
        self.assertEqual(env["HOME"], "/root")

    def test_unset_means_inherit(self):
        self.assertIsNone(profilers.ebpf_env({}))
        self.assertIsNone(profilers.ebpf_env(None))
        self.assertIsNone(profilers.ebpf_env({"ebpf_lib_dir": "", "ebpf_python_dir": ""}))

    def test_only_ebpf_tools_get_it(self):
        d = tempfile.mkdtemp()
        for cfg, redirected in ((profilers.ebpf("bpftrace", 99), True),
                                (profilers.ebpf("bcc", 99), True), (perf_c(5000), False)):
            env = profilers.Profiler(cfg, "6", 7, d, tools=self.TOOLS).env
            self.assertEqual(env is not None, redirected, cfg.name)

    def test_testbed_paths_are_absolute(self):
        tools = config.load().get("tools", {})
        for key in ("ebpf_lib_dir", "ebpf_python_dir"):
            value = tools.get(key, "")
            self.assertTrue(value == "" or value.startswith("/"), key)


class RecordStats(unittest.TestCase):
    def test_counts(self):
        s = profilers.parse_record_stats("  TOTAL events: 90\n  SAMPLE events: 80 (88.9%)\n"
                                         "  LOST_SAMPLES events: 3\n  THROTTLE events: 2\n")
        self.assertEqual((s["file_samples"], s["lost"], s["throttled"]), (80, 3, 2))

    def test_unreadable_file_is_an_error(self):
        with self.assertRaises(profilers.ProfilerError):
            profilers.parse_record_stats("failed to open perf.data")

    def test_chain_depth(self):
        self.assertEqual(profilers.chain_depth(["a\n", "b\n", "\n", "c\n", "d\n", "e\n", "f\n", "\n"]), 3)


class SampleTimes(unittest.TestCase):
    """`perf script -F time --ns`: one time per sample, call chains (if any) not printed."""

    def test_span_and_longest_gap(self):
        text = ["    1000.000000000: ", "    1000.000100000: ", "", "    1002.500100000: ",
                "    1002.500200000: "]
        t = profilers.sample_gaps(text)
        self.assertAlmostEqual(t["span_s"], 2.5002)
        self.assertAlmostEqual(t["max_gap_s"], 2.5)
        self.assertAlmostEqual(t["gap_at_s"], 0.0001)

    def test_seconds_roll_over(self):
        t = profilers.sample_gaps(["  9.999999999:", " 10.000000001:"])
        self.assertAlmostEqual(t["span_s"], 2e-9)

    def test_too_few_samples(self):
        self.assertEqual(profilers.sample_gaps([]), {})
        self.assertEqual(profilers.sample_gaps(["  5.000000000:"]), {})


class NmiTrace(unittest.TestCase):
    # The kernel's real format: the old suite looked for "delta_ns=" and could never match
    LINE = " synth-9 [006] d.Z1. {t}: nmi_handler: {f}() delta_ns: {ns} handled: 1\n"

    def test_parse(self):
        text = "".join(self.LINE.format(t=f"100.{i}", f="perf_event_nmi_handler", ns=2000) for i in range(6))
        text += self.LINE.format(t="100.55", f="ghes_notify_nmi", ns=60)
        text += " synth-9 [006] d.h1. 100.2: irq_work_entry: vector=246\n"
        r = nmitrace.parse(text)
        self.assertEqual(r["nmi_count"], 6)
        self.assertAlmostEqual(r["nmi_ns_per_s"], 6 * 2000 / 0.5, delta=1)
        self.assertAlmostEqual(r["nmi_other_ns_mean"], 10)
        self.assertAlmostEqual(r["irq_work_per_nmi"], 1 / 6)

    def test_empty_trace_is_an_error(self):
        with self.assertRaises(RuntimeError):
            nmitrace.parse("# tracer: nop\n")


class Validity(unittest.TestCase):
    ROW = dict(file_samples=1000, expected_samples=1000, lost=0, throttled=0)

    def reason(self, cfg=perf_c(100_000), **kw):
        return invalid_reason(cfg, {**self.ROW, **kw})

    def test_good_run(self):
        self.assertEqual(self.reason(), "")

    def test_silent_early_stop_is_caught(self):
        self.assertIn("0.10x", self.reason(file_samples=100))

    def test_lost_throttled_empty(self):
        self.assertIn("lost", self.reason(lost=1))
        self.assertIn("throttled", self.reason(throttled=1))
        self.assertIn("no samples", self.reason(file_samples=0))

    def test_no_sampling_expected(self):
        self.assertEqual(invalid_reason(PLACEBO, {}), "")
        self.assertEqual(invalid_reason(ATTACH, {"file_samples": 0}), "")

    def test_user_event_expects_user_cycles_only(self):
        row = dict(cycles_u=8e9, cycles_k=2e9, window_ns=5e9)
        self.assertEqual(expected_samples(perf_c(1_000_000), row, 5), 10_000)
        self.assertEqual(expected_samples(perf_c(1_000_000, event="cycles:u"), row, 5), 8_000)
        self.assertEqual(expected_samples(perf_f(99), row, 5), 495)


class Config(unittest.TestCase):
    def test_cpu_lists(self):
        self.assertEqual(config.parse_cpus("0-2,7"), [0, 1, 2, 7])

    def test_names(self):
        names = [perf_c(p).name for p in (7500, 20_000, 1_000_000, 2_000_000)]
        self.assertEqual(names, ["c7.5K", "c20K", "c1M", "c2M"])

    def test_freqmode_pairs_exist(self):
        """Every -F rate the report pairs has its fixed-period partner in the experiment."""
        from metaprof.analysis.report import Report
        from metaprof.experiments import EXPERIMENTS
        names = {c.name for c in EXPERIMENTS["freqmode"].configs}
        for f, c in Report.FREQ_PAIRS + (("perf_10", "c21M"),):
            self.assertIn(f, names)
            self.assertIn(c, names)

    def test_config_names_are_unique(self):
        from metaprof.experiments import EXPERIMENTS
        for e in EXPERIMENTS.values():
            for names in ([c.name for c in e.all_configs()],
                          [(w.name, w.load) for w in e.workloads]):
                self.assertEqual(len(names), len(set(names)), e.name)


class ServiceStart(unittest.TestCase):
    def services(self, outcomes):
        from unittest import mock
        from metaprof import services
        s = object.__new__(services.Services)
        calls = []

        def compose(*args, timeout=300):
            calls.append(args)
            err = outcomes[len(calls) - 1]
            if err:
                raise RuntimeError(err)
        s._compose = compose
        return s, calls, mock.patch("metaprof.services.time.sleep")

    def test_a_container_that_exits_while_starting_is_started_again(self):
        s, calls, nosleep = self.services(["... container metaprof-postgres exited (0)", None])
        with nosleep:
            s._up("postgres")
        self.assertEqual(len(calls), 2)

    def test_other_failures_and_the_last_try_are_not_retried(self):
        s, calls, nosleep = self.services(["no such service: x"])
        with nosleep, self.assertRaises(RuntimeError):
            s._up("x")
        self.assertEqual(len(calls), 1)
        s, calls, nosleep = self.services(["exited (2)"] * 3)
        with nosleep, self.assertRaises(RuntimeError):
            s._up("goapi")
        self.assertEqual(len(calls), 3)
