"""Isolated CPU replay of W2. No experiment runs without --execute."""
import argparse
import csv
import datetime
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
COST = ROOT.parent / "CAPE-Cost"
sys.path.insert(0, str(COST))
import bench

CASES = {"A": ("250k", "catbrand"), "B": ("500k", "brand"),
         "C": ("250k", "catprice"), "H0": "0", "H1": "1"}
NAMES = ["globalSparse", "globalReplay", "fixed", "capeCost", "costPoint", "auditSelected"]
MED = statistics.median
BUILD = ["g++", "-O3", "-march=native", "-std=c++17", "-fopenmp", str(ROOT / "replay.cpp")]


def inputs(case):
    value = CASES[case]
    if isinstance(value, str):
        return [dict(name=f"synthetic_h{value}_s{s}", h=value, seed=s) for s in [4, 5, 6]]
    size, key = value
    items, skipped = bench.datasets(SimpleNamespace(suite="scale", sizes=[size], keys=[key]))
    if skipped or len(items) != 1:
        raise ValueError("Unexpected input selection")
    return items


def write(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def analyze(folder, item, repeats):
    with (folder / "timings.csv").open() as f:
        rows = list(csv.DictReader(f))
    blocks = {i: {} for i in range(repeats + 1)}
    signatures = set()
    for row in rows:
        group = blocks[int(row["repeat"])]
        strategy = row["strategy"]
        if strategy in group or int(row["position"]) != len(group):
            raise ValueError("Duplicate or out-of-order measurement")
        group[strategy] = row
        for k in ("records", "partitions", "pairs"):
            if k in item and int(row[k]) != item[k]:
                raise ValueError("Input metadata mismatch")
        signatures.add(tuple(row[k] for k in ("records","partitions","pairs","hash","tp","candidates")))
        if not (0 < float(row["exec_ms"]) < math.inf and 0 <= float(row["plan_ms"]) < math.inf):
            raise ValueError("Bad timing")
    if len(signatures) != 1 or any(set(b) != set(NAMES) for b in blocks.values()):
        raise ValueError("Incomplete run or inconsistent outputs")
    del blocks[0]  # warmups are checked but never aggregated
    paired, summary = [], []
    for name in NAMES:
        if name == "globalSparse":
            continue
        values = []
        for rep, b in blocks.items():
            base, row = b["globalSparse"], b[name]
            ref, elapsed = float(base["exec_ms"]), float(row["exec_ms"])
            saved = ref - elapsed
            # The identical-plan control shares baseline planning, so charge equally.
            extra = 0 if name == "globalReplay" else float(row["plan_ms"]) - float(base["plan_ms"])
            result = dict(dataset=item["name"], strategy=name, repeat=rep, local=int(row["local"]),
                          global_exec_ms=ref, exec_ms=elapsed, extra_plan_ms=extra,
                          saved_exec_ms=saved, saved_exec_pct=100*saved/ref)
            for uses in (1, 2, 5, 10, 50):
                result[f"net_ms_{uses}"] = uses * saved - extra
            values.append(result)
            paired.append(result)
        fields = {k: MED(v[k] for v in values) for k in list(values[0])[3:]}
        gain = fields["saved_exec_ms"]
        threshold = max(1, math.floor(fields["extra_plan_ms"]/gain)+1) if gain > 0 else "no sustained gain"
        summary.append(dict(dataset=item["name"], strategy=name,
                            exec_wins=sum(v["saved_exec_ms"] > 0 for v in values),
                            repeats=repeats, projected_payback_uses=threshold, **fields))
        print(f"{name:15} execution saved {fields['saved_exec_pct']:+.2f}%   one-use net {fields['net_ms_1']:+.2f} ms")
    write(folder / "paired.csv", paired)
    return summary


def run(args, items):
    runs = ROOT / "runs"
    if runs.is_symlink():
        raise ValueError("Refusing redirected runs directory")
    runs.mkdir(exist_ok=True)
    prefix = datetime.datetime.now().strftime(args.case + "-%Y%m%d-%H%M%S-")
    out = Path(tempfile.mkdtemp(dir=runs, prefix=prefix))
    print("Output", out, flush=True)
    files = [ROOT/"run.py", ROOT/"replay.cpp", COST/"bench.py", COST/"gen/gen_synth.py",
             COST/"src/cape.cpp", COST/"src/cost.hpp", COST/"src/discovery.hpp"]
    manifest = dict(options=vars(args), inputs=items, rules=bench.RULES["W2"], build=BUILD,
                    sources={str(p.relative_to(ROOT.parent)): bench.digest(p) for p in files},
                    compiler=subprocess.check_output(["g++", "--version"], text=True),
                    cpu=subprocess.check_output(["lscpu"], text=True))
    (out/"manifest.json").write_text(json.dumps(manifest, indent=2))
    summary = []
    with tempfile.TemporaryDirectory(prefix="replay-") as temp:
        binary = Path(temp)/"cape_replay"
        subprocess.run(BUILD + ["-o", binary], check=True)
        for item in items:
            folder = out/item["name"]
            folder.mkdir()
            print("Preparing", item["name"], flush=True)
            data = Path(temp)/(item["name"]+".tsv")
            if "h" in item:
                subprocess.run([sys.executable, COST/"gen/gen_synth.py", "--parts", "1000",
                                "--max-size", "8000", "--h", item["h"], "--seed", str(item["seed"]),
                                "--out", data], check=True)
            else:
                shutil.copyfile(bench.DATA/data.name, data)
                bench.verify(data, item["sha256"])
            (folder/"input.sha256").write_text(bench.digest(data)+"  "+data.name+"\n")
            subprocess.run([binary, data, str(args.threads), str(args.repeats), str(args.seed)],
                           cwd=folder, check=True)
            summary.extend(analyze(folder, item, args.repeats))
    write(out/"summary.csv", summary)
    (out/"COMPLETE").write_text("All replay blocks validated.\n")
    print("Validated", out, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("case", choices=CASES)
    p.add_argument("--threads", type=int, default=len(os.sched_getaffinity(0)))
    p.add_argument("--repeats", type=int, default=6)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--execute", action="store_true")
    a = p.parse_args()
    if not 1 <= a.threads <= len(os.sched_getaffinity(0)) or a.repeats <= 0 or a.repeats % 6 or not 0 <= a.seed < 2**64:
        p.error("Use available threads, positive multiples of six repeats and a uint64 seed")
    selected = inputs(a.case)
    print("W2", [x["name"] for x in selected], a.threads, "threads", a.repeats, "repeats")
    if a.execute:
        with bench.acquire_lock():
            run(a, selected)
    else:
        print("Preview only. Add --execute to launch.")
