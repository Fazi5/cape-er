#!/usr/bin/env python3
"""Real-data figure (WDC Products).  Usage: python3 plot_wdc.py results/batch6_*.csv results/batch6gpu_*.csv"""
import sys, os, collections, statistics as st
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from plot_results import STRATS, NAME, COL, TEXT
def load(fn):
    L = open(fn).read().splitlines(); hdr = L[0].split(',')[1:]; rows = []
    for l in L[1:]:
        f = l.split(','); d = dict(zip(hdr, f[4:])); d['exp'], d['w'], d['h'], d['x'] = f[:4]; rows.append(d)
    return rows
cpu, gpu = load(sys.argv[1]), load(sys.argv[2]); out = os.path.join(os.path.dirname(sys.argv[1]), 'figures')
a = collections.defaultdict(list)
for r in cpu: a[(r['w'], r['h'], r['strategy'])].append(r)
fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.0), gridspec_kw={'width_ratios': [1.5, 1]})
ws = ['W1', 'W2', 'W3']; wd = 0.2; md = ['# Real data (WDC Products, brand blocking, x10 expansion)\n\n| workload | %s |\n|---|---|---|---|---|\n' % ' | '.join(NAME[s] for s in STRATS)]
for j, s in enumerate(STRATS):
    pl = [st.mean(float(r['plan_ms']) for r in a[(w, 'wdc=x10', s)]) for w in ws]; ex = [st.mean(float(r['exec_ms']) for r in a[(w, 'wdc=x10', s)]) for w in ws]
    xs = [i + (j - 1.5) * wd for i in range(3)]
    axes[0].bar(xs, ex, width=wd, color=COL[s], edgecolor='white', linewidth=1, label=NAME[s])
    axes[0].bar(xs, pl, bottom=ex, width=wd, color=COL[s], alpha=0.35, edgecolor='white', linewidth=1)
for w in ws: md.append('| %s | %s |\n' % (w, ' | '.join('%.0f (%.0f / %.0f)' % tuple(st.mean(float(r[c]) for r in a[(w, 'wdc=x10', s)]) for c in ('total_ms', 'plan_ms', 'exec_ms')) for s in STRATS)))
axes[0].set_xticks(range(3)); axes[0].set_xticklabels(ws); axes[0].set_ylabel('CPU time, ms (solid = execute,\nlight = planning)'); axes[0].grid(axis='x', visible=False)
axes[0].set_title('WDC Products x10, CPU 20 threads', loc='left', fontsize=10, color=TEXT); axes[0].legend(fontsize=7.5, ncol=2, loc='upper right')
g = {(r['w'], r['strategy'], r['device']): r for r in gpu}
for j, s in enumerate(STRATS):
    xs = [i + (j - 1.5) * wd for i in range(3)]
    axes[1].bar(xs, [float(g[(w, s, 'gpu')]['exec_ms']) for w in ws], width=wd, color=COL[s], edgecolor='white', linewidth=1)
    axes[1].bar(xs, [float(g[(w, s, 'gpu')]['plan_ms']) for w in ws], bottom=[float(g[(w, s, 'gpu')]['exec_ms']) for w in ws], width=wd, color=COL[s], alpha=0.35, edgecolor='white', linewidth=1)
axes[1].set_xticks(range(3)); axes[1].set_xticklabels(ws); axes[1].set_ylabel('GPU time, ms'); axes[1].grid(axis='x', visible=False)
axes[1].set_title('Same data, RTX 4050 (GPU cost model)', loc='left', fontsize=10, color=TEXT)
fig.tight_layout(); fig.savefig(os.path.join(out, 'fig8_real_data.png'), dpi=200); plt.close(fig)
md.append('\n## GPU (x10)\n\n| workload | %s |\n|---|---|---|---|---|\n' % ' | '.join(NAME[s] for s in STRATS))
for w in ws: md.append('| %s | %s |\n' % (w, ' | '.join('%.1f (%.1f / %.1f)' % (float(g[(w, s, 'gpu')]['total_ms']), float(g[(w, s, 'gpu')]['plan_ms']), float(g[(w, s, 'gpu')]['exec_ms'])) for s in STRATS)))
open(os.path.join(out, 'summary_wdc.md'), 'w').write(''.join(md)); print('ok')
