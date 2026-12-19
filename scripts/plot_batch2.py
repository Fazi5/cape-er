#!/usr/bin/env python3
"""Figures for batch 2 (E4 scale, E5 sensitivity).  Usage: python3 plot_batch2.py results/batch2_*.csv"""
import sys, os, collections, statistics as st
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from plot_results import STRATS, NAME, COL, MRK, TEXT

def load(p):
    lines = open(p).read().splitlines(); hdr = lines[0].split(',')[1:]; rows = []
    for l in lines[1:]:
        f = l.split(','); d = dict(zip(hdr, f[4:])); d['exp'], d['w'], d['h'], d['x'] = f[:4]; rows.append(d)
    return rows

def main():
    p = sys.argv[1]; rows = load(p); out = os.path.join(os.path.dirname(p), 'figures'); os.makedirs(out, exist_ok=True)
    md = ['# Batch 2 — scale (E4) and sensitivity (E5)\n']
    # ---- Fig 4: scale
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    for ax, e, xl in [(axes[0], 'E4a', 'Candidate pairs (millions), larger partitions'), (axes[1], 'E4b', 'Number of partitions (same total pairs)')]:
        a = collections.defaultdict(list)
        for r in rows:
            if r['exp'] == e and r['h'] == 'h=1': a[(r['x'], r['strategy'])].append(r)
        xs = sorted({k[0] for k in a}, key=lambda s: int(s.split('=')[1]))
        md.append('\n## %s (h=1) — total ms (plan / exec)\n\n| %s | %s |\n|---|%s\n' % (e, xs[0].split('=')[0], ' | '.join(NAME[s] for s in STRATS), '---|' * 4))
        for x in xs:
            md.append('| %s | %s |\n' % (x.split('=')[1], ' | '.join('%.0f (%.0f / %.0f)' % tuple(st.mean(float(r[c]) for r in a[(x, s)]) for c in ('total_ms', 'plan_ms', 'exec_ms')) for s in STRATS)))
        for s in STRATS:
            if e == 'E4a': xv = [st.mean(int(r['pairs']) for r in a[(x, s)]) / 1e6 for x in xs]
            else: xv = [int(x.split('=')[1]) for x in xs]
            g = [st.mean(float(r['total_ms']) for r in a[(x, 'global')]) for x in xs]
            yv = [st.mean(float(r['total_ms']) for r in a[(x, s)]) / gg for x, gg in zip(xs, g)]
            ax.plot(xv, yv, color=COL[s], marker=MRK[s], ms=5, lw=2, label=NAME[s])
        ax.axhline(1, color='#999999', lw=1, ls='--'); ax.set_xscale('log'); ax.set_xticks(xv); ax.set_xticklabels([('%.0f' % v) for v in xv]); ax.minorticks_off()
        ax.set_xlabel(xl); ax.set_title(('Larger partitions' if e == 'E4a' else 'More partitions') + ', h=1', loc='left', fontsize=10, color=TEXT)
    axes[0].set_ylabel('Total time relative to global plan'); axes[1].legend(fontsize=7.5, loc='upper left')
    fig.tight_layout(); fig.savefig(os.path.join(out, 'fig4_scale.png'), dpi=200); plt.close(fig)

    # ---- Fig 5: sensitivity (change vs global, per parameter value)
    a = collections.defaultdict(list)
    for r in rows:
        if r['exp'] == 'E5': a[(r['h'], r['x'])].append(float(r['total_ms']))
    params = [('s0', 'Pilot sample s0'), ('z', 'Confidence z'), ('mg', 'Min gain'), ('smax', 'Max sample')]
    fig, axes = plt.subplots(1, 4, figsize=(9.0, 2.7), sharey=True)
    md.append('\n## E5 — CAPE total time vs global plan (mean of 3 seeds)\n\n| setting | h=0 | h=1 |\n|---|---|---|\n')
    for ax, (k, lab) in zip(axes, params):
        vals = [x.split('=')[1] for (h, x) in a if h == 'h=0' and x.startswith(k + '=')]
        vals = sorted(set(vals), key=float)
        for h, col, off in [('h=0', '#257de0', -0.2), ('h=1', '#f47230', 0.2)]:
            base = st.mean(a[(h, 'base=global')])
            ys = [100 * (st.mean(a[(h, '%s=%s' % (k, v))]) / base - 1) for v in vals]
            ax.bar([i + off for i in range(len(vals))], ys, width=0.38, color=col, edgecolor='white', linewidth=1, label=h)
        for v in vals:
            md.append('| %s=%s | %+.1f%% | %+.1f%% |\n' % (k, v, *[100 * (st.mean(a[(h, '%s=%s' % (k, v))]) / st.mean(a[(h, 'base=global')]) - 1) for h in ('h=0', 'h=1')]))
        ax.set_xticks(range(len(vals))); ax.set_xticklabels(vals, fontsize=8); ax.axhline(0, color='#666666', lw=0.8)
        ax.set_title(lab, loc='left', fontsize=9.5, color=TEXT); ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('CAPE vs global plan (%)')
    h_, l_ = axes[0].get_legend_handles_labels(); fig.legend(h_, ['h=0 (homogeneous)', 'h=1 (heterogeneous)'], loc='upper right', ncol=2, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.9)); fig.savefig(os.path.join(out, 'fig5_sensitivity.png'), dpi=200); plt.close(fig)
    open(os.path.join(out, 'summary_batch2.md'), 'w').write(''.join(md))
    print('written to', out)

if __name__ == '__main__':
    main()
