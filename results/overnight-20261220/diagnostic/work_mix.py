"""Offline PDC work-mix diagnostic for commit 072364a. See ../README.md.

Run with Python 3.11+ and g++ on Linux/WSL. Set CAPE_PDC_DIR to the
directory containing pdc_2m_brand.tsv. The CSV goes to standard output.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

ARCHIVE = Path(__file__).resolve().parents[1]
ROOT = ARCHIVE.parents[1]
PDC = ARCHIVE / "mpi/night-20261220-033147/pdc"
SAMPLES = 300_000
POLICIES = ("equal", "threads", "profiled")

# Use the exact production scheduler and predicate implementations. The
# original driver passes pair counts to assign() and uses W2 for Fixed.
PROGRAM = r"""
#include <random>
#include <iomanip>
#define CAPE_NO_MAIN
#include "cape.cpp"
#include "assign.hpp"

int main(int argc, char **argv) {
    cout << setprecision(14);
    load(argv[1]);
    vector<double> cost;
    for (const auto &p : P) cost.push_back(p.pairs());
    Plan pl{{{3,4,5}, {0,1,4}, {2,5,6}}};
    mt19937_64 rng(426);
    const int n = stoi(argv[4]);
    for (auto wt : vector<vector<double>>{{1,1}, {20,12}, {stod(argv[2]),stod(argv[3])}}) {
        auto ranks = assign("lpt+split", 2, wt, cost);
        for (const auto &jobs : ranks) {
            // Index the upper triangle of each assigned slice by pair number.
            vector<u64> end;
            vector<int> ii, hi;
            u64 total = 0;
            for (auto w : jobs) {
                const auto &p = P[w.q];
                for (int i = p.lo + w.i0; i < p.lo + w.i1; ++i) {
                    total += p.hi - i - 1;
                    end.push_back(total);
                    ii.push_back(i);
                    hi.push_back(p.hi);
                }
            }
            uniform_int_distribution<u64> pick(0, total - 1);
            double units[NPRED] = {}, calls[NPRED] = {}, checks = 0, sum_sq = 0;
            for (int k = 0; k < n; ++k) {
                auto x = pick(rng);
                auto l = upper_bound(end.begin(), end.end(), x) - end.begin();
                int i = ii[l], j = hi[l] - int(end[l] - x);
                u64 ev[NPRED] = {};
                eval_pair(pl, R[i], R[j], ev);
                // A skipped predicate contributes zero work to this pair.
                for (int t = 0; t < NPRED; ++t) {
                    if (!ev[t]) continue;
                    double v = proxy(t, R[i], R[j]);
                    units[t] += v;
                    calls[t]++;
                    checks++;
                    if (t == TITLE_ED) sum_sq += v*v;
                }
            }
            double mean = units[TITLE_ED] / n;
            cout << total << " " << checks/n << " " << units[TITLE_JAC]/n
                 << " " << units[DESC_JAC]/n << " " << units[MODEL_ED]/n
                 << " " << calls[TITLE_ED]/n << " " << mean
                 << " " << sqrt((sum_sq/n - pow(mean,2))/n) << endl;
        }
    }
}
"""


def sample(dataset, weights):
    legacy = (ROOT / "src/cape_mpi.cpp").read_text()
    scheduler = legacy[legacy.index("static vector<vector<Work>> assign("):legacy.index("int main(")]
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "offline"
        (Path(tmp) / "assign.hpp").write_text(scheduler)
        subprocess.run(
            ["g++", "-I", tmp, "-I", str(ROOT / "CAPE-Cost/src"), "-x", "c++",
             "-O2", "-std=c++17", "-fopenmp", "-o", str(exe), "-"],
            text=True, input=PROGRAM, check=True,
        )
        return subprocess.check_output(
            [str(exe), str(dataset), *map(str, weights), str(SAMPLES)], text=True
        ).splitlines()


def main():
    test = json.loads((PDC / "manifest.json").read_text())["nodes"][0]["inputs"]["test"]
    dataset = Path(os.getenv("CAPE_PDC_DIR", ROOT.parent / "PDC2020-C/runner")) / test["name"]
    with dataset.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != test["sha256"]:
            raise ValueError(f"Input differs from archived test data: {dataset}")
    with (PDC / "raw.csv").open(newline="") as f:
        raw = [r for r in csv.DictReader(f) if r["strategy"] == "fixed"]

    def fixed(policy, rank):
        rows = [r for r in raw if r["policy"] == policy and int(r["rank"]) == rank]
        if len(rows) != 3 or {int(r["rep"]) for r in rows} != {1, 2, 3}:
            raise ValueError(f"Unexpected repetitions for {policy}, rank {rank}")
        return rows, statistics.median(float(r["exec_ms"]) for r in rows)

    # Both single-host runs have one rank, numbered zero on that host.
    solo = [fixed(policy, 0) for policy in ("local", "peer")]
    result = sample(dataset, json.loads((PDC / "weights.json").read_text()))
    if len(result) != 2 * len(POLICIES):
        raise ValueError("Unexpected number of sampled assignments")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow((
        "policy,rank,host,pairs,sample_size,fixed_sample_evals_per_pair,"
        "title_tokens_per_pair,desc_tokens_per_pair,model_cells_per_pair,"
        "title_ed_rate,title_cells_per_pair,title_cells_se,fixed_logged_evals_per_pair,"
        "fixed_median_ns_per_pair,pair_share,estimated_title_cell_share,"
        "normalized_exec_time,normalized_sum"
    ).split(","))
    for i, policy in enumerate(POLICIES):
        group = [line.split() for line in result[2*i:2*i+2]]
        pairs = [int(s[0]) for s in group]
        cells = [n * float(s[6]) for n, s in zip(pairs, group)]
        dual = [fixed(policy, rank) for rank in range(2)]
        norm = [d[1] / s[1] for d, s in zip(dual, solo)]
        for rank, s in enumerate(group):
            rows, elapsed = dual[rank]
            host = solo[rank][0][0]["host"]
            if not all(r["owned_pairs"] == s[0] and int(r["pairs"]) == sum(pairs)
                       and r["host"] == host for r in rows):
                raise ValueError(f"Assignment mismatch for {policy}, rank {rank}")
            if len({r["evals"] for r in rows}) != 1:
                raise ValueError("Fixed predicate counts varied across repetitions")
            out.writerow([
                policy, rank, host, pairs[rank], SAMPLES, *s[1:],
                int(rows[0]["evals"]) / pairs[rank], elapsed * 1e6 / pairs[rank],
                pairs[rank] / sum(pairs), cells[rank] / sum(cells), norm[rank], sum(norm),
            ])


if __name__ == "__main__":
    main()
