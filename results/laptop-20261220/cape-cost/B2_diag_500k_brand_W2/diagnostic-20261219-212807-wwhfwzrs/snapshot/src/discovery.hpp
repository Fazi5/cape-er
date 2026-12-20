#pragma once
// Called after the shared global optimization. No benchmark data or weights
// from the other machine are required.
static void discover(const string& strategy, const Cfg& cfg, const vector<int>& own,
                     const Plan& gp, double g, double full, double measured_draw,
                     double measured_search, vector<Plan>& plans, Result& result) {
  const double start=now_ms();
  const auto& opt=cfg.cost;
  auto& stats=result.cost;
  const bool admission=strategy!="capeBudget" && strategy!="capeMatched";
  const bool budgeted=strategy!="capeAdmission" && strategy!="capeMatched";
  const int threads=omp_get_max_threads();
  // GPU units are already elapsed ns/pair at measured throughput.
  const double exec=opt.gpu ? 1. : (opt.exec_lanes ? opt.exec_lanes : threads);
  const double lanes=min(double(threads),opt.plan_lanes ? opt.plan_lanes : double(threads));
  CostModel model{exec,lanes,max(full,measured_draw),measured_search,cfg.gamma,opt.switch_ns};
  const double pilot=model.estimate(cfg.s0,(cfg.s0+1)/2,cfg.s0/2);
  stats.pilot_ns=pilot;
  vector<int> jobs;
  for(int q:own){
    double n=P[q].pairs();
    double gross=model.benefit(n,g);
    stats.global_wall_ns+=gross;
    if(n<4) continue;
    bool eligible=admission ? model.admit(gross,opt.opportunity,pilot)
                            : n*g*.9>=cfg.gamma*cfg.s0*full;
    if(eligible) jobs.push_back(q);
  }
  stats.eligible=int(jobs.size());
  stats.budget_ns=budgeted ? stats.global_wall_ns*opt.budget : 0;
  // Budget in wall time. A wave must be able to afford at least one entire
  // pilot, even on an otherwise idle team. Never spend a fractional worker.
  const int width=max(1,int(floor(lanes)));
  if(budgeted){
    double waves=floor(stats.budget_ns/max(1.,pilot));
    size_t cap=size_t(min(double(jobs.size()),waves*width));
    if(!cap) jobs.clear();
    else {
      auto larger=[](int a,int b){
        return P[a].pairs()!=P[b].pairs() ? P[a].pairs()>P[b].pairs() : a<b;
      };
      partial_sort(jobs.begin(),jobs.begin()+cap,jobs.end(),larger);
      jobs.resize(cap);
    }
  }
  int looks=1;
  for(int s=cfg.s0;s<cfg.smax;s=min(2*s,cfg.smax)) ++looks;
  // costPoint uses the same stopping rule. Only the final deployment
  // decision substitutes the mean for the confidence bound.
  double z=norm_isf(norm_sf(cfg.z)/looks);
  vector<Decision> observed(jobs.size());
  stats.screen_ns=(now_ms()-start)*1e6;
  // One parallel team per wave. No concurrent clocks or RNG state are shared.
  for(int first=0;first<int(jobs.size());first+=width){
    double left=stats.budget_ns-(now_ms()-start)*1e6;
    if(budgeted && left<pilot) break;
    int end=min(int(jobs.size()),first+width);
    int remaining_waves=(int(jobs.size())-first+width-1)/width;
    const double quota=budgeted ? max(pilot,left/remaining_waves) : 1e300;
    #pragma omp parallel for schedule(static) num_threads(end-first) if(end-first>1)
    for(int ix=first;ix<end;ix++){
      int q=jobs[ix];
      const Part& p=P[q];
      auto& obs=observed[ix];
      obs.q=q;
      u64 st=cfg.seed*1000003ULL+q;
      Sample train,hold;
      unordered_set<u64> seen;
      int limit=int(min<u64>(p.pairs(),cfg.smax));
      int want=min(cfg.s0,limit);
      while(true){
        double t=now_ms();
        grow_sample(train,hold,seen,p,want,st);
        double t1=now_ms();
        obs.sample_ns+=(t1-t)*1e6;
        obs.samples=want;
        ++obs.looks;
        Plan lp=optimise(train);
        Evidence e=score_local(gp,lp,hold,z);
        obs.lower=model.benefit(p.pairs(),e.low);
        obs.upper=model.benefit(p.pairs(),e.high);
        obs.mean=model.benefit(p.pairs(),e.avg);
        double base=model.benefit(p.pairs(),e.base);
        if(!result.dec.empty()){
          result.dec[q]=0;
          result.cplan[q]=lp;
        }
        obs.search_ns+=(now_ms()-t1)*1e6;
        bool supported=model.use(obs.lower,base,cfg.min_gain);
        const char* stop=supported ? "supported" : (want>=limit ? "limit" : nullptr);
        int next=min(2*want,limit);
        if(!stop && budgeted){
          // Forecast incremental sampling plus re-search of the entire prefix.
          double estimate=model.estimate(next-want,(next+1)/2,next/2);
          double extrapolate=cfg.gamma*(obs.sample_ns*(next-want)/want +
                                      (now_ms()-t1)*1e6*next/want);
          double need=max(estimate,extrapolate);
          double remaining=quota-obs.work();
          if(!model.grow(obs.upper,base,cfg.min_gain,need,remaining)){
            stop=need>remaining ? "budget" : "low_upside";
          }
        }else if(!stop && e.high*p.pairs()<cfg.gamma*want*full){
          stop="legacy_stop";
        }
        if(stop){
          obs.reason=stop;
          if(supported || (strategy=="costPoint" && model.use(obs.mean,base,cfg.min_gain))){
            plans[q]=move(lp);
            if(!result.dec.empty()) result.dec[q]=1;
            obs.adopted=true;
          }
          break;
        }
        want=next;
      }
    }
  }
  for(const auto& d:observed){
    if(!d.samples) continue;
    ++result.sampled;
    result.spairs+=d.samples;
    stats.local_draws+=d.samples;
    stats.sample_worker_ns+=d.sample_ns;
    stats.search_worker_ns+=d.search_ns;
    if(d.adopted){
      ++result.local;
      stats.gross_lb_ns+=d.lower;
      stats.deployment_ns+=model.deploy;
      if(d.lower>model.deploy+d.work()/lanes) ++stats.positive_net;
    }else stats.reject_worker_ns+=d.work();
  }
  stats.local_wall_ns=(now_ms()-start)*1e6;
  if(!opt.trace.empty()) result.trace=move(observed);
}

// Calculate the per-partition model ledger after timing. Actual profitability
// is measured only by paired whole-run differences in the benchmark analysis.
static void write_cost_trace(const Cfg& cfg, const string& strategy, const Result& res) {
  if(cfg.cost.trace.empty() || !cost_policy(strategy)) return;
  bool header=!ifstream(cfg.cost.trace).good();
  ofstream f(cfg.cost.trace,ios::app);
  if(header) f<<"label,strategy,device,partition,pairs,draws,looks,reason,adopted,sample_worker_ns,search_worker_ns,mean_wall_ns,lower_wall_ns,upper_wall_ns,deploy_ns\n";
  f.precision(12);
  for(const Decision& d:res.trace) if(d.samples)
    f<<cfg.label<<','<<strategy<<','<<(cfg.cost.gpu?"gpu":"cpu")<<','<<d.q<<','<<P[d.q].pairs()
     <<','<<d.samples<<','<<d.looks<<','<<d.reason<<','<<d.adopted<<','<<d.sample_ns<<','<<d.search_ns<<','
     <<d.mean<<','<<d.lower<<','<<d.upper<<','<<(d.adopted?cfg.cost.switch_ns:0.)<<'\n';
  f.flush();
  if(!f) throw runtime_error("cannot write decision trace");
}
[[maybe_unused]] static const char* cost_columns=",eligible,model_net_positive,local_draws,screen_ms,model_global_ms,budget_ms,pilot_worker_ms,sampling_worker_ms,search_worker_ms,rejected_worker_ms,discovery_wall_ms,adopted_lower_ms,estimated_deploy_ms,model_batch_net_ms";
static void write_cost_fields(FILE* f, const Result& r){
  const auto& c=r.cost;
  fprintf(f,",%d,%d,%llu",c.eligible,c.positive_net,(unsigned long long)c.local_draws);
  for(double ns:{c.screen_ns,c.global_wall_ns,c.budget_ns,c.pilot_ns,c.sample_worker_ns,c.search_worker_ns,
                 c.reject_worker_ns,c.local_wall_ns,c.gross_lb_ns,c.deployment_ns,
                 c.gross_lb_ns-c.deployment_ns-c.local_wall_ns})
    fprintf(f,",%.6f",ns/1e6);
  fputc('\n',f);
}
