"""Local and two-host W2 Open MPI experiments. Preview unless --execute."""
import argparse
import csv
import datetime
import fcntl
import ipaddress
import json
import math
import os
from pathlib import Path
import random
import shlex
import shutil
import socket
import statistics
import subprocess as sp
import sys
import tempfile
import time
from contextlib import contextmanager
from build import ROOT, COST, FLAGS, build, digest, sources

METHODS = ['fixed','globalSparse','cape','capeCost']
FIELDS = ('strategy rank host weight records partitions pairs candidates hash tp truth '
          'assign_ms wall_ms threads owned_pairs load_ms calibration_ms plan_ms exec_ms '
          'compute_ms local_plans sampled budget_ms discovery_ms evals').split()
DATA = Path(os.environ.get('CAPE_PDC_DIR',ROOT.parent.parent/'PDC2020-C/runner')).expanduser().resolve()
PIN = 'eeb2ca99798c8051d3ae00d76b0f1402a8566968627bd3dfeed4663e5673d1aa'
MED = statistics.median
# W2 signatures from previously measured single-process CAPE-Cost CSVs.
EXPECTED = {
    ('pdc','train'): (1000238,160947,254021292,2909055,0x42b56da1ae77a79c),
    ('pdc','test'): (1999801,240090,1009781232,11623155,0xbf2478b6a57419b0),
    ('synthetic','train'): (123254,1000,72174951,134133,0x3357e18887074179),
    ('synthetic','test'): (123254,1000,72174951,106655,0x12fac5f4df1df726),
}


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def table(path, rows):
    with path.open('x',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def stage(suite, folder, role):
    path = folder/(role+'.tsv')
    training = role == 'train'
    if suite == 'pdc':
        check(digest(DATA/'SHA256SUMS') == PIN, 'wrong PDC manifest')
        hashes = {name:h for h,name in (s.split() for s in (DATA/'SHA256SUMS').read_text().splitlines())}
        name = 'pdc_1m_brand.tsv' if training else 'pdc_2m_brand.tsv'
        shutil.copyfile(DATA/name,path)
        check(digest(path)==hashes[name], 'failed input verification')
    elif suite == 'synthetic':
        seed = '4' if training else '6'
        name = 'synthetic_h1_s'+seed
        sp.run([sys.executable,COST/'gen/gen_synth.py','--parts','1000','--max-size','8000',
                '--h','1','--seed',seed,'--out',path],check=True,stdout=sys.stderr)
    else:
        name = 'fixture_'+role
        # One large block forces row splitting. Within a block, matching classes
        # share all fields. Distinct classes fail all W2 rules.
        sizes = [240,21,1] if training else [480,40,9,1]
        with path.open('w') as f:
            for q,n in enumerate(sizes):
                for i in range(n):
                    x='abcd'[i%4]
                    f.write(f'{q}\t{x}\t{x}\t10\t{x*8}\t{x}\t{x}\t{4*q+i%4}\n')
    return dict(name=name,sha256=digest(path))


@contextmanager
def prepared(suite):
    with (Path.home()/'.cape-pdc-queue.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Another PDC job holds the lock. Wait for completion.')
        check(sp.run(['pgrep','-x','cape|cape_gpu|cape_mpi|cape_cost|cape_cost_gpu|cape_replay|cape_w2'],
                     stdout=sp.DEVNULL).returncode==1,'another benchmark is running')
        with tempfile.TemporaryDirectory(prefix='cape-mpi-',dir='/tmp') as tmp:
            folder=Path(tmp)
            source=sources()
            build(folder/'cape_w2')
            inputs={r:stage(suite,folder,r) for r in ['train','test']}
            check(source==sources(),'source changed during preparation')
            yield dict(folder=tmp,host=socket.gethostname(),cores=len(os.sched_getaffinity(0)),
                       sources=source,inputs=inputs,binary=digest(folder/'cape_w2'),
                       mpi=sp.check_output(['mpicxx','--showme:version'],text=True).strip(),
                       cpu=sp.check_output(['lscpu'],text=True))


@contextmanager
def peer(a,local):
    if not a.peer:
        yield local
        return
    cmd=['python3','-B',str(Path(a.peer_dir)/'bench.py'),a.suite,'--worker','--execute']
    if a.peer_data:
        cmd=['env','CAPE_PDC_DIR='+a.peer_data,*cmd]
    with sp.Popen(['ssh','-T','-o','BatchMode=yes',a.peer,shlex.join(cmd)],
                  text=True,stdin=sp.PIPE,stdout=sp.PIPE) as proc:
        try:
            other=json.loads(proc.stdout.readline())
            for key in ['sources','inputs','mpi']:
                check(local[key]==other[key],f'peer mismatch: {key}')
            check(local['host']!=other['host'],'expected distinct host names')
            yield other
        finally:
            proc.stdin.close()
            proc.wait()
        check(proc.returncode==0,'remote worker failed')


def launch(a,nodes,layout,weights,seed,role):
    cmd=['mpirun','--bind-to','none','--map-by','slot','--oversubscribe']
    if a.subnet:
        major=int(nodes[0]['mpi'].split('Open MPI ')[1].split('.')[0])
        cmd+=['--mca','btl_tcp_if_include',a.subnet,'--prtemca' if major>=5 else '--mca',
              'oob_tcp_if_include',a.subnet]
    # One application context avoids an Open MPI 5 launcher crash with MPMD.
    # exec preserves the PMI environment and PID, even with distinct stage paths.
    cmd+=['-np',str(len(layout)),'--wdir','/tmp']
    if a.peer:
        hosts=[(a.peer if index else a.local_ip)+':1' for index,_ in layout]
        cmd+=['--host',','.join(hosts)]
    cmd+=['/usr/bin/python3','-c',
          "import os,sys; i=1+3*int(os.environ['OMPI_COMM_WORLD_RANK']); "
          "os.execv(sys.argv[i],sys.argv[i:i+3]+sys.argv[-3:])"]
    for index,threads in layout:
        folder=nodes[index]['folder']
        cmd+=[folder+'/cape_w2',folder+'/'+role+'.tsv',str(threads)]
    cmd+=[','.join(map(str,weights)),str(seed),str(int(role=='train'))]
    return cmd


def validate(text,layout,nodes,weights,role,suite,signatures):
    rows=[]
    for line in text.splitlines():
        if not line.startswith('RESULT '):
            continue
        r=dict(zip(FIELDS,line.split()[1:],strict=True))
        rank=int(r['rank'])
        check(0<=rank<len(layout),'rank out of bounds')
        index,threads=layout[rank]
        check(r['host']==nodes[index]['host'] and int(r['threads'])==threads,'incorrect placement')
        check(math.isclose(float(r['weight']),weights[rank]),'capacity mismatch')
        for k in FIELDS[3:]:
            check(0<=float(r[k])<math.inf,'invalid metric '+k)
        sig=tuple(int(r[k]) for k in 'records partitions pairs candidates hash tp truth'.split())
        check(0<=sig[5]<=min(sig[3],sig[6]) and max(sig[3],sig[6])<=sig[2],
              'impossible output counts')
        r['pair_completeness']=sig[5]/sig[6] if sig[6] else 1.0
        check(signatures.setdefault(role,sig)==sig,'output or input mismatch')
        if suite!='smoke':
            check(sig[:5]==EXPECTED[suite,role],'single-process reference mismatch')
        if suite=='smoke':
            sizes=[240,21,1] if role=='train' else [480,40,9,1]
            matches=sum(math.comb(len(range(i,n,4)),2) for n in sizes for i in range(4))
            check(sig[:4]==(sum(sizes),len(sizes),sum(math.comb(n,2) for n in sizes),matches)
                  and sig[5:]==(matches,matches),'fixture oracle failed')
        rows.append(r)
    methods=['globalSparse'] if role=='train' else METHODS
    check(len(rows)==len(methods)*len(layout),'missing or extra measurements')
    for method in methods:
        group=[r for r in rows if r['strategy']==method]
        check(sorted(int(r['rank']) for r in group)==list(range(len(layout))),'rank coverage')
        check(sum(int(r['owned_pairs']) for r in group)==int(group[0]['pairs']),'pair coverage')
    return rows


def summarize(out,rows,reps,distributed):
    stats=[]
    for policy in ['local','peer','equal','threads','profiled']:
        for method in METHODS:
            times=[]
            for rep in range(1,reps+1):
                block=[r for r in rows if r['policy']==policy and r['strategy']==method and r['rep']==rep]
                if not block:
                    continue
                r=block[0]
                execution=[float(x['exec_ms']) for x in block]
                times.append([float(r['assign_ms'])+float(r['wall_ms']),float(r['wall_ms']),
                              max(execution)/statistics.mean(execution),
                              float(r['assign_ms']),max(float(x['plan_ms']) for x in block),
                              max(execution),sum(int(x['local_plans']) for x in block)])
            if not times:
                continue
            check(len(times)==reps,'incomplete policy')
            total,wall,imbalance,assign,plan,execution,local=map(MED,zip(*times))
            entry=dict(policy=policy,strategy=method,repeats=reps,median_total_ms=total,
                       median_assign_ms=assign,median_max_plan_ms=plan,median_max_exec_ms=execution,
                       median_rank_overrides=local,
                       median_wall_ms=wall,median_exec_imbalance=imbalance,speedup='',efficiency='')
            if distributed and policy in ['equal','threads','profiled']:
                singles=[s['median_total_ms'] for s in stats if s['strategy']==method and
                         s['policy'] in ['local','peer']]
                entry['speedup']=min(singles)/total
                entry['efficiency']=1/(total*sum(1/v for v in singles))
            stats.append(entry)
    table(out/'summary.csv',stats)
    paired=[]
    for row in rows:
        if row['rank']!='0' or row['strategy']=='globalSparse':
            continue
        base=next(x for x in rows if x['rep']==row['rep'] and x['policy']==row['policy']
                  and x['rank']=='0' and x['strategy']=='globalSparse')
        saved=float(base['wall_ms'])-float(row['wall_ms'])
        paired.append(dict(rep=row['rep'],policy=row['policy'],strategy=row['strategy'],
                           saved_ms=saved,saved_pct=100*saved/(float(base['wall_ms'])+float(base['assign_ms']))))
    table(out/'paired.csv',paired)


def execute(a,nodes):
    remote=bool(a.peer)
    total=a.threads
    left,right=(total,a.peer_threads) if remote else (total//3,total-total//3)
    check(total<=nodes[0]['cores'] and right<=nodes[1]['cores'],'thread request exceeds CPU availability')
    runs=ROOT/'runs'
    check(not runs.is_symlink(),'redirected output folder')
    runs.mkdir(exist_ok=True)
    prefix=datetime.datetime.now().strftime(a.suite+('-dual-' if remote else '-local-')+'%Y%m%d-%H%M%S-')
    out=Path(tempfile.mkdtemp(prefix=prefix,dir=runs))
    print('Output',out,flush=True)
    (out/'manifest.json').write_text(json.dumps(dict(options=vars(a),nodes=nodes,flags=FLAGS,
        workload='W2',rules='3,4,5;0,1,4;2,5,6',planner_seed=1),indent=2))
    rows=[]
    signatures={}
    with (out/'raw.csv').open('x',newline='') as f,(out/'run.log').open('x') as log:
        writer=csv.DictWriter(f,fieldnames=['policy','rep','launch_s',*FIELDS,'pair_completeness'])
        writer.writeheader()
        def block(policy,rep,layout,weights,role):
            cmd=launch(a,nodes,layout,weights,rep,role)
            print(policy,rep,'threads',layout,'weights',weights,flush=True)
            print(shlex.join(cmd),file=log,flush=True)
            t=time.monotonic()
            result=sp.run(cmd,capture_output=True,text=True)
            elapsed=time.monotonic()-t
            print(result.stdout,result.stderr,file=log,flush=True)
            if result.returncode:
                print(result.stderr,file=sys.stderr)
                result.check_returncode()
            group=validate(result.stdout,layout,nodes,weights,role,a.suite,signatures)
            for r in group:
                r.update(policy=policy,rep=rep,launch_s=elapsed)
                writer.writerow(r)
            f.flush()
            rows.extend(group)
            print('  verified',len(group),'rank rows in',round(elapsed,1),'s',flush=True)
            return group
        rates=[]
        for index,threads in enumerate([left,right]):
            samples=[]
            for rep in range(1,a.profiles+1):
                r=block('calibrate'+str(index),rep,[(index,threads)],[1],'train')[0]
                samples.append(int(r['pairs'])/float(r['exec_ms']))
            rates.append(MED(samples))
        both=[(0,left),(1,right)]
        modes={'local':([(0,total)],[1]),'equal':(both,[1,1]),
               'threads':(both,[left,right]),'profiled':(both,rates)}
        if remote:
            modes['peer']=([(1,right)],[1])
        (out/'weights.json').write_text(json.dumps(rates))
        for rep in range(1,a.repeats+1):
            policies=list(modes)
            random.Random(rep).shuffle(policies)
            for name in policies:
                block(name,rep,*modes[name],'test')
    summarize(out,rows,a.repeats,remote)
    return out


def main():
    p=argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    p.add_argument('suite',choices=['smoke','synthetic','pdc'])
    p.add_argument('--threads',type=int,default=len(os.sched_getaffinity(0)))
    p.add_argument('--repeats',type=int)
    p.add_argument('--profiles',type=int)
    p.add_argument('--peer')
    p.add_argument('--peer-dir')
    p.add_argument('--peer-data')
    p.add_argument('--peer-threads',type=int,default=20)
    p.add_argument('--local-ip')
    p.add_argument('--subnet')
    p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    if a.profiles is None:
        a.profiles=1 if a.suite=='smoke' else 3
    if a.repeats is None:
        a.repeats=1 if a.suite=='smoke' else 3
    if min(a.repeats,a.profiles,a.peer_threads)<1 or a.threads<3:
        p.error('invalid repetition count or thread allocation')
    if a.peer:
        if not (a.peer_dir and Path(a.peer_dir).is_absolute() and a.local_ip and a.subnet):
            p.error('supply --peer-dir (absolute), --local-ip and --subnet')
        net=ipaddress.IPv4Network(a.subnet)
        if a.peer==a.local_ip or any(ipaddress.IPv4Address(x) not in net for x in [a.peer,a.local_ip]):
            p.error('expected distinct IPv4 addresses in subnet')
    elif a.local_ip or a.peer_dir or a.peer_data or a.subnet:
        p.error('missing --peer')
    if not a.execute:
        print('Preview',a.suite,'two hosts' if a.peer else 'local only',
              'profile launches',2*a.profiles,'test launches',(5 if a.peer else 4)*a.repeats)
        return
    if not a.worker:
        print('Building and staging',a.suite,flush=True)
    with prepared(a.suite) as local:
        if a.worker:
            print(json.dumps(local),flush=True)
            sys.stdin.readline()
            return
        with peer(a,local) as other:
            out=execute(a,[local,other])
    (out/'COMPLETE').write_text('Validated all MPI blocks.\n')
    print('Validated all MPI blocks.',out,flush=True)


if __name__=='__main__':
    main()
