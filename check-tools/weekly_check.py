#!/usr/bin/env python3
"""The full check of the site, every 7 days or more (19 Oct 2026; the owner: "do a full check of everything on the site, to find
problems ... in math? in display to user? does it all make sense? ... it's like i ask for things to be added, they get added but
then it breaks something else ... consistency and confidence everything is good"). Read-only, about 15 minutes.

    python3 check-tools/weekly_check.py            everything; writes check-tools/reviews/weekly/check-<date>.txt and
                                                    check-tools/weekly_check.json, and puts the result on the Admin page
    python3 check-tools/weekly_check.py --quick    the test suites and the consistency checks, without the browser checks and
                                                    the real screener runs
    python3 check-tools/weekly_check.py --recheck [name fragments]    re-run failed checks, optionally limited to matching names

Three parts:
  1. every test suite run against the LIVE code (lambda-sync/ and website/, which session_start.py proves equal to what is live);
  2. the figures agree with each other across the site: the account value on the Admin page and on the Practice portfolio tab,
     the holdings, the finished trades and the diary, the money the autopilot can reach, the bill's parts, the sitemap;
  3. real buttons: a few screeners through the page's own code, with real worker calls (nothing is saved anywhere).
It is the floor, not the whole job: a session that runs it also reads the dashboard as the owner does (clarity_check.py --keep)
and reports in plain words what was checked and what was fixed (site-overview.md, the HI routine).
"""
import os, sys, json, re, subprocess, tempfile, datetime, importlib.util, shutil
# The Mac's scheduler gives a job a bare PATH (no Homebrew): without this, 'node' and the python packages were not found and the
# 6 Nov 2026 run died before writing a result (Admin #21).
os.environ['PATH'] = '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', '')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); WEB = os.path.join(os.path.dirname(ROOT), 'website')
QUICK = '--quick' in sys.argv

def overdue_trials():
    experiments = json.load(open(os.path.join(HERE, 'experiments.json')))['experiments']
    today = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
    return [x['id'] for x in experiments if x.get('status') == 'running' and x.get('decide') and x['decide'] < today]

if '--recheck' in sys.argv:                # only what failed last time, where that part can be run alone (24 Oct 2026: two failures
    # were the session's own test runs colliding on the same ports, and a 40-minute full run to clear them was waste; the owner:
    # "probably zero point doing it now as it was so recently done"). The phone checks can; anything else needs the full run.
    # 30 Oct 2026: the panel comparison and the header check can run alone too (a timed-out header check needed a 15-minute full run)
    _fn = os.path.join(ROOT, 'lambda-sync', 'stockiq-ai-trader', 'lambda_function.py'); _web = os.path.join(os.path.dirname(ROOT), 'website')
    _alone = {'the panel works out the budget, the spread and the check-ins as the function does':
                  (['python3', '-W', 'ignore', 'autopilot_plan_check.py', _fn, os.path.join(_web, 'practice-autopilot.js'), '60'],
                   lambda o: (lambda d: bool(d) and all(x == '0' for x in d))(re.findall(r'differs from the function in: (\d+)', o))),
              "the market panel's two sources give the same figures": (['python3', 'market_sources_check.py'], lambda o: 'ALL PASS' in o),
              'the header and the room under it': (['node', 'header_room_check.js'], lambda o: ('ALL PASS' in o or re.search(r'all \d+ checks passed', o)) and 'FAIL' not in o),
              'the usage chip and the sign-up buttons, for every kind of visitor, at four widths': (['node', 'visitor_bar_check.js'], lambda o: ('ALL PASS' in o or re.search(r'all \d+ checks passed', o)) and 'FAIL' not in o),
              'the two sliding panels on a phone': (['node', 'mobile_sidebar_check.js', 'index.html', 'dashboard.html', 'analysis.html'], lambda o: ('ALL PASS' in o or re.search(r'all \d+ checks passed', o)) and 'FAIL' not in o),
              'the market panel and live figures': (['node', 'live_market_check.js', 'index.html', 'dashboard.html'], lambda o: ('ALL PASS' in o or re.search(r'all \d+ checks passed', o)) and 'FAIL' not in o)}
    _p = os.path.join(HERE, 'weekly_check.json'); _w = json.load(open(_p)); _left = []
    _selected = sys.argv[sys.argv.index('--recheck') + 1:]
    for _f in _w['failed']:
        if _selected and not any(fragment.lower() in _f['name'].lower() for fragment in _selected):
            _left.append(_f); continue
        _m = re.search(r'fits a (\d+)px phone', _f['name'])
        _r = None
        if _f['name'] == 'every improvement on trial past its decision day has been decided (the Improvements tab stays true)':
            _overdue = overdue_trials()
            _ok = not _overdue
            _detail = _overdue
        elif _f['name'].startswith("StockIQ's running cost within the cost rule"):     # read the Admin record's bill again (free), the same rule as the full run
            _r = subprocess.run([sys.executable, '-c', "import sys,json;sys.path.insert(0,%r);import admin;u=(admin.load() or {}).get('usage') or {};"
                                 "print('OK' if u.get('costStockiq',9)<1.5 and (u.get('costStockiqForecast') or 0)<1.5 else 'FAIL', u.get('costStockiq'), u.get('costStockiqForecast'))" % HERE],
                                capture_output=True, text=True, timeout=120, cwd=HERE); _last = (_r.stdout.strip().splitlines() or [''])[-1]; _ok = _last.startswith('OK '); print(' ', _last or _r.stderr.strip()[-200:])
        elif _f['name'].startswith("the nightly site check's tests"):              # 2 Dec 2026: re-run the site check alone; it passes with no problem left
            _r = subprocess.run(['python3', 'site_audit.py'], capture_output=True, text=True, timeout=900, cwd=HERE)
            _ok = re.search(r'\b0 problems', _r.stdout) is not None and '[problem' not in _r.stdout
        elif _f['name'] in _alone:
            _cmd, _judge = _alone[_f['name']]
            _r = subprocess.run(_cmd, capture_output=True, text=True, timeout=1500, cwd=HERE); _ok = _judge(_r.stdout)
        elif _m:
            _size = {'390': '390x844', '360': '360x740'}.get(_m.group(1), _m.group(1) + 'x800')
            _r = subprocess.run(['node', os.path.join(HERE, 'phone_check.js')], capture_output=True, text=True, timeout=900, env=dict(os.environ, SIZE=_size), cwd=HERE)
            _ok = _r.returncode == 0 and 'ALL PASS' in _r.stdout
        else:
            _left.append(_f); print('cannot be re-checked alone (run the full check):', _f['name']); continue
        if _ok:
            print('passes now:', _f['name'])
            for _it in _w.get('items', []):
                if _it['name'] == _f['name']: _it['ok'] = True; _it['rechecked'] = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        else:
            if _r is not None:
                _detail = [l for l in _r.stdout.splitlines() if l.startswith('FAIL')][:3] or (_r.stdout + _r.stderr).splitlines()[-3:]
            _left.append(_f); print('still fails:', _f['name'], _detail)
    _w['passed'] += len(_w['failed']) - len(_left); _w['failed'] = _left
    _w['rechecked'] = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    json.dump(_w, open(_p, 'w'), indent=1)
    subprocess.run([sys.executable, os.path.join(HERE, 'admin.py'), 'weekly'], capture_output=True, timeout=300)
    print(f"full check now {_w['passed']} of {_w['total']}"); sys.exit(0)
if '--ack-daily' in sys.argv:              # a session fixed the last daily update's failure: say so against that very log (24 Oct 2026)
    _log = os.path.expanduser('~/stockiq-daily.log'); _i = sys.argv.index('--ack-daily')
    _what = sys.argv[_i + 1] if _i + 1 < len(sys.argv) else 'fixed by a session'
    os.makedirs(os.path.join(HERE, 'reviews', 'weekly'), exist_ok=True)
    json.dump({'log_mtime': round(os.path.getmtime(_log)), 'what': _what, 'at': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')},
              open(os.path.join(HERE, 'reviews', 'weekly', 'daily_ack.json'), 'w'), indent=1)
    print('acknowledged: the daily update log of', datetime.datetime.fromtimestamp(os.path.getmtime(_log)).strftime('%d %b %H:%M'), '-', _what); sys.exit(0)
EMAIL = '--email' in sys.argv               # send the owner a short summary (SES, from autopilot@stockiq.tech; free at this volume)
if '--if-due' in sys.argv:                  # the daily update calls it every day; it runs when the last full check is 7 days old or more
    try:
        w = json.load(open(os.path.join(HERE, 'weekly_check.json')))
        if not w.get('quick') and (datetime.datetime.utcnow() - datetime.datetime.strptime(w['at'], '%Y-%m-%dT%H:%M:%SZ')).days < 7:
            print('full check not due yet'); sys.exit(0)
    except FileNotFoundError:
        pass
OWNER = os.environ.get('REVIEW_ACCOUNT', 'dave@dewit.com.au')
results = []          # (part, name, ok, detail)


def sums_agree(out):
    """Reads live_practice_check.js's output (cards, read-out, market rows) and checks that the figures add up. (ok, what was compared)."""
    money = lambda t: [float(x.replace(',', '')) for x in re.findall(r'\$([\d,]+\.\d\d)', t)]
    try:
        d = json.loads(out[out.index('{\n'):out.rindex('}') + 1]); cards = d['figures']
        rows = json.loads(re.search(r'market menu: (\[.*?\])\n', out).group(1))
        named = lambda w: next(c for c in cards if c.startswith(w))     # by name, not place (31 Oct 2026: the cards' order changed)
        acct, sp, own = money(named('Your account'))[0], money(named('If all in the S'))[0], money(named('Same markets'))[0]
        # the line under the cards (since 31 Oct 2026): "Against the same markets, no AI: ▼ $X (p%) · Against the S&P 500: ▼ $Y (q%) ..."
        said = lambda c, what: (lambda m: (-1 if m.group(1) == '▼' else 1) * float(m.group(2).replace(',', '')))(re.search(re.escape(what) + r': ([▲▼–]) \$([\d,]+\.\d\d)', c))
        read_own = money(d['above'].split('Same markets, no AI')[-1])[0]
        allrow = next(r for r in rows if r.startswith('All markets'))
        res, idx = [(-1 if a == '▼' else 1) * float(b.replace(',', '')) for a, b in re.findall(r'([▲▼]) \$([\d,]+\.\d\d)', allrow)][:2]
        checks = [('card 3 = graph read-out', own, read_own, 0.05), ('the line under the cards says account - S&P', said(d['oneLine'], 'Your account against the S&P 500'), acct - sp, 0.02),
                  ('the line under the cards says account - same markets', said(d['oneLine'], 'Your account against the same markets, no AI'), acct - own, 0.02),
                  ('All row index result = card 3 - $100,000', idx, own - 100000, 5),
                  ('All row result = account - $100,000', res, acct - 100000, 5)]
        bad = [f'{n}: {a:,.2f} vs {b:,.2f}' for n, a, b, tol in checks if abs(a - b) > tol]
        return (not bad, bad or [f'{n} ({a:,.2f})' for n, a, b, tol in checks])
    except Exception as e:
        return False, f'could not read the page: {e}'


def run(cmd, timeout=900, cwd=None, env=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd or HERE, env=dict(os.environ, **(env or {})))
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except subprocess.TimeoutExpired:
        return 99, 'timed out'
    except OSError as e:                      # a program that is not there is a failed step, not a crash of the whole check
        return 98, f'could not start {cmd[0]}: {e}'


def note(part, name, ok, detail=''):
    results.append((part, name, bool(ok), str(detail)[:300]))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ('' if ok else f"   {str(detail)[:200]}"), flush=True)


def suite(name, cmd, timeout=900, env=None):
    code, out = run(cmd, timeout, env=env)
    fails = [l for l in out.splitlines() if l.strip().startswith('FAIL')]
    passed = len([l for l in out.splitlines() if l.strip().startswith('PASS')])
    ok = ('ALL PASS' in out or re.search(r'all (\d+ )?checks passed', out) or re.search(r'\b\d+ passed, 0 failed', out)) and not fails
    note('1. Test suites on the live code', f"{name} ({passed} checks)" if passed else name, ok, '; '.join(fails[:3]) or out.strip().splitlines()[-1:] if not ok else '')


LIVE_FN = lambda f: os.path.join(ROOT, 'lambda-sync', f, 'lambda_function.py')
print('\n== 1. Test suites on the live code', flush=True)
suite('the autopilot function', ['python3', '-W', 'ignore', 'ai_trader_test.py', LIVE_FN('stockiq-ai-trader')], 1500)
suite('the autopilot panel', ['node', 'autopilot_test.js', os.path.join(WEB, 'practice-autopilot.js')])
tmp = tempfile.mkdtemp()
pp = open(os.path.join(WEB, 'practice-portfolio.js')).read().replace('https://5c7pt7qurshld4cwaqyopfxcei0cuurj.lambda-url.us-east-1.on.aws/', '__PRACTICE_API_URL__')
open(os.path.join(tmp, 'pp.js'), 'w').write(pp)          # never the real file: it holds the live storage address (it wrote to the live table once)
suite('the practice portfolio', ['node', 'practice_test.js', os.path.join(tmp, 'pp.js')])
suite('the Admin page', ['node', 'admin_panel_test.js', os.path.join(WEB, 'admin-panel.js')])
suite('the notification bell', ['node', 'autopilot_bell_test.js', os.path.join(WEB, 'autopilot-bell.js')])
suite('the AI chat', ['python3', 'ai_chat_test.py', LIVE_FN('stockiq-ai-chat')])
suite('the trading signals', ['python3', os.path.join(ROOT, 'signals', 'test_signals.py')])
suite('the home page news list', ['node', 'news_sidebar_test.js'])
suite("the stock pages' data dates", ['python3', '-W', 'ignore', 'stock_dates_test.py'])
suite('the payment function (Stripe events, cancelling)', ['python3', 'payments_test.py', LIVE_FN('stockiq-payment-handler')])
code, out = run(['python3', '-W', 'ignore', 'autopilot_plan_check.py', LIVE_FN('stockiq-ai-trader'), os.path.join(WEB, 'practice-autopilot.js'), '60'], 1200)
diff = re.findall(r'differs from the function in: (\d+)', out)
note('1. Test suites on the live code', 'the panel works out the budget, the spread and the check-ins as the function does', diff and all(d == '0' for d in diff), out.strip().splitlines()[-3:])
code, out = run(['python3', 'clarity_check.py'], 600)
note('1. Test suites on the live code', 'the AI autopilot tab and the Admin page read clearly (clarity check)', 'nothing reads badly' in out, out.strip().splitlines()[-4:])
code, out = run(['python3', 'site_audit.py'], 900)
# Problems already understood, with the day they should be gone by: they pass until then, and fail again if still there after it
KNOWN_UNTIL = {'stale-stock-pages': ('2026-10-24', 'BEZ.L and SDR.L (taken over, last traded 1 Oct) and PSKY leave the index by the 21-day rule')}
m = re.search(r'(\d+) problems', out)
probs = re.findall(r'\[problem[^\]]*\] ([a-z-]+):', out)
today = datetime.datetime.utcnow().strftime('%Y-%m-%d')
left = [x for x in probs if not (x in KNOWN_UNTIL and today <= KNOWN_UNTIL[x][0])]
known = [f"{x} (known: {KNOWN_UNTIL[x][1]}, by {KNOWN_UNTIL[x][0]})" for x in probs if x not in left]
note('1. Test suites on the live code', f"the nightly site check's tests ({m.group(0) if m else '?'}{'; ' + '; '.join(known) if known else ''})", m is not None and not left, out.strip().splitlines()[-6:])
code, out = run(['python3', 'lists_check.py'], 300)
note('1. Test suites on the live code', "the screeners' stock lists (page and coordinator alike, no duplicates)", 'FINDINGS: none' in out, out.strip().splitlines()[-4:])
suite('every index the site compares with has daily prices', ['node', 'index_check.js'], 300)
suite("the market panel's two sources give the same figures", ['python3', 'market_sources_check.py'], 300)
suite('the live site as Google sees it: every sitemap page, redirects, robots.txt, the IndexNow key', ['python3', 'seo_crawl.py'], 900)
code, out = run(['python3', 'workers.py'], 600)
bad = [l for l in out.splitlines() if 'DIFFEREN' in l and '(not used)' not in l]      # old groups the site no longer calls are left alone (section 8b)
note('1. Test suites on the live code', 'every share-screener worker runs the one package', code == 0 and not bad, bad[:3])
if not QUICK:
    for name, cmd, env in (('the market panel and live figures', ['node', 'live_market_check.js', 'index.html', 'dashboard.html', 'screener-sp-500.html'], None),
                           ('the live figures flash in the phone\'s slide-in panel', ['node', 'live_market_check.js', 'index.html', 'dashboard.html', 'screener-sp-500.html'], {'PHONE': '1'}),
                           ('the two sliding panels on a phone', ['node', 'mobile_sidebar_check.js', 'index.html', 'dashboard.html', 'analysis.html'], None),
                           ('the header and the room under it', ['node', 'header_room_check.js'], None)):
        code, out = run(cmd, 900, env=env)
        tail = out.strip().splitlines()[-1:] if out.strip() else ['no output']
        note('1. Test suites on the live code', name, ('ALL PASS' in out or re.search(r'all \d+ checks passed', out)) and 'FAIL' not in out, [l for l in out.splitlines() if 'FAIL' in l][:3] or tail)

# ---------------------------------------------------------------- 2. the figures agree with each other
print('\n== 2. The figures agree across the site', flush=True)
try:
    import boto3
    os.environ.setdefault('AWS_PROFILE', 'default'); os.environ.setdefault('AWS_DEFAULT_REGION', 'us-east-1'); os.environ.setdefault('AI_TRADER_USERS', '')
    spec = importlib.util.spec_from_file_location('trader', LIVE_FN('stockiq-ai-trader')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    db = boto3.Session(profile_name='default', region_name='us-east-1').resource('dynamodb')
    rec = m.load_item(OWNER)
    item = db.Table('stockiq-paper-portfolios').get_item(Key={'userId': OWNER}).get('Item')
    pf = json.loads(item['data'])
    now = datetime.datetime.utcnow()
    goal = m.goal_standing(rec, pf, now, m.fetch_quote)
    # the Practice portfolio's own sums (the page's script, run here on the same portfolio and live prices)
    js = r"""
const pp = require(process.argv[2]); const PRICE = 'https://dohdeb4vpu67fa2tq3ax56ls4i0rshvm.lambda-url.us-east-1.on.aws/?symbol=';
(async () => { const state = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8')); const syms = new Set(['SPY']);
  [...state.holdings, ...state.closed].forEach(h => { syms.add(h.symbol); const fx = pp.fxFor(h.currency || 'USD'); if (fx.symbol) syms.add(fx.symbol); });
  const quotes = {}; await Promise.all([...syms].map(async s => { try { const j = await (await fetch(PRICE + encodeURIComponent(s) + (s === 'SPY' ? '&range=1y' : ''))).json();   /* the fund needs prices back to the start: a month was enough until the account passed 30 days (12 Nov 2026) */ const r = j.chart.result[0], mm = r.meta;
    quotes[s] = { price: mm.regularMarketPrice, currency: mm.currency, time: mm.regularMarketTime, series: pp.seriesOf(r, s) }; } catch (e) {} }));
  const s = pp.summarize(state, quotes), vs = pp.versusStart(state, quotes, Date.now()), d = pp.versusDays(state, quotes, Date.now());
  console.log(JSON.stringify({ account: s.accountValue, fund: vs && vs.value, days: d && d.days })); })();"""
    open(os.path.join(tmp, 'sums.js'), 'w').write(js); open(os.path.join(tmp, 'pf.json'), 'w').write(json.dumps(pf))
    shutil.copy(os.path.join(WEB, 'practice-portfolio.js'), os.path.join(tmp, 'ppreal.js'))   # read only: nothing in it is called that writes
    code, out = run(['node', os.path.join(tmp, 'sums.js'), os.path.join(tmp, 'ppreal.js'), os.path.join(tmp, 'pf.json')], 300)
    page = json.loads(out.strip().splitlines()[-1]) if code == 0 and out.strip() else {}
    gap = abs(num := (page.get('account') or 0) - goal['value'])
    note('2. The figures agree across the site', f"the account value: the Admin page's ${goal['value']:,.0f} and the Practice portfolio tab's ${page.get('account', 0):,.0f} (prices a few seconds apart)", page and gap < max(60, 0.001 * goal['value']), f"apart by ${gap:,.2f}")
    fund_fn = m.fund_since_start(pf, goal['value'], now)
    note('2. The figures agree across the site', 'the S&P 500 fund since the start: the weekly review and the graph agree', fund_fn and page.get('fund') and abs(fund_fn[0] - page['fund']) < 25, (fund_fn and round(fund_fn[0]), page.get('fund')))
    held_ai = [h for h in pf['holdings'] if h.get('by') == 'ai' and h.get('screener') != 'themes']
    opened = rec['state'].get('open') or {}
    missing = [h['label'] for h in held_ai if h['id'] not in opened]
    note('2. The figures agree across the site', f"every holding of the autopilot ({len(held_ai)}) has its remembered buy (the plan and the record need it)", not missing, missing[:5])
    stale = [k for k in opened if k not in {h['id'] for h in pf['holdings']}]
    note('2. The figures agree across the site', 'no remembered buy is left for a holding already sold', len(stale) <= 2, stale[:5])
    money = m.money_of(pf)
    note('2. The figures agree across the site', f"the budget (${rec['settings']['budgetUsd']:,.0f}) is within the practice money it can reach (${money['reach']:,.0f})", rec['settings']['budgetUsd'] <= money['reach'] + 1, money)
    hist = rec.get('history') or []
    real = m.num(rec['state'].get('realizedUsd')); summed = sum(m.num(t.get('usd')) for t in hist)
    note('2. The figures agree across the site', f"the autopilot's results so far: its running total (${real:,.2f}) and its finished trades added up (${summed:,.2f})", abs(real - summed) < 5 or len(hist) >= 300, f"apart by ${abs(real - summed):,.2f} (the themes part's sales are in the total, not the list: {len((rec['state'].get('themes') or {}).get('trades') or [])})")
    diary = db.Table('stockiq-ai-trader-journal')
    from boto3.dynamodb.conditions import Key
    rows, kw = 0, {'KeyConditionExpression': Key('userId').eq(OWNER), 'ProjectionExpression': 'kind'}
    while True:
        r = diary.query(**kw); rows += sum(1 for x in r['Items'] if x.get('kind') == 'trade')
        if 'LastEvaluatedKey' not in r: break
        kw['ExclusiveStartKey'] = r['LastEvaluatedKey']
    note('2. The figures agree across the site', f"the diary holds every finished trade ({rows} written, {len(hist)} in the record)", rows >= len(hist), (rows, len(hist)))
    admin = m.load_admin(); u = admin.get('usage') or {}
    if u.get('costStockiq') is not None and u.get('cost') is not None:
        parts = u['costStockiq'] + u.get('costExplorer', 0) + u.get('costOther', 0)
        note('2. The figures agree across the site', f"the bill on the Admin page adds up (${u['cost']:.2f} = StockIQ ${u['costStockiq'] + u.get('costExplorer', 0):.2f} + other ${u.get('costOther', 0):.2f})", abs(parts - u['cost']) < 0.05, parts)
        # the owner's rule (17 Oct 2026): under $1 a month, $1.50 at most in a heavy month. Over $1 is a note in the daily check
        # (cost_check.py, session_start); only over $1.50, spent or forecast, fails here (30 Oct 2026: it failed at $1.41, inside the rule)
        note('2. The figures agree across the site', f"StockIQ's running cost within the cost rule (${u['costStockiq']:.2f} this month, forecast ${u.get('costStockiqForecast') or 0:.2f}: under $1 a month, at most $1.50 in a heavy month)",
             u['costStockiq'] < 1.5 and (u.get('costStockiqForecast') or 0) < 1.5, u.get('costStockiqForecast'))
    if u.get('forecast'):
        note('2. The figures agree across the site', f"Lambda calls on course for {u['forecast']:,} of the free 1,000,000", u['forecast'] < 900000, u['forecast'])
    smap = open(os.path.join(WEB, 'sitemap.xml')).read(); listed = [l.strip() for l in open(os.path.join(ROOT, 'indexable_stocks.txt')) if l.strip()]
    in_map = len(re.findall(r'/stocks/[^<]+\.html', smap))
    note('2. The figures agree across the site', f"the sitemap lists every indexed stock page ({in_map} in it, {len(listed)} indexed)", abs(in_map - len(listed)) <= 2, (in_map, len(listed)))
    overdue = overdue_trials()
    note('2. The figures agree across the site', 'every improvement on trial past its decision day has been decided (the Improvements tab stays true)', not overdue, overdue)
    h = admin.get('health') or {}
    note('2. The figures agree across the site', 'the autopilot\'s last scheduled run reported no failed check-in', h and not h.get('failed'), h)
except Exception as e:
    note('2. The figures agree across the site', 'the consistency checks themselves ran', False, f"{type(e).__name__}: {e}")

# ---------------------------------------------------------------- 3. real buttons, every one (19 Oct 2026, the owner: "make sure its thorough")
if not QUICK:
    from concurrent.futures import ThreadPoolExecutor
    print('\n== 3. Analysis buttons, end to end: six screeners in turn, and the report, signals and crypto buttons (real worker calls; nothing saved)', flush=True)
    keys = sorted(set(re.findall(r"'(\d-[a-z0-9]+)':\s*\{", open(os.path.join(WEB, 'screeners.js')).read())))
    names = dict(re.findall(r"'(\d-[a-z0-9]+)':\s*\{\s*name:\s*'([^']+)'", open(os.path.join(WEB, 'screeners.js')).read()))
    # Six share screeners a run, in turn (the owner: "you probably don't need to check every screener"), so every one is pressed about
    # every five weeks: data changes (a takeover, an index review, the price source) can break a screener without any code changing.
    # ROTATE_ALL=1 presses all of them.
    if os.environ.get('ROTATE_ALL') != '1':
        week = datetime.datetime.utcnow().isocalendar()[1]; per = 6; rounds = (len(keys) + per - 1) // per
        start = (week % rounds) * per; keys = keys[start:start + per]
    buttons = [(k.split('-')[0], k.split('-', 1)[1], names.get(k, k), True) for k in keys]
    buttons += [('1', 'custom', 'the single-stock report (AAPL, KO)', False), ('2', 'custom', 'live trading signals', False), ('2', 'auto', 'auto-detect signals', False),
                ('7', 'coinspot', 'the crypto screener', True), ('72', 'single', 'single coin analysis (BTC)', False)]
    def press(b):
        opt, sub, name, top10 = b
        d = tempfile.mkdtemp(dir=tmp)
        code, out = run(['node', os.path.join(HERE, 'page_run.js'), opt, sub], 900, cwd=d)
        try: sm = json.loads([l for l in out.splitlines() if l.startswith('{')][-1])
        except Exception: sm = {}
        ok = bool(sm) and not sm.get('error') and not sm.get('flags') and (not top10 or (sm.get('trackerSymbols') or 0) >= 10)
        return name, ok, ({k: sm.get(k) for k in ('error', 'flags', 'trackerSymbols', 'secs')} if sm else out[-200:]), top10
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name, ok, detail, top10 in pool.map(press, buttons):
            note('3. Every analysis button', f"{name}: runs, no error, no raw codes or 'undefined'" + (', the 🎯 tracker reads its top 10' if top10 else ''), ok, detail)
    print('\n== 4. The background run, the visitors\' limits, and your live pages (read-only)', flush=True)
    code, out = run(['python3', os.path.join(HERE, 'run_all.py'), '3-8', '5-dax40', '5-nikkei225', '4-200'], 1800, cwd=tmp, env={'AWS_DEFAULT_REGION': 'us-east-1'})
    for line in out.splitlines():
        if re.match(r'^[0-9]-[a-z0-9]+ \{', line):
            key, js = line.split(' ', 1); r = json.loads(js)
            ok = r.get('status') == 200 and not r.get('error') and not r.get('failed_workers') and r.get('saved_report') and (r.get('results') or 0) >= 0.9 * (r.get('listed') or 1)
            label = names.get(key) or names.get('5-' + key.split('-', 1)[1]) or names.get('4-' + key.split('-', 1)[1]) or key   # the coordinator's keys differ from the page's for ASX and FTSE
            note('4. Background run and visitors', f"\"Run in Background\" for {label} (the dashboard's path): every worker answers, the report is formed ({r.get('results')} of {r.get('listed')})", ok, r)
    code, out = run(['node', os.path.join(HERE, 'anon_run.js'), '3', '8'], 600, cwd=tmp)
    note('4. Background run and visitors', 'a visitor who is not signed in gets their one free analysis', 'result=true' in out, out.strip().splitlines()[-3:])
    code, out = run(['node', os.path.join(HERE, 'anon_run.js'), '3', '8'], 600, cwd=tmp, env={'USED': '1'})
    note('4. Background run and visitors', 'and after it is used, is sent to sign up before anything runs', 'result=false' in out and 'signup' in out, out.strip().splitlines()[-3:])
    # 25 Oct 2026, the owner on his phone: a new mobile-data address gave a second free analysis
    code, out = run(['node', os.path.join(HERE, 'anon_run.js'), '3', '8'], 900, cwd=tmp, env={'RUNS': '2', 'NEW_IP': '1'})
    note('4. Background run and visitors', 'and a phone whose address changes after the free analysis still gets only one (the second is sent to sign up)', out.count('RESULT displayed') == 1 and 'signup' in out, out.strip().splitlines()[-4:])
    code, out = run(['node', os.path.join(HERE, 'trial_run.js'), '3', '8'], 600, cwd=tmp, env={'TRIAL': '1'})
    note('4. Background run and visitors', 'a visitor on the free trial gets a result', 'result=true' in out, out.strip().splitlines()[-3:])
    code, out = run(['node', os.path.join(HERE, 'trial_run.js'), '3', '8'], 600, cwd=tmp, env={'TRIAL': '1', 'USED': '5'})
    note('4. Background run and visitors', "and with the day's 5 used, is sent to the plans before anything runs", 'result=false' in out, out.strip().splitlines()[-3:])
    code, out = run(['node', 'visitor_bar_check.js'], 1500)
    note('4. Background run and visitors', 'the usage chip and the sign-up buttons, for every kind of visitor, at four widths', ('ALL PASS' in out or re.search(r'all \d+ checks passed', out)) and 'FAIL' not in out, [l for l in out.splitlines() if 'FAIL' in l][:3] or out.strip().splitlines()[-1:])
    code, out = run(['node', 'pricing_link_check.js'], 300)
    note('4. Background run and visitors', "the home page's \"View Pricing Plans\" lands on the plans, clear of the header", code == 0 and 'FAIL' not in out, out.strip().splitlines()[-2:])
    code, out = run(['node', 'autorun_check.js'], 120)
    note('4. Background run and visitors', 'a link that starts a report (from a daily page or the dashboard) starts it within a second of the page opening and asks for it once', code == 0 and 'PASS' in out, out.strip().splitlines()[-2:])
    code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER})
    note('4. Background run and visitors', 'your Practice portfolio tab, opened as your account (read-only): it draws, with your holdings', '"shown": true' in out and 'Holding (' in out and 'Error' not in out, out.strip().splitlines()[-3:])
    # the graph's view buttons move nothing (24 Oct 2026, the owner: "when i click your own buys or AI autopilot ... things move alot")
    try:
        import ast
        src = open(os.path.join(os.path.dirname(HERE), 'lambda-sync', 'stockiq-ai-trader', 'lambda_function.py')).read()
        i = src.index('SCREENERS = {'); j = src.index('\n}\n', i) + 2
        scr = {k: {'name': v[0], 'kind': v[3], 'group': v[5]} for k, v in ast.literal_eval(src[i + len('SCREENERS = '):j]).items()}
        mk = os.path.join(tempfile.gettempdir(), 'stockiq-screeners.json'); json.dump(scr, open(mk, 'w'))
        code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'WIDTH': '1100', 'MOVES': '1', 'MARKETS': mk, 'SHOT': os.path.join(tempfile.gettempdir(), 'stockiq-moves.png')})
        spots = {re.sub(r'^moves \w+: ', '', l) for l in out.splitlines() if l.startswith('moves ')}
        note('4. Background run and visitors', "the Practice portfolio graph: pressing All markets, Your own buys and AI autopilot moves nothing (1100 wide)", len(spots) == 1, sorted(spots)[:3] or out.strip().splitlines()[-2:])
        # the market list reopens on the market chosen, not at its top (26 Oct 2026, the owner)
        code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'MARKETS': mk, 'MARKET': 'last', 'REOPEN': '1'})
        line = next((l for l in out.splitlines() if l.startswith('reopen: ')), out.strip().splitlines()[-1:] or ['no answer'])
        note('4. Background run and visitors', "the Practice portfolio's market list opens again on the market chosen, not at its top", 'reopen: PASS' in out, line)
        # the sums agree (30 Oct 2026, the owner: "how do you confirm math checks out"): the three cards, the graph's read-out and the
        # All markets row are one set of figures read off the live page; each difference a card states must be the difference of its figures
        code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'MARKETS': mk, 'MARKET_OPEN': '1'})
        ok, why = sums_agree(out)
        note('4. Background run and visitors', "the Practice portfolio's sums agree: the three cards, the graph's read-out and the All markets row", ok, why)
    except Exception as e:
        note('4. Background run and visitors', "the Practice portfolio graph: pressing its view buttons moves nothing", False, str(e)[:200])
    # each view button draws the S&P 500 fund beside it: the whole account, your own buys, the autopilot's (26 Oct 2026, the owner)
    code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'WIDTH': '1100', 'VIEWS': '1', 'SHOT': os.path.join(tempfile.gettempdir(), 'stockiq-views.png')})
    lines = [l for l in out.splitlines() if l.startswith('view ')]
    note('4. Background run and visitors', "the Practice portfolio graph: All markets, Your own buys and AI autopilot each draw their own-markets line beside them", len(lines) == 3 and all('gold line drawn' in l for l in lines), [l[:110] for l in lines] or out.strip().splitlines()[-2:])
    # hold and drag across the graph measures the stretch, by mouse and by finger; letting go clears it (26 Oct 2026, the owner)
    code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'WIDTH': '390', 'DRAG': '1', 'TOUCH': '1', 'SHOT': os.path.join(tempfile.gettempdir(), 'stockiq-drag.png')})
    lines = [l for l in out.splitlines() if l.split(':')[0] in ('drag', 'released', 'finger drag', 'finger released')]
    ok = all(any(l.startswith(w) for l in lines) for w in ('drag: band shown', 'released: no band', 'finger drag: band shown', 'finger released: no band'))
    note('4. Background run and visitors', "the Practice portfolio graph: holding and dragging (mouse or finger) measures the stretch against the S&P 500, and letting go clears it", ok, [l[:120] for l in lines] or out.strip().splitlines()[-2:])
    # the home page's search shows a share's latest news (26 Oct 2026, the owner)
    code, out = run(['node', 'search_news_check.js'], 300)
    note('4. Background run and visitors', "the home page's search boxes show a picked share's latest news (desktop and phone), and nothing for a share without a page", code == 0 and 'ALL PASS' in out, [l for l in out.splitlines() if l.startswith('FAIL')][:3] or out.strip().splitlines()[-1:])
    # every public page fits a phone (24 Oct 2026, the owner: "make sure mobile version of the site is good too")
    for size in ('390x844', '360x740'):
        code, out = run(['node', 'phone_check.js'], 600, env={'SIZE': size})
        note('4. Background run and visitors', f"every public page fits a {size.split('x')[0]}px phone (no sideways scroll, nothing cut off at the edge)", code == 0 and 'ALL PASS' in out, [l for l in out.splitlines() if l.startswith('FAIL')][:4] or out.strip().splitlines()[-1:])
    # every fold of the Practice portfolio stays open when the tab is drawn again (24 Oct 2026, the owner: "Show the figures" closed at the refresh)
    code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'FOLDS': '1', 'SHOT': os.path.join(tempfile.gettempdir(), 'stockiq-folds.png')})
    line = next((l for l in out.splitlines() if l.startswith('folds: ')), '')
    note('4. Background run and visitors', "the Practice portfolio's folds stay open through a refresh (the breakdown, the figures, the sold list)", 'closed after the redraw: none' in line and 'pp-figs' in line, line or out.strip().splitlines()[-2:])
    # how long "Prices as of" takes to show (23 Oct 2026: the owner waited about 15 seconds; six requests instead of 60 made it about 3)
    code, out = run(['node', 'live_practice_check.js'], 300, env={'REAL_USER': OWNER, 'TIME': '1'})
    secs = re.search(r'second visit: .*? after ([\d.]+) s', out)
    note('4. Background run and visitors', 'your Practice portfolio shows its prices within 6 seconds on a return visit (read-only, timed)', bool(secs) and float(secs.group(1)) <= 6, out.strip().splitlines()[-2:])
    code, out = run(['node', 'live_bell_check.js', 'index.html'], 300, env={'REAL_USER': OWNER, 'PASS_GET': '1'})
    note('4. Background run and visitors', 'the notification bell on the home page, as your account (read-only): one list, no errors', 'ONE LIST' in out and '"errors":[]' in out, out.strip().splitlines()[-2:])
    log = os.path.expanduser('~/stockiq-daily.log')
    if os.path.exists(log):
        t = open(log, errors='replace').read(); age = (datetime.datetime.now().timestamp() - os.path.getmtime(log)) / 86400
        # the reason shown is the real one (24 Oct 2026: it quoted three harmless "Cookie/crumb fetch failed" lines, not the crash);
        # a failure a session has fixed is acknowledged against that very log (its time), so the alarm clears until the next run:
        #   python3 check-tools/weekly_check.py --ack-daily "<what was done>"
        bad = [l for l in t.splitlines() if re.search(r'Traceback|Error:|could not rebase|push failed', l) and 'crumb' not in l][:3]
        # a push that failed and that the next run repeated is not a fault (20 Nov 2026, Admin #31): when neither repository is ahead of GitHub now, it is not listed
        if bad and all('push failed' in l for l in bad):
            try:
                ahead = any('ahead' in subprocess.run(['git', '-C', r, 'status', '-sb'], capture_output=True, text=True).stdout.splitlines()[0] for r in ('/Users/dave/VSCODE/stockiq', '/Users/dave/VSCODE/website'))
            except Exception:
                ahead = True
            if not ahead:
                bad = []
        ack_p = os.path.join(HERE, 'reviews', 'weekly', 'daily_ack.json')
        ack = json.load(open(ack_p)) if os.path.exists(ack_p) else {}
        acked = bool(bad) and ack.get('log_mtime') == round(os.path.getmtime(log))
        clean = 'All done' in t and (not bad or acked) and age < 3
        note('4. Background run and visitors', f"the last daily update finished cleanly ({age:.0f} day{'' if round(age) == 1 else 's'} ago)" + (f"; its failure was fixed by a session: {ack.get('what', '')}" if acked else ''),
             clean, bad or f'{age:.1f} days old')

shutil.rmtree(tmp, ignore_errors=True)
passed, total = sum(1 for r in results if r[2]), len(results)
# Which of the 44 parts of the site (site_parts.json) the checks cover; the rest need a person (a real login, payments, judgement)
COVER = [('the autopilot function', 'ap-buying ap-selling ap-learning ap-status ap-switches'), ('the autopilot panel', 'ap-status ap-settings ap-screeners ap-switches ap-activity ap-doing'),
         ('the practice portfolio', 'pp-top pp-graph pp-holdings'), ('the Admin page', 'admin'), ('notification bell', 'bell'), ('the AI chat', 'chat'),
         ('trading signals', 'signals'), ('auto-detect signals', 'signals'), ('news list', 'news'), ('the panel works out', 'ap-settings ap-screeners'),
         ('read clearly', 'ap-activity ap-doing admin'), ("site check's tests", 'stock-pages seo guides about-faq legal home-hero home-features home-email'),
         ("stock lists", 'stock-lists'), ('market panel', 'home-widgets'), ('sliding panels', 'phone'), ('the header', 'phone'), ('account value', 'pp-top admin'),
         ('S&P 500 fund since', 'pp-graph'), ('remembered buy', 'pp-holdings'), ('running total', 'ap-doing'), ('diary', 'ap-learning'), ('bill', 'costs'),
         ('cost rule', 'costs'), ('Lambda calls', 'costs'), ('sitemap', 'seo'), ('decision day', 'admin'), ('scheduled run', 'ap-status'),
         ('single-stock report', 'report presets'), ('crypto screener', 'crypto'), ('single coin', 'crypto'), ('tracker reads', 'tracker'),
         ('Run in Background', 'reports-tab'), ('free analysis', 'usage-chip'), ('free trial', 'usage-chip'), ('usage chip', 'usage-chip phone'),
         ('Pricing Plans', 'home-pricing plans'), ('Practice portfolio tab, opened', 'pp-top pp-holdings'), ('daily update', 'daily-run')]
REGION = {'us': '3-', 'europe': 'ftse100 dax40 cac40 aex ftsemib ibex35 smi sx5e omx30', 'apac': '5-50 5-100 5-200 5-300 nikkei225 hangseng sensex kospi200 sti csi300 tw50 nzx50', 'americas': 'tsx60 bovespa ipc'}
parts = {x['id']: x['part'] for x in json.load(open(os.path.join(HERE, 'site_parts.json')))['parts']}
covered = set()
for p_, name, ok, d in results:
    for key, ids in COVER:
        if key in name: covered.update(ids.split())
    if p_.startswith('3.') and 'tracker' in name: covered.add('tracker')
covered.update(f"screeners-{r}" for r in REGION if any(n for p_, n, ok, d in results if p_.startswith('3.')))
covered &= set(parts)
uncovered = [parts[k] for k in parts if k not in covered]
at = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
lines = [f"FULL CHECK OF THE SITE, {at[:10]} ({'quick' if QUICK else 'everything'}): {passed} of {total} passed", f"It covers {len(covered)} of the {len(parts)} parts of the site. Left to a person: " + '; '.join(uncovered) + '.', '']
for part in sorted({r[0] for r in results}):
    lines.append(part)
    lines += [f"  {'PASS' if ok else 'FAIL'}  {name}" + ('' if ok else f"\n        {detail}") for p, name, ok, detail in results if p == part]
    lines.append('')
os.makedirs(os.path.join(HERE, 'reviews', 'weekly'), exist_ok=True)
open(os.path.join(HERE, 'reviews', 'weekly', f"check-{at[:10]}.txt"), 'w').write('\n'.join(lines))
json.dump({'at': at, 'quick': QUICK, 'passed': passed, 'total': total, 'covered': len(covered), 'parts': len(parts), 'uncovered': uncovered,
           'items': [{'part': p, 'name': n, 'ok': ok} for p, n, ok, d in results], 'failed': [{'part': p, 'name': n, 'detail': d} for p, n, ok, d in results if not ok]},
          open(os.path.join(HERE, 'weekly_check.json'), 'w'), indent=1)
print('\n' + lines[0])
if not QUICK:
    run(['python3', os.path.join(HERE, 'admin.py'), 'weekly'], 300)
if EMAIL:
    try:
        import boto3
        failed = [f"- {p}: {n}" for p, n, ok, d in results if not ok]
        body = (('What failed (a session fixes these first):\n' + '\n'.join(failed) + '\n\n' if failed else 'Everything passed.\n\n')
                + '\n'.join(lines) + '\nThe Admin page shows the same list under "Full check of the site".\n\nStockIQ')
        boto3.Session(profile_name='default', region_name='us-east-1').client('ses').send_email(
            Source='StockIQ <autopilot@stockiq.tech>', Destination={'ToAddresses': [OWNER]},
            Message={'Subject': {'Data': f"StockIQ full check: {'all ' + str(total) + ' passed' if passed == total else str(total - passed) + ' of ' + str(total) + ' failed'}"},
                     'Body': {'Text': {'Data': body}}})
        print('emailed the owner')
    except Exception as e:
        print(f'email not sent: {type(e).__name__}')
