"""Validate complete randomized blocks, then compute paired savings."""
import csv
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics
import sys

COST = {"capeMatched", "capeCost", "capeBudget", "capeAdmission", "costPoint"}


def validate(path, block, item, gpu):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    expected = Counter((d, s) for d in (["cpu", "gpu"] if gpu else ["cpu"]) for s in block["order"])
    if Counter((r.get("device", "cpu"), r["strategy"]) for r in rows) != expected:
        raise ValueError(f"{path} missing or duplicate strategy/device rows")
    for r in rows:
        if None in r or None in r.values() or r["label"] != block["label"] or r.get("hash_match_cpu", "1") != "1":
            raise ValueError(f"{path} malformed or mismatched row")
        for name in ("pairs", "records", "partitions"):
            if name in item and int(r[name]) != item[name]:
                raise ValueError(f"{path} wrong {name}")
        times = [float(r.get(k, 0)) for k in ("plan_ms", "exec_ms", "total_ms", "plan_upload_ms")]
        if any(not math.isfinite(t) or t < 0 for t in times) or abs(sum(times[:2]) - times[2]) > .002:
            raise ValueError(f"{path} invalid timing")
        if r["strategy"] in COST:
            if not 0 <= int(r["local_plans"]) <= int(r["sampled_parts"]) <= int(r["eligible"]):
                raise ValueError(f"{path} invalid admission counts")
    if len({signature(r) for r in rows}) != 1:
        raise ValueError(f"{path} output disagreement")
    return rows


def signature(r):
    return tuple(r[k] for k in ("records", "partitions", "pairs", "candidates", "hash", "pair_completeness"))


def compare(base, row):
    plan = float(row["plan_ms"]) - float(base["plan_ms"])
    upload = float(row.get("plan_upload_ms", 0)) - float(base.get("plan_upload_ms", 0))
    saved = float(base["exec_ms"]) - float(row["exec_ms"])
    net = saved - plan - upload
    reference = float(base["plan_ms"]) + float(base["exec_ms"]) + float(base.get("plan_upload_ms", 0))
    return dict(extra_plan_ms=plan, extra_upload_ms=upload, execution_saved_ms=saved,
                net_saved_ms=net, saved_pct=100 * net / reference,
                local_plans=int(row["local_plans"]), sampled_parts=int(row["sampled_parts"]),
                discovery_wall_ms=float(row["discovery_wall_ms"]),
                rejected_worker_ms=float(row["rejected_worker_ms"]),
                budget_ms=float(row["budget_ms"]), model_batch_net_ms=float(row["model_batch_net_ms"]))


def write(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(folder):
    plan = json.loads((folder / "manifest.json").read_text())
    items = {item["name"]: item for item in plan["inputs"]}
    suite = plan["options"]["suite"]
    gpu = suite == "gpu"
    groups = defaultdict(list)
    signatures = {}
    comparisons = []
    for b in plan["blocks"]:
        item = items[b["dataset"]]
        rows = validate(folder / (b["label"] + ".csv"), b, item, gpu)
        k = b["dataset"], b["workload"]
        if signatures.setdefault(k, signature(rows[0])) != signature(rows[0]):
            raise ValueError(f"{k} changed results between repetitions or seeds")
        if suite == "diagnostic":
            continue
        for device in (["cpu", "gpu"] if gpu else ["cpu"]):
            table = {r["strategy"]: r for r in rows if r.get("device", "cpu") == device}
            for baseline in ("global", "globalSparse", "cape", "costPoint"):
                for strategy, row in table.items():
                    if strategy == baseline or (baseline in ("cape", "costPoint") and strategy != "capeCost"):
                        continue
                    key = (*k, b["seed"], device, baseline, strategy)
                    metric = compare(table[baseline], row)
                    groups[key].append(metric)
                    comparisons.append(dict(label=b["label"], device=device, baseline=baseline,
                                            strategy=strategy, **metric))
    if suite == "diagnostic":
        check_diagnostics(folder, plan)
        return
    summaries = []
    for key, group in sorted(groups.items()):
        gains = [m["net_saved_ms"] for m in group]
        med = {f"median_{k}": statistics.median(m[k] for m in group) for k in group[0]}
        summaries.append(dict(zip(("dataset", "workload", "planner_seed", "device", "baseline", "strategy"), key),
                              repeats=len(group), wins=sum(v > 0 for v in gains),
                              no_local=sum(m["local_plans"] == 0 for m in group),
                              min_saved_ms=min(gains), max_saved_ms=max(gains), **med))
    write(folder / "paired.csv", comparisons)
    write(folder / "summary.csv", summaries)


def check_diagnostics(folder, plan):
    trace = Counter()
    adopted = Counter()
    with (folder / "decisions.csv").open() as f:
        for r in csv.DictReader(f):
            key = r["label"], r["strategy"]
            trace[key] += 1
            adopted[key] += int(r["adopted"])
    with (folder / "audit.csv").open() as f:
        audit = list(csv.DictReader(f))
    expected = {(b["label"], s) for b in plan["blocks"] for s in b["order"] if s != "fixed"}
    if len(audit) != len(expected) or {(r["label"], r["strategy"]) for r in audit} != expected:
        raise ValueError("Audit coverage mismatch")
    for r in audit:
        if int(r["adopted_worth"]) + int(r["missed"]) != int(r["worth_specialising"]):
            raise ValueError("Inconsistent audit totals")
    for b in plan["blocks"]:
        with (folder / (b["label"] + ".csv")).open() as f:
            for r in csv.DictReader(f):
                if r["strategy"] in COST:
                    key = r["label"], r["strategy"]
                    if (trace[key], adopted[key]) != (int(r["sampled_parts"]), int(r["local_plans"])):
                        raise ValueError(f"{key} trace disagrees with counters")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
