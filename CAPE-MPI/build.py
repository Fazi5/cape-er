"""Build a private translation unit from the adjacent, unchanged sources."""
from pathlib import Path
import hashlib
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
COST = ROOT.parent / 'CAPE-Cost'
SRC = COST / 'src'
LEGACY = ROOT.parent / 'src/cape_mpi.cpp'
FLAGS = ['mpicxx','-std=c++17','-march=native','-O3','-fopenmp']


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def sources():
    files = [LEGACY, SRC/'cape.cpp', SRC/'cost.hpp', SRC/'discovery.hpp',
             COST/'gen/gen_synth.py', ROOT/'driver.cpp', ROOT/'build.py', ROOT/'bench.py',
             ROOT/'slices.hpp']
    return {str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_text().encode()).hexdigest()
            for p in files}


def change(text, old, new, count=1):
    if text.count(old) != count:
        raise RuntimeError('Incompatible planner source: '+old)
    return text.replace(old, new)


def build(binary):
    # All ranks retain the full, immutable partition table for calibration and
    # global training. Only local plan economics and local sampling use slices.
    cpp = (SRC/'cape.cpp').read_text()
    cpp = change(cpp, 'static void add_samples(', '#include "slices.hpp"\nstatic void add_samples(')
    cpp = change(cpp, 'double N = p.pairs();', 'double N = owned_pairs(q);')
    cpp = change(cpp, 'int i, j; rand_pair(p, st, i, j); unsigned m',
                 'int i, j; draw_pair(p, st, i, j); unsigned m')
    # Keep the global stratified draw on the whole input.
    cpp = change(cpp, 'static void add_samples(Sample& S, const Part& p, int cnt, u64& st)',
                 'static void add_samples(Sample& S, const Part& p, int cnt, u64& st, bool global=false)')
    cpp = change(cpp,'draw_pair(p, st, i, j); unsigned m',
                 '(global ? rand_pair : draw_pair)(p, st, i, j); unsigned m')
    cpp = change(cpp,'add_samples(G, P[q], c, st);','add_samples(G, P[q], c, st, true);')
    cost = change((SRC/'cost.hpp').read_text(),'rand_pair(part,state,i,j);','draw_pair(part,state,i,j);')
    disc = (SRC/'discovery.hpp').read_text()
    for expr, q, count in [('P[q]','q',1),('P[a]','a',2),('P[b]','b',2),('p','q',6)]:
        disc = change(disc,expr+'.pairs()',f'owned_pairs({q})',count)
    old = LEGACY.read_text()
    scheduler = old[old.index('static vector<vector<Work>> assign('):old.index('int main(')]
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in [('cape.cpp',cpp),('cost.hpp',cost),('discovery.hpp',disc),
                           ('assign.hpp',scheduler)]:
            (Path(tmp)/name).write_text(text)
        subprocess.run([*FLAGS, '-I', tmp, '-I', ROOT, ROOT/'driver.cpp','-o',binary],check=True)
