"""Sequential WSL desktop queue. Preview by default, resume validated stages."""
import argparse
import base64
import csv
import datetime
import fcntl
import json
import os
from pathlib import Path
import select
import shutil
import subprocess as sp
import sys
import tempfile
import termios
import time
from contextlib import contextmanager

from build import ROOT, COST, digest, sources
from bench import DATA, PIN

REPLAY = ROOT.parent / 'CAPE-Replay'
BASE = ROOT / 'runs' / 'overnight'
JOBS = [
    ('mpi-pdc', ROOT, 'bench.py pdc --profiles 3 --repeats 3', 'raw.csv', 90),
    ('mpi-synthetic', ROOT, 'bench.py synthetic --profiles 3 --repeats 3', 'raw.csv', 90),
    *[(f'replay-{case}-seed{seed}', REPLAY, f'run.py {case} --seed {seed} --repeats 6',
       'summary.csv', 15) for case in ('H1','H0') for seed in (2,3)],
    ('cost-500k-catprice', COST, 'bench.py --suite scale --sizes 500k --keys catprice --repeats 5',
     'paired.csv', 330)
]

# This thread-scoped Windows request allows the display to turn off. Closing
# the pipe or exiting the helper releases it. No power plan is edited.
PS = """
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
Add-Type -Name Awake -Namespace Cape -MemberDefinition '
[System.Runtime.InteropServices.DllImport("kernel32.dll")]
public static extern uint SetThreadExecutionState(uint flags);'
if ([Cape.Awake]::SetThreadExecutionState(2147483649) -eq 0) {throw 'Sleep request failed'}
try {
  [Console]::WriteLine('READY')
  [Console]::Out.Flush()
  [void][Console]::ReadLine()
} finally {
  [void][Cape.Awake]::SetThreadExecutionState(2147483648)
}
"""


@contextmanager
def awake():
    encoded=base64.b64encode(PS.encode('utf-16le')).decode()
    with sp.Popen(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],
                  stdin=sp.PIPE,stdout=sp.PIPE) as helper:
        try:
            if not select.select([helper.stdout],[],[],30)[0] or helper.stdout.readline().strip()!=b'READY':
                raise RuntimeError('Windows sleep prevention unavailable')
            time.sleep(.3)
            if helper.poll() is not None:
                raise RuntimeError('Windows helper exited early')
            yield helper
        finally:
            helper.stdin.close()
            try:
                helper.wait(timeout=8)
            except sp.TimeoutExpired:
                helper.terminate()


@contextmanager
def terminal():
    # Avoid another Ctrl+S pause. Restore terminal settings when done.
    if not sys.stdin.isatty():
        yield
        return
    old=termios.tcgetattr(0)
    new=termios.tcgetattr(0)
    new[0] &= ~termios.IXON
    termios.tcsetattr(0,termios.TCSANOW,new)
    try:
        yield
    finally:
        termios.tcsetattr(0,termios.TCSANOW,old)


def command(job):
    return [sys.executable,'-u','-B',*job[2].split(),'--threads','12','--execute']


def verified(job,path):
    if not path or path.parent!=job[1]/'runs':
        return False
    if not all((path/k).is_file() for k in ['COMPLETE','manifest.json','summary.csv',job[3]]):
        return False
    with (path/job[3]).open() as f:
        if len(list(csv.DictReader(f)))!=job[4]:
            return False
    options=json.loads((path/'manifest.json').read_text())['options']
    if options['threads']!=12:
        return False
    if job[1]==ROOT:
        return (options['suite']==job[0].split('-')[1] and not options['peer'] and
                options['profiles']==options['repeats']==3)
    if job[1]==REPLAY:
        return (options['case']==job[0].split('-')[1] and options['repeats']==6 and
                options['seed']==int(job[0][-1]))
    return (options['sizes']==['500k'] and options['keys']==['catprice'] and
            options['repeats']==5 and options['workloads']==['W1','W2','W3'])


def preflight():
    for tool in ['powershell.exe','mpirun','mpicxx','g++','pgrep']:
        if not shutil.which(tool):
            raise RuntimeError('Missing '+tool)
    if len(os.sched_getaffinity(0))<12:
        raise RuntimeError('Need 12 available CPUs')
    if digest(DATA/'SHA256SUMS')!=PIN:
        raise RuntimeError('Wrong PDC manifest at '+str(DATA))
    hashes={name:h for h,name in (line.split() for line in (DATA/'SHA256SUMS').read_text().splitlines())}
    for k in ['pdc_1m_brand.tsv','pdc_2m_brand.tsv','pdc_500k_catprice.tsv','summary.csv']:
        if digest(DATA/k)!=hashes[k]:
            raise RuntimeError('Hash mismatch '+k)
    if shutil.disk_usage('/tmp').free<1000*1024**2:
        raise RuntimeError('Insufficient WSL scratch storage')
    for job in JOBS:
        sp.run(command(job)[:-1],cwd=job[1],check=True,stdout=sp.DEVNULL)
    print('Inputs and all seven command previews verified.',flush=True)


def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def run(queue,helper):
    def log(msg):
        line=stamp()+' '+msg
        with (queue/'progress.log').open('a') as f:
            print(line,file=f)
        print(line,flush=True)

    failed=[]
    log('Queue '+str(queue))
    for step,job in enumerate(JOBS,1):
        name,folder=job[:2]
        marker=queue/(name+'.done')
        if marker.exists() and verified(job,Path(marker.read_text().strip())):
            log('SKIP verified '+name)
            continue
        if helper.poll() is not None:
            raise RuntimeError('Windows keep-awake helper exited')
        log(f'[{step}/{len(JOBS)}] START {name}')
        path=None
        with tempfile.NamedTemporaryFile(dir=queue,prefix=name+'-',suffix='.log',
                                         mode='w',delete=False) as f:
            print(' '.join(command(job)),file=f,flush=True)
            with sp.Popen(command(job),cwd=folder,text=True,stdout=sp.PIPE,
                          stderr=sp.STDOUT,stdin=sp.DEVNULL) as proc:
                for line in proc.stdout:
                    print(line,end='',file=f,flush=True)
                    print(line,end='',flush=True)
                    for prefix in ('Output ','New run in '):
                        if line.startswith(prefix):
                            path=Path(line[len(prefix):].strip())
                            log('OUTPUT '+str(path))
                rc=proc.wait()
            print('exit',rc,file=f)
        try:
            ok=rc==0 and verified(job,path)
        except (ValueError,KeyError,OSError) as exc:
            log(str(exc))
            ok=False
        if ok:
            marker.write_text(str(path)+'\n')
            log('PASS '+name)
        else:
            failed.append(name)
            log(f'FAILED {name} exit={rc}, see {f.name}. Continuing independent stages.')
    if failed:
        log('INCOMPLETE '+', '.join(failed))
        return 1
    (queue/'COMPLETE').write_text('All seven stages validated.\n')
    log('COMPLETE all seven stages validated.')
    return 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true')
    mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if not (args.execute or args.check):
        for job in JOBS:
            print(job[0],*command(job))
        return 0
    with (Path.home()/'.cape-overnight.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with (Path.home()/'.cape-pdc-queue.lock').open('a') as check:
                fcntl.flock(check,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Another queue or benchmark is active. No new run started.')
        with terminal(),awake() as helper:
            print('Windows keep-awake request active. Checking inputs...',flush=True)
            preflight()
            if args.check:
                return 0
            BASE.mkdir(parents=True,exist_ok=True)
            spec=dict(sources=sources(),extras={str(p):digest(p) for p in
                      [Path(__file__),REPLAY/'run.py',REPLAY/'replay.cpp',COST/'report.py']},
                      commands=[command(j) for j in JOBS])
            specfile=BASE/'plan.json'
            if specfile.exists() and json.loads(specfile.read_text())!=spec:
                raise SystemExit('Existing queue uses different sources or commands. Review plan.json.')
            if not specfile.exists():
                specfile.write_text(json.dumps(spec,indent=2))
            return run(BASE,helper)


if __name__=='__main__':
    sys.exit(main())
