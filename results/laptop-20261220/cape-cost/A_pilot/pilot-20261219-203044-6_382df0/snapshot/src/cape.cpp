// CAPE-ER: Confidence-gated, partition-adaptive execution planning for
// parallel rule-based entity blocking.  CS-426 research project.
//
// A pair (a,b) inside the same partition becomes a candidate if ANY rule holds;
// a rule is a conjunction of predicates.  Evaluation short-circuits and memoises
// predicate results within a pair, so the ORDER of rules and predicates changes
// the cost but never the output.  Strategies:
//   fixed   : declared order
//   global  : one plan optimised on a global sample (HyperBlocker-style)
//   perpart : every partition sampled and given its own plan
//   pilot   : ablation - one s0-pair sample per partition, point-estimate decision
//   size    : ablation - CAPE's size pre-gate, then one smax sample, point-estimate decision
//   capeH   : as cape, but the saving is estimated on a held-out half of the sample and
//             z is Bonferroni-corrected for the repeated looks (see make_plans)
//   cape    : confidence-gated -- sample only where it can pay off, grow the
//             sample until the saving is statistically reliable, else keep global
//
// Build: g++ -O3 -march=native -fopenmp -std=c++17 cape.cpp -o cape
#include <omp.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <iostream>
#include <numeric>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <stdexcept>
#include <vector>

using namespace std;
using u32 = uint32_t; using u64 = uint64_t;
static double now_ms() { return chrono::duration<double, milli>(chrono::steady_clock::now().time_since_epoch()).count(); }

// ---------------------------------------------------------------- data
struct Rec { u32 brand, cat; float price; string model, title_s; vector<u32> title, desc; u32 entity; };
struct Part { int lo, hi; u64 pairs() const { u64 n = hi - lo; return n * (n - 1) / 2; } };
static vector<Rec> R; static vector<Part> P;

static vector<u32> toks(const string& s) {
  vector<u32> v; string w; istringstream is(s);
  while (is >> w) v.push_back((u32)hash<string>{}(w));
  sort(v.begin(), v.end()); v.erase(unique(v.begin(), v.end()), v.end()); return v;
}
static void load(const string& path) {
  ifstream f(path); if (!f) { fprintf(stderr, "cannot open %s\n", path.c_str()); exit(1); }
  unordered_map<string, u32> ids; auto id = [&](const string& s) { auto it = ids.find(s); if (it != ids.end()) return it->second; u32 v = ids.size(); ids[s] = v; return v; };
  string line; int last = -1;
  while (getline(f, line)) {
    vector<string> c; size_t a = 0, b;
    while ((b = line.find('\t', a)) != string::npos) { c.push_back(line.substr(a, b - a)); a = b + 1; }
    c.push_back(line.substr(a)); if (c.size() < 8) continue;
    int pid = stoi(c[0]);
    Rec r{id(c[1]), id(c[2]), stof(c[3]), c[4], c[5], toks(c[5]), toks(c[6]), (u32)stoul(c[7])};
    if (pid != last) { P.push_back({(int)R.size(), (int)R.size()}); last = pid; }
    R.push_back(move(r)); P.back().hi = R.size();
  }
}

// ---------------------------------------------------------------- predicates
enum { BRAND_EQ, CAT_EQ, PRICE_CLOSE, TITLE_JAC, DESC_JAC, MODEL_ED, TITLE_ED, NPRED };
static const char* PNAME[NPRED] = {"brand_eq", "cat_eq", "price_close", "title_jac", "desc_jac", "model_ed", "title_ed"};

static double jac(const vector<u32>& a, const vector<u32>& b) {
  size_t i = 0, j = 0, in = 0;
  while (i < a.size() && j < b.size()) { if (a[i] < b[j]) i++; else if (a[i] > b[j]) j++; else { in++; i++; j++; } }
  size_t un = a.size() + b.size() - in; return un ? (double)in / un : 1.0;
}
static double edsim(const string& a, const string& b) {
  static thread_local vector<int> row; size_t n = a.size(), m = b.size();
  if (!n || !m) return n == m ? 1.0 : 0.0;
  row.resize(m + 1); for (size_t j = 0; j <= m; j++) row[j] = j;
  for (size_t i = 1; i <= n; i++) {
    int prev = row[0]; row[0] = i;
    for (size_t j = 1; j <= m; j++) { int t = row[j]; row[j] = min({row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] != b[j - 1])}); prev = t; }
  }
  return 1.0 - (double)row[m] / max(n, m);
}
static inline bool pred(int k, const Rec& a, const Rec& b) {
  switch (k) {
    case BRAND_EQ: return a.brand == b.brand;
    case CAT_EQ: return a.cat == b.cat;
    case PRICE_CLOSE: return fabs(a.price - b.price) <= 0.10f * max(a.price, b.price);
    case TITLE_JAC: return jac(a.title, b.title) >= 0.5;
    case DESC_JAC: return jac(a.desc, b.desc) >= 0.3;
    case MODEL_ED: return edsim(a.model, b.model) >= 0.75;
    case TITLE_ED: return edsim(a.title_s, b.title_s) >= 0.7;
  }
  return false;
}
// cost proxy (work units) and calibrated ns-per-unit
static inline double proxy(int k, const Rec& a, const Rec& b) {
  switch (k) {
    case TITLE_JAC: return a.title.size() + b.title.size();
    case DESC_JAC: return a.desc.size() + b.desc.size();
    case MODEL_ED: return (double)a.model.size() * b.model.size();
    case TITLE_ED: return (double)a.title_s.size() * b.title_s.size();
    default: return 1.0;
  }
}
static double UNIT[NPRED];
// PLAN_RATIO[k] converts a sampled cost (exec-device ns) into CPU ns: sampling and
// planning always run on the CPU even when execution runs on the GPU.
static double PLAN_RATIO[NPRED] = {1, 1, 1, 1, 1, 1, 1};

// ---------------------------------------------------------------- rules & plans
static vector<vector<int>> RULES;  // declared rules (predicate ids)
struct Plan { vector<vector<int>> rules; };  // ordered rules, each with ordered predicates

static string plan_str(const Plan& p) {
  string s; for (size_t r = 0; r < p.rules.size(); r++) { if (r) s += " | "; for (size_t i = 0; i < p.rules[r].size(); i++) { if (i) s += "&"; s += PNAME[p.rules[r][i]]; } }
  return s;
}

static inline bool eval_pair(const Plan& pl, const Rec& a, const Rec& b, u64* ev) {
  unsigned known = 0, val = 0;
  for (auto& rule : pl.rules) {
    bool ok = true;
    for (int k : rule) {
      bool r;
      if (known >> k & 1) r = val >> k & 1;
      else { r = pred(k, a, b); known |= 1u << k; val |= (unsigned)r << k; ev[k]++; }
      if (!r) { ok = false; break; }
    }
    if (ok) return true;
  }
  return false;
}

// ---------------------------------------------------------------- sampling & optimisation
struct Sample { vector<unsigned> pass; vector<array<float, NPRED>> cost; };  // per sampled pair
static inline u64 sm64(u64& x) { u64 z = (x += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }
static void rand_pair(const Part& p, u64& st, int& i, int& j) {
  int n = p.hi - p.lo; int a = sm64(st) % n, b = sm64(st) % (n - 1); if (b >= a) b++;
  i = p.lo + min(a, b); j = p.lo + max(a, b);
}
static void add_pair(Sample& S, int i, int j) {
  unsigned m = 0; array<float, NPRED> c;
  for (int k = 0; k < NPRED; k++) { if (pred(k, R[i], R[j])) m |= 1u << k; c[k] = UNIT[k] * proxy(k, R[i], R[j]); }
  S.pass.push_back(m); S.cost.push_back(c);
}
// standard normal upper-tail probability and its inverse (bisection; |error| < 1e-9)
static double norm_sf(double z) { return 0.5 * erfc(z / sqrt(2.0)); }
static double norm_isf(double a) { double lo = -10, hi = 10; for (int it = 0; it < 100; it++) { double m = (lo + hi) / 2; if (norm_sf(m) > a) lo = m; else hi = m; } return (lo + hi) / 2; }
static void add_samples(Sample& S, const Part& p, int cnt, u64& st) {
  for (int t = 0; t < cnt; t++) {
    int i, j; rand_pair(p, st, i, j); unsigned m = 0; array<float, NPRED> c;
    for (int k = 0; k < NPRED; k++) { if (pred(k, R[i], R[j])) m |= 1u << k; c[k] = UNIT[k] * proxy(k, R[i], R[j]); }
    S.pass.push_back(m); S.cost.push_back(c);
  }
}
// memo-aware simulated cost of one sampled pair under a plan
static inline double sim_cost(const Plan& pl, unsigned m, const array<float, NPRED>& c) {
  unsigned known = 0; double cost = 0;
  for (auto& rule : pl.rules) {
    bool ok = true;
    for (int k : rule) { if (!(known >> k & 1)) { cost += c[k]; known |= 1u << k; } if (!(m >> k & 1)) { ok = false; break; } }
    if (ok) break;
  }
  return cost;
}
// Plan search on a sample.  For every order of the rules (all permutations when
// there are <= 6 rules), predicates inside each rule are ordered greedily by
// incremental cost / (1 - pass rate) over the sampled pairs that reach the rule,
// where a predicate already evaluated by an earlier rule costs nothing (memo).
// The plan with the lowest simulated sample cost wins; the declared plan is
// always a candidate, so the result is never worse than 'fixed' on the sample.
static double sample_cost(const Plan& pl, const Sample& S) {
  double c = 0; for (size_t s = 0; s < S.pass.size(); s++) c += sim_cost(pl, S.pass[s], S.cost[s]); return c;
}
static Plan order_rules(const Sample& S, const vector<int>& rorder) {
  size_t n = S.pass.size(); vector<char> rem(n, 1); vector<unsigned> known(n, 0); Plan out;
  for (int r : rorder) {
    vector<int> left = RULES[r], ord; vector<char> alive(rem);
    while (!left.empty()) {
      double bs = 1e300; int bq = 0;
      for (size_t q = 0; q < left.size(); q++) {
        int k = left[q]; double cs = 0; size_t na = 0, np = 0;
        for (size_t s = 0; s < n; s++) if (alive[s]) { na++; if (!(known[s] >> k & 1)) cs += S.cost[s][k]; if (S.pass[s] >> k & 1) np++; }
        double score = na ? (cs / na) / max(1e-9, 1.0 - (double)np / na) : (double)q;
        if (score < bs) { bs = score; bq = q; }
      }
      int k = left[bq]; left.erase(left.begin() + bq); ord.push_back(k);
      for (size_t s = 0; s < n; s++) if (alive[s]) { known[s] |= 1u << k; if (!(S.pass[s] >> k & 1)) alive[s] = 0; }
    }
    for (size_t s = 0; s < n; s++) if (alive[s]) rem[s] = 0;  // accepted by this rule
    out.rules.push_back(ord);
  }
  return out;
}
static Plan optimise(const Sample& S) {
  Plan best{RULES}; double bc = sample_cost(best, S);
  vector<int> perm(RULES.size()); iota(perm.begin(), perm.end(), 0);
  if (RULES.size() <= 6) {
    do { Plan p = order_rules(S, perm); double c = sample_cost(p, S); if (c < bc - 1e-9) { bc = c; best = p; } } while (next_permutation(perm.begin(), perm.end()));
  } else { Plan p = order_rules(S, perm); if (sample_cost(p, S) < bc) best = p; }
  return best;
}

// ---------------------------------------------------------------- calibration
static void calibrate(u64 seed) {
  // pairs drawn the way execution touches them: a row i against a run of neighbours j
  u64 st = seed ^ 0xC0FFEE; vector<pair<int, int>> pr;
  vector<int> big; for (int q = 0; q < (int)P.size(); q++) if (P[q].hi - P[q].lo >= 2) big.push_back(q);
  while (pr.size() < 30000) {
    const Part& p = P[big[sm64(st) % big.size()]]; int n = p.hi - p.lo;
    int i = p.lo + sm64(st) % (n - 1); for (int j = i + 1; j < p.hi && j <= i + 32; j++) pr.push_back({i, j});
  }
  volatile int sink = 0;
  for (int k = 0; k < NPRED; k++) {
    double units = 0; for (auto& [i, j] : pr) units += proxy(k, R[i], R[j]);
    double best = 1e300;
    for (int rep = 0; rep < 4; rep++) { int c = 0; double t0 = now_ms(); for (auto& [i, j] : pr) c += pred(k, R[i], R[j]); best = min(best, now_ms() - t0); sink += c; }
    UNIT[k] = units > 0 ? best * 1e6 / units : 0;  // ns per unit (best of 4, warm cache)
  }
}


// ---------------------------------------------------------------- driver
#include "cost.hpp"
struct Cfg { string data, strategy = "all", csv, label = "run"; int threads = 0, s0 = 128, smax = 2048, gsample = 4096; double z = 1.645, gamma = 1.0, min_gain = 0.05; u64 seed = 1; bool verbose = false; string audit; CostOptions cost; };
struct Result { double plan_ms = 0, exec_ms = 0; u64 cand = 0, hash = 0, tp = 0; u64 ev[NPRED] = {}; int local = 0, sampled = 0; u64 spairs = 0; double est_ns = 0;
  CostStats cost; vector<Decision> trace;
  Plan gplan; vector<signed char> dec; vector<Plan> cplan;  // per partition: -1 not sampled, 0 kept global, 1 adopted local; candidate local plan
};
#include "discovery.hpp"
static const Plan& selected(const vector<Plan>& plan, int q, const Result& r) {
  return plan[q].rules.empty() ? r.gplan : plan[q];
}
static bool valid_config(const Cfg& cfg) {
  if(cfg.s0<4 || cfg.smax<cfg.s0 || cfg.smax>10000000 || cfg.gsample<1 ||
     !isfinite(cfg.z) || cfg.z<=0 || cfg.z>8 || !isfinite(cfg.gamma) || cfg.gamma<=0 ||
     !(cfg.min_gain>=0 && cfg.min_gain<1) || cfg.threads<0 || !valid_cost_options(cfg.cost) ||
     cfg.strategy.empty() || cfg.strategy.back()==',' || cfg.label.find_first_of(",\n\r")!=string::npos) return false;
  if(cfg.strategy=="all")return true;
  stringstream ss(cfg.strategy); string s; unordered_set<string> seen;
  while(getline(ss,s,',')) if(!valid_strategy(s)||!seen.insert(s).second) return false;
  return true;
}

// work: (partition, first row, last row) ranges this process executes; nullptr =
// every partition in full.  Rows [i0,i1) of a partition cover pairs (i, j>i), so a
// large partition can be split across MPI ranks.  The global plan is always built
// from a sample over ALL partitions, so every rank derives the same global plan
// (deterministic seed + shared calibration), and per-partition CAPE decisions are
// likewise identical on every rank that shares a partition.
struct Work { int q, i0, i1; };
static u64 work_pairs(const Work& w) { u64 n = P[w.q].hi - P[w.q].lo, s = 0; for (int i = w.i0; i < w.i1; i++) s += n - 1 - i; return s; }
// Planning step shared by the CPU, MPI and GPU drivers: returns one plan per
// partition (only partitions in `own` get a partition-specific plan).
static vector<Plan> make_plans(const string& strat, const Cfg& cfg, const vector<int>& own, Result& res) {
  double t0 = now_ms();
  int np = P.size(), nown = own.size(); vector<Plan> plan(np);
  Plan fixed{RULES};
  double draw_start=now_ms();
  if (strat == "fixed") { for (auto& p : plan) p = fixed; }
  else {
    // global plan from a pair sample stratified by partition pair counts
    Sample G; u64 st = cfg.seed * 7919; double tot = 0; for (auto& p : P) tot += p.pairs();
    for (int q = 0; q < np; q++) { if (P[q].hi - P[q].lo < 2) continue; double share = cfg.gsample * P[q].pairs() / tot; int c = (int)share + ((sm64(st) >> 11) * (1.0 / 9007199254740992.0) < share - (int)share); if (c) add_samples(G, P[q], c, st); }
    double search_start=now_ms();
    Plan gp = optimise(G); res.spairs += G.pass.size();
    { double cf = sample_cost(fixed, G), cg = sample_cost(gp, G); if (cg > (1 - cfg.min_gain) * cf) gp = fixed; }  // switch only if clearly better
    double g_per_pair = 0, full = 0;
    for (size_t s = 0; s < G.pass.size(); s++) { g_per_pair += sim_cost(gp, G.pass[s], G.cost[s]); for (int k = 0; k < NPRED; k++) full += G.cost[s][k] * PLAN_RATIO[k]; }
    g_per_pair /= max<size_t>(1, G.pass.size()); full /= max<size_t>(1, G.pass.size());
    if (cfg.verbose) fprintf(stderr, "  global plan: %s  (est %.1f ns/pair; declared plan est %.1f)\n", plan_str(gp).c_str(), g_per_pair, sample_cost(fixed, G) / max<size_t>(1, G.pass.size()));
    res.gplan = gp;
    const bool sparse=cost_policy(strat)||strat=="globalSparse";
    if(!sparse || !cfg.audit.empty()){res.dec.assign(np, -1); res.cplan.assign(np, Plan{});}
    if(sparse){
      if(cost_policy(strat) && !G.pass.empty() && g_per_pair>0){
        const double draw=(search_start-draw_start)*1e6/G.pass.size();
        const double search=(now_ms()-search_start)*1e6/G.pass.size();
        discover(strat,cfg,own,gp,g_per_pair,full,draw,search,plan,res);
      }
      res.plan_ms=now_ms()-t0;
      return plan;
    }
    if (strat == "global") { for (auto& p : plan) p = gp; }
    else {
      int loc = 0, smp = 0; u64 sp = 0;
      // capeH = CAPE with a held-out estimate: the local plan is searched on one half of
      // the sample and its saving is estimated on the other half (no winner's-curse bias),
      // and z is Bonferroni-corrected for the L possible looks of the doubling schedule.
      bool holdout = strat == "capeH";
      int looks = 1; for (int t = cfg.s0; t < cfg.smax; t *= 2) looks++;
      double zeff = strat=="capePoint" ? 0.0 : (holdout ? norm_isf(norm_sf(cfg.z) / looks) : cfg.z);
      #pragma omp parallel for schedule(dynamic, 1) reduction(+ : loc, smp, sp)
      for (int qi = 0; qi < nown; qi++) {
        int q = own[qi];
        plan[q] = gp; const Part& p = P[q]; double N = p.pairs(); if (N < 1) continue;
        u64 st2 = cfg.seed * 1000003ULL + q;
        if (strat == "perpart") {
          Sample S; add_samples(S, p, cfg.smax, st2); smp++; sp += S.pass.size();
          Plan lp = optimise(S); double cl = 0, cg = 0;
          for (size_t s = 0; s < S.pass.size(); s++) { cl += sim_cost(lp, S.pass[s], S.cost[s]); cg += sim_cost(gp, S.pass[s], S.cost[s]); }
          res.cplan[q] = lp; res.dec[q] = 0;
          if (cl < cg) { plan[q] = lp; loc++; res.dec[q] = 1; }
        } else if (strat == "pilot" || strat == "size") {
          // Ablation baselines for the confidence gate:
          //  pilot: every partition, one fixed sample of s0 pairs, adopt if the point-estimate
          //         saving exceeds min_gain (no pre-gate, no confidence bound, no growth)
          //  size : CAPE's size pre-gate only, then one sample of smax pairs and the same
          //         point-estimate rule (no confidence bound, no sequential growth)
          if (strat == "size" && N * g_per_pair * 0.9 < cfg.gamma * cfg.s0 * full) continue;
          Sample S; add_samples(S, p, strat == "pilot" ? cfg.s0 : cfg.smax, st2); smp++; sp += S.pass.size();
          Plan lp = optimise(S); double cl = 0, cg = 0;
          for (size_t s = 0; s < S.pass.size(); s++) { cl += sim_cost(lp, S.pass[s], S.cost[s]); cg += sim_cost(gp, S.pass[s], S.cost[s]); }
          res.cplan[q] = lp; res.dec[q] = 0;
          if (cg - cl > cfg.min_gain * cg) { plan[q] = lp; loc++; res.dec[q] = 1; }
        } else {  // cape / capeH: confidence gate
          double pilot_cost = cfg.s0 * full;  // ns to sample s0 pairs
          if (N * g_per_pair * 0.9 < cfg.gamma * pilot_cost) continue;  // cannot pay back even the pilot
          Sample S, H; int s = 0; smp++; res.dec[q] = 0;   // S: plan search (+ estimate if !holdout); H: held-out estimate
          while (true) {
            int want = min(cfg.smax, s ? 2 * s : cfg.s0);
            if (holdout) { add_samples(S, p, (want - s + 1) / 2, st2); add_samples(H, p, (want - s) / 2, st2); } else add_samples(S, p, want - s, st2);
            s = want;
            Plan lp = optimise(S); res.cplan[q] = lp;
            const Sample& E = holdout ? H : S; int ne = E.pass.size(); vector<double> d(ne);
            double mg = 0;
            for (int i = 0; i < ne; i++) { double g = sim_cost(gp, E.pass[i], E.cost[i]); d[i] = g - sim_cost(lp, E.pass[i], E.cost[i]); mg += g; }
            mg /= ne;
            double m = accumulate(d.begin(), d.end(), 0.0) / ne, v = 0; for (double x : d) v += (x - m) * (x - m);
            double se = sqrt(v / max(1, ne - 1) / ne), lb = m - zeff * se, ub = m + zeff * se;
            if (lb > cfg.min_gain * mg) { plan[q] = lp; loc++; res.dec[q] = 1; break; }   // reliable saving: adopt local plan
            if (N * ub < cfg.gamma * s * full || s >= cfg.smax) break;                      // cannot justify more sampling
          }
          sp += s;
        }
      }
      res.local = loc; res.sampled = smp; res.spairs += sp;
    }
  }
  res.plan_ms = now_ms() - t0;
  return plan;
}

static Result run(const string& strat, const Cfg& cfg, u64 total_true, const vector<Work>* work = nullptr) {
  Result res; int np = P.size();
  vector<Work> all; if (!work) { for (int q = 0; q < np; q++) all.push_back({q, 0, max(0, P[q].hi - P[q].lo - 1)}); work = &all; }
  vector<int> own; for (auto& w : *work) own.push_back(w.q);
  sort(own.begin(), own.end()); own.erase(unique(own.begin(), own.end()), own.end());
  double t0;
  vector<Plan> plan = make_plans(strat, cfg, own, res);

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

// ---------------------------------------------------------------- decision-quality audit
// For every partition: the true per-pair cost of the global plan, of each strategy's
// candidate local plan, and of an "oracle" plan searched on an audit set (ALL pairs
// when the partition has <= 20000 pairs, otherwise 20000 fresh random pairs drawn
// with a seed independent of the planner's samples).  Costs use the calibrated cost
// model. They represent aggregate modeled work, not measured elapsed time.
struct AuditRow { int adopted = 0, true_adopt = 0, false_adopt = 0, missed = 0, correct_keep = 0, not_sampled = 0; double realized = 0, fa_loss = 0; };
static void run_audit(const vector<pair<string, Result>>& rs, const Cfg& cfg, FILE* out) {
  int np = P.size(), ns = rs.size();
  // baseline = the global plan of the first strategy that built one (fixed builds none)
  int gi = -1; for (int r = 0; r < ns; r++) if (!rs[r].second.gplan.rules.empty()) { gi = r; break; }
  if (gi < 0) { fprintf(stderr, "audit: no strategy built a global plan (include global/perpart/cape/capeH)\n"); return; }
  const Plan& gp = rs[gi].second.gplan;
  vector<double> cg(np, 0), co(np, 0), full(np, 0); vector<vector<double>> cc(ns, vector<double>(np, 0)); vector<double> N(np, 0);
  #pragma omp parallel for schedule(dynamic, 1)
  for (int q = 0; q < np; q++) {
    const Part& p = P[q]; N[q] = p.pairs(); if (N[q] < 1) continue;
    Sample A;
    if (N[q] <= 20000) { for (int i = p.lo; i < p.hi; i++) for (int j = i + 1; j < p.hi; j++) add_pair(A, i, j); }
    else { u64 st = (cfg.seed ^ 0xA0D17ULL) * 2654435761ULL + q; for (int t = 0; t < 20000; t++) { int i, j; rand_pair(p, st, i, j); add_pair(A, i, j); } }
    double m = A.pass.size();
    cg[q] = sample_cost(gp, A) / m; co[q] = sample_cost(optimise(A), A) / m;
    for (size_t s = 0; s < A.pass.size(); s++) for (int k = 0; k < NPRED; k++) full[q] += A.cost[s][k] * PLAN_RATIO[k];
    full[q] /= m;
    for (int r = 0; r < ns; r++) { const Result& R_ = rs[r].second; if (R_.dec.size() == (size_t)np && R_.dec[q] >= 0) cc[r][q] = sample_cost(R_.cplan[q], A) / m; }
  }
  double fullavg = 0, nn = 0; for (int q = 0; q < np; q++) { fullavg += full[q] * N[q]; nn += N[q]; } fullavg /= max(1.0, nn);
  double achievable = 0, achievable_all = 0, global_ns = 0; int worth_n = 0; vector<char> worth(np, 0);
  for (int q = 0; q < np; q++) {
    global_ns += cg[q] * N[q]; double g = cg[q] - co[q]; if (g > 0) achievable_all += N[q] * g;
    if (N[q] >= 1 && g > cfg.min_gain * cg[q] && N[q] * g > cfg.s0 * fullavg) { worth[q] = 1; worth_n++; achievable += N[q] * g; }
  }
  for (int r = 0; r < ns; r++) {
    const Result& R_ = rs[r].second; AuditRow a;
    if (R_.dec.size() != (size_t)np) continue;  // fixed/global: no per-partition decisions
    for (int q = 0; q < np; q++) {
      if (N[q] < 1) continue;
      if (R_.dec[q] == 1) { a.adopted++; double d = cg[q] - cc[r][q]; a.realized += N[q] * d; if (d > 0) a.true_adopt++; else { a.false_adopt++; a.fa_loss += -N[q] * d; } }
      else { if (R_.dec[q] < 0) a.not_sampled++; if (worth[q]) a.missed++; else a.correct_keep++; }
    }
    int hits=worth_n-a.missed;
    fprintf(out, "%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n", cfg.label.c_str(), rs[r].first.c_str(), np, worth_n, a.adopted, hits, a.adopted-hits, a.true_adopt, a.false_adopt, a.missed, a.correct_keep, a.not_sampled,
            achievable / 1e6, achievable_all / 1e6, a.realized / 1e6, a.fa_loss / 1e6, global_ns / 1e6, R_.plan_ms);
    fflush(out);
  }
}

#ifndef CAPE_NO_MAIN
int main(int argc, char** argv) {
  Cfg cfg; string rules = "3,4,5;0,1,4;2,5,6";  // workload W2
  for (int i = 1; i < argc; i++) {
    string a = argv[i]; auto nx = [&]() { if(i+1>=argc) throw invalid_argument("missing value for "+a); return string(argv[++i]); };
    if(cost_arg(a,nx,cfg.cost))continue;
    if (a == "--data") cfg.data = nx(); else if (a == "--strategy") cfg.strategy = nx(); else if (a == "--threads") cfg.threads = stoi(nx());
    else if (a == "--s0") cfg.s0 = stoi(nx()); else if (a == "--smax") cfg.smax = stoi(nx()); else if (a == "--gsample") cfg.gsample = stoi(nx());
    else if (a == "--z") cfg.z = stod(nx()); else if (a == "--gamma") cfg.gamma = stod(nx()); else if (a == "--seed") cfg.seed = stoull(nx()); else if (a == "--min-gain") cfg.min_gain = stod(nx());
    else if (a == "--csv") cfg.csv = nx(); else if (a == "--label") cfg.label = nx(); else if (a == "--rules") rules = nx();
    else if (a == "-v") cfg.verbose = true; else if (a == "--audit") cfg.audit = nx();
    else { fprintf(stderr, "unknown arg %s\n", a.c_str()); return 1; }
  }
  if (cfg.data.empty()) { fprintf(stderr, "usage: cape_cost --data file.tsv --strategy global,globalSparse,cape,capeCost [--budget .03 --opportunity .10 --trace path --csv path] (see README.md)\n"); return 1; }
  { stringstream ss(rules); string r; while (getline(ss, r, ';')) { vector<int> v; stringstream rs(r); string k; while (getline(rs, k, ',')) v.push_back(stoi(k)); RULES.push_back(v); } }
  // input validation
  for (auto& rl : RULES) { if (rl.empty() || rl.size() > 8) { fprintf(stderr, "each rule needs 1-8 predicates\n"); return 1; } for (int k : rl) if (k < 0 || k >= NPRED) { fprintf(stderr, "predicate id %d out of range 0-%d\n", k, NPRED - 1); return 1; } }
  if (RULES.empty() || RULES.size() > 8) { fprintf(stderr, "need 1-8 rules\n"); return 1; }
  if (cfg.s0 < 2 || cfg.smax < cfg.s0 || cfg.gsample < 1 || cfg.z <= 0 || cfg.min_gain < 0) { fprintf(stderr, "invalid --s0/--smax/--gsample/--z/--min-gain\n"); return 1; }
  if(!valid_config(cfg)){fprintf(stderr,"invalid configuration or strategy\n");return 1;}
  if (cfg.threads > 0) omp_set_num_threads(cfg.threads);
  double t0 = now_ms(); load(cfg.data);
  u64 pairs = 0; for (auto& p : P) pairs += p.pairs();
  if(!pairs){fprintf(stderr,"no comparable pairs\n");return 1;}
  u64 true_pairs = 0;
  for (auto& p : P) { unordered_map<u32, u64> c; for (int i = p.lo; i < p.hi; i++) c[R[i].entity]++; for (auto& [e, n] : c) true_pairs += n * (n - 1) / 2; }
  fprintf(stderr, "loaded %zu records, %zu partitions, %llu pairs in %.0f ms; threads=%d\n", R.size(), P.size(), (unsigned long long)pairs, now_ms() - t0, omp_get_max_threads());
  calibrate(cfg.seed);
  if (cfg.verbose) { fprintf(stderr, "  ns/unit:"); for (int k = 0; k < NPRED; k++) fprintf(stderr, " %s=%.2f", PNAME[k], UNIT[k]); fprintf(stderr, "\n"); }

  vector<string> strats;
  if (cfg.strategy == "all") strats = {"fixed", "global", "perpart", "cape"};
  else { stringstream ss(cfg.strategy); string t; while (getline(ss, t, ',')) strats.push_back(t); }
  vector<pair<string, Result>> kept;
  FILE* out = nullptr;
  if (!cfg.csv.empty()) {
    bool exists = (bool)ifstream(cfg.csv); out = fopen(cfg.csv.c_str(), "a");
    if(!out) throw runtime_error("cannot open CSV");
    if (!exists) { fprintf(out, "label,strategy,threads,records,partitions,pairs,plan_ms,exec_ms,total_ms,evals"); for (int k = 0; k < NPRED; k++) fprintf(out, ",ev_%s", PNAME[k]); fprintf(out, ",candidates,hash,pair_completeness,local_plans,sampled_parts,sample_pairs,s0,smax,z,min_gain%s\n",cost_columns); }
  }
  u64 ref = 0,ref_count=0,ref_tp=0; bool first = true;
  printf("%-8s %10s %10s %10s %14s %12s %6s %6s  %s\n", "strategy", "plan_ms", "exec_ms", "total_ms", "pred_evals", "candidates", "local", "PC", "hash-check");
  for (auto& s : strats) {
    Result r = run(s, cfg, true_pairs); u64 evt = 0; for (int k = 0; k < NPRED; k++) evt += r.ev[k];
    if (!cfg.audit.empty()) kept.push_back({s, r});
    write_cost_trace(cfg,s,r);
    if (first) { ref = r.hash; ref_count=r.cand; ref_tp=r.tp; first = false; }
    double pc = true_pairs ? (double)r.tp / true_pairs : 1.0;
    printf("%-8s %10.1f %10.1f %10.1f %14llu %12llu %6d %6.3f  %s\n", s.c_str(), r.plan_ms, r.exec_ms, r.plan_ms + r.exec_ms, (unsigned long long)evt, (unsigned long long)r.cand, r.local, pc, r.hash == ref ? "OK" : "MISMATCH");
    if (out) { fprintf(out, "%s,%s,%d,%zu,%zu,%llu,%.3f,%.3f,%.3f,%llu", cfg.label.c_str(), s.c_str(), omp_get_max_threads(), R.size(), P.size(), (unsigned long long)pairs, r.plan_ms, r.exec_ms, r.plan_ms + r.exec_ms, (unsigned long long)evt);
      for (int k = 0; k < NPRED; k++) fprintf(out, ",%llu", (unsigned long long)r.ev[k]);
      fprintf(out, ",%llu,%016llx,%.5f,%d,%d,%llu,%d,%d,%.3f,%.3f", (unsigned long long)r.cand, (unsigned long long)r.hash, pc, r.local, r.sampled, (unsigned long long)r.spairs, cfg.s0, cfg.smax, cfg.z, cfg.min_gain); write_cost_fields(out,r); fflush(out); }
    if (r.hash != ref || r.cand!=ref_count || r.tp!=ref_tp) { fprintf(stderr, "ERROR: output of %s differs from %s\n", s.c_str(), strats[0].c_str()); return 2; }
  }
  if (out) fclose(out);
  if (!cfg.audit.empty() && !kept.empty()) {
    bool exists = (bool)ifstream(cfg.audit); FILE* fa = fopen(cfg.audit.c_str(), "a");
    if(!fa) throw runtime_error("cannot open audit");
    if (!exists) fprintf(fa, "label,strategy,partitions,worth_specialising,adopted,adopted_worth,adopted_outside_worth,positive_model_gain,nonpositive_model_gain,missed,correct_keep,not_sampled,achievable_model_ms,achievable_all_model_ms,realized_model_ms,nonpositive_loss_model_ms,global_model_ms,plan_ms\n");
    double ta = now_ms(); run_audit(kept, cfg, fa); fclose(fa);
    fprintf(stderr, "audit written to %s (%.0f ms)\n", cfg.audit.c_str(), now_ms() - ta);
  }
  return 0;
}
#endif
