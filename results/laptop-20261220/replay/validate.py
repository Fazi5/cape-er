"""Independent validation of one laptop CAPE-Replay run against its own files and the desktop archive.

usage: python3 -B validate.py <laptop_run_dir> <desktop_replay_dir> <integrity.csv>
Exits non-zero on any failed check. Appends one row per input to integrity.csv.
"""
import csv, glob, json, os, statistics, sys
from pathlib import Path

NAMES = ["globalSparse", "globalReplay", "fixed", "capeCost", "costPoint", "auditSelected"]
run, desk, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
case = run.name.split("-")[0]
problems, rows = [], []

def bad(msg):
    problems.append(msg)

if not (run / "COMPLETE").is_file():
    bad("COMPLETE marker missing")
man = json.loads((run / "manifest.json").read_text())
opt = man["options"]
if (opt["threads"], opt["repeats"], opt["seed"]) != (20, 6, 1):
    bad(f"unexpected options {opt}")
dmatch = [d for d in desk.glob(case + "-*") if d.is_dir()]
if len(dmatch) != 1:
    bad(f"desktop run for {case} not unique: {dmatch}")
ddir = dmatch[0]
summary = list(csv.DictReader((run / "summary.csv").open()))

for item in man["inputs"]:
    name = item["name"]
    f = run / name
    t = list(csv.DictReader((f / "timings.csv").open()))
    r = dict(case=case, input=name, rows=len(t), warmups=0, timed=0, strategies=0,
             outputs_identical=False, evals_stable=False, replay_evals_equal_sparse=False,
             positions_balanced=False, summary_recomputed=False, input_hash_matches_desktop=False,
             output_matches_desktop=False, candidates="", hash="", tp="", status="")
    if len(t) != 42:
        bad(f"{name}: {len(t)} rows, expected 42")
    warm = [x for x in t if x["repeat"] == "0"]
    timed = [x for x in t if x["repeat"] != "0"]
    r["warmups"], r["timed"] = len(warm), len(timed)
    r["strategies"] = len({x["strategy"] for x in t})
    if sorted(x["strategy"] for x in warm) != sorted(NAMES) or len(timed) != 36:
        bad(f"{name}: warmup/timed coverage")
    for rep in range(1, 7):
        if sorted(x["strategy"] for x in timed if x["repeat"] == str(rep)) != sorted(NAMES):
            bad(f"{name}: repeat {rep} incomplete")
    sig = {(x["records"], x["partitions"], x["pairs"], x["candidates"], x["hash"], x["tp"]) for x in t}
    r["outputs_identical"] = len(sig) == 1
    if len(sig) != 1:
        bad(f"{name}: output disagreement {sig}")
    r["candidates"], r["hash"], r["tp"] = t[0]["candidates"], t[0]["hash"], t[0]["tp"]
    ev = {s: {x["evals"] for x in t if x["strategy"] == s} for s in NAMES}
    r["evals_stable"] = all(len(v) == 1 for v in ev.values())
    r["replay_evals_equal_sparse"] = ev["globalReplay"] == ev["globalSparse"]
    if not (r["evals_stable"] and r["replay_evals_equal_sparse"]):
        bad(f"{name}: predicate counts unstable or control differs")
    r["positions_balanced"] = all(sorted(int(x["position"]) for x in timed if x["strategy"] == s) == list(range(6)) for s in NAMES)
    if not r["positions_balanced"]:
        bad(f"{name}: positions not balanced")
    # Recompute the per-strategy medians that run.py wrote to summary.csv.
    ok = True
    for s in NAMES[1:]:
        vals = []
        for rep in range(1, 7):
            b = next(x for x in timed if x["repeat"] == str(rep) and x["strategy"] == "globalSparse")
            y = next(x for x in timed if x["repeat"] == str(rep) and x["strategy"] == s)
            vals.append(100 * (float(b["exec_ms"]) - float(y["exec_ms"])) / float(b["exec_ms"]))
        srow = next(x for x in summary if x["dataset"] == name and x["strategy"] == s)
        ok &= abs(statistics.median(vals) - float(srow["saved_exec_pct"])) < 1e-6
        ok &= int(srow["exec_wins"]) == sum(v > 0 for v in vals)
    r["summary_recomputed"] = ok
    if not ok:
        bad(f"{name}: summary.csv does not match recomputation")
    lh = (f / "input.sha256").read_text().split()[0]
    dh = (ddir / name / "input.sha256").read_text().split()[0]
    r["input_hash_matches_desktop"] = lh == dh
    if lh != dh:
        bad(f"{name}: input hash {lh} differs from desktop {dh}")
    dt = next(csv.DictReader((ddir / name / "timings.csv").open()))
    r["output_matches_desktop"] = (dt["candidates"], dt["hash"], dt["tp"]) == (r["candidates"], r["hash"], r["tp"])
    if not r["output_matches_desktop"]:
        bad(f"{name}: output differs from desktop")
    r["status"] = "PASS" if not [p for p in problems if p.startswith(name)] else "FAIL"
    rows.append(r)
    print(f"{r['status']}: {case} {name}: {r['rows']} rows ({r['warmups']} warmup, {r['timed']} timed), "
          f"candidates {r['candidates']} hash {r['hash']} tp {r['tp']}, desktop match {r['output_matches_desktop']}, "
          f"input match {r['input_hash_matches_desktop']}")

new = not out.exists()
with out.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    if new:
        w.writeheader()
    w.writerows(rows)
if problems:
    print("VALIDATION FAILED:", *problems, sep="\n  ")
    sys.exit(1)
print(f"VALIDATION PASSED: {case} ({len(rows)} inputs)")
