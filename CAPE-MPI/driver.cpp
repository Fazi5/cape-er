#include <mpi.h>
#include <utility>
#include <iomanip>
#include <random>
#define CAPE_NO_MAIN
#include <cape.cpp>
#include <assign.hpp>

static void require(bool ok,const char* why){
  if(!ok) throw runtime_error(why);
}
static double maximum(double x){
  double high;
  MPI_Allreduce(&x,&high,1,MPI_DOUBLE,MPI_MAX,MPI_COMM_WORLD);
  return high;
}

// Scatter only from rank zero. Validate exact row coverage before dispatch.
static vector<Work> distribute(int rank,int size,vector<double> weights){
  vector<int> counts(size),displs(size),flat;
  if(rank==0){
    vector<double> cost;
    for(auto& p:P) cost.push_back(p.pairs());
    auto jobs=assign("lpt+split",size,weights,cost);
    vector<char> visited(R.size());
    for(int k=0;k<size;k++){
      displs[k]=flat.size();
      for(auto x:jobs[k]){
        const Part& p=P.at(x.q);
        require(x.i0>=0 && x.i0<=x.i1 && x.i1<=p.hi-p.lo-1,"bad slice");
        for(int i=x.i0;i<x.i1;i++) require(!visited[p.lo+i]++,"duplicate row");
        flat.insert(flat.end(),{x.q,x.i0,x.i1});
      }
      counts[k]=int(flat.size())-displs[k];
    }
    for(auto& p:P)for(int i=p.lo;i<p.hi-1;i++)require(visited[i],"missing row");
  }
  int count;
  MPI_Scatter(counts.data(),1,MPI_INT,&count,1,MPI_INT,0,MPI_COMM_WORLD);
  vector<int> recv(count);
  MPI_Scatterv(flat.data(),counts.data(),displs.data(),MPI_INT,recv.data(),count,MPI_INT,0,MPI_COMM_WORLD);
  vector<Work> jobs;
  owned.assign(P.size(),0);
  slices.clear();
  for(int i=0;i<count;i+=3){
    Work x{recv[i],recv[i+1],recv[i+2]};
    jobs.push_back(x);
    const Part& p=P.at(x.q);
    u64 n=p.hi-p.lo;
    owned[x.q]+=work_pairs(x);
    if(x.i0 || x.i1!=int(n)-1)
      slices[x.q].push_back({offset(n,x.i0),offset(n,x.i1)});
  }
  return jobs;
}

int main(int argc,char** argv){
  int provided,rank,size;
  MPI_Init_thread(&argc,&argv,MPI_THREAD_FUNNELED,&provided);
  MPI_Comm_rank(MPI_COMM_WORLD,&rank);
  MPI_Comm_size(MPI_COMM_WORLD,&size);
  try {
    require(provided>=MPI_THREAD_FUNNELED && argc==6 && size<=2,"expected data threads weights order_seed profile");
    Cfg cfg;
    cfg.threads=stoi(argv[2]);
    require(cfg.threads>0 && cfg.threads<=omp_get_num_procs(),"invalid thread count");
    omp_set_dynamic(0);
    omp_set_num_threads(cfg.threads);
    int actual=0;
    #pragma omp parallel
    {
      #pragma omp single
      actual=omp_get_num_threads();
    }
    require(actual==cfg.threads,"OpenMP team size mismatch");
    vector<double> weights;
    stringstream ss(argv[3]);string token;
    while(getline(ss,token,',')){
      double x=stod(token);require(isfinite(x)&&x>0,"bad weight");weights.push_back(x);
    }
    require(int(weights.size())==size,"bad weight count");
    RULES={{3,4,5},{0,1,4},{2,5,6}};
    char host[MPI_MAX_PROCESSOR_NAME]={};int len;
    MPI_Get_processor_name(host,&len);
    vector<char> hosts(size*MPI_MAX_PROCESSOR_NAME);
    MPI_Gather(host,MPI_MAX_PROCESSOR_NAME,MPI_CHAR,hosts.data(),MPI_MAX_PROCESSOR_NAME,MPI_CHAR,0,MPI_COMM_WORLD);
    double t=now_ms();
    load(argv[1]);
    double load_ms=now_ms()-t;
    u64 pairs=0,truth=0;
    for(auto& p:P){
      pairs+=p.pairs();
      unordered_map<u32,u64> seen;
      for(int i=p.lo;i<p.hi;i++) truth+=seen[R[i].entity]++;
    }
    require(pairs>0,"no pairs");
    t=now_ms();
    calibrate(cfg.seed);
    double calibration=now_ms()-t;
    MPI_Barrier(MPI_COMM_WORLD);
    t=now_ms();
    auto jobs=distribute(rank,size,weights);
    u64 mine=accumulate(owned.begin(),owned.end(),u64(0)),all;
    MPI_Allreduce(&mine,&all,1,MPI_UINT64_T,MPI_SUM,MPI_COMM_WORLD);
    require(all==pairs,"pair coverage mismatch");
    double assignment=maximum(now_ms()-t);
    vector<string> methods={"fixed","globalSparse","cape","capeCost"};
    if(stoi(argv[5])) methods={"globalSparse"};
    mt19937 rng(stoul(argv[4]));
    shuffle(methods.begin(),methods.end(),rng);
    array<u64,3> ref{};
    for(auto& method:methods){
      MPI_Barrier(MPI_COMM_WORLD);
      double start=now_ms();
      Result r=run(method,cfg,truth,&jobs);
      double compute=now_ms()-start;
      array<u64,3> part={r.cand,r.hash,r.tp},sum{};
      MPI_Allreduce(part.data(),sum.data(),3,MPI_UINT64_T,MPI_SUM,MPI_COMM_WORLD);
      double wall=maximum(now_ms()-start);
      if(method==methods.front()) ref=sum;
      require(sum==ref,"strategy output mismatch");
      double local[]={double(actual),double(mine),load_ms,calibration,r.plan_ms,r.exec_ms,
                      compute,double(r.local),double(r.sampled),r.cost.budget_ns/1e6,
                      r.cost.local_wall_ns/1e6,double(accumulate(begin(r.ev),end(r.ev),u64(0)))};
      constexpr int width=sizeof(local)/sizeof(double);
      vector<double> metrics(size*width);
      MPI_Gather(local,width,MPI_DOUBLE,metrics.data(),width,MPI_DOUBLE,0,MPI_COMM_WORLD);
      if(!rank)for(int k=0;k<size;k++){
        cout<<setprecision(15)<<"RESULT "<<method<<" "<<k<<" "<<hosts.data()+k*MPI_MAX_PROCESSOR_NAME
            <<" "<<weights[k]<<" "<<R.size()<<" "<<P.size()<<" "<<pairs<<" "<<sum[0]<<" "<<sum[1]
            <<" "<<sum[2]<<" "<<truth<<" "<<assignment<<" "<<wall;
        for(int j=0;j<width;j++) cout<<" "<<metrics[k*width+j];
        cout<<endl;
      }
    }
    MPI_Finalize();return 0;
  }catch(const exception& e){
    cerr<<"rank "<<rank<<": "<<e.what()<<endl;
    MPI_Abort(MPI_COMM_WORLD,2);return 2;
  }
}
