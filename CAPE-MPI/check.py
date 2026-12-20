"""Compile and check a tiny two-rank fixture. No research inputs or saved runs."""
import subprocess as sp
import tempfile
from pathlib import Path
from bench import (prepared, validate, launch, check, summarize, sources)
from types import SimpleNamespace

with prepared('smoke') as node, tempfile.TemporaryDirectory() as tmp:
    print('Built',node['mpi'],node['host'],flush=True)
    check(node['cores']>=2,'need two available CPUs')
    nodes=[node,node]
    a=SimpleNamespace(peer=None,subnet=None)
    rows=[]
    signatures={}
    for policy, layout, weights in [('local',[(0,2)],[1]),('equal',[(0,1),(1,1)],[1,1]),
                                    ('threads',[(0,1),(1,1)],[1,2])]:
        cmd=launch(a,nodes,layout,weights,1,'test')
        text=sp.check_output(cmd,text=True,timeout=90)
        block=validate(text,layout,nodes,weights,'test','smoke',signatures)
        for row in block:
            check(int(row['owned_pairs'])>0,'empty rank')
            row.update(rep=1,policy=policy)
        rows.extend(block)
        print(policy,'fixture passed')
    check(len(rows)==20,'unexpected result count')
    summarize(Path(tmp),rows,1,False)
    try:
        validate(text,layout,nodes,weights,'test','smoke',{'test':()})
    except RuntimeError as exc:
        check('output or input mismatch' in str(exc),'unexpected validator failure')
    else:
        raise RuntimeError('mismatched output accepted')
    check(node['sources']==sources(),'source changed')
    print('PASS: split coverage, one/two ranks, four strategies, output checks and reports')
