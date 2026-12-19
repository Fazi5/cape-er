#!/usr/bin/env python3
"""Convert WDC Products (multi-class JSON-lines files, possibly inside zips / .gz)
into the CAPE-ER TSV format:  pid brand category price model title desc entity

Blocking key (partition): normalised brand; offers without a brand use the first
title token (standard blocking).  category = price currency, model = first
alphanumeric title token that contains both letters and digits (model-number
heuristic), entity = cluster_id (ground truth for pair completeness).

--scale k  adds k-1 noisy copies of every offer (token drop / swap, price jitter)
           to study larger inputs while keeping the real distributions of
           partition sizes, text lengths and vocabularies.  Copies keep the
           cluster_id of their source.
"""
import argparse, gzip, io, json, os, random, re, sys, zipfile

TOK = re.compile(r"[a-z0-9]+")

def iter_lines(path):
    if path.endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith('/') or '__MACOSX' in n: continue
                data = z.read(n)
                if n.endswith('.gz'): data = gzip.decompress(data)
                if n.endswith(('.json', '.json.gz', '.jsonl')):
                    yield from io.TextIOWrapper(io.BytesIO(data), encoding='utf-8')
    elif path.endswith('.gz'):
        with gzip.open(path, 'rt', encoding='utf-8') as f: yield from f
    else:
        with open(path, encoding='utf-8') as f: yield from f

def norm_tokens(s): return TOK.findall((s or '').lower())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inputs', nargs='+'); ap.add_argument('--out', required=True)
    ap.add_argument('--scale', type=int, default=1); ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--max-title-chars', type=int, default=180); ap.add_argument('--max-desc-words', type=int, default=60)
    a = ap.parse_args(); rng = random.Random(a.seed)
    offers = {}
    for p in a.inputs:
        for line in iter_lines(p):
            line = line.strip()
            if not line or not line.startswith('{'): continue
            try: o = json.loads(line)
            except json.JSONDecodeError: continue
            if 'id' not in o or 'cluster_id' not in o or 'title' not in o: continue  # skip pair-wise rows
            offers[o['id']] = o
    if not offers: sys.exit('no offers found in inputs')
    recs = []
    for o in offers.values():
        tt = norm_tokens(o.get('title'))
        if not tt: continue
        bt = norm_tokens(o.get('brand'))
        brand = ''.join(bt) if bt else 'nobrand'
        key = brand if bt else 'title_' + tt[0]
        try: price = float(str(o.get('price') or '0').replace(',', ''))
        except ValueError: price = 0.0
        model = next((t for t in tt if re.search(r'[a-z]', t) and re.search(r'[0-9]', t) and len(t) >= 4), '')[:40] or 'none'
        title = ' '.join(tt)[:a.max_title_chars].strip()
        desc = norm_tokens(o.get('description'))[:a.max_desc_words] or ['nodesc']
        recs.append([key, brand, (o.get('priceCurrency') or 'na').lower(), price, model, title.split(), desc, int(o['cluster_id'])])
    out = []
    for r in recs:
        out.append(r)
        for c in range(a.scale - 1):
            t = [w if rng.random() > 0.15 else rng.choice(r[5]) for w in r[5]]
            if len(t) > 2 and rng.random() < 0.3: t.pop(rng.randrange(len(t)))
            while len(' '.join(t)) > a.max_title_chars and len(t) > 1: t.pop()  # keep the length cap after noise
            d = [w if rng.random() > 0.15 else rng.choice(r[6]) for w in r[6]]
            out.append([r[0], r[1], r[2], round(r[3] * (1 + rng.uniform(-0.03, 0.03)), 2), r[4], t, d, r[7]])
    keys = sorted({r[0] for r in out}); pid = {k: i for i, k in enumerate(keys)}
    out.sort(key=lambda r: pid[r[0]])
    sizes = {}
    with open(a.out, 'w') as f:
        for r in out:
            sizes[r[0]] = sizes.get(r[0], 0) + 1
            f.write('%d\t%s\t%s\t%.2f\t%s\t%s\t%s\t%d\n' % (pid[r[0]], r[1], r[2], r[3], r[4], ' '.join(r[5]), ' '.join(r[6]), r[7]))
    pairs = sum(n * (n - 1) // 2 for n in sizes.values()); big = sorted(sizes.values(), reverse=True)
    print('offers=%d (unique %d) partitions=%d largest=%s candidate_pairs=%d clusters=%d -> %s'
          % (len(out), len(recs), len(sizes), big[:5], pairs, len({r[7] for r in out}), a.out))

if __name__ == '__main__':
    main()
