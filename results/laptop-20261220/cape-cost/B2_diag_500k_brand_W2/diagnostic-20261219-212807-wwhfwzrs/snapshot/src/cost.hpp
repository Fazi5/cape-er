#pragma once
// Shared host planner for the isolated OpenMP and CUDA executors.
// All estimates below are nanoseconds. Wall estimates are heuristic, not guarantees.
struct CostOptions {
  double opportunity = .10; // plausible fraction of global work saved
  double budget = .03;      // projected local planning wall / global execution wall
  double switch_ns = 0;     // optional extra wall cost per override
  double exec_lanes = 0, plan_lanes = 0; // zero means automatic
  bool gpu = false;
  string trace;
};

struct CostStats {
  int eligible = 0, positive_net = 0;
  u64 local_draws = 0;
  double screen_ns = 0;
  double global_wall_ns = 0, budget_ns = 0, pilot_ns = 0;
  double sample_worker_ns = 0, search_worker_ns = 0, reject_worker_ns = 0;
  double local_wall_ns = 0, gross_lb_ns = 0, deployment_ns = 0;
};

struct Decision {
  int q = -1, samples = 0, looks = 0;
  double sample_ns = 0, search_ns = 0, lower = 0, upper = 0, mean = 0;
  const char* reason = "unvisited";
  bool adopted = false;
  double work() const { return sample_ns + search_ns; }
};
static bool cost_policy(const string& s) {
  return s=="capeCost" || s=="capeBudget" || s=="capeAdmission" || s=="costPoint" || s=="capeMatched";
}
static bool valid_strategy(const string& s) {
  return cost_policy(s) || s=="globalSparse" || s=="capePoint" || s=="fixed" ||
         s=="global" || s=="perpart" || s=="pilot" || s=="size" || s=="cape" || s=="capeH";
}
template<class Next> static bool cost_arg(const string& a, Next nx, CostOptions& c) {
  if(a=="--opportunity") c.opportunity=stod(nx());
  else if(a=="--budget") c.budget=stod(nx());
  else if(a=="--switch-ns") c.switch_ns=stod(nx());
  else if(a=="--exec-lanes") c.exec_lanes=stod(nx());
  else if(a=="--plan-lanes") c.plan_lanes=stod(nx());
  else if(a=="--trace") c.trace=nx();
  else return false;
  return true;
}
static bool valid_cost_options(const CostOptions& c) {
  auto lanes=[](double v){return v==0 || (isfinite(v) && v>=1);};
  return c.opportunity>0 && c.opportunity<=1 && c.budget>=0 && c.budget<=1 &&
         c.switch_ns>=0 && isfinite(c.switch_ns) && lanes(c.plan_lanes) && lanes(c.exec_lanes);
}
struct CostModel {
  double exec_lanes, plan_lanes, draw_ns, search_ns, gamma, deploy;
  double benefit(double pairs, double per_pair) const { return pairs*per_pair/exec_lanes; }
  double estimate(int draws,int train,int validation) const {
    // Global search and cost replay time are charged on every look.
    return gamma*(draw_ns*draws + search_ns*(train+validation));
  }
  bool admit(double gross, double opportunity, double pilot) const {
    return gross*opportunity > pilot/plan_lanes + deploy;
  }
  bool use(double lower_wall, double baseline_wall, double min_gain) const {
    // The search is already paid for. Charge only remaining deployment here.
    return lower_wall > max(deploy, min_gain*baseline_wall);
  }
  bool grow(double upper_wall, double baseline_wall, double min_gain,
            double next_worker_ns, double remaining_worker_ns) const {
    return next_worker_ns<=remaining_worker_ns &&
           upper_wall>max(min_gain*baseline_wall,deploy+next_worker_ns/plan_lanes);
  }
};
// Deterministic per-partition stream. Unique pairs keep search and validation
// disjoint, even when the sample approaches the entire partition.
static void grow_sample(Sample& train, Sample& hold, unordered_set<u64>& seen,
                        const Part& part, int want, u64& state) {
  while(seen.size()<size_t(want)) {
    int i,j; rand_pair(part,state,i,j);
    if(!seen.insert((u64(i)<<32)|u32(j)).second) continue;
    add_pair(seen.size()%2 ? train : hold,i,j);
  }
}
struct Evidence { double avg, low, high, base; };
static Evidence score_local(const Plan& global, const Plan& local, const Sample& h, double z) {
  double avg=0, m2=0, base=0;
  for(size_t i=0;i<h.pass.size();++i) {
    const double g=sim_cost(global,h.pass[i],h.cost[i]);
    const double d=g-sim_cost(local,h.pass[i],h.cost[i]);
    double delta=d-avg;
    avg+=delta/(i+1);
    m2+=delta*(d-avg);
    base+=g;
  }
  double n=double(h.pass.size());
  double radius=z*sqrt(max(0.,m2)/(n*(n-1)));
  return {avg,avg-radius,avg+radius,base/n};
}
