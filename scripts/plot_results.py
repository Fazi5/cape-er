#!/usr/bin/env python3
"""Plots + summary tables for CAPE-ER result CSVs.  Usage: python3 plot_results.py results/quick_*.csv"""
import sys, os, collections, statistics as st
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

STRATS = ['fixed', 'global', 'perpart', 'cape']
NAME = {'fixed': 'Fixed order', 'global': 'Global plan', 'perpart': 'Per-partition', 'cape': 'CAPE-ER'}
COL = {'fixed': '#257de0', 'global': '#f47230', 'perpart': '#00b894', 'cape': '#f2a600'}
MRK = {'fixed': 'o', 'global': 's', 'perpart': '^', 'cape': 'D'}
TEXT, GRID = '#333333', '#e6e6e6'
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': '#999999', 'axes.labelcolor': TEXT, 'xtick.color': TEXT,
                     'ytick.color': TEXT, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': GRID, 'grid.linewidth': 0.6, 'legend.frameon': False, 'savefig.dpi': 200})

def load(paths):
    rows = []
    for p in paths:
        lines = open(p).read().splitlines(); hdr = lines[0].split(',')[1:]
        for l in lines[1:]:
            f = l.split(','); d = dict(zip(hdr, f[4:])); d['exp'], d['w'], d['h'], d['x'] = f[:4]; rows.append(d)
    return rows

def main():
    paths = sys.argv[1:]; rows = load(paths)
    out = os.path.join(os.path.dirname(paths[0]), 'figures'); os.makedirs(out, exist_ok=True)
    groups = collections.defaultdict(set)
    for r in rows: groups[(r['exp'], r['w'], r['h'], r['x'])].add(r['hash'])
    mism = sum(len(v) > 1 for v in groups.values())

    agg = collections.defaultdict(list)
    for r in rows:
        if r['exp'] == 'E2': agg[(r['w'], r['h'], r['strategy'])].append(r)
    hs = sorted({k[1] for k in agg}, key=lambda s: float(s.split('=')[1])); hv = [float(h.split('=')[1]) for h in hs]
    ws = sorted({k[0] for k in agg})

    # Fig 1: total time vs heterogeneity, one panel per workload
    fig, axes = plt.subplots(1, len(ws), figsize=(3.3 * len(ws), 3.0), sharey=False)
    for ax, w in zip(axes, ws):
        for s in STRATS:
            t = [[float(r['total_ms']) for r in agg[(w, h, s)]] for h in hs]
            m = [st.mean(x) for x in t]; lo = [mm - min(x) for mm, x in zip(m, t)]; hi = [max(x) - mm for mm, x in zip(m, t)]
            ax.errorbar(hv, m, yerr=[lo, hi], color=COL[s], marker=MRK[s], ms=5, lw=2, capsize=2, label=NAME[s])
        ax.set_title('Workload ' + w, color=TEXT, fontsize=10, loc='left'); ax.set_xlabel('Partition heterogeneity h'); ax.set_ylim(bottom=0)
    axes[0].set_ylabel('Total time, ms (plan + execute)')
    axes[0].legend(loc='upper left', fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'fig1_time_vs_heterogeneity.png')); plt.close(fig)

    # Fig 2: planning vs execution at h=1 for each workload (stacked, 2px gap)
    fig, axes = plt.subplots(1, len(ws), figsize=(3.3 * len(ws), 2.6), sharex=False)
    for ax, w in zip(axes, ws):
        hmax = hs[-1]; y = range(len(STRATS))
        pl = [st.mean(float(r['plan_ms']) for r in agg[(w, hmax, s)]) for s in STRATS]
        ex = [st.mean(float(r['exec_ms']) for r in agg[(w, hmax, s)]) for s in STRATS]
        ax.barh(y, ex, color='#257de0', height=0.6, edgecolor='white', linewidth=1, label='Execution')
        ax.barh(y, pl, left=ex, color='#f47230', height=0.6, edgecolor='white', linewidth=1, label='Planning')
        for i in y: ax.text(ex[i] + pl[i], i, '  %.0f' % (ex[i] + pl[i]), va='center', fontsize=8, color=TEXT)
        ax.set_yticks(list(y)); ax.set_yticklabels([NAME[s] for s in STRATS]); ax.invert_yaxis()
        ax.set_title('%s, %s' % (w, hmax), color=TEXT, fontsize=10, loc='left'); ax.set_xlabel('ms'); ax.grid(axis='y', visible=False)
        ax.set_xlim(0, max(e + p for e, p in zip(ex, pl)) * 1.2)
    axes[0].legend(loc='lower right', fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'fig2_plan_vs_exec.png')); plt.close(fig)

    # Fig 3: thread scaling
    e3 = collections.defaultdict(dict)
    for r in rows:
        if r['exp'] == 'E3': e3[int(r['x'].split('=')[1])][r['strategy']] = r
    if e3:
        ts = sorted(e3); fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
        for s in STRATS:
            base = float(e3[ts[0]][s]['total_ms'])
            axes[0].plot(ts, [base / float(e3[t][s]['total_ms']) for t in ts], color=COL[s], marker=MRK[s], ms=5, lw=2, label=NAME[s])
            axes[1].plot(ts, [float(e3[t][s]['total_ms']) for t in ts], color=COL[s], marker=MRK[s], ms=5, lw=2, label=NAME[s])
        axes[0].plot(ts, ts, color='#999999', lw=1, ls='--', label='Ideal')
        for ax in axes: ax.axvspan(0.5, 6.5, color='#f2f2f2', zorder=0); ax.set_xlabel('OpenMP threads')
        axes[0].text(1, max(ts) * 0.9, '≤ 6 threads\n(= no. of P-cores;\nthreads not pinned)', fontsize=7.5, color='#666666', va='top')
        axes[0].set_ylabel('Speedup vs 1 thread'); axes[0].legend(fontsize=7.5, loc='lower right')
        axes[1].set_ylabel('Total time, ms (log)'); axes[1].set_yscale('log')
        axes[0].set_title('Strong scaling (W2, h=0.5)', color=TEXT, fontsize=10, loc='left')
        fig.tight_layout(); fig.savefig(os.path.join(out, 'fig3_thread_scaling.png')); plt.close(fig)

    # summary markdown
    with open(os.path.join(out, 'summary.md'), 'w') as f:
        f.write('# CAPE-ER results summary\n\nRuns: %d, output-hash mismatches: **%d**\n\n' % (len(rows), mism))
        for w in ws:
            f.write('## Workload %s — total ms, mean of seeds (plan / exec)\n\n| h | %s | CAPE vs global | CAPE vs per-part | CAPE local plans / sampled |\n|---|%s---|---|---|\n' % (w, ' | '.join(NAME[s] for s in STRATS), '---|' * len(STRATS)))
            for h in hs:
                m = {s: st.mean(float(r['total_ms']) for r in agg[(w, h, s)]) for s in STRATS}
                cells = ['%.0f (%.0f / %.0f)' % (m[s], st.mean(float(r['plan_ms']) for r in agg[(w, h, s)]), st.mean(float(r['exec_ms']) for r in agg[(w, h, s)])) for s in STRATS]
                c = agg[(w, h, 'cape')]
                f.write('| %s | %s | %+.1f%% | %+.1f%% | %.0f / %.0f |\n' % (h.split('=')[1], ' | '.join(cells), 100 * (m['cape'] / m['global'] - 1), 100 * (m['cape'] / m['perpart'] - 1), st.mean(int(r['local_plans']) for r in c), st.mean(int(r['sampled_parts']) for r in c)))
            f.write('\n')
        if e3:
            f.write('## Thread scaling (W2, h=0.5) — total ms (speedup)\n\n| threads | %s |\n|---|%s\n' % (' | '.join(NAME[s] for s in STRATS), '---|' * len(STRATS)))
            for t in sorted(e3):
                f.write('| %d | %s |\n' % (t, ' | '.join('%.0f (%.1fx)' % (float(e3[t][s]['total_ms']), float(e3[sorted(e3)[0]][s]['total_ms']) / float(e3[t][s]['total_ms'])) for s in STRATS)))
    print('figures + summary written to', out, '| hash mismatches:', mism)

if __name__ == '__main__':
    main()
