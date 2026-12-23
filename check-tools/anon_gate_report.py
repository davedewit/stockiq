#!/usr/bin/env python3
"""What the report function's anonymous gate saw (4 Dec 2026, Admin #59), read from its free log (filter-log-events: no charge).
Every run of the single-stock report with no account prints one "ANON-GATE <verdict> tz=<offset>" line: ok (a counted free analysis of the same
address stands behind it), no-row / stale / over (none does), error. Runs with an account print nothing.
    python3 check-tools/anon_gate_report.py [days]          counts a day, and what to do next
Decision rule, fixed 4 Dec and narrowed 5 Dec 2026 (the first rule needed 10+ "ok" runs in 3 days, but real anonymous visitors are about 4 a day, so traffic alone
would never meet it): switch ANON_GATE_ENFORCE on (a deploy of the function) for runs that are NOT ok AND come from tz 8 when, over at least 3 full days,
those are 90% or more of all runs with no account, and the not-ok runs from any other zone are under 5 a day (those stay allowed, so a real visitor
elsewhere is never turned away; only a real visitor on a UTC+8 clock whose address changed between the page and the report could be). A refused visitor is offered the free trial; nobody with an account is touched."""
import subprocess, json, sys, re, collections, datetime
# The current day is partial and excluded from the verdict. Default to a full week of completed days.
days = int(sys.argv[1]) if len(sys.argv) > 1 else 8
now = datetime.datetime.now(datetime.timezone.utc)
def read(day0):
    s = int(day0.timestamp() * 1000)
    r = subprocess.run(['aws', 'logs', 'filter-log-events', '--profile', 'default', '--region', 'us-east-1', '--log-group-name', '/aws/lambda/stockiq-option-1-1-custom-analysis',
                        '--start-time', str(s), '--end-time', str(s + 86400000), '--filter-pattern', '"ANON-GATE"', '--output', 'json'], capture_output=True, text=True)
    try: return json.loads(r.stdout).get('events', [])
    except Exception: return None
out = {}; wide = collections.Counter(); full = 0
for i in range(days):
    d0 = (now - datetime.timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
    ev = read(d0)
    if ev is None: print(f"  {d0:%Y-%m-%d}: not read"); continue
    c = collections.Counter(); tz8 = collections.Counter()
    for e in ev:
        m = re.search(r'ANON-GATE (\S+) tz=(\S+)', e['message'])
        if m: c[m.group(1)] += 1; tz8[(m.group(1), m.group(2) == '8')] += 1
    out[d0.strftime('%Y-%m-%d')] = c
    if d0.strftime('%Y-%m-%d') != now.strftime('%Y-%m-%d'):      # full days only, for the narrow rule
        full += 1
        for (k, t), v in tz8.items(): wide[('tz8' if t else 'other', 'ok' if k == 'ok' else 'notok')] += v
    n = sum(c.values()); ok = c['ok']
    print(f"  {d0:%Y-%m-%d}: {n} runs with no account: ok {ok}, no-row {c['no-row']}, stale {c['stale']}, over {c['over']}, error {c['error']}; "
          f"ok from tz 8: {tz8[('ok', True)]}, not ok from tz 8: {sum(v for (k, t), v in tz8.items() if t and k != 'ok')}")
tot = collections.Counter(); [tot.update(c) for k, c in out.items() if k != now.strftime('%Y-%m-%d')]
n = sum(tot.values())
if n == 0: print('  no full day of data yet (the gate went live 08:30 UTC on 4 Dec 2026)')
else: print(f"  full days so far: {n} runs, {tot['ok']} ok ({100 * tot['ok'] / n:.0f}%); enforce when the rule in this file's top lines is met")
if n:
    t8_bad, t8_ok, ot_bad = wide[('tz8', 'notok')], wide[('tz8', 'ok')], wide[('other', 'notok')]
    print(f"  the narrow rule (refuse not-ok runs from tz 8) over {full} full day(s): would refuse {t8_bad} runs ({100 * t8_bad / n:.0f}% of all); "
          f"runs from tz 8 that passed: {t8_ok}; not-ok runs from other zones, which stay allowed: {ot_bad} ({ot_bad / max(full, 1):.1f} a day)")
    print("  rule met" if full >= 3 and t8_bad >= 0.9 * n and ot_bad / max(full, 1) < 5 else "  rule not met yet (needs 3 full days, 90%+ of runs from tz 8, under 5 a day from other zones)")
