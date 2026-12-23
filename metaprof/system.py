"""Host control: put the machine in a known state, record it, and undo it."""
import glob
import gzip
import json
import os
import platform
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from . import config, ftrace, nmitrace

STATE = config.RESULTS / ".host_state.json"
VULN = "/sys/devices/system/cpu/vulnerabilities"
UNCORE = "/sys/devices/system/cpu/intel_uncore_frequency"
CODE = ("metaprof", "workloads", "services", "config")  # what a run's result depends on
FP_PROGRAMS = ("xz", "sort", "python3")                  # scripts/build_fp.sh


def read(path, default="n/a"):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


def _selected(text):
    """'always [madvise] never' -> 'madvise'"""
    return text.split("[")[1].split("]")[0] if "[" in text else text


def _write(path, value):
    try:
        Path(path).write_text(str(value))
        return True
    except OSError as e:
        print(f"  ! could not write {value} to {path}: {e.strerror}")
        return False


def _sh(cmd, env=None):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return "n/a"


# ---------------------------------------------------------------------------
# Harden / restore
# ---------------------------------------------------------------------------

def _targets(cfg):
    """(path, wanted value), in the order they must be applied."""
    k = "/proc/sys/kernel/"
    t = [
        (k + "perf_event_paranoid", -1),
        (k + "nmi_watchdog", 0),            # it would hold a PMU counter
        # The sample-rate cap rejects writes while the CPU-time cap is 0, so
        # enable the latter, raise the former, then disable the latter.
        (k + "perf_cpu_time_max_percent", 25),
        (k + "perf_event_max_sample_rate", 10_000_000),
        (k + "perf_cpu_time_max_percent", 0),
        # ASLR stays ON: layouts are randomised across runs, not frozen at one.
        (k + "randomize_va_space", 2),
        ("/sys/kernel/mm/transparent_hugepage/enabled", "never"),
        ("/sys/devices/system/cpu/intel_pstate/no_turbo", 1),
        ("/sys/devices/system/cpu/cpufreq/boost", 0),          # AMD, acpi-cpufreq
    ]
    t += [(p, "performance") for p in
          sorted(glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"))]
    for cpu in (cfg["cpus"]["workload"], cfg["cpus"]["profiler"]):  # no deep idle states
        t += [(p, 1) for p in
              sorted(glob.glob(f"/sys/devices/system/cpu/cpu{cpu}/cpuidle/state[2-9]/disable"))]
    return [(p, v) for p, v in t if os.path.exists(p)]


def harden(cfg):
    targets = _targets(cfg)
    if not STATE.exists():  # never overwrite the original values
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps({p: _selected(read(p)) for p, _ in targets}, indent=1))
    for p, v in targets:
        _write(p, v)
    isolated = set(config.parse_cpus(cfg["cpus"]["isolated"]))
    online = config.parse_cpus(read("/sys/devices/system/cpu/online", "0"))
    rest = ",".join(str(c) for c in online if c not in isolated)
    for irq in glob.glob("/proc/irq/[0-9]*/smp_affinity_list"):
        try:
            Path(irq).write_text(rest)
        except OSError:
            pass  # per-CPU interrupts cannot be moved
    set_uncore("pinned")
    print(f"Host hardened. Undo with: sudo python3 -m metaprof restore   (saved: {STATE})")


def restore():
    if not STATE.exists():
        print("Nothing to restore.")
        return
    set_uncore("auto")
    saved = json.loads(STATE.read_text())
    cap = "/proc/sys/kernel/perf_cpu_time_max_percent"
    if cap in saved:
        _write(cap, 25)  # unlocks perf_event_max_sample_rate
    for p, v in saved.items():
        if p != cap:
            _write(p, v)
    if cap in saved:
        _write(cap, saved[cap])
    STATE.unlink()
    print("Host restored. (Interrupt affinities return to default at reboot.)")


# ---------------------------------------------------------------------------
# Uncore frequency: L3 and memory speed float independently of the cores
# ---------------------------------------------------------------------------

def uncore_available():
    if not os.path.isdir(UNCORE):
        _sh(["modprobe", "intel_uncore_frequency"])
    return bool(glob.glob(f"{UNCORE}/package_*/min_freq_khz"))


def set_uncore(mode):
    """'pinned' = fixed at the maximum; 'auto' = the hardware range."""
    if not uncore_available():
        return False
    ok = True
    for d in glob.glob(f"{UNCORE}/package_*"):
        lo, hi = read(f"{d}/initial_min_freq_khz"), read(f"{d}/initial_max_freq_khz")
        ok &= _write(f"{d}/max_freq_khz", hi)
        ok &= _write(f"{d}/min_freq_khz", hi if mode == "pinned" else lo)
    return ok


# ---------------------------------------------------------------------------
# State and pre-flight
# ---------------------------------------------------------------------------

def mitigations_tag():
    """'off' if booted with mitigations=off, else 'on'."""
    return "off" if "mitigations=off" in read("/proc/cmdline", "").split() else "on"


def ghes_tag():
    """'off' if the platform's GHES NMI handler is disabled, else 'on'.

    GHES (Generic Hardware Error Source) is how the platform's firmware reports
    hardware errors; the handler that polls it is kernel code.

    When enabled with an NMI error source, ghes_notify_nmi runs on every NMI,
    perf's included: on our Broadwell it adds 1.5-2 us to every sample.
    """
    off = ("ghes.disable=1" in read("/proc/cmdline", "").split()
           or read("/sys/module/ghes/parameters/disable", "N") == "Y")
    return "off" if off else "on"


def nohz_cpus():
    """CPUs whose scheduler tick stops when one task runs alone (nohz_full=)."""
    text = read("/sys/devices/system/cpu/nohz_full", "")
    return set(config.parse_cpus(text)) if text[:1].isdigit() else set()


def nohz_tag(cfg=None):
    """'on' if the workload CPU was booted with nohz_full, else 'off'."""
    cfg = cfg or config.load()
    return "on" if cfg["cpus"]["workload"] in nohz_cpus() else "off"


def variant_name(mitigations, ghes, nohz="off"):
    parts = ((mitigations == "off", "mitigations-off"), (ghes == "off", "ghes-off"),
             (nohz == "on", "nohz-full"))
    return "+".join(name for on, name in parts if on) or "default"


def variant(cfg=None):
    """The boot's configuration: 'default', or what differs from it."""
    return variant_name(mitigations_tag(), ghes_tag(), nohz_tag(cfg))


def kernel_option(name):
    """The running kernel's CONFIG_<name>: its value, 'n' if unset, '' if unreadable."""
    text = read(f"/boot/config-{platform.release()}", "")
    if not text:
        try:
            with gzip.open("/proc/config.gz", "rt") as f:
                text = f.read()
        except OSError:
            return ""
    return next((ln.split("=", 1)[1].strip('"') for ln in text.splitlines()
                 if ln.startswith(f"CONFIG_{name}=")), "n")


def code_version():
    """The commit being run, with '+' if the code differs from it."""
    git = ["git", "-c", f"safe.directory={config.ROOT}", "-C", str(config.ROOT)]
    head = _sh([*git, "rev-parse", "--short=10", "HEAD"])
    return head + ("+" if _sh([*git, "status", "--porcelain", "--", *CODE]) else "")


def timer_interrupts(cpu, label):
    """Interrupts so far in the row `label` of /proc/interrupts on one CPU, or None."""
    return parse_interrupts(read("/proc/interrupts", ""), cpu, label)


def parse_interrupts(text, cpu, label):
    lines = text.splitlines()
    if not lines or f"CPU{cpu}" not in lines[0].split():
        return None
    col = lines[0].split().index(f"CPU{cpu}")
    for ln in lines[1:]:
        f = ln.split()
        # the row's name is its first field (LOC:) or, for a numbered interrupt, appears later
        if f and (f[0] == f"{label}:" or label in f[1 + len(lines[0].split()):]):
            return int(f[1 + col])
    return None


def kernel_log():
    """Every line of the kernel log."""
    return _sh(["dmesg"]).splitlines()


def new_log_lines(before, after):
    """Lines of `after` that came after the last line of `before`."""
    if not before:
        return after
    for i in range(len(after) - 1, -1, -1):
        if after[i] == before[-1]:
            return after[i + 1:]
    return after  # the old end has rotated out of the buffer


def sampling_limits():
    """perf's own throttle settings, which the kernel lowers when handlers run long."""
    return {"cpu_pct": read("/proc/sys/kernel/perf_cpu_time_max_percent", ""),
            "rate": read("/proc/sys/kernel/perf_event_max_sample_rate", "")}


@lru_cache(maxsize=None)
def lbr_supported():
    """Can perf record call stacks from the last branch record (LBR) on this CPU?

    perf's LBR call-stack mode exists on Intel only; on AMD Zen 1 the PMU has
    no branch stack at all. Asked once per process by recording `true`.
    """
    if not shutil.which("perf"):
        return False
    with tempfile.TemporaryDirectory() as d:
        try:
            r = subprocess.run(["perf", "record", "-q", "-e", "cycles:u", "--call-graph", "lbr",
                                "-o", os.path.join(d, "lbr.data"), "--", "true"],
                               capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return r.returncode == 0


def missing(exp, cfg):
    """Why an experiment, or some of its configs, cannot run here.

    -> {config name, or '*' for all of them: reason}. Empty if nothing is missing.
    """
    out = {}
    if exp.name == "heldout_fp":
        absent = [p for p in FP_PROGRAMS if not (config.FP_BIN / p).exists()]
        if absent:
            return {"*": f"no frame-pointer build of {', '.join(absent)}: run bash scripts/build_fp.sh"}
    for c in exp.all_configs():
        if c.ftrace and not ftrace.traceable(cfg.get("tick", {}).get("functions", [])):
            out[c.name] = "the ftrace function profiler, or every function in [tick], is absent"
        if c.trace and not nmitrace.tracefs():
            out[c.name] = "the tracepoint nmi:nmi_handler is absent"
        if c.tool == "perf" and c.callgraph == "lbr" and not lbr_supported():
            out[c.name] = "this CPU cannot record call stacks from the last branch record (LBR)"
    return out


def features(cfg):
    """What the addendum's experiments need -> [(experiment, what, ok, detail)]."""
    tick = cfg.get("tick", {})
    names = tick.get("functions", [])
    found = ftrace.traceable(names)
    hz, full = kernel_option("HZ"), kernel_option("NO_HZ_FULL")
    label = tick.get("timer_interrupt", "")
    irqs = timer_interrupts(cfg["cpus"]["workload"], label)
    built = [p for p in FP_PROGRAMS if (config.FP_BIN / p).exists()]
    log = _sh(["dmesg"])
    return [
        ("all", "boot kind", True, variant(cfg)),
        ("callgraph", "LBR call stacks", lbr_supported(), "the lbr configurations are skipped if absent"),
        ("mitigations", "tracepoint nmi:nmi_handler", bool(nmitrace.tracefs()), ""),
        ("mitigations", "GHES present", os.path.isdir("/sys/module/ghes"),
         "ghes-off boots will match default ones if absent"),
        ("tick", "CONFIG_HZ readable", hz.isdigit(), hz),
        ("tick", "CONFIG_NO_HZ_FULL (for nohz-full boots)", full == "y", full),
        ("tick", "tick functions traceable", found == names,
         ", ".join(f"{n}: {'yes' if n in found else 'no'}" for n in names)),
        ("tick", f"timer interrupts ({label})", irqs is not None, "" if irqs is None else str(irqs)),
        ("scope", "docker", shutil.which("docker") is not None, ""),
        ("gaps", "kernel log readable", log not in ("", "n/a"), ""),
        ("heldout_fp", "frame-pointer builds", len(built) == len(FP_PROGRAMS),
         f"{', '.join(built) or 'none'} of {', '.join(FP_PROGRAMS)} (scripts/build_fp.sh)"),
    ]


# Imports Python's bcc module (which loads libbcc) and prints both files.
_BCC_PROBE = ("import bcc, inspect, os\n"
              "lib = next((l.split()[-1] for l in open('/proc/self/maps') if 'libbcc.so' in l), 'n/a')\n"
              "print(inspect.getfile(bcc)); print(os.path.realpath(lib))")


def ebpf_libs(cfg):
    """Which libbcc and Python bcc module bpftrace and BCC really load, [tools] applied.

    Recorded in the state file of every session, and checked by preflight when
    [tools] redirects them.
    """
    from .profilers import BCC, ebpf_env
    env = ebpf_env(cfg.get("tools"))
    out = {}
    bt = shutil.which("bpftrace")
    if bt:
        out["bpftrace_version"] = _sh([bt, "--version"], env) or "n/a (it crashed)"
        line = next((ln for ln in _sh(["ldd", bt], env).splitlines() if "libbcc.so" in ln), "")
        out["bpftrace_libbcc"] = (os.path.realpath(line.split("=>")[1].split("(")[0].strip())
                                  if "=>" in line else "n/a")
    if shutil.which(BCC):
        # the interpreter of BCC's own scripts (their first line), not a virtualenv's
        py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else "python3"
        got = _sh([py, "-c", _BCC_PROBE], env).splitlines()
        out["bcc_python"], out["bcc_libbcc"] = got if len(got) == 2 else ("n/a", "n/a")
    return out


def ebpf_problems(cfg):
    """[(level, message)] for bpftrace and BCC: errors when [tools] redirects them."""
    tools = cfg.get("tools") or {}
    lib, py = tools.get("ebpf_lib_dir", ""), tools.get("ebpf_python_dir", "")
    level = "error" if lib or py else "warn"
    fix = "run: sudo scripts/machine2_setup.sh ebpf" if lib or py else "see MACHINE2_RUNBOOK.md, troubleshooting"
    out = []
    if lib and not os.path.exists(os.path.join(lib, "libbcc.so.0")):
        return [("error", f"{lib}/libbcc.so.0 is missing ({fix})")]
    if py and not os.path.exists(os.path.join(py, "bcc", "__init__.py")):
        return [("error", f"{py}/bcc is missing ({fix})")]
    got = ebpf_libs(cfg)
    if got.get("bpftrace_version", "bpftrace").startswith("n/a"):
        out.append((level, f"bpftrace crashes at start, e.g. two LLVM copies ({fix})"))
    if lib:
        want = os.path.realpath(os.path.join(lib, "libbcc.so.0"))
        for key in ("bpftrace_libbcc", "bcc_libbcc"):
            if key in got and got[key] != want:
                out.append(("error", f"{key.split('_')[0]} loads {got[key]}, not {want} ({fix})"))
    if py and "bcc_python" in got and not got["bcc_python"].startswith(py.rstrip("/") + "/"):
        out.append(("error", f"BCC imports the Python module {got['bcc_python']}, not the one in {py} ({fix})"))
    return out


def boot_id():
    return read("/proc/sys/kernel/random/boot_id")[:8]


def snapshot(cfg=None):
    cpu = [ln for ln in _sh(["lscpu"]).splitlines()
           if ln.startswith(("Model name", "CPU(s)", "Socket", "Core(s)", "Thread", "L1", "L2",
                             "L3", "NUMA"))]
    files = {p: read(p) for p in sorted(json.loads(STATE.read_text()))} if STATE.exists() else {}
    return {
        "boot_id": boot_id(), "kernel": platform.release(), "perf": _sh(["perf", "--version"]),
        "cmdline": read("/proc/cmdline"), "mitigations": mitigations_tag(), "ghes": ghes_tag(),
        "nohz": nohz_tag(), "config_hz": kernel_option("HZ"),
        "config_no_hz_full": kernel_option("NO_HZ_FULL"),
        "vulnerabilities": {os.path.basename(p): read(p) for p in sorted(glob.glob(f"{VULN}/*"))},
        "lscpu": cpu, "microcode": next((ln.split(":")[1].strip() for ln in
                                         read("/proc/cpuinfo", "").splitlines()
                                         if ln.startswith("microcode")), "n/a"),
        "uncore_min": read(f"{UNCORE}/package_00_die_00/min_freq_khz"),
        "uncore_max": read(f"{UNCORE}/package_00_die_00/max_freq_khz"),
        "git": _sh(["git", "-c", f"safe.directory={config.ROOT}", "-C", str(config.ROOT), "rev-parse", "HEAD"]),
        "git_dirty": bool(_sh(["git", "-c", f"safe.directory={config.ROOT}", "-C", str(config.ROOT), "status", "--porcelain",
                               "--", *CODE])),
        "settings": files,
        "ebpf": ebpf_libs(cfg) if cfg else {},
        "tools": (cfg or {}).get("tools", {}),
    }


def preflight(cfg):
    """List of (level, message); level is 'error' or 'warn'."""
    out = []

    def check(ok, msg, level="error"):
        if not ok:
            out.append((level, msg))

    check(platform.system() == "Linux", "Linux is required")
    check(hasattr(os, "geteuid") and os.geteuid() == 0, "run as root (sudo)")
    for exe in ("perf", "taskset", "gcc", "make"):
        check(shutil.which(exe), f"{exe} is not installed (scripts/install.sh)")
    c = cfg["cpus"]
    iso = read("/sys/devices/system/cpu/isolated", "")
    have = set(config.parse_cpus(iso)) if iso not in ("", "n/a") else set()
    want = set(config.parse_cpus(c["isolated"]))
    check(want <= have, f"CPUs {sorted(want - have)} are not isolated (scripts/isolate.sh, then reboot)")
    check({c["workload"], c["profiler"], c["ruler"]} <= want,
          "workload, profiler and ruler CPUs must all be in cpus.isolated")
    for cpu in (c["workload"], c["profiler"], c["ruler"]):
        sib = read(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list", "")
        if sib not in ("", "n/a"):
            check(set(config.parse_cpus(sib)) <= want, f"CPU {cpu} has a non-isolated sibling ({sib})")

    def l3(cpu):
        return read(f"/sys/devices/system/cpu/cpu{cpu}/cache/index3/shared_cpu_list", "")
    check(l3(c["workload"]) == l3(c["profiler"]), "workload and profiler should share an L3", "warn")
    check(l3(c["workload"]) != l3(c["ruler"]), "the ruler should not share the workload's L3", "warn")

    k = "/proc/sys/kernel/"
    check(read(k + "nmi_watchdog") == "0", "nmi_watchdog is on (run: metaprof harden)")
    check(read(k + "perf_cpu_time_max_percent") == "0", "sample throttling is on (run: metaprof harden)")
    check(int(read(k + "perf_event_max_sample_rate", "0")) >= 10_000_000,
          "perf_event_max_sample_rate is too low (run: metaprof harden)")
    check(read("/sys/devices/system/cpu/intel_pstate/no_turbo", "1") == "1", "Turbo Boost is on (run: metaprof harden)")
    # AMD and other acpi-cpufreq machines: a global switch and one per policy
    boost = ["/sys/devices/system/cpu/cpufreq/boost", *glob.glob("/sys/devices/system/cpu/cpufreq/policy*/boost")]
    on = [p for p in boost if read(p, "0") not in ("0", "n/a")]
    check(not on, f"CPU boost is on in {on[0] if on else ''} (run: metaprof harden)")
    for cpu in (c["workload"], c["profiler"], c["ruler"]):
        gov = read(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor", "performance")
        check(gov in ("performance", "n/a"), f"CPU {cpu} uses the {gov} governor, not performance (run: metaprof harden)")
    data = Path(cfg["measure"]["data_dir"])
    data.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(data).free / 1e9
    check(free >= cfg["measure"]["min_free_gb"], f"only {free:.1f} GB free in {data}")
    check(uncore_available(), "uncore frequency cannot be pinned; the `uncore` experiment is skipped", "warn")
    if _sh(["systemd-detect-virt"]) not in ("none", "n/a", ""):
        out.append(("warn", "this looks like a virtual machine; its PMU may be unreliable"))
    others = [p for p in _sh(["pgrep", "-ax", "perf|bpftrace"]).splitlines() if p]
    check(not others, f"another profiler is running: {others}")
    out += ebpf_problems(cfg)
    return out
