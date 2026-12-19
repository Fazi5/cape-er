"""Validate the benchmark specification without invoking a planner or building a job."""
import ast
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from report import compare, validate
from bench import DATA, ROOT as BENCH_ROOT, PIN, RULES, verify, make_plan, options

for src in ROOT.rglob("*.py"):
    if "runs" not in src.relative_to(ROOT).parts:
        ast.parse(src.read_text())
assert ROOT == BENCH_ROOT
verify(DATA / "SHA256SUMS", PIN)
assert set(RULES) == {"W1", "W2", "W3"}
assert len(RULES["W1"].split(";")) == 4
base = dict(plan_ms="10", exec_ms="90", plan_upload_ms="1")
row = dict(plan_ms="14", exec_ms="83", plan_upload_ms="3", local_plans="1", sampled_parts="4",
           discovery_wall_ms="4", rejected_worker_ms="7", budget_ms="3", model_batch_net_ms="-2")
assert compare(base, row)["net_saved_ms"] == 1
assert compare(base, {**row, "exec_ms": "86"})["net_saved_ms"] == -2

# Inspect only the design and its pinned metadata. Never call main or execute.
for suite, count in [("pilot", 45), ("diagnostic", 9), ("scale", 150),
                     ("gpu", 15), ("synthetic", 135)]:
    with patch.object(sys, "argv", ["bench.py", "--suite", suite]):
        args = options()
        assert not args.execute
        design = make_plan(args)
    assert len(design["blocks"]) == count
    assert len({b["label"] for b in design["blocks"]}) == count
    assert len(design["skipped"]) == (2 if suite == "scale" else 0)
    assert all(len(set(b["order"])) == 11 for b in design["blocks"])

fixture = dict(label="mock", strategy="globalSparse", plan_ms="1", exec_ms="2", total_ms="3",
               records="2", partitions="1", pairs="1", candidates="1", hash="a",
               pair_completeness="1.00000")
variant = dict(fixture, strategy="global")
block = dict(label="mock", order=["globalSparse", "global"])
with TemporaryDirectory() as tmp:
    path = Path(tmp) / "fake.csv"
    for second, valid in [(variant, True), (fixture, False), (dict(variant, hash="b"), False)]:
        with path.open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(fixture))
            writer.writeheader()
            writer.writerows([fixture, second])
        try:
            validate(path, block, {"pairs": 1}, False)
        except ValueError:
            assert not valid
        else:
            assert valid
print("Python syntax, input manifest, suite designs, paired arithmetic and row checks passed")
