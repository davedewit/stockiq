#!/usr/bin/env python3
"""Reads a Search Console Performance export (the zip from Performance, Export, Download CSV) and says what is real (2 Dec 2026).
    python3 check-tools/gsc_read.py ~/Downloads/stockiq.tech-Performance-on-Search-<date>.zip
Read-only; unzips into a temporary folder. Why it exists: on 2 Dec 2026, 96% of the impressions in the export were 977 queries of the
form "tencent<5 digits>" (an automated rank checker; 0 clicks) that put /stocks/0700.HK.html at 199,000 impressions, so the totals
Search Console shows say nothing about people. Brand searches ("stockiq", "stock iq", "login") were 135 of the 137 clicks.
Prints: totals with and without that junk, brand against non-brand, pages by kind, pages at positions 8-20 (the ones a better title
or a link could lift), and the real non-brand queries."""
import csv, collections, re, sys, tempfile, zipfile, os

JUNK = re.compile(r'^[a-z .&-]*\d{4,}$', re.I)          # a name followed by a long number: nobody types it
BRAND = ('stockiq', 'stock iq', 'stockiq.tech')

def rows(folder, name, first):
    out = list(csv.DictReader(open(os.path.join(folder, name), encoding='utf-8-sig')))
    for x in out:
        x['name'] = x[first]; x['c'] = int(x['Clicks']); x['i'] = int(x['Impressions']); x['p'] = float(x['Position'])
    return out

def kind(url):
    u = url.replace('https://stockiq.tech', '') or '/'
    return 'a stock page' if u.startswith('/stocks/') else 'a daily screener page' if u.startswith('/screener-') else u

def main(path):
    folder = tempfile.mkdtemp(prefix='gsc_')
    if path.endswith('.zip'): zipfile.ZipFile(path).extractall(folder)
    else: folder = path
    Q, P = rows(folder, 'Queries.csv', 'Top queries'), rows(folder, 'Pages.csv', 'Top pages')
    junk = [x for x in Q if JUNK.match(x['name'])]
    brand = [x for x in Q if not JUNK.match(x['name']) and any(b in x['name'].lower() for b in BRAND)]
    real = [x for x in Q if x not in junk and x not in brand]
    tot = lambda l, k: sum(x[k] for x in l)
    print(f"Queries: {tot(Q,'i'):,} impressions, {tot(Q,'c')} clicks (the export keeps the top 1,000 queries; rarer ones are hidden by Google)")
    print(f"  junk (name + digits):  {len(junk):4d} queries {tot(junk,'i'):9,} impressions {tot(junk,'c'):4d} clicks  <- not people")
    print(f"  brand (stockiq etc.):  {len(brand):4d} queries {tot(brand,'i'):9,} impressions {tot(brand,'c'):4d} clicks")
    print(f"  real non-brand:        {len(real):4d} queries {tot(real,'i'):9,} impressions {tot(real,'c'):4d} clicks")
    print("\nPages by kind (pages, clicks, impressions):")
    k = collections.defaultdict(lambda: [0, 0, 0])
    for x in P: v = k[kind(x['name'])]; v[0] += 1; v[1] += x['c']; v[2] += x['i']
    for n, v in sorted(k.items(), key=lambda kv: -kv[1][2])[:12]: print(f"  {v[0]:4d} {v[1]:5d} {v[2]:8,}  {n}")
    print("\nPages at position 8-20 with 30+ impressions (a better title, description or a link may lift them):")
    for x in sorted([x for x in P if 8 <= x['p'] <= 20 and x['i'] >= 30], key=lambda x: -x['i'])[:15]:
        print(f"  {x['c']:3d} clicks {x['i']:6,} impr pos {x['p']:5.1f}  {x['name'].replace('https://stockiq.tech','') or '/'}")
    print("\nReal non-brand queries, most impressions first:")
    for x in sorted(real, key=lambda x: -x['i'])[:20]: print(f"  {x['c']:3d} clicks {x['i']:5,} impr pos {x['p']:5.1f}  {x['name']}")

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(os.path.expanduser(sys.argv[1]))
