"""Prepare matched strategy blocks. A launch always needs --execute."""
import argparse
import csv
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
import tempfile

from report import validate, summarize

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CAPE_PDC_DIR", ROOT.parent.parent / "PDC2020-C" / "runner")).expanduser().resolve()
PIN = "eeb2ca99798c8051d3ae00d76b0f1402a8566968627bd3dfeed4663e5673d1aa"
RULES = {"W1": "0,3;2,5,1;3,4,5;4,6,2", "W2": "3,4,5;0,1,4;2,5,6", "W3": "3,4,5,0;4,5,2;3,6,1"}
BASE = "fixed global globalSparse cape capeH capePoint capeMatched capeAdmission capeBudget costPoint capeCost".split()
SIZES = ["100k", "250k", "500k", "1m", "2m"]
KEYS = ["brand", "catbrand", "catprice"]
CAP = 4_000_000_000


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise RuntimeError(f"Input hash mismatch for {path}")


def datasets(args):
    if args.suite == "synthetic":
        return [dict(name=f"synthetic_h{h}_s{s}", h=h, seed=s)
                for h in ("0", "0.5", "1") for s in (4, 5, 6)], []
    verify(DATA / "SHA256SUMS", PIN)
    checks = {name: sha for sha, name in
              (line.split() for line in (DATA / "SHA256SUMS").read_text().splitlines())}
    verify(DATA / "summary.csv", checks["summary.csv"])
    with (DATA / "summary.csv").open() as f:
        index = {(r["target"], r["key"]): r for r in csv.DictReader(f)}
    accepted, skipped = [], []
    for size in args.sizes:
        for key in args.keys:
            meta = index[size, key]
            name = f"pdc_{size}_{key}"
            item = dict(name=name, sha256=checks[name + ".tsv"],
                        pairs=int(meta["pairs"]), records=int(meta["offers"]),
                        partitions=int(meta["blocks"]), blocking_recall=float(meta["blocking_recall"]))
            if item["pairs"] > CAP:
                skipped.append(item)
            else:
                accepted.append(item)
    return accepted, skipped


def options():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--execute", action="store_true", help="explicitly build and run the selected suite")
    p.add_argument("--suite", choices=["pilot", "scale", "gpu", "synthetic", "diagnostic"], default="pilot")
    p.add_argument("--sizes", nargs="+", choices=SIZES)
    p.add_argument("--keys", nargs="+", choices=KEYS)
    p.add_argument("--workloads", nargs="+", choices=RULES, default=list(RULES))
    p.add_argument("--threads", type=int, default=len(os.sched_getaffinity(0)))
    p.add_argument("--repeats", type=int)
    p.add_argument("--seeds", nargs="+", type=int, default=[1], help="planner seeds")
    p.add_argument("--include-slow", action="store_true", help="add pilot, size and perpart")
    p.add_argument("--s0", type=int, default=128)
    p.add_argument("--smax", type=int, default=2048)
    p.add_argument("--budget", type=float, default=.03)
    p.add_argument("--opportunity", type=float, default=.10)
    p.add_argument("--switch-ns", type=float, default=0.)
    p.add_argument("--exec-lanes", type=float, default=0.)
    p.add_argument("--plan-lanes", type=float, default=0.)
    a = p.parse_args()
    if a.suite == "synthetic" and (a.sizes or a.keys):
        p.error("size and key filters apply to PDC only")
    a.sizes = a.sizes or (SIZES[1:] if a.suite == "scale" else ["100k"])
    a.keys = a.keys or (["catbrand"] if a.suite == "gpu" else KEYS)
    if a.repeats is None:
        a.repeats = 1 if a.suite == "diagnostic" else 5
    if a.repeats < 1 or not 1 <= a.threads <= len(os.sched_getaffinity(0)):
        p.error("invalid repeats or thread count")
    if not 4 <= a.s0 <= a.smax <= 10_000_000 or not 0 <= a.budget <= 1 or not 0 < a.opportunity <= 1:
        p.error("invalid sampling or budget settings")
    if not 0 <= a.switch_ns < float("inf") or any(x != 0 and not 1 <= x <= a.threads
                                                  for x in (a.exec_lanes, a.plan_lanes)):
        p.error("invalid switching cost or lane count")
    if any(len(xs) != len(set(xs)) for xs in (a.sizes, a.keys, a.seeds, a.workloads)):
        p.error("duplicate settings")
    if any(s < 0 or s >= 2**64 for s in a.seeds):
        p.error("invalid seed")
    return a


def make_plan(a):
    items, skipped = datasets(a)
    strategies = BASE + (["pilot", "size", "perpart"] if a.include_slow else [])
    blocks = []
    for item in items:
        for seed in a.seeds:
            for rep in range(1, a.repeats + 1):
                for w in a.workloads:
                    label = f"{item['name']}_{w}_s{seed}_r{rep}"
                    order = strategies.copy()
                    random.Random(label).shuffle(order)
                    blocks.append(dict(label=label, dataset=item["name"], seed=seed, repeat=rep,
                                       workload=w, order=order))
    return dict(options=vars(a), inputs=items, skipped=skipped, blocks=blocks, rules=RULES,
                pair_cap=CAP, data_dir=str(DATA) if a.suite != "synthetic" else None)


def acquire_lock():
    lock = (Path.home() / ".cape-pdc-queue.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("PDC queue is active. No run started.")
    status = subprocess.run(["pgrep", "-x", "cape|cape_gpu|cape_mpi|cape_cost|cape_cost_gpu|rsync|scp|sftp-server"],
                            stdout=subprocess.DEVNULL)
    if status.returncode != 1:
        raise SystemExit("Another workload is active or the idle check failed. No run started.")
    return lock


def execute(plan, a):
    gpu = a.suite == "gpu"
    diagnostic = a.suite == "diagnostic"
    binary = "cape_cost_gpu" if gpu else "cape_cost"
    env = dict(os.environ, OMP_DYNAMIC="FALSE", OMP_NUM_THREADS=str(a.threads),
               PATH="/usr/local/cuda/bin:" + os.environ["PATH"])
    runs = ROOT / "runs"
    if runs.is_symlink():
        raise RuntimeError("Refusing a redirected output directory")
    runs.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=dt.datetime.now().strftime(f"{a.suite}-%Y%m%d-%H%M%S-"), dir=runs))
    print(f"New run in {out}", flush=True)
    snap = out / "snapshot"
    snap.mkdir()
    for src in ["build.sh", "bench.py", "report.py", "gen/gen_synth.py", "baseline.sha256",
                "src/cape.cpp", "src/cape_gpu.cu", "src/discovery.hpp", "src/cost.hpp"]:
        (snap / src).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / src, snap / src)
    plan["sources"] = {str(p.relative_to(snap)): digest(p) for p in snap.rglob("*") if p.is_file()}
    plan["host"] = [platform.node(), platform.platform(), sys.version]
    plan["openmp"] = {k: v for k, v in env.items() if k.startswith("OMP_")}
    (out / "manifest.json").write_text(json.dumps(plan, indent=2))
    with (out / "run.log").open("x") as log, tempfile.TemporaryDirectory(prefix="cape-cost-") as tmp:
        def call(cmd):
            print(json.dumps(list(map(str, cmd))), file=log, flush=True)
            subprocess.run(cmd, cwd=snap, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)

        call(["g++", "--version"])
        call(["lscpu"])
        if gpu:
            call(["nvcc", "--version"])
            call(["nvidia-smi", "-L"])
        call(["bash", "build.sh", "gpu" if gpu else "cpu"])
        print("binary", digest(snap / binary), file=log)
        for item in plan["inputs"]:
            data = Path(tmp) / (item["name"] + ".tsv")
            if a.suite == "synthetic":
                call([sys.executable, "gen/gen_synth.py", "--parts", "1000", "--max-size", "8000",
                      "--seed", str(item["seed"]), "--h", item["h"], "--out", data])
            else:
                shutil.copyfile(DATA / data.name, data)
                verify(data, item["sha256"])
            print(data.name, digest(data), file=log, flush=True)
            for b in plan["blocks"]:
                if b["dataset"] != item["name"]:
                    continue
                print(b["label"], flush=True)
                path = out / (b["label"] + ".csv")
                cmd = [snap / binary, "--data", data, "--rules", RULES[b["workload"]],
                       "--strategy", ",".join(b["order"]), "--label", b["label"], "--csv", path,
                       "--seed", str(b["seed"])]
                for k in ("threads", "s0", "smax", "budget", "opportunity", "switch_ns", "exec_lanes", "plan_lanes"):
                    cmd.extend(["--" + k.replace("_", "-"), str(getattr(a, k))])
                if gpu:
                    cmd.extend(["--gpu-cost", "--reps", "5"])
                if diagnostic:
                    cmd.extend(["--trace", out / "decisions.csv", "--audit", out / "audit.csv"])
                call(cmd)
                validate(path, b, item, gpu)
            data.unlink()
    summarize(out)
    (out / "COMPLETE").write_text("All planned blocks validated.\n")


def main():
    a = options()
    plan = make_plan(a)
    for item in plan["skipped"]:
        print(f"Skipping {item['name']} with {item['pairs']} pairs above {CAP}")
    if not plan["blocks"]:
        raise SystemExit("Nothing selected")
    if not a.execute:
        print(json.dumps(plan, indent=2))
        print(f"Plan only. {len(plan['blocks'])} blocks. No build or experiment started.")
        return
    with acquire_lock():
        execute(plan, a)


if __name__ == "__main__":
    main()
