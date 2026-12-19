#!/usr/bin/env python3
"""Build nested, cluster-preserving subsets of WDC PDC2020-C for CAPE-ER.

Inputs (public, https://data.dws.informatik.uni-mannheim.de/largescaleproductcorpus/data/wdc-products/):
  wdcproducts_corpus_with_url.json.gz                      all offers, one JSON object per line
  categorization/WDC_Corpus_LargeScaleExperiment_*.json.gz  predicted category (24 classes)

Sampling: an offer is kept for subset S if u(cluster_id) < |S| / N_total, where u is a
64-bit hash of the cluster id mapped to [0,1).  Whole clusters are kept together, so every
true duplicate relation inside a kept cluster survives, and the subsets are nested
(100K is inside 250K is inside 500K ...).  One streaming pass; memory is bounded by the
largest subset, not by the 22M-offer corpus.

Outputs, per size and blocking key, the CAPE-ER TSV (pid brand category price model title
desc entity) plus stats.json with partition sizes, candidate pairs and BOTH recall
denominators: true pairs overall (any two offers of the same cluster) and true pairs that
share a block (what the engine's pair_completeness measures).

Blocking keys:
  brand     normalised brand; offers without one use the first non-stopword title token
  catbrand  predicted category + brand key  (finer)
  catprice  predicted category + log2 price band (brand-independent)

Usage:
  python3 gen/pdc_build.py --corpus RAW/wdcproducts_corpus_with_url.json.gz \
      --cats RAW/WDC_Corpus_LargeScaleExperiment_WithoutMajorityVoting.json.gz --out data/pdc
"""
import argparse, gzip, io, json, math, os, re, sys, time, collections

try:
    import orjson
    loads = orjson.loads
except ImportError:
    loads = json.loads

N_TOTAL = 21_929_210  # offers in PDC2020-C (WDC documentation); only used to set sampling rates
TOK = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "and", "for", "with", "of", "new", "in", "to", "by", "on", "set", "pack", "x"}
M64 = (1 << 64) - 1

def u64(x):  # splitmix64 finaliser -> uniform in [0,1)
    z = (x + 0x9E3779B97F4A7C15) & M64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
    return (z ^ (z >> 31)) / 2.0 ** 64

def toks(s): return TOK.findall((s or "").lower()) if isinstance(s, str) else []

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True); ap.add_argument("--cats", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sizes", default="100000,250000,500000,1000000,2000000")
    ap.add_argument("--keys", default="brand,catbrand,catprice")
    ap.add_argument("--max-title-chars", type=int, default=180); ap.add_argument("--max-desc-words", type=int, default=50)
    ap.add_argument("--limit", type=int, default=0, help="stop after this many corpus lines (testing)")
    ap.add_argument("--n-total", type=int, default=N_TOTAL, help="offers in the corpus (sets sampling rates)")
    a = ap.parse_args()
    sizes = sorted(int(s) for s in a.sizes.split(",")); keys = a.keys.split(",")
    os.makedirs(a.out, exist_ok=True)
    NT = a.n_total; rmax = min(1.0, sizes[-1] / NT)

    # ---- pass 1: stream corpus, keep offers whose cluster hash is below the largest rate
    stage = os.path.join(a.out, "_stage.tsv")
    n = kept = bad = 0; seen = set(); t0 = time.time()
    with gzip.open(a.corpus, "rb") as f, open(stage, "w", encoding="utf-8") as w:
        for line in f:
            n += 1
            if a.limit and n > a.limit: break
            if n % 2_000_000 == 0: log(f"pass1 {n:,} lines, kept {kept:,} ({(time.time()-t0)/60:.1f} min)")
            try: o = loads(line)
            except Exception: bad += 1; continue
            cid = o.get("cluster_id"); oid = o.get("id")
            if cid is None or oid is None or oid in seen: continue
            u = u64(int(cid))
            if u >= rmax: continue
            tt = toks(o.get("title"))
            if not tt: continue
            seen.add(oid)
            bt = toks(o.get("brand"))
            try: price = float(str(o.get("price") or "0").replace(",", ""))
            except ValueError: price = 0.0
            if not math.isfinite(price) or price < 0: price = 0.0
            model = next((t for t in tt if re.search(r"[a-z]", t) and re.search(r"[0-9]", t) and len(t) >= 4), "")[:40] or "none"
            title = " ".join(tt)
            while len(title) > a.max_title_chars and " " in title: title = title.rsplit(" ", 1)[0]
            title = title[:a.max_title_chars]
            desc = " ".join(toks(o.get("description"))[:a.max_desc_words]) or "nodesc"
            brand = "".join(bt)[:40] if bt else ""
            head = next((t for t in tt if t not in STOP), tt[0])
            w.write(f"{u:.12f}\t{oid}\t{int(cid)}\t{brand}\t{head}\t{price:.2f}\t{model}\t{title}\t{desc}\n")
            kept += 1
    log(f"pass1 done: {n:,} lines, {bad:,} unparsable, staged {kept:,} offers (rate {rmax:.5f})")

    # ---- pass 2: predicted categories for the staged offers / clusters
    ids = set(); cids = set()
    with open(stage, encoding="utf-8") as f:
        for l in f:
            p = l.split("\t", 3); ids.add(int(p[1]) if p[1].isdigit() else p[1]); cids.add(int(p[2]))
    cat_by_id, cat_by_cid = {}, {}; m = 0
    with gzip.open(a.cats, "rb") as f:
        for line in f:
            m += 1
            try: o = loads(line)
            except Exception: continue
            lab = next((v for k, v in o.items() if "ategory" in k), None)
            if lab is None: continue
            if "id" in o and o["id"] in ids: cat_by_id[o["id"]] = lab
            elif "cluster_id" in o and o["cluster_id"] in cids: cat_by_cid.setdefault(o["cluster_id"], lab)
    log(f"pass2 done: {m:,} category lines, {len(cat_by_id):,} offer- and {len(cat_by_cid):,} cluster-level labels matched")
    del ids, cids, seen

    # ---- pass 3: per size and key, write TSV + stats
    allstats = {"source": {"corpus": os.path.basename(a.corpus), "categories": os.path.basename(a.cats), "corpus_lines": n,
                           "unparsable": bad, "n_total_assumed": NT}, "subsets": {}}
    for size in sizes:
        rate = size / NT; recs = []
        with open(stage, encoding="utf-8") as f:
            for l in f:
                p = l.rstrip("\n").split("\t")
                if float(p[0]) >= rate: continue
                oid = int(p[1]) if p[1].isdigit() else p[1]; cid = int(p[2])
                cat = cat_by_id.get(oid) or cat_by_cid.get(cid) or "Unknown"
                recs.append((oid, cid, p[3], p[4], float(p[5]), p[6], p[7], p[8], cat))
        clus = collections.Counter(r[1] for r in recs)
        true_all = sum(c * (c - 1) // 2 for c in clus.values())
        multi = sum(1 for c in clus.values() if c > 1)
        catc = collections.Counter(r[8] for r in recs)
        tag = f"{size // 1000}k" if size < 1_000_000 else f"{size // 1_000_000}m"
        st = {"offers": len(recs), "clusters": len(clus), "clusters_with_duplicates": multi, "true_pairs_overall": true_all,
              "categories": dict(catc.most_common()), "with_brand": sum(1 for r in recs if r[2]), "keys": {}}
        for key in keys:
            def kf(r):
                b = r[2] or ("t_" + r[3])
                if key == "brand": return b
                if key == "catbrand": return r[8] + "|" + b
                if key == "catprice": return r[8] + "|p" + (str(int(math.log2(r[4]))) if r[4] >= 1 else "0")
                raise ValueError(key)
            groups = collections.defaultdict(list)
            for i, r in enumerate(recs): groups[kf(r)].append(i)
            order = sorted(groups, key=lambda k: (-len(groups[k]), k))
            fn = os.path.join(a.out, f"pdc_{tag}_{key}.tsv"); pairs = 0; tp_blk = 0; sizes_b = []
            with open(fn, "w", encoding="utf-8") as w:
                for pid, k in enumerate(order):
                    g = groups[k]; nb = len(g); sizes_b.append(nb); pairs += nb * (nb - 1) // 2
                    cc = collections.Counter(recs[i][1] for i in g); tp_blk += sum(c * (c - 1) // 2 for c in cc.values())
                    for i in g:
                        r = recs[i]
                        w.write(f"{pid}\t{r[2] or 'nobrand'}\t{r[8]}\t{r[4]:.2f}\t{r[5]}\t{r[6]}\t{r[7]}\t{r[1] & 0xFFFFFFFF}\n")
            sizes_b.sort(reverse=True)
            st["keys"][key] = {"file": os.path.basename(fn), "partitions": len(order), "candidate_pairs": pairs,
                               "largest_partitions": sizes_b[:10], "singleton_partitions": sum(1 for x in sizes_b if x == 1),
                               "true_pairs_within_blocks": tp_blk,
                               "blocking_recall": (tp_blk / true_all) if true_all else None}
            log(f"{tag} {key}: {len(recs):,} offers, {len(order):,} partitions, {pairs:,} pairs, largest {sizes_b[:3]}, "
                f"block recall {st['keys'][key]['blocking_recall']}")
        allstats["subsets"][tag] = st
        with open(os.path.join(a.out, "stats.json"), "w") as w: json.dump(allstats, w, indent=1)
    os.remove(stage)
    log("done ->", a.out)

if __name__ == "__main__":
    main()
