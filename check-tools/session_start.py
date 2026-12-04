#!/usr/bin/env python3
"""The first command of every session (17 Oct 2026; the owner: "i don't want to keep having to ask things, you should be active
in this as well"). Read-only. It gathers what a session must know before it says anything, and ends with a list of FINDINGS:
everything that is off, due or waiting, so that the session acts on it instead of waiting to be told.

    python3 check-tools/session_start.py

What it looks at:
  1. the result: the practice account at the latest prices, against the same $100,000 in an S&P 500 fund, and the month's goal
  2. the Admin page: what the owner said yes to (for this session), what waits for his answer, how the scheduled runs went,
     this month's AWS bill and Lambda calls
  3. the weekly review: due when the newest file in check-tools/reviews/ is 7 days old or more
  4. faults: error lines in the logs of the functions that matter (48 hours), the daily deploy's log
  5. drift: each function that matters, live against its mirror in lambda-sync/; the site's key files, live against local
  6. both repositories: uncommitted files, commits not pushed, staging folders left over
  7. the improvements list: what the notes say is due (site-overview.md, "Improvements to come")
Never prints an account's address. Costs: a few reads, and the price function for the holdings (no Cost Explorer question:
the Admin page's figure is read).
"""
import os, sys, json, glob, time, hashlib, subprocess, importlib.util, datetime, urllib.request, zipfile, io, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); WEB = os.path.join(os.path.dirname(ROOT), 'website')
os.environ.setdefault('AWS_DEFAULT_REGION', 'us-east-1'); os.environ.setdefault('AWS_PROFILE', 'default')
import boto3
findings, now = [], datetime.datetime.utcnow()
def finding(text): findings.append(text)
def head(t): print(f'\n== {t}')
def sh(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True).stdout.strip()

spec = importlib.util.spec_from_file_location('trader', os.path.join(ROOT, 'lambda-sync', 'stockiq-ai-trader', 'lambda_function.py'))
m = importlib.util.module_from_spec(spec)
with open(os.devnull, 'w') as quiet:
    _o = sys.stdout; sys.stdout = quiet
    try: spec.loader.exec_module(m)
    finally: sys.stdout = _o
db = boto3.resource('dynamodb')

# 1. the result
head('1. The result (fake money)')
owner = [u for u in (os.environ.get('AI_TRADER_OWNER') or '').split(',') if u]
rows = db.Table('stockiq-ai-trader').scan(ProjectionExpression='userId, enabled').get('Items', [])
on = [r['userId'] for r in rows if r.get('enabled') and not r['userId'].startswith('_')]
for uid in (owner or on)[:3]:
    rec = m.load_item(uid); item = db.Table('stockiq-paper-portfolios').get_item(Key={'userId': uid}).get('Item')
    pf = json.loads(item['data']) if item else m.new_portfolio(now)
    g = m.goal_standing(rec, pf, now, m.fetch_quote); vs = m.fund_since_start(pf, g['value'], now)
    print(f"  account ${g['value']:,.2f} ({g['value'] - 100000:+,.2f} since the start)" + (f"; the same $100,000 in an S&P 500 fund ${vs[0]:,.2f}: {'ahead' if vs[1] >= 0 else 'BEHIND'} by ${abs(vs[1]):,.2f}" if vs else ''))
    print(f"  {g['name']} (due {g['due']}, {g['daysLeft']} days left): {g['trades']} of {g['tradesGoal']} trades; this month {g['avg']:+.2f}% a trade "
          f"(probably between {g['avg'] - 2 * g['se']:+.2f}% and {g['avg'] + 2 * g['se']:+.2f}%, {g['n']} trades) against above {g['avgGoal']:+.1f}%; account target ${g['valueGoal']:,.0f}")
    hist = rec.get('history') or []
    up = sum(t['usd'] for t in hist if isinstance(t.get('usd'), (int, float)) and t['usd'] > 0); down = -sum(t['usd'] for t in hist if isinstance(t.get('usd'), (int, float)) and t['usd'] <= 0)
    shr = [t for t in hist if not str(t.get('symbol', '')).endswith('-USD')]
    sup = sum(t['usd'] for t in shr if isinstance(t.get('usd'), (int, float)) and t['usd'] > 0); sdn = -sum(t['usd'] for t in shr if isinstance(t.get('usd'), (int, float)) and t['usd'] <= 0)
    if up + down > 0:   # the owner's standing target (19 Oct 2026): gains 70% or more of the money moved, in dollars
        print(f"  gains as a share of the money moved: {100 * up / (up + down):.0f}% in all, {100 * sup / (sup + sdn) if sup + sdn else 0:.0f}% for shares (target 70% or more; $7 made for every $3 lost)")
    if vs and vs[1] < 0: finding(f"BEHIND THE S&P 500 FUND by ${abs(vs[1]):,.0f}: say so first, find which groups lost, bring changes")
    # what the owner sees in "Needs you" (23 Oct 2026: it showed two warnings in a row that were not true): each is a finding, to be
    # checked against the figures before anything else, and the check is taught whatever was wrong
    try:
        for n in m.needs(rec, pf, now):
            finding(f"NEEDS YOU on the owner's autopilot tab ({n['kind']}): \"{n['text'][:160]}\" - is it true? check it against the figures; if not, fix needs() and add a test")
    except Exception as e:
        finding(f'needs() could not be worked out: {type(e).__name__}: {e}')
    if g['n'] >= 30 and g['avg'] + 2 * g['se'] < 0: finding(f"finished trades clearly losing this month ({g['avg']:+.2f}% a trade over {g['n']}): which groups? what changes?")
    if g['daysLeft'] <= 10 and not g['met']: finding(f"{g['name']} due in {g['daysLeft']} days and not met")
    print(f"  settings: level {rec['settings'].get('risk')}, holdings {rec['settings'].get('holdings')}, every {rec['settings'].get('everyHours')} h, keeps up to {rec['settings'].get('maxHoldDays')} days, "
          f"AI review sales {'on' if rec['settings'].get('aiSell') else 'off'}, {len(rec['settings'].get('screeners', []))} screeners; open trials: order {rec['state'].get('order', {}).get('mode')}, patient {'on' if m.PATIENT else 'off'}")

    if hasattr(m, 'theme_review_lines'):
        for l in m.theme_review_lines(rec, pf, now, m.fetch_quote): print('  ' + l)
        th = rec['state'].get('themes') or {}
        if m.themes_on(rec['settings']) and th.get('last') and (now - m.parse_time(th['last'])).days > m.THEME_EVERY_DAYS + 3:
            finding(f"the themes part's monthly change is overdue (last {th['last'][:10]}): look at the function's log")


# 1c. the account against the market, day by day (19 Oct 2026, the owner: whether it does well on the days the market falls is
# "something AI thinks about"): the dashboard's own sums, against an S&P 500 fund and an all-world fund
head('1c. Against the market, day by day (the graph\'s own sums)')
try:
    out = subprocess.run(['node', os.path.join(HERE, 'versus_market.js'), on[0]], capture_output=True, text=True, timeout=180).stdout if on else ''
    print('\n'.join('  ' + l for l in out.strip().splitlines()[-9:]) or '  not worked out')
except Exception as e:
    print(f'  not worked out ({type(e).__name__}): node check-tools/versus_market.js <account>')

# 1d. the full check of the site (weekly_check.py), every 7 days or more (19 Oct 2026, the owner)
try:
    w = json.load(open(os.path.join(HERE, 'weekly_check.json')))
    wage = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.strptime(w['at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)).days
    print(f"\n== 1d. The full check of the site\n  last {w['at'][:10]} ({wage} days ago){' (quick)' if w.get('quick') else ''}: {w['passed']} of {w['total']} passed")
    for f in w.get('failed', []): finding(f"full check: {f['name']}: {f['detail'][:120]}")
    if wage >= 7: finding('the full check of the site is 7 days old or more: python3 check-tools/weekly_check.py (about 15 minutes), then read a tab with clarity_check.py --keep and tell the owner in plain words what was checked')
except FileNotFoundError:
    finding('the full check of the site has never run: python3 check-tools/weekly_check.py')
# a run that crashed under the Mac's scheduler leaves a Traceback in its log and no result (6 Nov 2026, Admin #21)
try:
    _wl = os.path.expanduser('~/stockiq-weekly-check.log'); _t = open(_wl, errors='replace').read()
    if 'Traceback' in _t and os.path.getmtime(_wl) > os.path.getmtime(os.path.join(HERE, 'weekly_check.json')):
        _l = [l for l in _t.splitlines() if l.strip()][-1]
        finding(f'the last automatic full check CRASHED before writing a result ({_l[:150]}): see ~/stockiq-weekly-check.log')
    # a log that stops with no result and no Traceback: the run was stopped from outside (2 Dec 2026, Admin #51: the scheduler ended it
    # with the daily job; the log stopped at its first heading for 10 days)
    elif ('== 1.' in _t and '== 4.' not in _t and os.path.getmtime(_wl) > os.path.getmtime(os.path.join(HERE, 'weekly_check.json'))
          and time.time() - os.path.getmtime(_wl) > 3600):
        finding('the last automatic full check STOPPED part way, with no error and no result (stopped from outside?): see ~/stockiq-weekly-check.log')
except OSError:
    pass

# 1b. the nightly site check (site_audit.py, run by the daily deploy): its problems are findings
head('1b. The nightly site check')
try:
    aud = json.load(open(os.path.join(HERE, 'audit', 'latest.json')))
    age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.strptime(aud['at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)).total_seconds() / 3600
    print(f"  last {aud['at']} ({age:.0f} h ago): {aud['problems']} problems, {aud['ideas']} ideas, {aud.get('new', 0)} new")
    for f in aud['findings']:
        if f['level'] == 'problem': finding(f"site check: {f['text']}" + (f" ({f['where']})" if f['where'] else ''))
    if age > 36: finding('the nightly site check has not run for over a day and a half: look at the daily deploy')
except Exception as e:
    print(f'  not read ({type(e).__name__}): python3 check-tools/site_audit.py')

# 2. the Admin page
head('2. The Admin page')
admin = m.load_admin()
yes = [p for p in admin['proposals'] if p['status'] == 'yes']; waiting = [p for p in admin['proposals'] if p['status'] == 'open']
for p in yes: finding(f"the owner said YES on the Admin page, for a session: #{p['id']} {p['title']} (do it, then: python3 check-tools/admin.py done {p['id']} \"...\")")
print(f"  waiting for his answer: {len(waiting)}" + ''.join(f"\n    #{p['id']} {p['title']}" for p in waiting))
h, u = admin.get('health') or {}, admin.get('usage') or {}
print(f"  last scheduled run {h.get('at')}: {h.get('ran')} of {h.get('on')} checked in, {h.get('failed', 0)} failed")
if not h or (now - (m.parse_time(h.get('at')) or now)).total_seconds() > 75 * 60: finding('the scheduled run has not reported for more than 75 minutes: is the schedule enabled?')
if h.get('failed'): finding(f"{h['failed']} check-in(s) stopped on an error at the last scheduled run")
if u:
    print(f"  AWS this month (read {u.get('at')}): bill ${u.get('cost', '?')}, Lambda calls {u.get('calls', '?'):,} of {u.get('free', 1000000):,} free, on course for {u.get('forecast') or '?'}, yesterday {u.get('yesterday')}")
    # The bill split by account and service, from CloudWatch's billing figures (free, unlike Cost Explorer). The Cost Explorer
    # charge of October 2026 ($2.65: the session's own test runs of 17 Oct, stopped that evening) is known and is not counted
    # against the running cost; any Cost Explorer charge beyond it is a finding of its own.
    KNOWN_CE = {'2026-10': 2.65}
    try:
        cw = boto3.Session(profile_name='default', region_name='us-east-1').client('cloudwatch')
        parts, stamps = {}, []
        for mt in cw.list_metrics(Namespace='AWS/Billing', MetricName='EstimatedCharges')['Metrics']:
            dd = {x['Name']: x['Value'] for x in mt['Dimensions']}
            if dd.get('LinkedAccount') != '114366766218' or 'ServiceName' not in dd: continue
            pts = cw.get_metric_statistics(Namespace='AWS/Billing', MetricName='EstimatedCharges', Dimensions=mt['Dimensions'],
                                           StartTime=now - datetime.timedelta(days=2), EndTime=now, Period=21600, Statistics=['Maximum'])['Datapoints']
            if pts:
                pt = max(pts, key=lambda p: p['Timestamp']); parts[dd['ServiceName']] = (pt['Maximum'], pt['Timestamp']); stamps.append(pt['Timestamp'])
        # the month the figures belong to (early on the 1st AWS still serves last month's totals: cost_check.py, 1 Nov 2026)
        bill_month = max(stamps).astimezone(datetime.timezone.utc).strftime('%Y-%m') if stamps else now.strftime('%Y-%m')
        # a service with no charge yet this month sends no new figure: its latest is last month's total (2 Nov 2026, Cost Explorer)
        parts = {k: v for k, (v, t) in parts.items() if t.astimezone(datetime.timezone.utc).strftime('%Y-%m') == bill_month}
        ce = parts.pop('AWSCostExplorer', 0); known = KNOWN_CE.get(bill_month, 0)
        running = sum(parts.values())
        print(f"  StockIQ's running cost this month ${running:.2f} (" + ', '.join(f"{k} ${v:.2f}" for k, v in sorted(parts.items(), key=lambda x: -x[1]) if v >= 0.01) +
              f"); Cost Explorer ${ce:.2f}" + (f" (${known:.2f} of it the known charge of 17 Oct)" if known else ''))
        if ce > known + 0.02: finding(f"Cost Explorer has been charged ${ce - known:.2f} beyond the known amount: something asks it (aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventSource,AttributeValue=ce.amazonaws.com)")
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from cost_check import KNOWN_OVER
        except Exception:
            KNOWN_OVER = {}
        over = KNOWN_OVER.get(bill_month)
        if over and running <= over['upTo']: print(f"  over $1 this month, known: {over['why']} (a finding again above ${over['upTo']:.2f})")
        elif running >= 1: finding(f"StockIQ's running AWS cost this month is ${running:.2f}: the owner's limit is about $1 a month")
    except Exception as e:
        print(f'  bill by service not read ({type(e).__name__})')
        if (u.get('cost') or 0) >= 1: finding(f"the AWS bill this month is ${u['cost']:.2f}: the owner's limit is about $1 a month")
    if (u.get('forecast') or 0) > 0.9 * (u.get('free') or 1e6): finding(f"Lambda calls on course for {u['forecast']:,} this month, near or over the free million")
else:
    print('  AWS figures not read yet')

# 3. the weekly review
head('3. The weekly review')
files = sorted(glob.glob(os.path.join(HERE, 'reviews', 'review-*.txt')))
age = (time.time() - os.path.getmtime(files[-1])) / 86400 if files else 99
print(f"  newest: {os.path.basename(files[-1]) if files else 'none'}, {age:.1f} days old")
if age >= 7: finding(f"THE WEEKLY REVIEW IS DUE (the newest is {age:.0f} days old): run the routine in site-overview.md section 8c before anything else")

# 3b. made-up test accounts in the user table (24 Oct 2026: a session's one-off browser script, signed in as someone@example.com,
# reached the live usage tracker; any call with an email creates a "registration", which the owner's daily email lists as a new
# social-login user). Tests must answer the site's POSTs locally; a row found here is ours to explain and, with his yes, delete.
try:
    fake, kw = [], dict(FilterExpression='contains(user_date, :e) AND contains(user_date, :r)',
                        ExpressionAttributeValues={':e': '@example.', ':r': '#registration'}, ProjectionExpression='user_date')
    t = db.Table('stockiq-user-tracking')
    while True:
        r = t.scan(**kw); fake += [i['user_date'].split('#')[0] for i in r.get('Items', [])]
        if 'LastEvaluatedKey' not in r: break
        kw['ExclusiveStartKey'] = r['LastEvaluatedKey']
    new = sorted(set(fake))                       # the three of 24 Oct 2026 were deleted at the owner's yes
    if new: finding(f"Made-up test accounts in the user table ({', '.join(new)}): a test reached a live function; find which, make it answer locally, and ask the owner before deleting the rows")
except Exception as e:
    print('   user table not read:', e)

# 4. faults
head('4. Faults in the last 48 hours')
logs = boto3.client('logs'); since = int((time.time() - 48 * 3600) * 1000)
for fn in ('stockiq-ai-trader', 'stockiq-screener-coordinator', 'stockiq-option-1-1-custom-analysis', 'stockiq-ai-chat', 'stockiq-paper-portfolio', 'stockiq-price-proxy', 'stockiq-option-7-1-orchestrator'):
    try:
        ev = logs.filter_log_events(logGroupName=f'/aws/lambda/{fn}', startTime=since, filterPattern='?Traceback ?ERROR ?"Task timed out" ?failed', limit=50).get('events', [])
        ev = [e for e in ev if 'shared learning failed' in e['message'] or 'Traceback' in e['message'] or 'timed out' in e['message'] or 'ERROR' in e['message']]
        print(f"  {fn}: {len(ev)} error line(s)" + (f" (latest: {ev[-1]['message'].strip()[:140]})" if ev else ''))
        if ev: finding(f"{fn}: {len(ev)} error line(s) in 48 hours: read them (aws logs tail /aws/lambda/{fn} --since 48h)")
    except Exception as e:
        print(f"  {fn}: log not read ({type(e).__name__})")
daily = os.path.expanduser('~/stockiq-daily.log')
if os.path.exists(daily):
    text = open(daily, errors='replace').read()
    # Most stocks without a price from Yahoo are small, not indexed and need none; what counts is whether the price function on AWS
    # filled in the ones that can be indexed (19 Oct 2026: "No price data: 1788" was a false alarm while AWS had 1,155 of 1,159)
    mm = re.search(r'Prices through the price function on AWS: (\d+) of (\d+)', text)
    if mm and int(mm.group(2)) - int(mm.group(1)) > 20:
        finding(f"the daily run's prices through AWS: only {mm.group(1)} of {mm.group(2)} indexable stocks: re-run update_stock_analysis.py later")
    elif not mm and (lambda n: n and int(n.group(1)) > 1000)(re.search(r'No price data: (\d+)', text)):
        finding("the daily run got no prices for many stocks and did not reach the price function on AWS: re-run update_stock_analysis.py later")
    fails = text.count('Failed to resolve')
    if fails > 200: finding(f"the daily run's stock news met {fails} 'Failed to resolve' errors (this Mac lost its internet part-way): those stocks were not checked that day")
    for bad in ('could not rebase', 'push failed', 'Traceback', 'FAILED'):
        if bad in text: finding(f"the daily deploy's log says '{bad}': read ~/stockiq-daily.log")
    gap = (time.time() - os.path.getmtime(daily)) / 86400            # the laptop is often off a few days (18 Oct 2026)
    if gap > 1.5:
        print(f"  the daily update last ran {gap:.0f} days ago (the laptop was off): its first run back catches up by itself")
    if gap > 8:
        finding(f"the daily update has not run for {gap:.0f} days: news after 7 days is missed and stock figures are {gap:.0f} days old; run it now (cd stockiq && ./deploy.sh) or leave the laptop on for an afternoon")
    print(f"  daily deploy log: {time.strftime('%d %b %H:%M', time.localtime(os.path.getmtime(daily)))}; " + ('; '.join(l.strip() for l in text.splitlines() if re.search(r'Indexable|All done|pushed to GitHub', l))[:300]))
# the daily email's "to look at" list (check-tools/daily_report.py keeps those days' logs as daily-<date>-warn.log): each is a finding
# until a session has fixed it and renamed the file -done.log (25 Oct 2026)
import glob as _g
for w in sorted(_g.glob(os.path.expanduser('~/stockiq-logs/daily-*-warn.log'))):
    if time.time() - os.path.getmtime(w) < 7 * 86400:
        finding(f"the daily email of {os.path.basename(w)[6:16]} listed something to look at: python3 check-tools/daily_report.py --show {w} "
                f"lists it, fix it, then rename the file to …-done.log")

# the watch list (.kiro/steering/watch-list.md): entries past their "remove after" date are checked and removed (25 Oct 2026)
try:
    _wl = open(os.path.join(HERE, '..', '.kiro', 'steering', 'watch-list.md')).read()
    for _title, _date in re.findall(r'^### (.+?)\n(?:.*\n)*?- \*\*Remove after:\*\* (\d{4}-\d\d-\d\d)', _wl, re.M):
        if _date <= time.strftime('%Y-%m-%d'):
            finding(f"watch-list.md: \"{_title.strip()}\" is past its date ({_date}): check nothing in its 'could break' happened, then delete the entry (or fix and move the lesson to site-overview.md)")
except Exception as e:
    print(f"  watch list not read ({type(e).__name__})")

# the notes against the files: a note naming a file that exists nowhere is out of date (notes_check.py, 25 Oct 2026)
try:
    sys.path.insert(0, HERE); import notes_check
    for _md, _n in notes_check.missing():
        finding(f"{_md} names `{_n}`, which exists nowhere: rewrite that line (or say the file was removed)")
except Exception as e:
    print(f"  notes not checked against the files ({type(e).__name__})")

# AWS cost and usage day by day: the daily site check's cost part (cost_check.py); its findings are shown with the site check's

# The report function's anonymous gate (Admin #59, 4 Dec 2026): what runs with no account looked like, from its free log
head('4b. Free analyses with no counted use behind them (the report function\'s gate)')
try:
    _r = subprocess.run([sys.executable, os.path.join(HERE, 'anon_gate_report.py'), '3'], capture_output=True, text=True, timeout=120)
    print(_r.stdout.rstrip() or '  (no output)')
except Exception as e:
    print(f'  not read ({type(e).__name__}): python3 check-tools/anon_gate_report.py')

# 5. drift
head('5. Live against local')
lam = boto3.client('lambda')
for fn, f in (('stockiq-ai-trader', 'lambda_function.py'), ('stockiq-screener-coordinator', 'lambda_function.py'), ('stockiq-ai-chat', 'lambda_function.py'), ('stockiq-option-1-1-custom-analysis', 'lambda_function2.py')):
    try:
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(lam.get_function(FunctionName=fn)['Code']['Location'], timeout=60).read()))
        same = z.read(f) == open(os.path.join(ROOT, 'lambda-sync', fn, f), 'rb').read()
        print(f"  {fn}: {'live equals the mirror' if same else 'LIVE DIFFERS FROM THE MIRROR'}")
        if not same: finding(f"{fn}: the live code is not the mirror in lambda-sync/ (another session, or a deploy by hand?): find out before changing it")
    except Exception as e:
        print(f"  {fn}: not compared ({type(e).__name__})")
for f in ('dashboard.html', 'practice-portfolio.js', 'practice-autopilot.js', 'admin-panel.js', 'analysis-functions.js', 'screeners.js', 'autopilot-bell.js', 'index.html', 'analysis.html'):
    try:
        live = urllib.request.urlopen(f'https://stockiq.tech/{f}?check={int(time.time())}', timeout=30).read()
        same = live == open(os.path.join(WEB, f), 'rb').read()
        if not same: finding(f"website/{f}: the live file differs from the local one (not deployed, or changed elsewhere)")
        print(f"  {f}: {'same' if same else 'DIFFERS'}")
    except Exception as e:
        print(f"  {f}: not compared ({type(e).__name__})")

# 6. the repositories
head('6. The repositories')
for repo in (ROOT, WEB):
    st = sh('git status -sb', repo).splitlines()
    dirty = [l for l in st[1:] if not re.search(r'news\.html|news\.js|sitemap\.xml', l)]
    print(f"  {os.path.basename(repo)}: {st[0] if st else '?'}; {len(dirty)} other uncommitted file(s)")
    if 'ahead' in (st[0] if st else ''): finding(f"{os.path.basename(repo)}: commits not pushed ({st[0]})")
    if dirty: finding(f"{os.path.basename(repo)}: uncommitted: {', '.join(l[3:] for l in dirty[:6])} (another session's work? look before committing)")
kept = {'pending-cleanup-undo', 'pending-banners-undo', 'pending-panel-undo'}
left = [os.path.basename(d) for d in glob.glob(os.path.join(HERE, 'pending-*')) if os.path.basename(d) not in kept]
# a folder that holds nothing but Python's cache (left by a test run after the folder was removed from git) is cleared, not reported
for d in list(left):
    real = [f for dp, _, fs in os.walk(os.path.join(HERE, d)) for f in fs if '__pycache__' not in dp]
    if not real:
        import shutil; shutil.rmtree(os.path.join(HERE, d), ignore_errors=True); left.remove(d)
if left: finding(f"staging folders left over: {', '.join(left)} (a deploy not finished, or another session's)")
print(f"  staging folders: {', '.join(sorted(kept & set(os.listdir(HERE))))} (kept on purpose)" + (f"; others: {', '.join(left)}" if left else ''))

# 6b. the screeners' stock lists (lists_check.py: page and coordinator alike, no duplicates; the full check monthly)
head('6b. The screeners\' stock lists')
r = subprocess.run([sys.executable, os.path.join(HERE, 'lists_check.py')], capture_output=True, text=True)
got = [l.strip()[3:] if l.strip()[:3].rstrip('.').isdigit() else l.strip() for l in r.stdout.splitlines() if re.match(r'\s+\d+\. ', l)]
print('  ' + (r.stdout.strip().splitlines()[0] if r.stdout.strip() else 'not run: ' + r.stderr.strip()[:200]))
for g in got: finding('stock list: ' + re.sub(r'^\d+\.\s*', '', g))
try:
    last = json.load(open(os.path.join(ROOT, 'research-data', 'lists_check.json'))).get('full')
except Exception:
    last = None
age_days = (now - datetime.datetime.strptime(last[:19], '%Y-%m-%dT%H:%M:%S')).days if last else 99
print(f'  the full check (prices of every symbol, members against each index\'s own source): {last or "never"}')
if age_days >= 30: finding(f"the screeners' full list check is {'never run' if not last else str(age_days) + ' days old'}: python3 check-tools/lists_check.py --full (about 15 minutes), then update what it finds")

# 6c. parts of the site to review today, without being asked (site_parts.py; the owner's idea, 17 Oct 2026)
head('6c. Parts of the site to look at this session')
r = subprocess.run([sys.executable, os.path.join(HERE, 'site_parts.py'), 'next', '3'], capture_output=True, text=True)
for l in r.stdout.splitlines()[:3]:
    print('  ' + l); finding('IMPROVE without being asked: ' + l.split(' (where')[0] + ' (profit parts must end in an improvement; others may end "fine" with a reason: python3 check-tools/site_parts.py done <id> fixed|improved|simplified|idea|question|fine "<what>")')

# 6d. experiments whose day has come (experiments.py: keep or remove on the figures; the owner, 17 Oct 2026)
head('6d. Experiments')
r = subprocess.run([sys.executable, os.path.join(HERE, 'experiments.py'), 'due'], capture_output=True, text=True)
due_now = [l for l in r.stdout.splitlines() if l.strip()]
print(f"  due for a decision: {len(due_now)}" + ''.join('\n    ' + l for l in due_now))
for l in due_now: finding('DECIDE an experiment (keep or remove, on the figures): ' + l.split(' (started')[0])
# 6d2. do the lists match what is live? (registers_check.py; 23 Oct 2026, the owner found the Improvements tab missing a live rule and
#      questions marked open whose trials were running: "it seems you aren't asking the right questions to auto action and fix these")
r = subprocess.run([sys.executable, os.path.join(HERE, 'registers_check.py')], capture_output=True, text=True)
for l in r.stdout.splitlines():
    print('  ' + l)
    if l.startswith('PROBLEM '): finding('LISTS: ' + l[8:])
synced = m.parse_time(((admin.get('plan') or {}).get('at')) or '')
for f in ('experiments.json', os.path.join('reviews', 'questions.md')):
    changed = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(HERE, f)), datetime.timezone.utc)
    if synced and synced.tzinfo is None: changed = changed.replace(tzinfo=None)      # the function's parse_time gives UTC without a zone
    if synced and changed > synced + datetime.timedelta(minutes=2): finding(f'LISTS: {f} changed after the Admin page last copied it: python3 check-tools/admin.py sync')
finding('every session: add at least one new idea of your own to check-tools/experiments.py (any angle: profit, ease of use, appearance, analysis, AI use, cost)')

# 6e. the page as the owner reads it (clarity_check.py; the owner, 17 Oct 2026: "anything else confusing you want to optimise?
#     and i'm tired of asking this!"): near-identical lines, "A and B and C", a switched-off feature still described, huge menus
head('6e. The dashboard as the owner reads it')
CHECKIN_TEXT = None
try:
    r = subprocess.run([sys.executable, os.path.join(HERE, 'clarity_check.py')], capture_output=True, text=True, timeout=400)
    out = [l for l in r.stdout.splitlines() if l.strip()]
    for l in out: print('  ' + l)
    for l in out:
        if l.startswith('FLAG '): finding('CLARITY (fix it, or teach clarity_check.py that it is fine): ' + l[5:])
        if l.startswith('CHECKIN '): CHECKIN_TEXT = l[8:]
        if l.startswith('CHECKIN ') and not l[8:].startswith('No, all good'):
            finding('THE ADMIN PAGE ASKS THE OWNER TO CHECK IN (fix the cause, or it stays so after the session): ' + l[8:][:240])
    if not out: finding('clarity_check.py printed nothing: ' + (r.stderr.strip().splitlines() or ['no error'])[-1][:150])
except Exception as e:
    finding(f'clarity_check.py did not run: {type(e).__name__}: {e}')
# what the owner had to point out this week (changes.json, found: owner): each is a gap in the checks or in how the sessions work, to be
# closed, not only fixed (23 Oct 2026, the owner: "i say a few things you figure out more improvements. so will me saying hi in a week
# continue this"). With none, the session still asks itself the question below.
try:
    cj = json.load(open(os.path.join(HERE, 'changes.json')))['changes']
    mine = [c for c in cj if c.get('found') == 'owner' and (now - datetime.datetime.fromisoformat(c['at'] + 'T12:00:00')).days <= 7]
    if mine:
        finding(f"THE OWNER POINTED OUT {len(mine)} PROBLEM(S) IN THE LAST 7 DAYS: for each, why did no check and no session find it first? Close the gap (a check, a lens, a rule in the notes), not only the fault: " + '; '.join(c['what'][:70] for c in mine[:6]))
except Exception as e:
    finding(f'changes.json not read: {type(e).__name__}')
finding('every session, and in full at the weekly one: question the process itself. Would the next session know what to do from the notes and this list alone? What did a session do by hand that a script should do? What part of the site, the record or the notes has nobody looked at? Fix the answer in the same session')
finding('every session: anything the owner points out on a page is also a check to add (registers_check, site_audit, clarity_check, weekly_check): mark the fix with admin.py change --found owner')
finding('every session: read at least one tab of the dashboard as the owner would (clarity_check.py --keep gives its text) and fix whatever reads confusingly, without being asked')

# 7. the improvements list
head('7. What the notes say is due')
notes = open(os.path.join(ROOT, '.kiro', 'steering', 'site-overview.md'), encoding='utf-8').read()
part = notes[notes.find('**Improvements to come'):]
part = part[:part.find('*Housekeeping')]
for line in part.splitlines():
    if line.startswith('- **') or re.match(r'^\d+\. \*\*', line): print('  ' + line[:170])
finding('every session: add new ideas of your own to check-tools/reviews/questions.md and the improvements list, and look again at what was ruled out')

# 8. THE WEEKLY CHECK-IN, item by item (30 Oct 2026, the owner: "no point me having you skip things during our weekly checkin the md
#    should know what to do thats the whole point of the hi"). Shown when the weekly review is due or was written today: each item done
#    today (✓) or still to do (✗). The session is not over until every line is ✓, whatever else the owner asked for in it.
_today = datetime.date.today(); _iso = _today.isoformat()
_rev_today = os.path.exists(os.path.join(HERE, 'reviews', f'review-{_iso}.txt'))
if age >= 7 or _rev_today:
    head('8. The weekly check-in: every item, done today or not')
    _plan = (admin or {}).get('plan') or {}
    _ests = _plan.get('estimates') or []
    try:
        _ex = json.load(open(os.path.join(HERE, 'experiments.json')))['experiments']
    except Exception:
        _ex = []
    try:
        _parts = json.load(open(os.path.join(HERE, 'site_parts.json')))['parts']
    except Exception:
        _parts = []
    try:
        _yes = int(re.search(r'FOR THIS SESSION TO DO \(the owner said yes\): (\d+)', subprocess.run([sys.executable, os.path.join(HERE, 'admin.py')], capture_output=True, text=True, timeout=120).stdout).group(1))
    except Exception:
        _yes = None
    try:
        _chg = json.load(open(os.path.join(HERE, 'changes.json')))['changes']
    except Exception:
        _chg = []
    _warn = glob.glob(os.path.expanduser('~/stockiq-logs/daily-*-warn.log'))
    _stand = f"last: {_today.day} {_today.strftime('%b')} {_today.year}"
    items = [
        (_rev_today, 'the autopilot review written (autopilot_review.py --days 7 --out check-tools/reviews/review-<date>.txt) and read: faults, dollars, losses, trials'),
        (bool(_ests) and str(_ests[-1].get('at', ''))[:10] == _iso, "Claude's forecast updated (admin.py estimate <pct> '<why>', single quotes: a $ inside double quotes is lost)"),
        (not [e for e in _ex if e.get('status') == 'running' and e.get('decide') and e['decide'] <= _iso], 'every trial due is decided (experiments.py decide)'),
        (_yes == 0, f"what the owner said yes to on the Admin page is built ({_yes if _yes is not None else '?'} open; admin.py lists them; too big for one session: build a stage and say which is next)"),
        (sum(1 for p in _parts if p.get('last') == _iso) >= 3, 'three parts of the site reviewed, profit parts ending in an improvement (site_parts.py done)'),
        (any(e.get('added') == _iso for e in _ex), 'at least one new idea of your own in the register (experiments.py idea)'),
        (datetime.date.fromtimestamp(os.path.getmtime(os.path.join(HERE, 'reviews', 'questions.md'))) == _today, 'questions.md: answers brought up to date and new questions added'),
        (not _warn, f"every daily email warning fixed and its log renamed …-done.log ({len(_warn)} left)"),
        (any(str(c.get('at', ''))[:10] == _iso for c in _chg), 'each change written as a line on the Admin page (admin.py change … --found)'),
        (_stand in notes, f'"WHERE THINGS STAND" rewritten for today (its heading says "{_stand}")'),
        (bool(CHECKIN_TEXT) and CHECKIN_TEXT.startswith('No, all good'), f"the Admin card says \"No, all good\" (now: {(CHECKIN_TEXT or '?')[:40]})"),
    ]
    for ok_, what in items: print(f"  {'✓' if ok_ else '✗'} {what}")
    left = [w for ok_, w in items if not ok_]
    if left: finding(f"THE WEEKLY CHECK-IN IS NOT FINISHED: {len(left)} of {len(items)} items still to do (part 8 above); do them before saying the session is done, whatever else the owner asked for")

print('\n== FINDINGS (act on these; tell the owner the result in dollars first)')
for i, f in enumerate(findings, 1): print(f'  {i}. {f}')
