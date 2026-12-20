"""Cross-machine analysis of frozen-plan replay runs, computed from raw timings.csv only.

usage: python3 -B analyse_replay.py <laptop_runs_dir> <desktop_replay_dir> <out_dir>
  laptop_runs_dir    folder holding the laptop H1-/H0-/A-/B-/C- run directories
  desktop_replay_dir results/replay-desktop from commit 45b80d0
Writes cross_machine_comparison.csv and per_input_long.csv. Savings are medians of
within-repetition paired differences against frozen globalSparse (positive = faster).
"""
import csv, glob, math, os, statistics as st, sys
from pathlib import Path

STRATS = ["globalReplay", "fixed", "capeCost", "costPoint", "auditSelected"]
USES = (1, 2, 5, 10, 50)
lap, desk, out = map(Path, sys.argv[1:4])
out.mkdir(parents=True, exist_ok=True)


def load(root):
    data = {}
    for run in sorted(p for p in root.glob("*-*") if p.is_dir() and (p / "COMPLETE").exists()):
        case = run.name.split("-")[0]
        for t in sorted(run.glob("*/timings.csv")):
            rows = [r for r in csv.DictReader(t.open())]
            data[t.parent.name] = dict(case=case, run=run.name, rows=rows,
                                       input_sha=(t.parent / "input.sha256").read_text().split()[0])
    return data


def metrics(entry):
    timed = [r for r in entry["rows"] if r["repeat"] != "0"]
    by = {(r["repeat"], r["strategy"]): r for r in timed}
    reps = sorted({r["repeat"] for r in timed}, key=int)
    base_plan = float(next(r for r in timed if r["strategy"] == "globalSparse")["plan_ms"])
    base_ev = int(next(r for r in timed if r["strategy"] == "globalSparse")["evals"])
    res = {"_globalSparse_exec_ms": st.median(float(by[(k, "globalSparse")]["exec_ms"]) for k in reps),
           "_globalSparse_plan_ms": base_plan}
    for s in STRATS:
        pct, ms = [], []
        for k in reps:
            b, y = float(by[(k, "globalSparse")]["exec_ms"]), float(by[(k, s)]["exec_ms"])
            ms.append(b - y); pct.append(100 * (b - y) / b)
        row = next(r for r in timed if r["strategy"] == s)
        extra = 0.0 if s == "globalReplay" else float(row["plan_ms"]) - base_plan
        gain = st.median(ms)
        m = dict(exec_saved_pct=st.median(pct), exec_saved_pct_min=min(pct), exec_saved_pct_max=max(pct),
                 exec_saved_ms=gain, wins=sum(v > 0 for v in ms), reps=len(ms),
                 local=int(row["local"]), sampled=int(row["sampled"]), plan_ms=float(row["plan_ms"]),
                 extra_plan_ms=extra, eval_reduction_pct=100 * (base_ev - int(row["evals"])) / base_ev)
        for u in USES:
            m[f"net_ms_{u}"] = st.median(u * v - extra for v in ms)
        m["break_even_uses"] = (max(1, math.floor(extra / gain) + 1) if gain > 0 else "none")
        res[s] = m
    return res


L, D = load(lap), load(desk)
wide, long_rows = [], []
for name in sorted(L, key=lambda n: (L[n]["case"], n)):
    ml, md = metrics(L[name]), metrics(D[name])
    seed = name.rsplit("_s", 1)[1] if name.startswith("synthetic") else ""
    for s in STRATS:
        w = dict(case=L[name]["case"], input=name, data_seed=seed, strategy=s,
                 input_hash_equal=L[name]["input_sha"] == D[name]["input_sha"],
                 output_equal=L[name]["rows"][0]["hash"] == D[name]["rows"][0]["hash"]
                 and L[name]["rows"][0]["candidates"] == D[name]["rows"][0]["candidates"]
                 and L[name]["rows"][0]["tp"] == D[name]["rows"][0]["tp"])
        for mach, m in (("desktop", md), ("laptop", ml)):
            for k, v in m[s].items():
                w[f"{mach}_{k}"] = round(v, 4) if isinstance(v, float) else v
            w[f"{mach}_globalSparse_exec_ms"] = round(m["_globalSparse_exec_ms"], 3)
            w[f"{mach}_globalSparse_plan_ms"] = round(m["_globalSparse_plan_ms"], 3)
            long_rows.append(dict(machine=mach, case=w["case"], input=name, strategy=s,
                                  **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in m[s].items()}))
        wide.append(w)
for fn, rows in (("cross_machine_comparison.csv", wide), ("per_input_long.csv", long_rows)):
    with (out / fn).open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
print(f"{len(L)} laptop inputs, {len(D)} desktop inputs, {len(wide)} matched comparisons -> {out}")
