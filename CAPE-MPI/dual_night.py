"""Laptop coordinates MPI. The desktop independently validates the returned files."""
import csv
import datetime
import fcntl
import json
import math
import os
from pathlib import Path
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time

import bench
from build import ROOT, digest, sources
from overnight import awake, terminal, stamp

SUITES = ('smoke','synthetic','pdc')
FILES = ('COMPLETE','manifest.json','raw.csv','summary.csv','paired.csv','weights.json','run.log')
DESKTOP = '/mnt/c/Work/PDC/cape-er-repo/CAPE-MPI'
HOST = '192.168.100.128'
SUBNET = '192.168.100.0/24'
LAPTOP_DATA = Path.home()/'hb-replica/PDC2020-C/runner'
check = bench.check


def info(text):
    print(stamp(),text,flush=True)


def seal(folder):
    return {f:digest(folder/f) for f in FILES}


def validate(folder, suite):
    """Reapply the driver's checks to the archived rows, including rank placement."""
    m=json.loads((folder/'manifest.json').read_text())
    n=1 if suite=='smoke' else 3
    a=m['options']
    nodes=m['nodes']
    check((a['suite'],a['peer'],a['threads'],a['peer_threads'],a['profiles'],a['repeats'])==
          (suite,HOST,20,12,n,n),'run configuration mismatch')
    check(len(nodes)==2 and nodes[0]['host']!=nodes[1]['host'] and
          nodes[1]['host']=='DESKTOP-PJKJHSJ','incorrect hosts')
    check(nodes[0]['sources']==nodes[1]['sources']==sources(),'source mismatch')
    check(nodes[0]['inputs']==nodes[1]['inputs'],'input mismatch')
    check((folder/'COMPLETE').read_text().strip()=='Validated all MPI blocks.','incomplete')
    weights=json.loads((folder/'weights.json').read_text())
    both=[(0,20),(1,12)]
    policy={'local':(both[:1],[1]),'peer':(both[1:],[1]),'equal':(both,[1,1]),
            'threads':(both,[20,12]),'profiled':(both,weights),
            'calibrate0':(both[:1],[1]),'calibrate1':(both[1:],[1])}
    with (folder/'raw.csv').open() as f:
        rows=list(csv.DictReader(f))
    check(len(rows)==34*n,'wrong rank row count')
    signatures={}
    for name,(layout,w) in policy.items():
        train=name.startswith('calibrate')
        rates=[]
        for rep in range(1,n+1):
            block=[r for r in rows if r['policy']==name and int(r['rep'])==rep]
            text='\n'.join('RESULT '+' '.join(r[k] for k in bench.FIELDS) for r in block)
            bench.validate(text,layout,nodes,w,'train' if train else 'test',suite,signatures)
            if train:
                rates.append(int(block[0]['pairs'])/float(block[0]['exec_ms']))
        if train:
            check(math.isclose(bench.MED(rates),weights[int(name[-1])]),'invalid profile')
    with tempfile.TemporaryDirectory() as tmp:
        for r in rows:
            r['rep']=int(r['rep'])
        bench.summarize(Path(tmp),rows,n,True)
        for name in ('summary.csv','paired.csv'):
            check(digest(folder/name)==digest(Path(tmp)/name),'report disagreement: '+name)
    return seal(folder)


def copy_back(src,dst):
    for attempt in range(3):
        rc=sp.call(['rsync','-rt','--timeout=90','-e',
                    'ssh -o BatchMode=yes -o ConnectTimeout=12 -o StrictHostKeyChecking=yes',
                    *map(str,src),HOST+':'+dst])
        if rc==0:
            return
        time.sleep(5*(attempt+1))
    raise RuntimeError('Return transfer failed. Laptop results preserved.')


def laptop():
    setup=json.loads((ROOT/'session.json').read_text())
    dest=setup['dest']
    route=sp.check_output(['ip','-4','route','get',HOST],text=True).split()
    ip=route[route.index('src')+1]
    check(ip!='' and ip!=HOST,'expected laptop LAN address')
    check((LAPTOP_DATA/'SHA256SUMS').is_file(),'Laptop runner directory missing')
    check(digest(LAPTOP_DATA/'SHA256SUMS')==bench.PIN,'Laptop data manifest mismatch')
    for name in ('1m','2m'):
        check((LAPTOP_DATA/f'pdc_{name}_brand.tsv').is_file(),'Missing PDC '+name)
    check(len(os.sched_getaffinity(0))>=20,'laptop must have 20 CPUs')
    check(sources()==setup['sources'],'laptop source mismatch')
    os.environ['CAPE_PDC_DIR']=str(LAPTOP_DATA)
    # The previous laptop-to-desktop SSH setup already has the user, port and key.
    opts=['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=12','-o','StrictHostKeyChecking=yes',HOST]
    answer=sp.check_output([*opts,'hostname; id -un; cat '+dest+'/READY'],text=True).splitlines()
    check(answer==['DESKTOP-PJKJHSJ','muhib',setup['id']],'desktop session is not armed')
    info('Verified desktop identity, laptop IP '+ip)
    (ROOT/'STARTED').write_text(setup['id'])
    copy_back([ROOT/'STARTED'],dest+'/')
    sent={}
    for suite in SUITES:
        n=1 if suite=='smoke' else 3
        info('MULTI-NODE '+suite)
        runs=ROOT/'runs'
        marker=ROOT/(suite+'.validated')
        if marker.exists():
            folder=Path(marker.read_text())
            info('Rechecking retained '+str(folder))
        else:
            args=[sys.executable,'-u','-B','bench.py',suite,'--threads','20','--peer-threads','12',
                  '--profiles',str(n),'--repeats',str(n),'--peer',HOST,'--local-ip',ip,
                  '--subnet',SUBNET,'--peer-dir',DESKTOP,'--peer-data',
                  '/mnt/c/Work/PDC/PDC2020-C/runner','--execute']
            before=set(runs.glob(suite+'-dual-*'))
            sp.run(args,cwd=ROOT,check=True,timeout={'smoke':240,'synthetic':1800,'pdc':18000}[suite])
            new=set(runs.glob(suite+'-dual-*'))-before
            check(len(new)==1,'ambiguous result folder')
            folder=new.pop()
        sent[suite]=validate(folder,suite)
        marker.write_text(str(folder))
        copy_back([folder/f for f in FILES],dest+'/'+suite+'/')
        info('PASS '+suite+' returned to desktop')
    (ROOT/'FINISHED.json').write_text(json.dumps(dict(id=setup['id'],files=sent)))
    copy_back([ROOT/'FINISHED.json'],dest+'/')
    info('All two-host stages passed. Waiting for desktop verification.')
    for _ in range(20):
        if sp.call([*opts,'test -f '+dest+'/VERIFIED'])==0:
            info('Desktop verified the return. Laptop no longer needed.')
            return
        time.sleep(3)
    raise RuntimeError('No desktop acknowledgement. Inspect desktop status.')


def desktop():
    check(str(ROOT)==DESKTOP and socket.gethostname()=='DESKTOP-PJKJHSJ','wrong controller')
    check(HOST in sp.check_output(['hostname','-I'],text=True).split(),'desktop address changed')
    parent=ROOT/'runs'
    folder=parent/('night-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    folder.mkdir(parents=True)
    info('Desktop gate '+str(folder))
    launch=folder/'launch'
    for s in SUITES:
        (folder/s).mkdir()
    for name in [*sources(),'CAPE-MPI/dual_night.py','CAPE-MPI/overnight.py']:
        target=launch/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT.parent/name,target)
    (launch/'CAPE-MPI/session.json').write_text(json.dumps(dict(id=folder.name,dest=str(folder),sources=sources())))
    ready=folder/'READY'
    ready.write_text(folder.name+'\n')
    info('READY '+str(launch))
    try:
        until=time.monotonic()+3600
        while not (folder/'STARTED').exists():
            check(time.monotonic()<until,'Laptop did not start within one hour. No local jobs.')
            time.sleep(3)
        check((folder/'STARTED').read_text()==folder.name,'stale session')
        info('Laptop connected')
        until=time.monotonic()+7*3600
        for suite in SUITES:
            while not (folder/suite/'COMPLETE').exists():
                check(time.monotonic()<until,'MPI deadline expired. No local jobs.')
                time.sleep(5)
            info('Received '+suite)
        while not (folder/'FINISHED.json').is_file():
            check(time.monotonic()<until,'Missing completion receipt. No local jobs.')
            time.sleep(3)
        receipt=json.loads((folder/'FINISHED.json').read_text())
        check(receipt['id']==folder.name,'wrong receipt')
        for suite in SUITES:
            check(validate(folder/suite,suite)==receipt['files'][suite],'transfer checksum failed')
            info('VERIFIED '+suite)
        (folder/'VERIFIED').write_text(stamp())
    finally:
        ready.unlink(missing_ok=True)
    info('Starting desktop overnight.py --execute')
    os.environ['CAPE_PDC_DIR']='/mnt/c/Work/PDC/PDC2020-C/runner'
    sp.run([sys.executable,'-u','-B','overnight.py','--execute'],cwd=ROOT,check=True)
    (folder/'LOCAL_COMPLETE').write_text(stamp())
    info('All distributed and desktop stages complete')


if __name__=='__main__':
    role=sys.argv[1]
    check(role in ['desktop','laptop'],'select desktop or laptop')
    with (Path.home()/'.cape-dual-night.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with terminal(),awake():
            if role=='desktop':
                desktop()
            else:
                laptop()
