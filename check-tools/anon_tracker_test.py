"""Tests for the anonymous usage tracker (stockiq-daily-usage-tracker-anonymous), with a stand-in table; nothing real is touched.
    python3 check-tools/anon_tracker_test.py <the tracker's .py file>
2 Dec 2026: the site-wide ceiling on free analyses (a residential-proxy bot farm ran 44 in one minute on 28 Nov)."""
import importlib.util, json, sys, types
spec = importlib.util.spec_from_file_location('t', sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ok = True
def check(name, cond, extra=''):
    global ok
    ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  {extra}'))

class Table:
    name = 'stockiq-user-tracking'
    def __init__(s): s.rows = {}; s.reads = 0; s.meta = types.SimpleNamespace(client=s)
    def get_item(s, Key): s.reads += 1; r = s.rows.get(Key['user_date']); return {'Item': r} if r else {}
    def put_item(s, Item): s.rows[Item['user_date']] = dict(Item)
    def update_item(s, Key, UpdateExpression, ExpressionAttributeValues, ExpressionAttributeNames=None):
        r = s.rows.setdefault(Key['user_date'], {'user_date': Key['user_date'], 'usage_count': 0})
        if 'ADD usage_count' in UpdateExpression: r['usage_count'] = int(r.get('usage_count', 0)) + 1
        else: r['usage_count'] = ExpressionAttributeValues[':usage']
    def batch_get_item(s, RequestItems):
        s.reads += 1; keys = RequestItems[s.name]['Keys']
        return {'Responses': {s.name: [s.rows[k['user_date']] for k in keys if k['user_date'] in s.rows]}}

T = Table()
m.boto3 = types.SimpleNamespace(resource=lambda *a, **k: types.SimpleNamespace(Table=lambda n: T))
def call(action, ip):
    r = m.lambda_handler({'body': json.dumps({'action': action}), 'requestContext': {'http': {'sourceIp': ip}}}, None)
    return json.loads(r['body'])

# one visitor: free, then used
check('a new visitor has a free analysis', call('get_usage', '73.1.1.1')['usage'] == 0)
check('and has used it after one', call('increment_usage', '73.1.1.1')['usage'] == 1 and call('get_usage', '73.1.1.1')['usage'] == 1)
# a burst from different home addresses: the ninth in the window is refused
m._CACHE.clear()
got = []
for i in range(2, 12):
    ip = f'{70 + i}.{i}.{i}.{i}'
    u = call('get_usage', ip)
    got.append(u.get('blocked', False))
    if not u.get('blocked'):
        call('increment_usage', ip)
    m._CACHE.clear()
check('in one window, after 8 free analyses site-wide the next visitors are refused (usage 1, so the page offers the trial)',
      got.count(False) == 7 and all(got[7:]), got)
# the counts are cached: a burst of reads inside 15 s costs one read
T.reads = 0
for i in range(20): call('get_usage', f'90.0.0.{i}')
check('twenty checks in a burst read the site-wide counts once', T.reads <= 21, T.reads)
check('the counters are kept out of the daily email (they use "@")', all('#' not in k for k in T.rows if k.startswith('anon')))

# a caller cannot get fresh counts by naming another date (2 Dec 2026): the server's own UTC day is the key
T2 = Table(); m.boto3 = types.SimpleNamespace(resource=lambda *a, **k: types.SimpleNamespace(Table=lambda n: T2)); m._CACHE.clear()
def call2(action, ip, date):
    r = m.lambda_handler({'body': json.dumps({'action': action, 'date': date}), 'requestContext': {'http': {'sourceIp': ip}}}, None)
    return json.loads(r['body'])
call2('increment_usage', '81.2.3.4', '2020-01-01')
check('naming another date does not give a fresh free analysis', call2('get_usage', '81.2.3.4', '2020-01-02')['usage'] == 1)
check('and the counters are the server\'s day, whatever date was named',
      any(k.startswith('anonday@' + m.datetime.now(m.timezone.utc).strftime('%Y-%m-%d')) for k in T2.rows) and not any('2020' in k for k in T2.rows if k.startswith('anon')))

# the real shape of the 28 Nov and 1 Dec bursts: about 42 visitors, one a second, each a new address; the page asks, then counts a moment later
from datetime import datetime as _dt, timedelta, timezone as _tz
T3 = Table(); m.boto3 = types.SimpleNamespace(resource=lambda *a, **k: types.SimpleNamespace(Table=lambda n: T3)); m._CACHE.clear()
clock = [None]
class FakeDT(_dt):
    @classmethod
    def now(cls, tz=None): return clock[0]
real_dt = m.datetime; m.datetime = FakeDT
start = _dt(2030, 1, 5, 7, 8, 0, tzinfo=_tz.utc); allowed = 0
events = []
for k in range(42):
    t = start + timedelta(seconds=k * 0.9)
    events += [(t - timedelta(seconds=1.0), 'get_usage', k), (t, 'increment_usage', k)]
passed = set()
for t, act, k in sorted(events, key=lambda e: e[0]):
    clock[0] = t
    r = m.lambda_handler({'body': json.dumps({'action': act}), 'requestContext': {'http': {'sourceIp': f'{60 + k}.9.{k}.7'}}}, None)
    if act == 'get_usage' and not json.loads(r['body']).get('blocked'): passed.add(k)
m.datetime = real_dt
check('a burst of 42 visitors from 42 addresses, one a second: about 8 analyses run (one or two more can be in flight when the limit is reached), the rest are offered the trial', 8 <= len(passed) <= 10, len(passed))
print('ALL PASS' if ok else 'SOME FAILED')
