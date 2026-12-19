#!/usr/bin/env python3
"""Synthetic product-record generator for CAPE-ER experiments.

Records are grouped into partitions (blocking key). Each partition has a
"profile" that controls how selective / expensive each matching predicate is.
The heterogeneity knob h is the probability that a profile attribute of a
partition deviates from the dominant (base) profile:
  h = 0   -> every partition looks the same (one global plan is optimal)
  h > 0   -> partitions differ, so partition-specific plans can pay off

Output: TSV with columns
  pid  brand  category  price  model  title  desc  entity
"""
import argparse, random, string, math

def zipf_sizes(n_parts, max_size, alpha, min_size, rng):
    sizes = [max(min_size, int(max_size / (r ** alpha))) for r in range(1, n_parts + 1)]
    rng.shuffle(sizes)
    return sizes

BASE = dict(n_brands=20, n_cats=5, price_sigma=1.0, desc_template=0.0,
            title_vocab=400, title_len=(6, 10), model_len=10, desc_len=25, model_family=0.0)
# Partition archetypes: each one makes a different predicate unselective.
ARCHETYPES = {
    'T': dict(title_vocab=25),                    # homogeneous titles  -> title_jac passes often
    'D': dict(desc_template=0.85, desc_len=40),   # templated descriptions -> desc_jac passes often
    'B': dict(n_brands=1, n_cats=1),              # single-brand store   -> brand_eq / cat_eq pass
    'P': dict(price_sigma=0.03),                  # narrow price band    -> price_close passes
    'M': dict(model_family=0.9, model_len=14),    # one model family     -> model_ed passes often
}

def make_profile(h, rng):
    """With probability h a partition takes a non-base archetype."""
    p = dict(BASE); arch = 'base'
    if rng.random() < h:
        arch = rng.choice(sorted(ARCHETYPES)); p.update(ARCHETYPES[arch])
    return p, arch

def rand_model(n, rng):
    return ''.join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(n))

def perturb_model(m, rng):
    m = list(m)
    for _ in range(rng.randint(0, 2)):
        m[rng.randrange(len(m))] = rng.choice(string.ascii_uppercase + string.digits)
    return ''.join(m)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parts', type=int, default=400)
    ap.add_argument('--max-size', type=int, default=4000)
    ap.add_argument('--min-size', type=int, default=20)
    ap.add_argument('--alpha', type=float, default=0.8, help='Zipf skew of partition sizes')
    ap.add_argument('--h', type=float, default=0.5, help='heterogeneity in [0,1]')
    ap.add_argument('--dup', type=float, default=0.3, help='fraction of records that are noisy duplicates')
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rng = random.Random(a.seed)

    gvocab = ['w%d' % i for i in range(20000)]
    sizes = zipf_sizes(a.parts, a.max_size, a.alpha, a.min_size, rng)
    eid = 0; n_rec = 0; n_pairs = 0
    with open(a.out, 'w') as f:
        for pid, size in enumerate(sizes):
            p, arch = make_profile(a.h, rng)
            tvocab = rng.sample(gvocab, p['title_vocab'])
            dvocab = rng.sample(gvocab, 1500)
            template = [rng.choice(dvocab) for _ in range(p['desc_len'])]
            brands = ['b%d_%d' % (pid, i) for i in range(p['n_brands'])]
            cats = ['c%d' % rng.randrange(40) for _ in range(p['n_cats'])]
            base_price = math.exp(rng.uniform(2, 7))
            fam = rand_model(p['model_len'], rng)
            produced = 0
            while produced < size:
                brand = rng.choice(brands); cat = rng.choice(cats)
                price = base_price * math.exp(rng.gauss(0, p['price_sigma']))
                model = perturb_model(fam, rng) if rng.random() < p['model_family'] else rand_model(p['model_len'], rng)
                title = [rng.choice(tvocab) for _ in range(rng.randint(*p['title_len']))]
                if rng.random() < p['desc_template']:
                    desc = [w if rng.random() > 0.1 else rng.choice(dvocab) for w in template]
                else:
                    desc = [rng.choice(dvocab) for _ in range(p['desc_len'])]
                copies = 1 + (rng.randint(1, 3) if rng.random() < a.dup else 0)
                for c in range(min(copies, size - produced)):
                    t, d, m, pr = title, desc, model, price
                    if c > 0:  # noisy duplicate
                        t = [w if rng.random() > 0.15 else rng.choice(tvocab) for w in title]
                        d = [w if rng.random() > 0.15 else rng.choice(dvocab) for w in desc]
                        m = perturb_model(model, rng)
                        pr = price * (1 + rng.uniform(-0.05, 0.05))
                    f.write('%d\t%s\t%s\t%.2f\t%s\t%s\t%s\t%d\n' % (
                        pid, brand, cat, pr, m, ' '.join(t), ' '.join(d), eid))
                    produced += 1
                eid += 1
            n_rec += size; n_pairs += size * (size - 1) // 2
    print('records=%d partitions=%d candidate_pairs=%d h=%.2f -> %s' % (n_rec, a.parts, n_pairs, a.h, a.out))

if __name__ == '__main__':
    main()
