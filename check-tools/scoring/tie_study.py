"""How to order the shares that tie at the top score (2 Dec 2026; Admin #33, question 69).
The trend score stops at +2.7 (the live score is the worker's own, rounded to 0.1), and on many days far more than ten shares stand on it
(103 of the Russell 2000 and 11 of the S&P 500 on 2 Dec): every ranking breaks the tie by NAME, so the autopilot's buys and the daily pages'
top 10 are decided by the alphabet. Candidates written down BEFORE any result was seen:
  alpha     the symbol's alphabet (what runs today)               a baseline: unrelated to what a share does next
  rise      the biggest year-without-the-last-month rise first   (the part of the score the 60% cap cuts off)
  low       the furthest above its 52-week low first             (the part the 100% cap cuts off)
  calm_rsi  the lowest RSI first                                   (the least stretched)
  not_chased the smallest 30-day change first                     (the one that has not just jumped)
  calm      the smallest average daily range (atr) first
Measured: each week (every 5th day) on every list, among the shares whose live score is the list's top score and where at least 12 tie,
the 10 chosen by each rule against ALL the tied shares, over the next 5 and 20 trading days (bought at the next open); each list's first and
second half of the weeks apart. A rule counts only if it is ahead in both halves of most lists, beyond twice its margin of error,
and ahead of the alphabet; with 5 rules tried the bar is higher than one.
  python3 check-tools/scoring/tie_study.py
"""
import os, sys, io, bisect, statistics, contextlib, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wide_study as W
worker = W.worker

RULES = {'alpha': lambda r: r['sym'], 'rise': lambda r: -r['mom'], 'low': lambda r: -r['low'], 'calm_rsi': lambda r: r['rsi'],
         'not_chased': lambda r: r['c30'], 'calm': lambda r: r['atr']}

def collect(name):
    raw = json.load(open(os.path.join(W.DATA, name + '.json')))
    bars = {s: [{'timestamp': b[0], 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4], 'volume': int(b[5] or 0)} for b in v] for s, v in raw.items() if len(v) > 300}
    bars['SPY'] = [{'timestamp': b[0], 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4], 'volume': int(b[5] or 0)} for b in W.spy]
    dates = {s: [W.day(b['timestamp']) for b in v] for s, v in bars.items()}
    cal = sorted({d for s, ds in dates.items() if s != 'SPY' for d in ds})
    cal = [d for d in cal if sum(1 for s in bars if s != 'SPY' and d in dates[s]) > 0.6 * (len(bars) - 1)]
    now = {'d': None}
    def get_stock_data(symbol, period='1y'):
        symbol = symbol.upper()
        if symbol not in bars: return None
        i = bisect.bisect_right(dates[symbol], now['d']); data = bars[symbol][max(0, i - 252):i]
        return data if len(data) >= 20 else None
    worker.get_stock_data = get_stock_data
    worker.check_earnings_risk = lambda symbol: 'HIGH' if int(now['d'][5:7]) in (1, 4, 7, 10) else 'LOW'
    def px(s, d, field):
        i = bisect.bisect_left(dates[s], d)
        return bars[s][i][field] if i < len(dates[s]) and dates[s][i] == d else None
    def fwd(s, d, h):
        i = bisect.bisect_right(cal, d)
        if i + h - 1 >= len(cal): return None
        o, c = px(s, cal[i], 'open'), px(s, cal[i + h - 1], 'close')
        return (c / o - 1) * 100 if o and c and o > 0 else None
    weeks = []
    for d in cal[260::5]:
        now['d'] = d; rows = []
        with contextlib.redirect_stdout(io.StringIO()):
            market = worker.get_market_context()
            for s in bars:
                if s == 'SPY' or d not in set(dates[s][-1300:]): continue
                r = worker.analyze_stock_advanced(s, market)
                if not r: continue
                m = ((1 + r['change_1yr'] / 100) / (1 + r['change_30d'] / 100) - 1) * 100 if r['change_30d'] > -100 else 0
                rows.append({'sym': s, 'score': r['score'], 'mom': m, 'low': r['distance_from_52w_low'], 'rsi': r['rsi'], 'c30': r['change_30d'], 'atr': r['atr']})
        if not rows: continue
        top = max(x['score'] for x in rows); tied = [x for x in rows if x['score'] == top]
        if len(tied) < 12: continue
        for x in tied: x['f5'], x['f20'] = fwd(x['sym'], d, 5), fwd(x['sym'], d, 20)
        tied = [x for x in tied if x['f5'] is not None and x['f20'] is not None]
        if len(tied) >= 12: weeks.append((d, tied))
    return weeks

def t(xs): return statistics.mean(xs) / (statistics.stdev(xs) / len(xs) ** 0.5) if len(xs) > 2 and statistics.stdev(xs) > 0 else 0.0

if __name__ == '__main__':
    names = [n[:-5] for n in sorted(os.listdir(W.DATA)) if n.endswith('.json') and n != 'spy.json']
    allw = {}
    for name in names:
        cache = os.path.join(os.path.dirname(W.DATA), 'ties-' + name + '.json')      # kept beside the prices (not in git)
        if os.path.exists(cache): w = json.load(open(cache))
        else:
            w = collect(name); json.dump(w, open(cache, 'w'))
        allw[name] = w
        print(f'{name}: {len(w)} weeks with 12+ tied at the top (tied shares a week: {statistics.mean(len(x[1]) for x in w):.0f})' if w else f'{name}: no such weeks', flush=True)
    print()
    for h in ('f5', 'f20'):
        print(f'== over the next {h[1:]} trading days: the 10 chosen minus all the tied shares, in points (t-statistic); first half | second half of each list\'s weeks')
        for rule, key in RULES.items():
            a, b, wins, lists = [], [], 0, 0
            for name, w in allw.items():
                if len(w) < 6: continue
                half = len(w) // 2; res = []
                for k, part in enumerate((w[:half], w[half:])):
                    ex = []
                    for d, tied in part:
                        ch = sorted(tied, key=key)[:10]
                        ex.append(statistics.mean(x[h] for x in ch) - statistics.mean(x[h] for x in tied))
                    res.append(statistics.mean(ex)); (a if k == 0 else b).extend(ex)
                lists += 1; wins += all(r > 0 for r in res)
            print(f'  {rule:10s} first {statistics.mean(a):+.2f} (t {t(a):+.1f}, {len(a)} wks) | second {statistics.mean(b):+.2f} (t {t(b):+.1f}, {len(b)} wks) | ahead in both halves in {wins} of {lists} lists')
        print()
