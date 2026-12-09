# Performance Analysis: Meta-Profiling

This repository contains the architecture, target application, and scripts for our **Meta-Profiling (Instrumentation of Instrumentation)** research project.

Our research quantifies the "observer effect" of Linux profilers: what does `perf record` (and eBPF profilers) cost, who pays it, and what does it depend on? Every profiled window is measured from both sides at once: the profiler's own process on CPU 7 and the workload it slows down on CPU 6, with `perf stat` in counting mode as the outer ruler on the other socket (CPU 14). The main finding so far: measuring the profiler's process alone sees about 2% of its work, and about 45% of the cost happens inside the PMU interrupt handler, where every hardware counter is off.

## Repository Structure

- **[`meta_profiling_deliverables/`](meta_profiling_deliverables/)**: the experiment pipeline.
  - [`run_paper_experiments.sh`](meta_profiling_deliverables/run_paper_experiments.sh): **the paper's campaign driver** (resumable phases, see below).
  - [`dummy_workload_test/`](meta_profiling_deliverables/dummy_workload_test/): `run_hypotheses_dummy.py` (H1, H1W, H2, H3, two-sided), `run_mechanisms.py` (NMI handler timing, H5 eBPF/mechanism comparison, lifecycle cost), workloads `dummy_workload.c` and `synth_wl.c` (controlled stack depth and working set).
  - [`go_api_test/`](meta_profiling_deliverables/go_api_test/): H4 on the Go microservice under constant work (1,000 POST requests per run).
  - [`common/`](meta_profiling_deliverables/common/): `perf_stat_ruler.py` (outer ruler), `perf_record_stats.py` (lost/throttle/sample counts), `analyze_v2.py` (report, statistics, figures), `system_harden.sh`.
  - [`results/`](meta_profiling_deliverables/results/): one folder per session. `paper_20261128_232001/` is the paper's main run. Older folders (`archive_bpftrace/`, `verify_*`) used the single-sided method and are kept for reference only.
  - `run_full_experiments.sh`, `verify_setup.sh`, `common/analyze_hypotheses.py`: the July pipeline (single-sided), superseded.

- **[`paper/`](paper/)**: the paper draft (`main.tex`), bibliography and the script that regenerates its figures from the session CSVs.

- **[`docs/`](docs/)**: hypothesis framework, NUMA topology analysis, code review findings and project notes.

- **[`microservice/`](microservice/)**: the target Go REST API, instrumented with Prometheus metrics. Exposes `/metrics`, `/healthz`, `/users` (I/O-bound) and `/compute` (CPU-bound).

- **[`config/`](config/)**: configuration for the surrounding observability stack (Prometheus, Nginx, PostgreSQL, Grafana).

- **[`loadtest/`](loadtest/)**: `k6` scripts for generating traffic against the microservice.

- **`docker-compose.yml`**: boots the multi-tier stack that the Go API experiments profile.

## CPU Roles

| CPU | Role |
|-----|------|
| 6  | workload (`dummy_workload`, `synth_wl`, or the Go API) |
| 7  | profiler under study (`perf record`, BCC `profile`, `bpftrace`) |
| 14 | `perf stat` (outer ruler, other socket) |

Required kernel parameter: `isolcpus=6,7,14,15,22,23,30,31` (includes the hyper-thread siblings).

## Running the Pipeline

See [docs/experiment_plan.md](docs/experiment_plan.md) for what each phase answers, and [docs/paper_results_explained.md](docs/paper_results_explained.md) for the results so far.

```bash
cd meta_profiling_deliverables
sudo bash common/system_harden.sh                   # turbo off, THP off, ASLR off, IRQs moved
sudo bash run_paper_experiments.sh check            # pre-flight (~1 min)
sudo bash run_paper_experiments.sh all              # main campaign (~10 h)

# Experiments still needed for the paper (~4.5 h), into the main session:
sudo bash run_paper_experiments.sh --session paper_20261128_232001 followup
```

Each session folder holds the CSVs, `system_state.txt`, `run.log`, `report.md` and `figures/`. A phase whose CSV exists is skipped, so an interrupted run is resumed by repeating the command with `--session`.
