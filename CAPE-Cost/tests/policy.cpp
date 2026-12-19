// Arithmetic and data-structure tests only. No calibration or benchmark calls.
#define CAPE_NO_MAIN
#include "../src/cape.cpp"
#include <cassert>

int main(){
  CostModel m{8,4,10,5,1,25};
  assert(m.benefit(800,2)==200);
  assert(m.estimate(8,8,8)==160);
  assert(!m.admit(650,.10,160));
  assert(m.admit(660,.10,160));
  assert(!m.use(24,100,.05));
  assert(!m.use(50,1000,.05));
  assert(m.use(51,1000,.05));
  assert(!m.grow(100,1000,.05,160,159));
  assert(!m.grow(65,1000,.05,160,160));
  assert(m.grow(66,1000,.05,160,160));

  Plan g{{{0,1}}}, l{{{1,0}}};
  Sample h;
  h.pass={1,2};
  h.cost={{{4,2}},{{4,2}}};
  auto e=score_local(g,l,h,1.);
  // First pair saves 4, second costs 2 more. Sample SE equals 3.
  assert(e.base==5 && e.avg==1 && e.low==-2 && e.high==4);
  Result res; res.gplan=g;
  vector<Plan> sparse(2); sparse[1]=l;
  assert(selected(sparse,0,res).rules==g.rules);
  assert(selected(sparse,1,res).rules==l.rules);
  Cfg cfg;
  cfg.strategy="globalSparse,capePoint,capeCost,costPoint,capeBudget,capeAdmission,capeMatched";
  assert(valid_config(cfg));
  cfg.cost.budget=0;
  assert(valid_config(cfg));
  cfg.cost.budget=-1;
  assert(!valid_config(cfg));
  cfg.cost.budget=.03;
  cfg.strategy="capeCost,capeCost";
  assert(!valid_config(cfg));
}
