# Parallel Fuzzing-Oriented Program Input Generation

CIIC 5019 - High-Performance Computing

This project compares a sequential mutation-based fuzzer with OpenMP, MPI4Py and a hybrid implementation on a synthetic shopping-basket pricing function. The target is self-contained; no external systems, credentials, or datasets are used. The four seeded defects are harmless pricing errors. All experiments use the same native C target and mutation engine.

## Requirements

- Python 3.10 or later, C compiler, OpenMP runtime, MPI runtime (Open MPI or MPICH) and Python dependencies in `requirements.txt`.
- macOS (Homebrew):

```sh
brew install libomp open-mpi uv
uv python install 3.13
uv venv --managed-python --python 3.13 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

- Ubuntu/Debian:

```sh
sudo apt install build-essential libopenmpi-dev openmpi-bin python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Reproduce

```sh
python run_project.py --output results --repo-url https://github.com/angelramos1/parallel-fuzzing-hpc
```

The runner builds the native library, validates the target and each architecture, runs three trials per configuration, saves raw measurements and environment details, and generates `results/Final_Report.pdf`. Set `--repo-url` to the public repository URL to include it in the report. Use `--local-only` for a sequential/OpenMP-only run (not the complete architecture comparison) or `--quick` for reduced workloads. Run without other heavy workloads. If using Open MPI and ranks are bound to individual cores, set `OMPI_MCA_hwloc_base_binding_policy=none` before running so hybrid ranks can use multiple threads. Do not run more workers than the available CPUs unless intentionally studying oversubscription.

## Archived measurements

The `measurements/` directory contains the 114 original trials from an Apple M4 Mac, including `raw.json` (full coverage histories), `raw.csv` (per-trial summaries), `system.json`, `validation.txt`, and terminal screenshot evidence. The report can be regenerated from these measurements without running new benchmarks:

```sh
python make_report.py --output measurements --repo-url https://github.com/angelramos1/parallel-fuzzing-hpc --screenshot measurements/terminal_excerpt.png
```

## Implementation

- `fuzz.c`: deterministic toy target, reference oracle, worker-local mutation, corpus, coverage and duplicate tracking, OpenMP execution.
- `campaign.py`: executes and merges worker states; MPI mode uses `allgather` for coverage/corpus exchange and a final rank reduction for counts and bitmap gathering for exact distinct inputs.
- `test_project.py`: target/oracle and merge tests.
- `validate_local_replay.py`: additional local deterministic-replay check (after building the library).
- `config.json`: input counts, worker counts, seeds and synchronization intervals.
- `run_project.py`: compilation, validation and experiments.
- `make_report.py`: produces tables, figures and research report from raw results.

### Synthetic data and metrics

Inputs are 20-bit integers encoding four five-bit fields (product group, quantity pattern, discount, shipping zone). Each input defines a 64-item basket, with deterministic prices and quantities. A reference function checks the expected total. Four independent pricing errors are intentionally inserted. Coverage consists of 32 input-category bins and eight defect-predicate outcomes; it is explicit instrumentation, not compiler-measured line coverage. A worker starts with `0x84210` and retains a seed only when it increases its coverage; coverage representatives are exchanged at the end of each round. All input IDs are recorded using a bitset over the exact input domain. The final union provides the unique input count; duplicates are total executions minus distinct inputs. The timed campaign includes worker computation and periodic synchronization, excluding setup, startup, reporting and final bitmap aggregation. MPI elapsed time is the maximum rank duration; communication time is the maximum of accumulated rank allgather times (includes waiting).

The strong scaling study keeps total input count fixed; weak scaling keeps input count per worker fixed. Synchronization intervals are per worker. Speedup uses the median sequential time for matching input count and interval; efficiency divides speedup by the total worker count. Three random seeds are recorded per configuration. All results are from actual execution, not predicted data.
