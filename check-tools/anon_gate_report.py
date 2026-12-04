#!/usr/bin/env python3
"""What the report function's anonymous gate saw (4 Dec 2026, Admin #59), read from its free log (filter-log-events: no charge).
Every run of the single-stock report with no account prints one "ANON-GATE <verdict> tz=<offset>" line: ok (a counted free analysis of the same
address stands behind it), no-row / stale / over (none does), error. Runs with an account print nothing.
    python3 check-tools/anon_gate_report.py [days]          counts a day, and what to do next
Decision rule, fixed now: switch ANON_GATE_ENFORCE on (a deploy of the function) when, over at least 3 days with 10+ runs that carry an "ok",
the runs that are not "ok" are bot-shaped (tz=8, in bursts, no tracker row at all) and the runs a real visitor makes are "ok" in 95% or more."""
import subprocess, json, sys, re, collections, datetime
days = int(sys.argv[1]) if len(sys.argv) > 1 else 3
now = datetime.datetime.now(datetime.timezone.utc)
def read(day0):
    s = int(day0.timestamp() * 1000)
    r = subprocess.run(['aws', 'logs', 'filter-log-events', '--profile', 'default', '--region', 'us-east-1', '--log-group-name', '/aws/lambda/stockiq-option-1-1-custom-analysis',
                        '--start-time', str(s), '--end-time', str(s + 86400000), '--filter-pattern', '"ANON-GATE"', '--output', 'json'], capture_output=True, text=True)
    try: return json.loads(r.stdout).get('events', [])
    except Exception: return None
out = {}
for i in range(days):
    d0 = (now - datetime.timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
    ev = read(d0)
    if ev is None: print(f"  {d0:%Y-%m-%d}: not read"); continue
    c = collections.Counter(); tz8 = collections.Counter()
    for e in ev:
        m = re.search(r'ANON-GATE (\S+) tz=(\S+)', e['message'])
        if m: c[m.group(1)] += 1; tz8[(m.group(1), m.group(2) == '8')] += 1
    out[d0.strftime('%Y-%m-%d')] = c
    n = sum(c.values()); ok = c['ok']
    print(f"  {d0:%Y-%m-%d}: {n} runs with no account: ok {ok}, no-row {c['no-row']}, stale {c['stale']}, over {c['over']}, error {c['error']}; "
          f"ok from tz 8: {tz8[('ok', True)]}, not ok from tz 8: {sum(v for (k, t), v in tz8.items() if t and k != 'ok')}")
tot = collections.Counter(); [tot.update(c) for k, c in out.items() if k != now.strftime('%Y-%m-%d')]
n = sum(tot.values())
if n == 0: print('  no full day of data yet (the gate went live 08:30 UTC on 4 Dec 2026)')
else: print(f"  full days so far: {n} runs, {tot['ok']} ok ({100 * tot['ok'] / n:.0f}%); enforce when the rule in this file's top lines is met")
