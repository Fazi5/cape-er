"""Correctness check on 24 invented records, without benchmark inputs."""
import csv
import subprocess
import tempfile
from pathlib import Path
from run import BUILD, CASES, analyze, inputs

for case in CASES:
    inputs(case)
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    binary = folder / "check"
    subprocess.run(BUILD + ["-o", binary], check=True)
    lines = [f"{i//12}\tb{i%2}\tc\t{10+i%3}\tmodel{i%4}\twidget {i%2}\twidget red\t{i//2}\n"
             for i in range(24)]
    (folder/"fixture.tsv").write_text("".join(lines))
    subprocess.run([binary, "fixture.tsv", "2", "6", "1"], cwd=folder, check=True, stdout=subprocess.DEVNULL)
    item = dict(name="test", records=24, partitions=2, pairs=132)
    path = folder/"timings.csv"
    with path.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 42
    for name in set(x["strategy"] for x in rows):
        assert len({x["position"] for x in rows[6:] if x["strategy"] == name}) == 6
    rows[-1]["hash"] = "bad"
    with (folder/"tampered").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    path.rename(folder/"original")
    (folder/"tampered").rename(path)
    try:
        analyze(folder, item, 6)
    except ValueError as e:
        assert "inconsistent outputs" in str(e)
    else:
        raise AssertionError("Bad checksum accepted")
    (folder/"original").replace(path)
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        summary = analyze(folder, item, 6)
    assert len(summary) == 5 and summary[0]["extra_plan_ms"] == 0
print("Replay fixture, balanced order, checksum rejection and report checks passed.")
