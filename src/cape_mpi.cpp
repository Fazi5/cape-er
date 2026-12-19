// CAPE-ER distributed driver: MPI across processes, OpenMP inside each process.
// Partitions are assigned to ranks before planning; each rank plans (CAPE gate
// or baseline) and executes only the partitions it owns, then results are reduced.
//
// Assignment policies (--assign):
//   block    contiguous ranges with equal partition counts
//   cyclic   partition q -> rank q % size
//   lpt      longest-processing-time on pair counts, weighted by rank capacity
//   lpt+split / lptcost+split: as below, after splitting giant partitions into row ranges
//   lptcost  LPT on an estimated cost: pairs x per-pair cost of the global plan,
//            estimated from a 32-pair probe of each partition (cost proxies only,
//            so every rank computes the identical assignment)
// Rank capacity: --rank-threads "12,4,2,2" gives each rank its own OpenMP thread
// count; --rank-weights threads|auto|w1,w2,... sets the LPT capacity weights
// (auto = measured throughput per rank, for genuinely different machines).
//
// Build: mpicxx -O3 -march=native -fopenmp -std=c++17 cape_mpi.cpp -o cape_mpi
// Run:   mpirun --bind-to none -np 4 ./cape_mpi --data f.tsv --rank-threads 5,5,5,5 --assign lptcost
#define CAPE_NO_MAIN
#include "cape.cpp"
#include <mpi.h>

static vector<int> parse_ints(const string& s) { vector<int> v; stringstream ss(s); string t; while (getline(ss, t, ',')) v.push_back(stoi(t)); return v; }

// per-partition cost estimate (ns) under plan gp from a deterministic 32-pair probe
static vector<double> estimate_cost(const Plan& gp, u64 seed) {
  vector<double> c(P.size(), 0);
  for (size_t q = 0; q < P.size(); q++) {
    if (P[q].hi - P[q].lo < 2) continue;
    Sample S; u64 st = seed * 7777 + q; add_samples(S, P[q], 32, st);
    c[q] = P[q].pairs() * sample_cost(gp, S) / S.pass.size();
  }
  return c;
}

// Assignment returns row-range work items per rank.  "+split" policies first cut
// any partition holding more than total/(4*ranks) pairs into row ranges of roughly
// that size, so a single giant partition no longer bounds the makespan.
static vector<vector<Work>> assign(const string& pol, int size, const vector<double>& w, const vector<double>& cost) {
  int np = P.size(); vector<vector<Work>> own(size);
  auto whole = [&](int q) { return Work{q, 0, max(0, P[q].hi - P[q].lo - 1)}; };
  if (pol == "block") { for (int q = 0; q < np; q++) own[(long long)q * size / np].push_back(whole(q)); return own; }
  if (pol == "cyclic") { for (int q = 0; q < np; q++) own[q % size].push_back(whole(q)); return own; }
  bool split = pol.size() > 6 && pol.substr(pol.size() - 6) == "+split";
  vector<Work> units; vector<double> ucost; u64 total = 0; for (auto& p : P) total += p.pairs();
  u64 cap = max<u64>(1, total / (4ULL * size));
  for (int q = 0; q < np; q++) {
    Work wq = whole(q); u64 pq = P[q].pairs();
    if (!split || pq <= cap) { units.push_back(wq); ucost.push_back(cost[q]); continue; }
    int n = P[q].hi - P[q].lo, i0 = 0; u64 acc = 0;
    for (int i = 0; i < n - 1; i++) { acc += n - 1 - i; if (acc >= cap) { units.push_back({q, i0, i + 1}); ucost.push_back(cost[q] * acc / pq); i0 = i + 1; acc = 0; } }
    if (i0 < n - 1) { units.push_back({q, i0, n - 1}); ucost.push_back(cost[q] * acc / pq); }
  }
  vector<int> idx(units.size()); iota(idx.begin(), idx.end(), 0);
  stable_sort(idx.begin(), idx.end(), [&](int a, int b) { return ucost[a] > ucost[b]; });
  vector<double> load(size, 0);
  for (int u : idx) { int r = 0; for (int k = 1; k < size; k++) if ((load[k] + ucost[u]) / w[k] < (load[r] + ucost[u]) / w[r]) r = k; own[r].push_back(units[u]); load[r] += ucost[u]; }
  return own;
}

int main(int argc, char** argv) {
  int prov; MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &prov);
  int rank, size; MPI_Comm_rank(MPI_COMM_WORLD, &rank); MPI_Comm_size(MPI_COMM_WORLD, &size);
  Cfg cfg; string rules = "3,4,5;0,1,4;2,5,6", pol = "lptcost", rt, wmode = "threads";
  for (int i = 1; i < argc; i++) {
    string a = argv[i]; auto nx = [&]() { return string(argv[++i]); };
    if (a == "--data") cfg.data = nx(); else if (a == "--strategy") cfg.strategy = nx(); else if (a == "--rules") rules = nx();
    else if (a == "--s0") cfg.s0 = stoi(nx()); else if (a == "--smax") cfg.smax = stoi(nx()); else if (a == "--z") cfg.z = stod(nx());
    else if (a == "--min-gain") cfg.min_gain = stod(nx()); else if (a == "--seed") cfg.seed = stoull(nx());
    else if (a == "--csv") cfg.csv = nx(); else if (a == "--label") cfg.label = nx();
    else if (a == "--assign") pol = nx(); else if (a == "--rank-threads") rt = nx(); else if (a == "--rank-weights") wmode = nx();
    else { if (!rank) fprintf(stderr, "unknown arg %s\n", a.c_str()); MPI_Abort(MPI_COMM_WORLD, 1); }
  }
  { stringstream ss(rules); string r; while (getline(ss, r, ';')) RULES.push_back(parse_ints(r)); }
  vector<int> thr = rt.empty() ? vector<int>(size, max(1, omp_get_num_procs() / size)) : parse_ints(rt);
  if ((int)thr.size() != size) { if (!rank) fprintf(stderr, "--rank-threads needs %d values\n", size); MPI_Abort(MPI_COMM_WORLD, 1); }
  omp_set_num_threads(thr[rank]);

  double t0 = now_ms(); load(cfg.data); double load_ms = now_ms() - t0;
  u64 true_pairs = 0;
  for (auto& p : P) { unordered_map<u32, u64> c; for (int i = p.lo; i < p.hi; i++) c[R[i].entity]++; for (auto& [e, n] : c) true_pairs += n * (n - 1) / 2; }
  if (!rank) calibrate(cfg.seed);
  MPI_Bcast(UNIT, NPRED, MPI_DOUBLE, 0, MPI_COMM_WORLD);  // identical cost model on all ranks

  // ---- rank capacities used by LPT.  "threads": thread count (assumes equal
  // per-thread speed); "auto": each rank measures its own throughput on a fixed
  // benchmark (same pairs on every rank, declared plan, its own OpenMP threads),
  // so different CPUs on different machines are weighted by real speed;
  // otherwise a comma-separated list of weights.
  vector<double> w(size, 0); double bench_ms = 0;
  char hn[MPI_MAX_PROCESSOR_NAME] = {}; int hl; MPI_Get_processor_name(hn, &hl);
  vector<char> hosts((size_t)size * MPI_MAX_PROCESSOR_NAME);
  MPI_Allgather(hn, MPI_MAX_PROCESSOR_NAME, MPI_CHAR, hosts.data(), MPI_MAX_PROCESSOR_NAME, MPI_CHAR, MPI_COMM_WORLD);
  if (wmode == "threads") for (int k = 0; k < size; k++) w[k] = thr[k];
  else if (wmode == "auto") {
    vector<pair<int, int>> bp; u64 st = cfg.seed ^ 0xB3C4; vector<int> big;
    for (int q = 0; q < (int)P.size(); q++) if (P[q].hi - P[q].lo >= 2) big.push_back(q);
    while (bp.size() < 400000) { const Part& p = P[big[sm64(st) % big.size()]]; int n = p.hi - p.lo; int i = p.lo + sm64(st) % (n - 1); for (int j = i + 1; j < p.hi && j <= i + 64; j++) bp.push_back({i, j}); }
    Plan decl{RULES}; double best = 1e300;
    for (int rep = 0; rep < 3; rep++) {
      double t1 = now_ms(); u64 hits = 0;
      #pragma omp parallel reduction(+ : hits)
      {
        u64 ev[NPRED] = {};
        #pragma omp for schedule(dynamic, 1024)
        for (size_t k = 0; k < bp.size(); k++) hits += eval_pair(decl, R[bp[k].first], R[bp[k].second], ev);
      }
      best = min(best, now_ms() - t1); if (hits == ~0ULL) fprintf(stderr, " ");
    }
    bench_ms = best; double mine = bp.size() / best;  // pairs per ms
    MPI_Allgather(&mine, 1, MPI_DOUBLE, w.data(), 1, MPI_DOUBLE, MPI_COMM_WORLD);
  } else { vector<int> wv = parse_ints(wmode); if ((int)wv.size() != size) { if (!rank) fprintf(stderr, "--rank-weights needs %d values\n", size); MPI_Abort(MPI_COMM_WORLD, 1); } for (int k = 0; k < size; k++) w[k] = wv[k]; }
  if (!rank) {
    double ws = accumulate(w.begin(), w.end(), 0.0);
    printf("rank  host                 threads  weight (share)\n");
    for (int k = 0; k < size; k++) printf("%4d  %-20.20s %7d  %8.1f (%4.1f%%)\n", k, &hosts[(size_t)k * MPI_MAX_PROCESSOR_NAME], thr[k], w[k], 100 * w[k] / ws);
  }

  // partition assignment (same on every rank)
  double ta = now_ms();
  vector<double> cost(P.size());
  if (pol.rfind("lpt", 0) == 0 && pol.find("cost") == string::npos) for (size_t q = 0; q < P.size(); q++) cost[q] = (double)P[q].pairs();
  else if (pol.rfind("lptcost", 0) == 0) {
    Sample G; u64 st = cfg.seed * 7919; double tot = 0; for (auto& p : P) tot += p.pairs();
    for (size_t q = 0; q < P.size(); q++) { if (P[q].hi - P[q].lo < 2) continue; double share = cfg.gsample * P[q].pairs() / tot; int c = (int)share + ((sm64(st) >> 11) * (1.0 / 9007199254740992.0) < share - (int)share); if (c) add_samples(G, P[q], c, st); }
    cost = estimate_cost(optimise(G), cfg.seed);
  }
  vector<vector<Work>> own = assign(pol, size, w, cost);
  double assign_ms = now_ms() - ta;

  u64 pairs = 0; for (auto& p : P) pairs += p.pairs();
  string rtc = rt.empty() ? "auto" : rt; replace(rtc.begin(), rtc.end(), ',', ':');  // CSV-safe
  vector<string> strats;
  if (cfg.strategy == "all") strats = {"fixed", "global", "perpart", "cape"};
  else { stringstream ss(cfg.strategy); string t; while (getline(ss, t, ',')) strats.push_back(t); }
  FILE* out = nullptr;
  if (!rank && !cfg.csv.empty()) {
    bool exists = (bool)ifstream(cfg.csv); out = fopen(cfg.csv.c_str(), "a");
    if (!exists) fprintf(out, "label,strategy,ranks,rank_threads,assign,records,partitions,pairs,assign_ms,plan_ms_max,exec_ms_max,wall_ms,exec_imbalance,load_imbalance_pairs,evals,candidates,hash,pair_completeness,local_plans,weight_mode,rank_weights,rank_hosts,rank_exec_ms\n");
  }
  if (!rank) { printf("ranks=%d threads/rank=%s weights=%s assign=%s (%.0f ms), load %.0f ms, bench %.1f ms\n", size, rt.empty() ? "auto" : rt.c_str(), wmode.c_str(), pol.c_str(), assign_ms, load_ms, bench_ms);
               printf("%-8s %9s %9s %9s %9s %12s %6s %s\n", "strategy", "plan_max", "exec_max", "wall_ms", "imbal", "candidates", "local", "hash"); }
  u64 ref = 0; int rc = 0;
  for (auto& s : strats) {
    MPI_Barrier(MPI_COMM_WORLD); double tw = now_ms();
    Result r = run(s, cfg, true_pairs, &own[rank]);
    double wall = now_ms() - tw, mywall = wall;
    MPI_Allreduce(&mywall, &wall, 1, MPI_DOUBLE, MPI_MAX, MPI_COMM_WORLD);
    double pm, em, esum; u64 evl = 0; for (int k = 0; k < NPRED; k++) evl += r.ev[k];
    MPI_Reduce(&r.plan_ms, &pm, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    MPI_Reduce(&r.exec_ms, &em, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    MPI_Reduce(&r.exec_ms, &esum, 1, MPI_DOUBLE, MPI_SUM, 0, MPI_COMM_WORLD);
    u64 loc[5] = {r.cand, r.hash, r.tp, evl, (u64)r.local}, glob[5];
    MPI_Reduce(loc, glob, 5, MPI_UINT64_T, MPI_SUM, 0, MPI_COMM_WORLD);
    vector<double> allexec(size); MPI_Gather(&r.exec_ms, 1, MPI_DOUBLE, allexec.data(), 1, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    u64 mypairs = 0; for (auto& wk : own[rank]) mypairs += work_pairs(wk); u64 maxp;
    MPI_Reduce(&mypairs, &maxp, 1, MPI_UINT64_T, MPI_MAX, 0, MPI_COMM_WORLD);
    if (!rank) {
      if (s == strats[0]) ref = glob[1];
      double imb = em / (esum / size), limb = (double)maxp / ((double)pairs / size);
      double pc = true_pairs ? (double)glob[2] / true_pairs : 1;
      printf("%-8s %9.1f %9.1f %9.1f %9.2f %12llu %6llu %s\n", s.c_str(), pm, em, wall, imb, (unsigned long long)glob[0], (unsigned long long)glob[4], glob[1] == ref ? "OK" : "MISMATCH");
      if (out) { fprintf(out, "%s,%s,%d,%s,%s,%zu,%zu,%llu,%.3f,%.3f,%.3f,%.3f,%.4f,%.4f,%llu,%llu,%016llx,%.5f,%llu", cfg.label.c_str(), s.c_str(), size, rtc.c_str(), pol.c_str(), R.size(), P.size(),
                   (unsigned long long)pairs, assign_ms, pm, em, wall, imb, limb, (unsigned long long)glob[3], (unsigned long long)glob[0], (unsigned long long)glob[1], pc, (unsigned long long)glob[4]);
                 string ws_, hs_, es_; for (int k = 0; k < size; k++) { char b[64]; snprintf(b, sizeof b, "%s%.1f", k ? ":" : "", w[k]); ws_ += b; hs_ += (k ? ":" : ""); hs_ += &hosts[(size_t)k * MPI_MAX_PROCESSOR_NAME]; snprintf(b, sizeof b, "%s%.1f", k ? ":" : "", allexec[k]); es_ += b; }
                 for (auto& c : hs_) if (c == ',') c = '_';
                 fprintf(out, ",%s,%s,%s,%s", wmode.find(',') == string::npos ? wmode.c_str() : "list", ws_.c_str(), hs_.c_str(), es_.c_str()); fprintf(out, "\n"); fflush(out); }
      if (glob[1] != ref) { fprintf(stderr, "ERROR: hash mismatch for %s\n", s.c_str()); rc = 2; }
    }
  }
  if (out) fclose(out);
  MPI_Finalize(); return rc;
}
