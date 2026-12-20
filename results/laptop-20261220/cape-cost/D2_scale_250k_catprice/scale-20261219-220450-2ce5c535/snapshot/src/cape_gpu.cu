// CAPE-ER GPU executor (CUDA).  Planning (fixed / global / perpart / cape) runs on
// the CPU exactly as in cape.cpp; the pair evaluation runs on the GPU, one thread
// per candidate pair (grid-stride), with the same short-circuit + memo semantics.
// Each strategy is also run on the CPU (OpenMP) so the GPU output hash is checked
// against the CPU hash and both execution times are reported.
//
// Build: nvcc -O3 -arch=sm_89 -std=c++17 -fmad=false -Xcompiler -fopenmp,-march=native cape_gpu.cu -o cape_gpu
// Run:   ./cape_gpu --data f.tsv [--rules ...] [--csv out.csv --label L]
#define CAPE_NO_MAIN
#include "cape.cpp"
#include <cuda_runtime.h>

#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { fprintf(stderr, "CUDA error %s at %s:%d\n", cudaGetErrorString(e_), __FILE__, __LINE__); exit(1); } } while (0)
constexpr int MAXR = 8, MAXP = 8, MAXL = 320;
typedef unsigned long long ull;

struct Dev {
  const u32 *brand, *cat, *ent; const float* price;
  const u32 *moff, *toff, *ttoff, *dtoff; const char *mch, *tch; const u32 *ttok, *dtok;
  const int *plo, *pn; const ull* pref; const signed char* plan; int np;
};

__device__ __forceinline__ ull d_sm64(ull x) { ull z = x + 0x9e3779b97f4a7c15ULL; z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }
__device__ double d_jac(const u32* a, int na, const u32* b, int nb) {
  int i = 0, j = 0, in = 0;
  while (i < na && j < nb) { u32 x = a[i], y = b[j]; if (x < y) i++; else if (x > y) j++; else { in++; i++; j++; } }
  int un = na + nb - in; return un ? (double)in / un : 1.0;
}
__device__ double d_edsim(const char* a, int n, const char* b, int m) {
  if (!n || !m) return n == m ? 1.0 : 0.0;
  short row[MAXL + 1];
  for (int j = 0; j <= m; j++) row[j] = j;
  for (int i = 1; i <= n; i++) {
    short prev = row[0]; row[0] = i; char ca = a[i - 1];
    for (int j = 1; j <= m; j++) { short t = row[j]; short v = min(row[j] + 1, row[j - 1] + 1); v = min((int)v, prev + (ca != b[j - 1])); row[j] = v; prev = t; }
  }
  return 1.0 - (double)row[m] / max(n, m);
}
__device__ bool d_pred(const Dev& D, int k, int a, int b) {
  switch (k) {
    case BRAND_EQ: return D.brand[a] == D.brand[b];
    case CAT_EQ: return D.cat[a] == D.cat[b];
    case PRICE_CLOSE: { float pa = D.price[a], pb = D.price[b]; return fabsf(pa - pb) <= 0.10f * fmaxf(pa, pb); }
    case TITLE_JAC: return d_jac(D.ttok + D.ttoff[a], D.ttoff[a + 1] - D.ttoff[a], D.ttok + D.ttoff[b], D.ttoff[b + 1] - D.ttoff[b]) >= 0.5;
    case DESC_JAC: return d_jac(D.dtok + D.dtoff[a], D.dtoff[a + 1] - D.dtoff[a], D.dtok + D.dtoff[b], D.dtoff[b + 1] - D.dtoff[b]) >= 0.3;
    case MODEL_ED: return d_edsim(D.mch + D.moff[a], D.moff[a + 1] - D.moff[a], D.mch + D.moff[b], D.moff[b + 1] - D.moff[b]) >= 0.75;
    case TITLE_ED: return d_edsim(D.tch + D.toff[a], D.toff[a + 1] - D.toff[a], D.tch + D.toff[b], D.toff[b + 1] - D.toff[b]) >= 0.7;
  }
  return false;
}

__global__ void k_exec(Dev D, ull total, ull* out, ull* ev) {
  __shared__ ull s_out[3], s_ev[NPRED];
  if (threadIdx.x < 3) s_out[threadIdx.x] = 0;
  if (threadIdx.x < NPRED) s_ev[threadIdx.x] = 0;
  __syncthreads();
  ull cand = 0, hsh = 0, tp = 0; unsigned lev[NPRED] = {};
  for (ull g = (ull)blockIdx.x * blockDim.x + threadIdx.x; g < total; g += (ull)gridDim.x * blockDim.x) {
    int lo = 0, hi = D.np;                                   // partition: last q with pref[q] <= g
    while (hi - lo > 1) { int mid = (lo + hi) >> 1; if (D.pref[mid] <= g) lo = mid; else hi = mid; }
    int q = lo; ull k = g - D.pref[q]; ull n = D.pn[q];
    auto S = [&](ull i) { return i * (2 * n - i - 1) / 2; };  // pairs before row i
    double nn = (double)n, disc = (2 * nn - 1) * (2 * nn - 1) - 8.0 * (double)k;
    long long i = (long long)floor(((2 * nn - 1) - sqrt(fmax(disc, 0.0))) / 2);
    if (i < 0) i = 0; while (i > 0 && S(i) > k) i--; while (i + 1 < (long long)n - 1 && S(i + 1) <= k) i++;
    int a = D.plo[q] + (int)i, b = D.plo[q] + (int)(i + 1 + (k - S(i)));
    const signed char* pl = D.plan + (size_t)q * MAXR * MAXP;
    unsigned known = 0, val = 0; bool hit = false;
    for (int r = 0; r < MAXR && pl[r * MAXP] >= 0 && !hit; r++) {
      bool ok = true;
      for (int p = 0; p < MAXP; p++) {
        int kk = pl[r * MAXP + p]; if (kk < 0) break;
        bool res;
        if (known >> kk & 1) res = val >> kk & 1;
        else { res = d_pred(D, kk, a, b); known |= 1u << kk; val |= (unsigned)res << kk; lev[kk]++; }
        if (!res) { ok = false; break; }
      }
      hit = ok;
    }
    if (hit) { cand++; hsh += d_sm64(((ull)a << 32) | (u32)b); tp += D.ent[a] == D.ent[b]; }
  }
  atomicAdd(&s_out[0], cand); atomicAdd(&s_out[1], hsh); atomicAdd(&s_out[2], tp);
  for (int k = 0; k < NPRED; k++) if (lev[k]) atomicAdd(&s_ev[k], (ull)lev[k]);
  __syncthreads();
  if (threadIdx.x < 3) atomicAdd(&out[threadIdx.x], s_out[threadIdx.x]);
  if (threadIdx.x < NPRED) atomicAdd(&ev[threadIdx.x], s_ev[threadIdx.x]);
}

// GPU cost calibration: each predicate alone over many neighbour pairs, at full occupancy
__global__ void k_calib(Dev D, const int2* pr, int n, int k, unsigned* sink) {
  unsigned c = 0;
  for (int g = blockIdx.x * blockDim.x + threadIdx.x; g < n; g += gridDim.x * blockDim.x) c += d_pred(D, k, pr[g].x, pr[g].y);
  if (c == 0xFFFFFFFFu) *sink = c;  // keeps the work observable
}

template <class T> static T* up(const vector<T>& v, size_t& bytes) { T* d; size_t b = max<size_t>(1, v.size() * sizeof(T)); CK(cudaMalloc(&d, b)); if (!v.empty()) CK(cudaMemcpy(d, v.data(), v.size() * sizeof(T), cudaMemcpyHostToDevice)); bytes += b; return d; }

int main(int argc, char** argv) {
  Cfg cfg; string rules = "3,4,5;0,1,4;2,5,6"; int reps = 3; bool gpu_cost = false;
  for (int i = 1; i < argc; i++) {
    string a = argv[i]; auto nx = [&]() { if(i+1>=argc) throw invalid_argument("missing value for "+a); return string(argv[++i]); };
    if(cost_arg(a,nx,cfg.cost))continue;
    if(a=="--gamma"){cfg.gamma=stod(nx());continue;}
    if(a=="--gsample"){cfg.gsample=stoi(nx());continue;}
    if (a == "--data") cfg.data = nx(); else if (a == "--strategy") cfg.strategy = nx(); else if (a == "--rules") rules = nx();
    else if (a == "--s0") cfg.s0 = stoi(nx()); else if (a == "--smax") cfg.smax = stoi(nx()); else if (a == "--z") cfg.z = stod(nx());
    else if (a == "--min-gain") cfg.min_gain = stod(nx()); else if (a == "--seed") cfg.seed = stoull(nx()); else if (a == "--threads") cfg.threads = stoi(nx());
    else if (a == "--csv") cfg.csv = nx(); else if (a == "--label") cfg.label = nx(); else if (a == "--reps") reps = stoi(nx()); else if (a == "--gpu-cost") gpu_cost = true;
    else { fprintf(stderr, "unknown arg %s\n", a.c_str()); return 1; }
  }
  { stringstream ss(rules); string r; while (getline(ss, r, ';')) { vector<int> v; stringstream rs(r); string k; while (getline(rs, k, ',')) v.push_back(stoi(k)); RULES.push_back(v); } }
  if(!valid_config(cfg) || cfg.data.empty() || reps<1 || RULES.empty() || RULES.size()>MAXR) {
    fprintf(stderr,"invalid GPU arguments or policy\n");return 1;
  }
  for(const auto& rule:RULES){
    if(rule.empty()||rule.size()>MAXP)return 1;
    for(int k:rule)if(k<0||k>=NPRED)return 1;
  }
  if (cfg.threads > 0) omp_set_num_threads(cfg.threads);
  load(cfg.data);
  u64 pairs = 0, true_pairs = 0; for (auto& p : P) pairs += p.pairs();
  if(!pairs){fprintf(stderr,"no comparable pairs\n");return 1;}
  calibrate(cfg.seed);
  for (auto& p : P) { unordered_map<u32, u64> c; for (int i = p.lo; i < p.hi; i++) c[R[i].entity]++; for (auto& [e, n] : c) true_pairs += n * (n - 1) / 2; }

  // ---- flatten records and upload once
  int nr = R.size(), np = P.size();
  vector<u32> brand(nr), cat(nr), ent(nr), moff(nr + 1), toff(nr + 1), ttoff(nr + 1), dtoff(nr + 1), ttok, dtok; vector<float> price(nr); vector<char> mch, tch;
  for (int i = 0; i < nr; i++) {
    auto& r = R[i]; brand[i] = r.brand; cat[i] = r.cat; ent[i] = r.entity; price[i] = r.price;
    if (r.model.size() > MAXL || r.title_s.size() > MAXL) { fprintf(stderr, "string longer than MAXL=%d at record %d\n", MAXL, i); return 1; }
    moff[i] = mch.size(); mch.insert(mch.end(), r.model.begin(), r.model.end());
    toff[i] = tch.size(); tch.insert(tch.end(), r.title_s.begin(), r.title_s.end());
    ttoff[i] = ttok.size(); ttok.insert(ttok.end(), r.title.begin(), r.title.end());
    dtoff[i] = dtok.size(); dtok.insert(dtok.end(), r.desc.begin(), r.desc.end());
  }
  moff[nr] = mch.size(); toff[nr] = tch.size(); ttoff[nr] = ttok.size(); dtoff[nr] = dtok.size();
  vector<int> plo(np), pn(np); vector<ull> pref(np + 1, 0);
  for (int q = 0; q < np; q++) { plo[q] = P[q].lo; pn[q] = P[q].hi - P[q].lo; pref[q + 1] = pref[q] + P[q].pairs(); }

  cudaDeviceProp prop; CK(cudaGetDeviceProperties(&prop, 0));
  double th = now_ms(); size_t bytes = 0; Dev D;
  D.brand = up(brand, bytes); D.cat = up(cat, bytes); D.ent = up(ent, bytes); D.price = up(price, bytes);
  D.moff = up(moff, bytes); D.toff = up(toff, bytes); D.ttoff = up(ttoff, bytes); D.dtoff = up(dtoff, bytes);
  D.mch = up(mch, bytes); D.tch = up(tch, bytes); D.ttok = up(ttok, bytes); D.dtok = up(dtok, bytes);
  D.plo = up(plo, bytes); D.pn = up(pn, bytes); D.pref = up(pref, bytes); D.np = np;
  signed char* dplan; CK(cudaMalloc(&dplan, (size_t)np * MAXR * MAXP)); D.plan = dplan;
  ull *dout, *dev; CK(cudaMalloc(&dout, 3 * sizeof(ull))); CK(cudaMalloc(&dev, NPRED * sizeof(ull)));
  CK(cudaDeviceSynchronize()); double h2d_ms = now_ms() - th;
  int threads = 256, blocks = prop.multiProcessorCount * 32;
  fprintf(stderr, "GPU %s (%d SMs), %zu records, %d partitions, %llu pairs, uploaded %.1f MB in %.1f ms; CPU threads=%d\n",
          prop.name, prop.multiProcessorCount, R.size(), np, (unsigned long long)pairs, bytes / 1e6, h2d_ms, omp_get_max_threads());

  // ---- optional GPU-calibrated cost model for planning GPU execution
  double UNIT_CPU[NPRED], UNIT_GPU[NPRED]; memcpy(UNIT_CPU, UNIT, sizeof(UNIT));
  if (gpu_cost) {
    vector<int2> pr; u64 st = cfg.seed ^ 0xBEEF; vector<int> big; for (int q = 0; q < np; q++) if (P[q].hi - P[q].lo >= 2) big.push_back(q);
    while (pr.size() < 400000) { const Part& p = P[big[sm64(st) % big.size()]]; int n = p.hi - p.lo; int i = p.lo + sm64(st) % (n - 1); for (int j = i + 1; j < p.hi && j <= i + 32; j++) pr.push_back(make_int2(i, j)); }
    size_t b2 = 0; int2* dpr = up(pr, b2); unsigned* dsink; CK(cudaMalloc(&dsink, sizeof(unsigned)));
    cudaEvent_t c0, c1; CK(cudaEventCreate(&c0)); CK(cudaEventCreate(&c1));
    for (int k = 0; k < NPRED; k++) {
      double units = 0; for (auto& x : pr) units += proxy(k, R[x.x], R[x.y]); float best = 1e30f;
      for (int rep = 0; rep < 5; rep++) { CK(cudaEventRecord(c0)); k_calib<<<blocks, threads>>>(D, dpr, (int)pr.size(), k, dsink); CK(cudaEventRecord(c1)); CK(cudaEventSynchronize(c1)); float ms; CK(cudaEventElapsedTime(&ms, c0, c1)); if (rep) best = min(best, ms); }
      UNIT_GPU[k] = units>0 && best>0 ? best * 1e6 / units : UNIT_CPU[k];
    }
    CK(cudaFree(dpr)); CK(cudaFree(dsink));
    fprintf(stderr, "  ns/unit  CPU:"); for (int k = 0; k < NPRED; k++) fprintf(stderr, " %s=%.3f", PNAME[k], UNIT_CPU[k]);
    fprintf(stderr, "\n  ns/unit  GPU:"); for (int k = 0; k < NPRED; k++) fprintf(stderr, " %s=%.4f", PNAME[k], UNIT_GPU[k]); fprintf(stderr, "\n");
  }
  auto use_gpu_model = [&](bool on) {
    for (int k = 0; k < NPRED; k++) { UNIT[k] = on ? UNIT_GPU[k] : UNIT_CPU[k]; PLAN_RATIO[k] = on && UNIT_GPU[k]>0 ? UNIT_CPU[k] / UNIT_GPU[k] : 1.0; }
  };

  vector<string> strats;
  if(cfg.strategy=="all") strats={"fixed","global","perpart","cape"};
  else {stringstream ss(cfg.strategy);string s;while(getline(ss,s,','))strats.push_back(s);}
  FILE* out = nullptr;
  if (!cfg.csv.empty()) {
    bool exists = (bool)ifstream(cfg.csv); out = fopen(cfg.csv.c_str(), "a");
    if(!out) throw runtime_error("cannot open CSV");
    if (!exists) { fprintf(out, "label,strategy,device,records,partitions,pairs,plan_ms,exec_ms,total_ms,h2d_ms,evals"); for (int k = 0; k < NPRED; k++) fprintf(out, ",ev_%s", PNAME[k]); fprintf(out, ",candidates,hash,pair_completeness,local_plans,hash_match_cpu,sampled_parts,sample_pairs,plan_upload_ms%s\n",cost_columns); }
  }
  printf("%-8s %-4s %9s %9s %9s %14s %12s %6s %s\n", "strategy", "dev", "plan_ms", "exec_ms", "total_ms", "pred_evals", "candidates", "local", "gpu==cpu");
  vector<int> own(np); iota(own.begin(), own.end(), 0); int rc = 0;
  u64 ref_hash=0,ref_count=0,ref_tp=0;bool first=true;
  for (auto& s : strats) {
    if(cost_policy(s)&&!gpu_cost){fprintf(stderr,"cost policies require --gpu-cost\n");return 1;}
    if (gpu_cost) use_gpu_model(false);
    Result cpu = run(s, cfg, true_pairs);                    // CPU reference (CPU cost model, OpenMP execution)
    if (gpu_cost) use_gpu_model(true);                       // GPU execution planned with the GPU cost model
    Cfg device_cfg=cfg;device_cfg.cost.gpu=true;
    Result pr; vector<Plan> plan = make_plans(s, device_cfg, own, pr); double plan_ms = pr.plan_ms;
    double upload_start=now_ms();
    vector<signed char> hp((size_t)np * MAXR * MAXP, -1);
    for (int q = 0; q < np; q++){
      const auto& rules_q=selected(plan,q,pr).rules;
      for(size_t r=0;r<rules_q.size();r++)for(size_t p=0;p<rules_q[r].size();p++)
        hp[(size_t)q*MAXR*MAXP+r*MAXP+p]=rules_q[r][p];
    }
    CK(cudaMemcpy(dplan, hp.data(), hp.size(), cudaMemcpyHostToDevice));
    CK(cudaDeviceSynchronize());
    double upload_ms=now_ms()-upload_start;
    double best = 1e300; ull ho[3], he[NPRED];
    cudaEvent_t e0, e1; CK(cudaEventCreate(&e0)); CK(cudaEventCreate(&e1));
    for (int rep = 0; rep <= reps; rep++) {                  // rep 0 = warm-up
      CK(cudaMemset(dout, 0, 3 * sizeof(ull))); CK(cudaMemset(dev, 0, NPRED * sizeof(ull)));
      CK(cudaEventRecord(e0)); k_exec<<<blocks, threads>>>(D, pairs, dout, dev); CK(cudaGetLastError()); CK(cudaEventRecord(e1)); CK(cudaEventSynchronize(e1));
      float ms; CK(cudaEventElapsedTime(&ms, e0, e1)); if (rep) best = min(best, (double)ms);
      CK(cudaMemcpy(ho, dout, sizeof(ho), cudaMemcpyDeviceToHost));
      if(ho[1]!=cpu.hash || ho[0]!=cpu.cand || ho[2]!=cpu.tp){
        fprintf(stderr,"MISMATCH %s GPU rep %d\n",s.c_str(),rep); return 2;
      }
    }
    CK(cudaMemcpy(ho, dout, sizeof(ho), cudaMemcpyDeviceToHost)); CK(cudaMemcpy(he, dev, sizeof(he), cudaMemcpyDeviceToHost));
    ull gev = 0, cev = 0; for (int k = 0; k < NPRED; k++) { gev += he[k]; cev += cpu.ev[k]; }
    CK(cudaEventDestroy(e0));CK(cudaEventDestroy(e1));
    if(first){ref_hash=cpu.hash;ref_count=cpu.cand;ref_tp=cpu.tp;first=false;}
    bool match = ho[1]==cpu.hash && ho[0]==cpu.cand && ho[2]==cpu.tp &&
                 cpu.hash==ref_hash && cpu.cand==ref_count && cpu.tp==ref_tp;
    if (!match) rc = 2;
    write_cost_trace(cfg,s,cpu);write_cost_trace(device_cfg,s,pr);
    double pc = true_pairs ? (double)ho[2] / true_pairs : 1;
    printf("%-8s %-4s %9.1f %9.1f %9.1f %14llu %12llu %6d %s\n", s.c_str(), "cpu", cpu.plan_ms, cpu.exec_ms, cpu.plan_ms + cpu.exec_ms, cev, (ull)cpu.cand, cpu.local, "");
    printf("%-8s %-4s %9.1f %9.1f %9.1f %14llu %12llu %6d %s\n", s.c_str(), "gpu", plan_ms, best, plan_ms + best, gev, ho[0], pr.local, match ? "OK" : "MISMATCH");
    if (out) {
      fprintf(out, "%s,%s,cpu,%zu,%d,%llu,%.3f,%.3f,%.3f,0,%llu", cfg.label.c_str(), s.c_str(), R.size(), np, (ull)pairs, cpu.plan_ms, cpu.exec_ms, cpu.plan_ms + cpu.exec_ms, cev);
      for (int k = 0; k < NPRED; k++) fprintf(out, ",%llu", (ull)cpu.ev[k]);
      fprintf(out, ",%llu,%016llx,%.5f,%d,1,%d,%llu,0", (ull)cpu.cand, (ull)cpu.hash, true_pairs ? (double)cpu.tp / true_pairs : 1, cpu.local,cpu.sampled,(ull)cpu.spairs);
      write_cost_fields(out,cpu);
      fprintf(out, "%s,%s,gpu,%zu,%d,%llu,%.3f,%.3f,%.3f,%.3f,%llu", cfg.label.c_str(), s.c_str(), R.size(), np, (ull)pairs, plan_ms, best, plan_ms + best, h2d_ms, gev);
      for (int k = 0; k < NPRED; k++) fprintf(out, ",%llu", he[k]);
      fprintf(out, ",%llu,%016llx,%.5f,%d,%d,%d,%llu,%.6f", ho[0], ho[1], pc, pr.local, (int)match,pr.sampled,(ull)pr.spairs,upload_ms);
      write_cost_fields(out,pr); fflush(out);
    }
  }
  if (out) fclose(out);
  return rc;
}
