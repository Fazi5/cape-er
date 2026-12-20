"""replay_comparison.png from raw timings. usage: python3 -B plot_replay.py <laptop_runs_dir> <desktop_replay_dir> <out_png>"""
import csv, glob, statistics as st, sys
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
lap, desk, out = sys.argv[1:4]
def load(root):
    D = {}
    for t in glob.glob(root + "/*-*/*/timings.csv"):
        D[t.split("/")[-2]] = [r for r in csv.DictReader(open(t)) if r["repeat"] != "0"]
    return D
M = {"Desktop (Ryzen 5 5600X, 12 threads)": load(desk), "Laptop (i7-13650HX, 20 threads)": load(lap)}
cols = dict(zip(M, ["#0072B2", "#D55E00"]))
def sav(R, s):
    by = {(r["repeat"], r["strategy"]): float(r["exec_ms"]) for r in R}; reps = sorted({r["repeat"] for r in R})
    return [100 * (by[(k, "globalSparse")] - by[(k, s)]) / by[(k, "globalSparse")] for k in reps]
panels = [("Homogeneous synthetic (h = 0)", ["synthetic_h0_s4", "synthetic_h0_s5", "synthetic_h0_s6"], ["seed 4", "seed 5", "seed 6"]),
          ("Heterogeneous synthetic (h = 1)", ["synthetic_h1_s4", "synthetic_h1_s5", "synthetic_h1_s6"], ["seed 4", "seed 5", "seed 6"]),
          ("Real PDC2020-C, W2", ["pdc_250k_catbrand", "pdc_500k_brand", "pdc_250k_catprice"], ["A: 250K\ncat+brand", "B: 500K\nbrand", "C: 250K\ncat+price"])]
ink = "#1F2933"
plt.rcParams.update({"font.size": 9.5, "text.color": ink, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink, "axes.edgecolor": "#C8CED4"})
fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.9))
w = 0.19
for ax, (title, names, labels) in zip(axes, panels):
    for j, name in enumerate(names):
        for m, (mach, D) in enumerate(M.items()):
            base = j + (m - 0.5) * 0.42
            c, v = sav(D[name], "globalReplay"), sav(D[name], "capeCost")
            loc = int(next(r for r in D[name] if r["strategy"] == "capeCost")["local"])
            ax.bar(base - w / 2, st.median(c), w * .92, color="#C8CED4", zorder=2, label="Identical-plan control" if j == 0 and m == 0 else None)
            ax.vlines(base - w / 2, min(c), max(c), color="#7A8794", lw=1, zorder=3)
            ax.bar(base + w / 2, st.median(v), w * .92, color=cols[mach], zorder=2, label=f"CAPE-Cost, {mach}" if j == 0 else None)
            ax.scatter(np.full(len(v), base + w / 2), v, s=8, facecolor="white", edgecolor=cols[mach], lw=.7, zorder=4)
            ax.text(base + w / 2, max(max(v), st.median(v)), str(loc), ha="center", va="bottom", fontsize=7, color="#52606D")
    ax.axhline(0, color=ink, lw=.8, zorder=1); ax.set_xticks(range(3), labels)
    ax.set_title(title, loc="left", fontweight="bold", fontsize=10); ax.grid(axis="y", color="#E6EAEE", zorder=0)
    for s in ["top", "right"]: ax.spines[s].set_visible(False)
axes[0].set_ylabel("Execution-only saving vs frozen GlobalSparse (%)")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.995))
fig.text(0.01, 0.01, "Bars: median of 6 within-round paired savings; dots: individual rounds; grey whisker: control range. Number above bar = local plans adopted (of 1,000 partitions for synthetic).\n"
         "Panels use separate y-scales. Planning time excluded. Positive = faster than GlobalSparse. Desktop data: commit 45b80d0, results/replay-desktop.", fontsize=7.8, color="#52606D")
fig.tight_layout(rect=(0, .06, 1, .93)); fig.savefig(out, dpi=170)
