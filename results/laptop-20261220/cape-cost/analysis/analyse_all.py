"""Cross-stage analysis of the laptop CAPE-Cost runs (reads bench.py outputs only)."""
import csv, glob, json, os, statistics as st, collections as C, sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMED=['A_pilot','C_synthetic','D1_scale_250k500k_brand_catbrand','D2_scale_250k_catprice','D3_scale_500k_catprice','E_gpu']
STRATS="fixed global globalSparse cape capeH capePoint capeMatched capeAdmission capeBudget costPoint capeCost".split()
def run_dir(stage): return glob.glob(f'{R}/{stage}/*/')[0]
def rd(p): return list(csv.DictReader(open(p)))
out=[]; integ=[]
for stage in TIMED:
    d=run_dir(stage); man=json.load(open(d+'manifest.json'))
    gpu=man['options']['suite']=='gpu'
    blocks=man['blocks']; nrows=0; sigs=C.defaultdict(set); per=C.defaultdict(lambda:C.defaultdict(list))
    for b in blocks:
        rows=rd(d+b['label']+'.csv'); nrows+=len(rows)
        for r in rows:
            dev=r.get('device','cpu')
            sigs[(b['dataset'],b['workload'])].add((r['records'],r['partitions'],r['pairs'],r['candidates'],r['hash'],r['pair_completeness']))
            per[(b['dataset'],b['workload'],dev)][r['strategy']].append(r)
    exp=len(blocks)*11*(2 if gpu else 1)
    integ.append(dict(stage=stage,blocks=len(blocks),rows=nrows,expected_rows=exp,configs=len(sigs),
                      max_outputs_per_config=max(len(v) for v in sigs.values()),
                      hash_match_cpu_all=all(r.get('hash_match_cpu','1')=='1' for k in per for s in per[k] for r in per[k][s])))
    paired=rd(d+'paired.csv')
    P=C.defaultdict(list)
    for p in paired:
        ds,w=p['label'].rsplit('_s',1)[0].rsplit('_',1)
        P[(ds,w,p['device'],p['baseline'],p['strategy'])].append(p)
    for (ds,w,dev),S in sorted(per.items()):
        med=lambda s,k='total_ms': st.median(float(r[k]) for r in S[s])
        row=dict(stage=stage,input=ds,workload=w,device=dev,reps=len(S['global']),
                 partitions=S['global'][0]['partitions'],pairs=S['global'][0]['pairs'],candidates=S['global'][0]['candidates'],
                 pair_completeness=S['global'][0]['pair_completeness'])
        for s in ['global','globalSparse','cape','capeCost']: row[f'{s}_total_ms']=round(med(s),3)
        for base in ['global','globalSparse','cape']:
            ps=P[(ds,w,dev,base,'capeCost')]
            row[f'cc_vs_{base}_pct']=round(st.median(float(p['saved_pct']) for p in ps),3)
            row[f'cc_vs_{base}_wins']=f"{sum(float(p['net_saved_ms'])>0 for p in ps)}/{len(ps)}"
        ps=P[(ds,w,dev,'globalSparse','capeCost')]
        for k in ['extra_plan_ms','extra_upload_ms','execution_saved_ms','net_saved_ms','sampled_parts','local_plans','rejected_worker_ms','budget_ms','discovery_wall_ms']:
            row['cc_'+k]=round(st.median(float(p[k]) for p in ps),3)
        row['cc_zero_local_reps']=sum(int(p['local_plans'])==0 for p in ps)
        row['globalSparse_vs_global_pct']=round(st.median(float(p['saved_pct']) for p in P[(ds,w,dev,'global','globalSparse')]),3)
        for s in ['cape','capeH','capePoint','capeMatched','capeAdmission','capeBudget','costPoint','capeCost']:
            ps=P[(ds,w,dev,'globalSparse',s)]
            row[f'{s}_vs_gS_pct']=round(st.median(float(p['saved_pct']) for p in ps),3)
            row[f'{s}_sampled']=st.median(float(p['sampled_parts']) for p in ps)
            row[f'{s}_local']=st.median(float(p['local_plans']) for p in ps)
            row[f'{s}_rejected_ms']=round(st.median(float(p['rejected_worker_ms']) for p in ps),3)
        out.append(row)
w=csv.DictWriter(open(f'{R}/analysis/all_configs.csv','w',newline=''),fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
w=csv.DictWriter(open(f'{R}/analysis/integrity.csv','w',newline=''),fieldnames=list(integ[0])); w.writeheader(); w.writerows(integ)
for i in integ: print(i)
print(len(out),'config rows')
