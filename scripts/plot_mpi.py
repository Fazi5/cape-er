#!/usr/bin/env python3
"""MPI figures (E6 hybrid configs, E7 assignment policies).  Usage: python3 plot_mpi.py results/batch3_*.csv results/batch3b_*.csv"""
import sys, os, collections, statistics as st
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
from plot_results import TEXT

def load(paths):
    rows = []
    for p in paths:
        L = open(p).read().splitlines(); hdr = L[0].split(',')[1:]
        for l in L[1:]:
            f = l.split(','); d = dict(zip(hdr, f[4:])); d['exp'], d['w'], d['h'], d['x'] = f[:4]; rows.append(d)
    return rows

def main():
    rows = load(sys.argv[1:]); out = os.path.join(os.path.dirname(sys.argv[1]), 'figures'); os.makedirs(out, exist_ok=True)
    a = collections.defaultdict(list)
    for r in rows: a[(r['exp'], r['x'], r['assign'], r['strategy'])].append(r)
    m = lambda k, c: st.mean(float(r[c]) for r in a[k])
    md = ['# MPI results (E6, E7) — wall ms (exec imbalance = slowest rank / mean)\n']

    # Fig 6: hybrid configurations, whole vs split partitions (CAPE and global)
    cfgs = ['1x20', '2x10', '4x5', '5x4', '10x2', '20x1']
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.0))
    series = [('cape', 'lptcost', '#f2a600', 'D', '-', 'CAPE-ER, whole partitions'), ('cape', 'lptcost+split', '#f2a600', 'D', '--', 'CAPE-ER, split partitions'),
              ('global', 'lptcost', '#f47230', 's', '-', 'Global plan, whole'), ('global', 'lptcost+split', '#f47230', 's', '--', 'Global plan, split')]
    for s, asg, col, mk, ls, lab in series:
        axes[0].plot(range(len(cfgs)), [m(('E6', 'cfg=' + c, asg, s), 'wall_ms') for c in cfgs], color=col, marker=mk, ls=ls, lw=2, ms=5, label=lab)
        axes[1].plot(range(len(cfgs)), [m(('E6', 'cfg=' + c, asg, s), 'exec_imbalance') for c in cfgs], color=col, marker=mk, ls=ls, lw=2, ms=5, label=lab)
    for ax in axes: ax.set_xticks(range(len(cfgs))); ax.set_xticklabels(cfgs); ax.set_xlabel('MPI ranks x OpenMP threads (20 in total)')
    axes[0].set_ylabel('Wall time, ms'); axes[0].set_yscale('log'); axes[1].set_ylabel('Exec imbalance (max / mean)')
    axes[0].set_title('Hybrid MPI+OpenMP, h=1', loc='left', fontsize=10, color=TEXT); axes[1].legend(fontsize=7, loc='upper left')
    fig.tight_layout(); fig.savefig(os.path.join(out, 'fig6_mpi_hybrid.png'), dpi=200); plt.close(fig)
    md.append('\n## E6 hybrid configurations (cost-aware LPT)\n\n| ranks x threads | global whole | global split | CAPE whole | CAPE split |\n|---|---|---|---|---|\n')
    for c in cfgs:
        md.append('| %s | %s |\n' % (c, ' | '.join('%.0f (%.2f)' % (m(('E6', 'cfg=' + c, asg, s), 'wall_ms'), m(('E6', 'cfg=' + c, asg, s), 'exec_imbalance')) for s in ('global', 'cape') for asg in ('lptcost', 'lptcost+split'))))

    # Fig 7: assignment policies under heterogeneous rank capacities (CAPE strategy)
    caps = ['5:5:5:5', '12:4:2:2', '8:8:2:2']; pols = ['block', 'cyclic', 'lpt', 'lptcost', 'lpt+split', 'lptcost+split']
    pcol = {'block': '#9c9c9c', 'cyclic': '#c8c8c8', 'lpt': '#84b9f3', 'lptcost': '#257de0', 'lpt+split': '#00b894', 'lptcost+split': '#008a17'}
    fig, ax = plt.subplots(figsize=(7.6, 3.0)); wdt = 0.13
    for j, pnm in enumerate(pols):
        ax.bar([i + (j - 2.5) * wdt for i in range(len(caps))], [m(('E7', 'cap=' + c, pnm, 'cape'), 'wall_ms') for c in caps], width=wdt, color=pcol[pnm], edgecolor='white', linewidth=1, label=pnm)
    ax.set_xticks(range(len(caps))); ax.set_xticklabels(['threads per rank ' + c for c in caps]); ax.set_ylabel('CAPE-ER wall time, ms')
    ax.set_title('Partition-to-rank assignment, 4 ranks, h=1', loc='left', fontsize=10, color=TEXT); ax.grid(axis='x', visible=False)
    ax.legend(fontsize=7.5, ncol=3, loc='upper left')
    fig.tight_layout(); fig.savefig(os.path.join(out, 'fig7_mpi_assignment.png'), dpi=200); plt.close(fig)
    md.append('\n## E7 assignment policies, 4 ranks — wall ms (imbalance)\n\n| capacities | policy | fixed | global | per-partition | CAPE-ER |\n|---|---|---|---|---|---|\n')
    for c in caps:
        for pnm in pols:
            md.append('| %s | %s | %s |\n' % (c, pnm, ' | '.join('%.0f (%.2f)' % (m(('E7', 'cap=' + c, pnm, s), 'wall_ms'), m(('E7', 'cap=' + c, pnm, s), 'exec_imbalance')) for s in ('fixed', 'global', 'perpart', 'cape'))))
    open(os.path.join(out, 'summary_mpi.md'), 'w').write(''.join(md)); print('written to', out)

if __name__ == '__main__':
    main()
