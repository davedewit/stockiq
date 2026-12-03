// The core-sleeve replay (3 Dec 2026, Admin #57; idea `core-sleeve`, question 63). Read-only: the portfolio's own "get" and the price
// function, the dashboard's own sums (practice-portfolio.js valueSeries), exactly as versus_market.js.
//   node check-tools/core_sleeve_replay.js <account>
// Question: had a part of the account (0, 20, 30, 50%) sat in an S&P 500 fund instead of in what the account held, rebalanced to that
// share every day, where would it stand against the same $100,000 in the fund, and is the answer the same in both halves of the days?
// Written down before the result: a core counts as an improvement only if it is no worse in BOTH halves and the gap to the fund is
// narrower in both; it can never beat the fund by itself (it only moves the account toward the fund), so say that whenever it is quoted.
// No costs are taken for the daily rebalance (a fund is one holding: a real core would be rebalanced weekly or monthly, with a
// small cost), and the fund's price return only (no dividends), as the graph does.
const pp = require(require('path').join(__dirname, '..', '..', 'website', 'practice-portfolio.js'));
const API = 'https://5c7pt7qurshld4cwaqyopfxcei0cuurj.lambda-url.us-east-1.on.aws/';
const PRICE = 'https://dohdeb4vpu67fa2tq3ax56ls4i0rshvm.lambda-url.us-east-1.on.aws/?symbol=';
(async () => {
  const r = await (await fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'get', userId: process.argv[2] }) })).json();
  const state = typeof r.data === 'string' ? JSON.parse(r.data) : (r.data || r.portfolio || r);
  const syms = new Set(['SPY']);
  [...state.holdings, ...state.closed].forEach(h => { syms.add(h.symbol); const fx = pp.fxFor(h.currency || 'USD'); if (fx.symbol) syms.add(fx.symbol); });
  const quotes = {};
  await Promise.all([...syms].map(async s => {
    try { const rng = s === 'SPY' ? pp.fundRange(state.createdAt, Date.now()) : null;
      const j = await (await fetch(PRICE + encodeURIComponent(s) + (rng ? '&range=' + rng : ''))).json(); const res = j.chart.result[0], m = res.meta;
      quotes[s] = { price: m.regularMarketPrice, currency: m.currency, time: m.regularMarketTime, series: pp.seriesOf(res, s) }; } catch (e) {}
  }));
  const now = Date.now(), vs = pp.valueSeries(state, quotes, now, undefined, 0);
  const value = t => { const pts = vs.points; for (let i = 1; i < pts.length; i++) if (pts[i].t >= t) { const a = pts[i - 1], b = pts[i]; return a.value + (b.value - a.value) * (t - a.t) / ((b.t - a.t) || 1); } return pts.at(-1).value; };
  const start = Date.parse(state.createdAt);
  const spy = (quotes.SPY.series || []).filter(([t]) => t >= start - 4 * 864e5);
  let prev = null; const rows = [];
  for (const [t, p] of spy) {
    if (t < start) { prev = { v: 100000, s: p }; continue; }
    const v = value(t);
    if (prev) rows.push({ day: new Date(t).toISOString().slice(0, 10), acc: v / prev.v - 1, spy: p / prev.s - 1 });
    prev = { v, s: p };
  }
  const n = rows.length, half = Math.floor(n / 2);
  const run = (rs, c) => { let w = 1, f = 1, up = [], dn = [];
    for (const x of rs) { const b = (1 - c) * x.acc + c * x.spy; w *= 1 + b; f *= 1 + x.spy; (x.spy < 0 ? dn : up).push([b, x.spy]); }
    const cap = a => a.length ? a.reduce((s, q) => s + q[0], 0) / a.reduce((s, q) => s + q[1], 0) : NaN;   // average blend day / average fund day
    let peak = 1, w2 = 1, dd = 0; for (const x of rs) { w2 *= 1 + (1 - c) * x.acc + c * x.spy; peak = Math.max(peak, w2); dd = Math.min(dd, w2 / peak - 1); }
    return { c, ret: w - 1, fund: f - 1, gap: (w - f) * 100000, up: cap(up), dn: cap(dn), dd };
  };
  const pc = x => (x * 100).toFixed(2) + '%', d0 = x => (x >= 0 ? '+$' : '-$') + Math.abs(Math.round(x)).toLocaleString();
  console.log(`core-sleeve replay: ${n} trading days ${rows[0].day} to ${rows.at(-1).day}; halves ${rows[0].day}..${rows[half - 1].day} and ${rows[half].day}..${rows.at(-1).day}`);
  const parts = [['whole period', rows], ['first half', rows.slice(0, half)], ['second half', rows.slice(half)]];
  for (const [name, rs] of parts) {
    console.log(`\n${name} (${rs.length} days)`);
    console.log('  core in fund   blend return   S&P 500 fund   gap to fund (on $100k)   captures: up days / down days   worst fall');
    for (const c of [0, 0.2, 0.3, 0.5]) { const o = run(rs, c);
      console.log(`  ${String(c * 100).padStart(5)}%      ${pc(o.ret).padStart(12)}   ${pc(o.fund).padStart(12)}   ${d0(o.gap).padStart(22)}   ${(o.up * 100).toFixed(0).padStart(8)}% / ${(o.dn * 100).toFixed(0)}%${' '.repeat(10)}${pc(o.dd)}`); }
  }
  const fb = (rs, c) => run(rs, c).gap, a1 = parts[1][1], a2 = parts[2][1];
  const ok = [0.2, 0.3, 0.5].map(c => [c, fb(a1, c) > fb(a1, 0) && fb(a2, c) > fb(a2, 0)]);
  console.log('\nThe written-down test (the gap to the fund narrower than the account as it is, in BOTH halves):', ok.map(([c, y]) => `${c * 100}%: ${y ? 'yes' : 'no'}`).join(', '));
  console.log('A core only moves the account toward the fund. It cannot put the account ahead of the fund, and 5% a year ahead (the owner\'s bar) is out of its reach.');
})();
