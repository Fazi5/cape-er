# CAPE-MPI

This isolated W2 driver uses one MPI rank per PC with an OpenMP team on each.
It reads CAPE-Cost and the original scheduler from the adjacent folders.
It creates a temporary build under /tmp on each host. The original sources,
datasets and archived results are read-only inputs. Use Ubuntu WSL with Python
3.10+, Open MPI, mpicxx, g++, procps and enough memory for the replicated input.
Run from a clean checkout of the same revision on both hosts.

## Local workflow

Use a single Ubuntu terminal. Wait for the previous CAPE-Cost run to validate
and release the queue lock. Each command runs independently. Omit --execute to
preview the number of launches.

```bash
cd /mnt/c/Work/PDC/cape-er-repo/CAPE-MPI
export CAPE_PDC_DIR=/mnt/c/Work/PDC/PDC2020-C/runner
python3 -B check.py
python3 -u -B bench.py smoke --threads 12 --execute
python3 -u -B bench.py synthetic --threads 12 --profiles 1 --repeats 1 --execute
```

Check uses an invented fixture with a large split partition and known candidate
counts. It tests one rank and two ranks with equal and unequal weights. No
research input is needed. Smoke additionally exercises the calibration and
profiled launch sequence and produces a permanent run directory.

The optional local PDC test is much slower. One repeat is a feasibility test.

```bash
python3 -u -B bench.py pdc --threads 12 --profiles 1 --repeats 1 --execute
```

Local runs compare a 12-thread rank with two unbound ranks sharing those CPUs
(4 and 8 threads at the default desktop setting). Rates for the unequal teams
are measured separately. They contend for one machine during execution. Use
local runs for validation only. Speedup and capacity efficiency are deliberately
blank in local reports.

## Two hosts later

Run from the controller after checking passwordless SSH, compatible MPI
installations and the network interface used by Open MPI. The remote must be
reachable by IPv4 through the controller user's SSH config with a matching
remote username or a configured User. This code does not edit SSH, firewall
or OS settings. Obtain the actual addresses, subnet and absolute paths first.
The example assumes desktop as controller and laptop as peer. On the laptop
use its own Linux checkout and verified data path. Each system must have the
same input and implementation. Only the controller launches commands.

```bash
args=(--threads 12 --peer-threads 20 --local-ip "$DESKTOP_IP" --peer "$LAPTOP_IP"
      --subnet "$LAN_CIDR" --peer-dir "$LAPTOP_REPO/CAPE-MPI"
      --peer-data "$LAPTOP_RUNNER")
python3 -u -B bench.py smoke "${args[@]}" --execute
python3 -u -B bench.py synthetic "${args[@]}" --profiles 3 --repeats 3 --execute
python3 -u -B bench.py pdc "${args[@]}" --profiles 3 --repeats 3 --execute
```

The remote SSH helper locks its queue, builds locally and stages its own data.
It stays alive for the duration of the run. Each host needs scratch space for
both calibration and evaluation inputs. No dataset is sent over MPI. Verify
the smoke stage before launching expensive runs. MPI startup, host discovery,
SSH and network transport must be checked on the real LAN.

## Experimental design

| Suite | Standalone GlobalSparse calibration | Evaluation |
|---|---|---|
| smoke | small known fixture | larger known fixture |
| synthetic | h=1, data seed 4 | h=1, data seed 6 |
| pdc | PDC2020-C 1M Brand | PDC2020-C 2M Brand |

Both synthetic inputs have 1,000 partitions and maximum size 8,000.
PDC subsets overlap. The 1M profile tests transfer to a larger input from
the same corpus. It is not a disjoint validation set. The PDC manifest and
selected TSVs must match their pinned checksums. Scientific suites also check
record, partition, pair and candidate counts and candidate hashes against
prior W2 single-process runs. Every policy must agree on true matches too.

Each real two-host repeat has five configurations: controller only, peer only,
equal weights, thread-count weights and profiled weights. Capacity is median
GlobalSparse execution throughput (pairs/ms) on the calibration input.
The same frozen weights serve all strategies. The runner shuffles configuration
order and uses a common shuffled strategy order per repeat. Three repeats
produce 60 evaluation strategy measurements per suite plus six standalone
calibrations. Repeats reuse planner seed 1.

Rank 0 runs the original weighted LPT scheduler with row splitting above
total_pairs/(4*ranks). It checks that every row contributing pairs appears
exactly once, then scatters ranges. Every rank calibrates predicates locally
and draws the same full-input global sample. Predicate prices and hence global
orders can differ across hosts. The frozen global ordering is shared within a
rank for globalSparse. Fixed and original cape retain their materialisation
policies. CAPE-Cost uses the original 3% soft discovery budget and 10% initial
opportunity assumption per rank. Both adaptive strategies use assigned pair
counts and sample from rank-owned row slices. An original partition can have
one local override on each rank. Do not sum these as distinct partitions.

build.py creates a temporary translation unit with explicit checked edits to
the original CAPE-Cost sampling and cost accounting sites. It extracts the
assignment function from src/cape_mpi.cpp. Review the adapter if upstream
code changes. MPI calls run only on the main thread.

## Reading results

Use only runs with COMPLETE. Inspect manifest.json, weights.json, run.log,
raw.csv, paired.csv and summary.csv. Measurements are logged when each MPI
launch returns. Large inputs can take several minutes per launch.

- raw.csv contains one row per rank per strategy, including training launches.
  Global counts and wall times repeat across ranks. Never sum them. Per-rank
  load, calibration, planning, execution, discovery, budget and work counts
  are separate. Launch duration includes process startup and teardown.
- wall_ms measures maximum elapsed time from synchronized start through
  planning, execution and output reduction. The assignment timer includes
  coverage checks and work distribution. Median total charges that one common
  assignment once to each strategy as a standalone scenario. Excludes startup,
  loading, training, predicate calibration and monitoring gathers.
- paired.csv compares each strategy with globalSparse within a launch.
  Positive saved_pct means faster. summary.csv gives medians and execution
  imbalance (maximum divided by mean rank execution time).
- Speedup compares the faster standalone median for that same strategy to
  the two-host median. Capacity efficiency is 1/(Tdual*(1/Tlocal+1/Tpeer)).
  These measure scaling. Use paired.csv to assess planner improvement.
