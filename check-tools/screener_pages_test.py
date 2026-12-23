"""Tests for the daily screener pages' ordering (update_screener_pages.py); nothing is fetched or written.
    python3 check-tools/screener_pages_test.py
2 Dec 2026, Admin #33: shares tied at the top score were listed by name alone (the Russell 2000's top 10 was ten A-names)."""
import importlib.util, os
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('u', os.path.join(os.path.dirname(HERE), 'update_screener_pages.py'))
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
ok = True
def check(name, cond, extra=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  {extra}'))
mk = lambda s, score, y, m: {'symbol': s, 'score': score, 'change_1yr': y, 'change_30d': m}
rows = u.ranked([mk('AAA', 2.7, 70, 0), mk('ZZZ', 2.7, 300, 10), mk('MMM', 2.7, 300, 10), mk('BBB', 2.6, 900, 0), mk('NOY', 2.7, None, None)])
check('tied at the top: the bigger rise over the year without the last month first, then the name', [r['symbol'] for r in rows] == ['MMM', 'ZZZ', 'AAA', 'NOY', 'BBB'], [r['symbol'] for r in rows])
check('a higher score still beats any rise', rows[-1]['symbol'] == 'BBB' or rows[0]['score'] == 2.7)
check('the rise leaves the last month out', abs(u.rise(mk('X', 0, 100, 100)) - 0.0) < 1e-9 and u.rise(mk('X', 0, 50, -100)) == 50)
many = [mk(f'S{i:02d}', 2.7, 100 + i, 0) for i in range(12)] + [mk('LOW', 1.0, 5, 0)]
note = u.tie_note(u.ranked(many))
check('with more than ten at the top score the page says how many and what orders them', '12 of the 13 shares share the highest score (+2.7)' in note and 'rise over the year' in note, note)
check('with ten or fewer there is no note', u.tie_note(u.ranked(many[:10] + [mk('LOW', 1.0, 5, 0)])) == '')
prior = {'sig': 'friday', 'day': '7 December 2026', 'sday': '2026-12-04'}
check('Monday after market open is a new session even on the same publication date', not u.same_session(prior, 'monday', prior['day'], '2026-12-07'))
check('a new price fingerprint within the same exchange session keeps the comparison', u.same_session(prior, 'friday-close', '8 December 2026', prior['sday']))
check('unchanged prices keep the comparison on a holiday', u.same_session(prior, 'friday', '8 December 2026', '2026-12-08'))
check('old state without a trading date still uses the publication date', u.same_session({'sig': 'old', 'day': prior['day']}, 'new', prior['day'], '2026-12-07'))
print('ALL PASS' if ok else 'SOME FAILED')
