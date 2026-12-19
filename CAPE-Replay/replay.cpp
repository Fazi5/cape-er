#define CAPE_NO_MAIN
#include "../CAPE-Cost/src/cape.cpp"
#include <random>
#include <iomanip>

struct Frozen {
  vector<Plan> orders;
  Result info;
};

// Same chunking and hot loop as CAPE-Cost 41b5fce, with a frozen plan table.
static Result replay(const Frozen& f, const vector<Work>* work) {
  Result res;
  res.gplan=f.info.gplan;
  const auto& plan=f.orders;
  double t0;
  // ------------- parallel execution over row-chunks of roughly equal pair counts
  u64 total = 0; for (auto& w : *work) total += work_pairs(w);
  int T = omp_get_max_threads(); u64 target = max<u64>(4096, total / (T * 64ULL));
  struct Chunk { int q, i0, i1; }; vector<Chunk> ch;
  for (auto& w : *work) {
    int q = w.q, n = P[q].hi - P[q].lo, i0 = w.i0; u64 acc = 0;
    for (int i = w.i0; i < w.i1; i++) { acc += n - 1 - i; if (acc >= target) { ch.push_back({q, i0, i + 1}); i0 = i + 1; acc = 0; } }
    if (i0 < w.i1) ch.push_back({q, i0, w.i1});
  }
  sort(ch.begin(), ch.end(), [](const Chunk& a, const Chunk& b) { u64 na = P[a.q].hi - P[a.q].lo, nb = P[b.q].hi - P[b.q].lo; return na - a.i0 > nb - b.i0; });
  // per-thread counters live on each thread's own stack (avoids false sharing
  // on a shared counter array) and are merged once at the end
  t0 = now_ms(); u64 cand = 0, hsh = 0, tp = 0; vector<array<u64, NPRED>> evs(T);
  #pragma omp parallel reduction(+ : cand, hsh, tp)
  {
    alignas(64) u64 ev[NPRED] = {};
    #pragma omp for schedule(dynamic, 1) nowait
    for (size_t c = 0; c < ch.size(); c++) {
      const Chunk& k = ch[c]; const Plan& pl = selected(plan,k.q,res); int lo = P[k.q].lo, hi = P[k.q].hi;
      for (int i = lo + k.i0; i < lo + k.i1; i++) for (int j = i + 1; j < hi; j++)
        if (eval_pair(pl, R[i], R[j], ev)) { cand++; u64 x = ((u64)i << 32) | (u32)j; hsh += sm64(x); tp += R[i].entity == R[j].entity; }
    }
    for (int k = 0; k < NPRED; k++) evs[omp_get_thread_num()][k] = ev[k];
  }
  res.exec_ms = now_ms() - t0; res.cand = cand; res.hash = hsh; res.tp = tp;
  for (auto& e : evs) for (int k = 0; k < NPRED; k++) res.ev[k] += e[k];
  return res;
}

// Independent search stream, disjoint local training and scoring samples.
// Full execution includes the sampled pairs, as in the production workflow.
static void audit_search(Frozen& f, const Cfg& cfg) {
  double start=now_ms();
  int adopted=0, sampled=0;
  #pragma omp parallel for schedule(dynamic,1) reduction(+:adopted,sampled)
  for(int q=0;q<int(P.size());++q){
    int n=int(min<u64>(P[q].pairs(),20000));
    if(n<4) continue;
    ++sampled;
    Sample train,hold;
    unordered_set<u64> seen;
    u64 state=(cfg.seed^0xA0D17ULL)*2654435761ULL+q;
    grow_sample(train,hold,seen,P[q],n,state);
    Plan candidate=optimise(train);
    if(sample_cost(candidate,hold)<sample_cost(f.info.gplan,hold)){
      f.orders[q]=move(candidate);
      ++adopted;
    }
  }
  f.info.plan_ms+=now_ms()-start;
  f.info.local=adopted;
  f.info.sampled=sampled;
}

int main(int argc,char** argv) {
  if(argc!=5) return 1;
  Cfg cfg;
  cfg.threads=stoi(argv[2]);
  int repeats=stoi(argv[3]);
  cfg.seed=stoull(argv[4]);
  if(cfg.threads<1 || repeats<1) return 1;
  omp_set_dynamic(0);
  omp_set_num_threads(cfg.threads);
  RULES={{3,4,5},{0,1,4},{2,5,6}};
  load(argv[1]);
  vector<int> own;
  vector<Work> work;
  u64 pairs=0;
  for(int q=0;q<int(P.size());++q){
    own.push_back(q);
    work.push_back({q,0,max(0,P[q].hi-P[q].lo-1)});
    pairs+=P[q].pairs();
  }
  if(!pairs) return 1;
  calibrate(cfg.seed);
  const vector<string> names={"globalSparse","globalReplay","fixed","capeCost","costPoint","auditSelected"};
  vector<Frozen> plans(names.size());
  ofstream table("plans.tsv"), raw("timings.csv");
  table.exceptions(ios::badbit|ios::failbit);
  raw.exceptions(ios::badbit|ios::failbit);
  table<<"strategy\tpartition\torder\n";
  raw<<setprecision(15)<<"repeat,position,strategy,records,partitions,pairs,plan_ms,exec_ms,local,sampled,candidates,hash,tp,evals\n";
  for(int i:{0,2,3,4,5}){
    auto& f=plans[i];
    cout<<"Planning "<<names[i]<<endl;
    f.orders=make_plans(i==5?"globalSparse":names[i],cfg,own,f.info);
    if(i==5) audit_search(f,cfg);
    if(i!=2 && f.info.gplan.rules!=plans[0].info.gplan.rules) return 3;
    table<<names[i]<<"\tdefault\t"<<plan_str(i==2?f.orders.front():f.info.gplan)<<'\n';
    if(i!=2) for(int q:own) if(!f.orders[q].rules.empty())
      table<<names[i]<<'\t'<<q<<'\t'<<plan_str(f.orders[q])<<'\n';
  }
  table<<"globalReplay\tdefault\t"<<plan_str(plans[0].info.gplan)<<endl;
  vector<int> order={0,1,2,3,4,5};
  mt19937_64 rng(cfg.seed^0x512EFF);
  Result ref;
  vector<u64> checks(6);
  for(int r=0;r<=repeats;++r){
    if(r==0 || r%6==1) shuffle(order.begin(),order.end(),rng);
    else rotate(order.begin(),order.begin()+1,order.end());
    int pos=0;
    for(int i:order){
      const auto& f=plans[i==1?0:i];
      cout<<(r?"Replay ":"Warmup ")<<r<<"/"<<repeats<<" "<<names[i]<<endl;
      Result x=replay(f,&work);
      if(!r && !pos) ref=x;
      if(x.hash!=ref.hash || x.tp!=ref.tp || x.cand!=ref.cand)
        throw runtime_error("Output mismatch");
      u64 ev=accumulate(begin(x.ev),end(x.ev),u64(0));
      if(!r) checks[i]=ev;
      if(ev!=checks[i] || (r && checks[1]!=checks[0])) throw runtime_error("Unstable predicate counts");
      raw<<r<<','<<pos++<<','<<names[i]<<','<<R.size()<<','<<P.size()<<','<<pairs<<','
         <<(i==1?0.:f.info.plan_ms)<<','<<x.exec_ms<<','<<f.info.local<<','<<f.info.sampled
         <<','<<x.cand<<','<<x.hash<<','<<x.tp<<','<<ev<<endl;
    }
  }
}
