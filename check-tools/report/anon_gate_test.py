#!/usr/bin/env python3
"""Tests of anon_gate in the single-stock report function (4 Dec 2026, Admin #59): a run with no account must follow a free analysis the tracker
counted for the same address. Stand-in table; nothing real is read.   python3 check-tools/report/anon_gate_test.py <lambda_function2.py>"""
import sys, hashlib, importlib.util, json
from datetime import datetime, timezone, timedelta
spec = importlib.util.spec_from_file_location('lf2', sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ok = bad = 0
def check(name, got, want):
    global ok, bad
    if got == want: ok += 1; print('PASS', name)
    else: bad += 1; print('FAIL', name, '->', got, 'wanted', want)

class Table:
    def __init__(s, rows=None, fail=False): s.rows = rows or {}; s.fail = fail; s.updates = 0
    def get_item(s, Key):
        if s.fail: raise RuntimeError('down')
        r = s.rows.get(Key['user_date']); return {'Item': dict(r)} if r else {}
    def update_item(s, Key, UpdateExpression, ExpressionAttributeValues, ConditionExpression=None):
        r = s.rows[Key['user_date']]; s.updates += 1
        if ConditionExpression == 'runs = :r' and r.get('runs') != ExpressionAttributeValues[':r']: raise RuntimeError('ConditionalCheckFailedException')
        if ConditionExpression == 'attribute_not_exists(runs)' and 'runs' in r: raise RuntimeError('ConditionalCheckFailedException')
        r['runs'] = ExpressionAttributeValues[':n']

IP = '203.0.113.9'; fp = hashlib.sha256(IP.encode()).hexdigest()[:16]
NOW = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc); day = NOW.strftime('%Y-%m-%d')
ev = lambda ip=IP: {'requestContext': {'http': {'sourceIp': ip}}}
row = lambda mins=1, n=1, runs=None: dict({'usage_count': n, 'updated_at': (NOW - timedelta(minutes=mins)).isoformat()}, **({'runs': runs} if runs is not None else {}))
g = lambda body, e=None, t=None: m.anon_gate(ev() if e is None else e, body, table=t, now=NOW)

check('an account is not judged', g({'userId': 'a@b.c'}, t=Table()), 'skip')
check('a background run is not judged', g({'isBackgroundTask': True}, t=Table()), 'skip')
check('no source address (not through the URL) is not judged', g({}, e={}, t=Table()), 'skip')
check('no counted use: no-row', g({}, t=Table()), 'no-row')
check('counted a minute ago: ok', g({}, t=Table({f'fp_{fp}#{day}': row()})), 'ok')
t = Table({f'fp_{fp}#{day}': row()}); [g({}, t=t) for _ in range(3)]
check('the 4th run of one counted use: over', g({}, t=t), 'over')
check('three runs were allowed for one use', t.rows[f'fp_{fp}#{day}']['runs'], 3)
check('two counted uses allow six runs', [g({}, t=(t2 := Table({f'fp_{fp}#{day}': row(n=2, runs=5)}))), g({}, t=t2)], ['ok', 'over'])
check('counted 45 minutes ago: stale', g({}, t=Table({f'fp_{fp}#{day}': row(mins=45)})), 'stale')
check('another address: no-row', g({}, e=ev('198.51.100.7'), t=Table({f'fp_{fp}#{day}': row()})), 'no-row')
check('a row with no use counted: no-row', g({}, t=Table({f'fp_{fp}#{day}': {'usage_count': 0, 'updated_at': NOW.isoformat()}})), 'no-row')
check('a failed read never refuses', g({}, t=Table(fail=True)), 'error')
mid = datetime(2026, 12, 4, 0, 10, tzinfo=timezone.utc)
check('counted 5 minutes before midnight UTC, run 5 minutes after: ok', m.anon_gate(ev(), {}, table=Table({f'fp_{fp}#2026-12-03': {'usage_count': 1, 'updated_at': (mid - timedelta(minutes=10)).isoformat()}}), now=mid), 'ok')
check('yesterday\'s row is not looked at at 14:00', g({}, t=Table({f'fp_{fp}#2026-12-02': row()})), 'no-row')
# a lost race on the counter does not let a run through
class Racy(Table):
    def update_item(s, **kw): s.rows[f'fp_{fp}#{day}']['runs'] = 99; return super().update_item(**kw)
check('a lost race: over', g({}, t=Racy({f'fp_{fp}#{day}': row(runs=0)})), 'over')
check('the switch is off (log only) as shipped', m.ANON_GATE_ENFORCE, False)
# the handler: log-only lets a run with no counted use through to the validation (400 for no symbols), and refuses once enforced
m.anon_gate = lambda event, body, **k: 'no-row'
r = m.lambda_handler({'requestContext': {'http': {'sourceIp': '198.51.100.7'}}, 'body': json.dumps({'symbols': []})}, None)
check('log-only: the run goes on (to the symbols check)', r['statusCode'], 400)
m.ANON_GATE_ENFORCE = True
r = m.lambda_handler({'requestContext': {'http': {'sourceIp': '198.51.100.7'}}, 'body': json.dumps({'symbols': ['AAPL']})}, None)
check('enforced: refused with 429 and a plain line', (r['statusCode'], 'not counted' in r['body']), (429, True))
print(f'{ok} passed, {bad} failed'); sys.exit(1 if bad else 0)
