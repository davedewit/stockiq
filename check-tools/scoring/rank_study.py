"""Question 66 (2 Dec 2026): live, shares bought at rank 1-3 lost 1.58% a trade (197) against -0.50% for ranks 4-10 (97). Is the very top of
the trend score a stretched ceiling? Five years, weekly, trend score as live since 17 Oct 2026, 20 trading days from the next open,
against the whole list. Ranks 1-3 against 4-10, per list and half.
Written down BEFORE the result: buying from ranks 4-10 instead of 1-3 is worth a live trial only if 4-10 beat 1-3 in at least 7 of 9
(here: 7/9 of the lists that have 30+ shares) in BOTH halves. Ties in the score are broken by the year's rise, as the daily pages do.
Limits: today's members; weekly decisions; no costs (the same for both).
  python3 check-tools/scoring/rank_study.py"""
import os, statistics, math, datetime
from depth_rsi_study import load, trend, LISTS, HOLD, STEP, mean_se
lines = []
def say(x=''): print(x); lines.append(x)
say(f'RANK STUDY {datetime.date.today()}: lead over the whole list, 20 days, ranks 1-3 against ranks 4-10 (trend score)')
used = 0; ok = {'first': 0, 'second': 0}; tot = {h: {'top3': [], 'mid': []} for h in ('first', 'second')}
for name in LISTS:
    series, cal, index, closes = load(name); half = cal[len(cal) // 2]
    res = {h: {'top3': [], 'mid': []} for h in ('first', 'second')}
    for t in range(260, len(cal) - HOLD - 1, STEP):
        d, d1, dn = cal[t], cal[t + 1], cal[t + 1 + HOLD]
        sc = []
        for s, rows in series.items():
            i, j, k = index[s].get(d), index[s].get(d1), index[s].get(dn)
            if i is None or j is None or k is None: continue
            tr = trend(closes[s], i)
            if not tr or rows[j][1] <= 0: continue
            c = closes[s]; mom = c[i - 21] / c[i - 252] if c[i - 252] > 0 else 0
            sc.append((tr[0], mom, (rows[k][1] / rows[j][1] - 1) * 100))
        if len(sc) < 30: continue
        avg = statistics.mean(x[2] for x in sc); sc.sort(key=lambda x: (-x[0], -x[1]))
        h = 'first' if d < half else 'second'
        res[h]['top3'].append(statistics.mean(x[2] for x in sc[:3]) - avg)
        res[h]['mid'].append(statistics.mean(x[2] for x in sc[3:10]) - avg)
    if not res['first']['top3']: continue
    used += 1; cells = []
    for h in ('first', 'second'):
        a, b = statistics.mean(res[h]['top3']), statistics.mean(res[h]['mid'])
        if b > a: ok[h] += 1
        tot[h]['top3'] += res[h]['top3']; tot[h]['mid'] += res[h]['mid']
        cells.append(f'{h}: 1-3 {a:+.2f}, 4-10 {b:+.2f} ({len(res[h]["top3"])} wk)')
    say(f'  {name:10s} ' + ' | '.join(cells))
say('\nPooled (points over the list):')
for h in ('first', 'second'):
    for k in ('top3', 'mid'):
        m, se = mean_se(tot[h][k]); say(f'  {h:6s} {"ranks 1-3" if k=="top3" else "ranks 4-10"}: {m:+.2f} +- {se:.2f} ({len(tot[h][k])} weeks)')
need = math.ceil(used * 7 / 9)
say(f'\nRanks 4-10 ahead of 1-3 in {ok["first"]} of {used} lists (first half) and {ok["second"]} of {used} (second half); needed {need} in both')
say('RESULT: ' + ('passes: a live trial of buying from ranks 4-10' if ok['first'] >= need and ok['second'] >= need else 'does not pass: no sign the very top is a ceiling'))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results-rank-2026-12-03.txt'), 'w').write('\n'.join(lines) + '\n')
