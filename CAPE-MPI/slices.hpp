#pragma once
// Store half-open ranges in the triangular pair enumeration for split blocks.
struct Slice { u64 start, end; };
static vector<u64> owned;
static unordered_map<int,vector<Slice>> slices;
static u64 owned_pairs(int q) { return owned[q]; }
static u64 offset(u64 n, u64 row) { return row*(2*n-row-1)/2; }

static void draw_pair(const Part& p, u64& state, int& i, int& j) {
  const int q=int(&p-P.data());
  if(owned[q]==p.pairs()) {rand_pair(p,state,i,j);return;}
  u64 pos=sm64(state)%owned[q];
  for(const auto& s:as_const(slices).at(q)){
    if(pos>=s.end-s.start){pos-=s.end-s.start;continue;}
    pos+=s.start;
    int n=p.hi-p.lo, lo=0,hi=n-1;
    while(hi-lo>1){
      int mid=lo+(hi-lo)/2;
      if(offset(n,mid)<=pos)lo=mid;else hi=mid;
    }
    i=p.lo+lo;
    j=i+1+int(pos-offset(n,lo));
    return;
  }
  abort();
}
