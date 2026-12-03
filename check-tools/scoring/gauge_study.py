"""Question 64 (2 Dec 2026): live, buys made when the market-risk gauge read "low" lost 3.38% a trade (106), "very low" -2.67% (48),
while "high" made +4.27% (22). Are momentum buys in a calm, rising market the ones that fail?
Five years of daily prices (fetch_wide.py), each week's top 10 by the trend score (the score live since 17 Oct 2026), 20 trading days
from the next open, against the whole list; split by the gauge as it stood at that week's close: the live gauge exactly
(`market_gauge` in stockiq-ai-trader: a point each for the S&P 500 fund under its 200-day and under its 50-day average and the VIX over
20 and over 30), from SPY and ^VIX history. Groups: calm (0-1), middling (2), scared (3-4; rare).

Written down BEFORE the result: calm weeks are a worse time to buy the top 10 only if the top 10's lead over its list is lower in calm
weeks than in the others in at least 7 of the 9 lists in BOTH halves, and in the S&P 400+600 (the US list the gauge is about).
Otherwise the live figures are the luck of a few weeks (the live record's 106 "low" buys come from perhaps 20 distinct weeks).
Limits: today's members; weekly decisions (so about 40 weeks in the calm group a list); the live buys are the autopilot's, not the top 10.
  python3 check-tools/scoring/gauge_study.py"""
import json, os, statistics, math, datetime, urllib.request
from depth_rsi_study import load, trend, LISTS, DATA, HOLD, STEP, mean_se
VIX = os.path.join(DATA, 'vix.json')
PROXY = 'https://dohdeb4vpu67fa2tq3ax56ls4i0rshvm.lambda-url.us-east-1.on.aws/'
if not os.path.exists(VIX):
    with urllib.request.urlopen(PROXY + '?symbol=%5EVIX&range=5y', timeout=40) as r:
        d = json.load(r)['chart']['result'][0]
    json.dump([[t, c] for t, c in zip(d['timestamp'], d['indicators']['quote'][0]['close']) if c], open(VIX, 'w'))
day = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime('%Y-%m-%d')
spy = {day(b[0]): b[4] for b in json.load(open(os.path.join(DATA, 'spy.json')))['SPY']}
vix = {day(t): c for t, c in json.load(open(VIX))}
sd = sorted(spy); sc = [spy[d] for d in sd]; spos = {d: i for i, d in enumerate(sd)}
def gauge(d):
    i = spos.get(d)
    if i is None or i < 200 or d not in vix: return None
    return int(sc[i] < sum(sc[i-199:i+1]) / 200) + int(sc[i] < sum(sc[i-49:i+1]) / 50) + int(vix[d] > 20) + int(vix[d] > 30)
grp = lambda g: 'calm' if g <= 1 else ('mid' if g == 2 else 'scared')
lines = []
def say(x=''): print(x); lines.append(x)
say(f'GAUGE STUDY {datetime.date.today()}: top-10 trend shares, 20 trading days, lead over the whole list, by the gauge at the decision day')
tot = {h: {'calm': [], 'mid': [], 'scared': []} for h in ('first', 'second')}
ok = {'first': 0, 'second': 0}; usok = {}; used = 0
for name in LISTS:
    series, cal, index, closes = load(name)
    half = cal[len(cal) // 2]
    res = {h: {'calm': [], 'mid': [], 'scared': []} for h in ('first', 'second')}
    for t in range(260, len(cal) - HOLD - 1, STEP):
        d, d1, dn = cal[t], cal[t + 1], cal[t + 1 + HOLD]
        g = gauge(d)
        if g is None: continue
        sc_ = []
        for s, rows in series.items():
            i, j, k = index[s].get(d), index[s].get(d1), index[s].get(dn)
            if i is None or j is None or k is None: continue
            tr = trend(closes[s], i)
            if not tr or rows[j][1] <= 0: continue
            sc_.append((tr[0], (rows[k][1] / rows[j][1] - 1) * 100))
        if len(sc_) < 30: continue
        avg = statistics.mean(x[1] for x in sc_); sc_.sort(key=lambda x: -x[0])
        h = 'first' if d < half else 'second'
        lead = statistics.mean(x[1] for x in sc_[:10]) - avg
        res[h][grp(g)].append(lead); tot[h][grp(g)].append(lead)
    cells = []
    for h in ('first', 'second'):
        c = res[h]; m = lambda k: statistics.mean(c[k]) if c[k] else float('nan')
        others = c['mid'] + c['scared']
        worse = bool(c['calm'] and others and statistics.mean(c['calm']) < statistics.mean(others))
        if worse: ok[h] += 1
        usok[(name, h)] = worse
        cells.append(f"{h}: calm {m('calm'):+.2f} ({len(c['calm'])} wk), mid {m('mid'):+.2f} ({len(c['mid'])}), scared {m('scared'):+.2f} ({len(c['scared'])})")
    used = used + 1 if any(res[h][k] for h in res for k in res[h]) else used
    say(f'  {name:10s} ' + ' | '.join(cells))
say('\nAll lists pooled (weekly leads, in points over the list):')
for h in ('first', 'second'):
    for k in ('calm', 'mid', 'scared'):
        m, se = mean_se(tot[h][k]); say(f'  {h:6s} {k:7s} {m:+.2f} +- {se:.2f} ({len(tot[h][k])} weeks)')
n = used
say(f'\nCalm weeks worse than the others: {ok["first"]} of {n} lists with 30 or more shares in the first half, {ok["second"]} in the second; S&P 400+600: first {usok[("sp400_600","first")]}, second {usok[("sp400_600","second")]}')
passed = ok['first'] >= math.ceil(n * 7 / 9) and ok['second'] >= math.ceil(n * 7 / 9) and usok[('sp400_600', 'first')] and usok[('sp400_600', 'second')]
say('RESULT: ' + ('passes the written test: a lead worth a trial' if passed else 'does not pass: the live figures are not a standing weakness of buying in calm weeks'))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results-gauge-2026-12-03.txt'), 'w').write('\n'.join(lines) + '\n')
