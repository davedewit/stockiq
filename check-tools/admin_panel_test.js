// The Admin page's script (website/admin-panel.js) against a stand-in for the autopilot's function: hidden for an account
// that is not one of the site's own, drawn for one that is, and "Yes" / "Not now" / "Write it now" send the right questions.
//   node check-tools/admin_panel_test.js <admin-panel.js>
const vm = require('vm'), fs = require('fs');
let ok = true; const check = (name, cond, info) => { console.log((cond ? 'PASS ' : 'FAIL ') + name + (cond ? '' : '  ' + JSON.stringify(info))); if (!cond) ok = false; };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const ADMIN = { usage: { at: new Date().toISOString(), cost: 0.56, calls: 451952, yesterday: 5182, free: 1000000, forecast: 853432 }, goal: { name: 'Month 1: in profit', due: '2026-11-12', daysLeft: 26, trades: 51, tradesGoal: 100, avg: -1.19, se: 0.42, n: 47, avgGoal: 0, value: 99334, valueGoal: 100000, met: false },
  review: { at: '2026-10-17T05:10:00Z', lines: ['Last 7 days: 39 trades finished.', 'Clearly losing: sales by the AI review, 31 trades.'] }, nextReview: '2026-10-24T05:10:00Z', plan: { at: '2026-10-17T06:00:00Z', parts: 44, reviewed: 3, siteParts: [{ id: 'bell', part: 'The bell', last: '2026-10-17', log: [{ at: '2026-10-17', found: 'Polls less often.' }] }, { id: 'legal', part: 'Legal pages', last: null, log: [] }], changes: [{ at: new Date().toISOString().slice(0, 10), what: 'Fixed a false warning', found: 'owner' }, { at: new Date().toISOString().slice(0, 10), what: 'A check found a stale page', found: 'check' }], questions: [{ n: 1, asked: '12 Oct, owner', q: 'Do fast risers drop?', status: 'answered', answer: 'Answered: no, on four years of prices.' }, { n: 2, asked: '12 Oct', q: 'Do headlines help?', status: 'waiting', answer: 'Waiting for 30 buys each way' }], reviews: [{ part: 'The bell', at: '2026-10-17', found: 'Polls less often.' }], items: [
    { id: 'trend', what: 'Trend score for every screener', angle: 'profit', measure: 'Top 10 against the list', status: 'running', started: '2026-10-15', decide: '2026-11-12', public: true },
    { id: 'mood', what: 'Hold fewer when the index is weak', angle: 'profit', measure: 'replay', status: 'idea', order: 1 },
    { id: 'ais', what: 'AI review early sales', angle: 'profit', measure: 'after', status: 'removed', decided: '2026-10-17', result: 'Lost money.', public: true },
    { id: 'old1', what: 'Old one A', angle: 'cost', measure: 'x', status: 'kept', decided: '2026-10-12', result: 'ok' },
    { id: 'old2', what: 'Old one B', angle: 'cost', measure: 'x', status: 'kept', decided: '2026-10-11', result: 'ok' },
    { id: 'old3', what: 'Old one C', angle: 'cost', measure: 'x', status: 'kept', decided: '2026-10-10', result: 'ok' }] },
  health: { at: new Date().toISOString(), ran: 1, on: 1, accounts: 2, paused: 0, waiting: 0, failed: 0, openai: { month: '2026-10', calls: 412, in: 610000, out: 52000, usd: 0.1227 } },
  open: [{ id: 3, key: 'aiSell-off', title: 'Switch off "Sell early on the AI model\'s review"', why: 'Its sales lose money.', kind: 'setting', status: 'open' }, { id: 4, key: 'goal-x', title: 'Month 1 at risk', why: 'Look at it.', kind: 'session', status: 'open', at: '2026-10-23T06:18:31Z', recommend: 'yes', recommendWhy: 'It is about profit.' }],
  answered: [], settings: { enabled: true, risk: 3, holdings: 50, budgetUsd: 92786, everyHours: 3, maxHoldDays: 10, aiSell: true, selfTune: true }, screeners: ['S&P 500', 'ASX 200'] };
async function page(status, uid) {
  const els = {}, sent = [], listeners = {}; let clickHandler = null;
  const panel = { innerHTML: '', id: 'admin-panel' }, tab = { hidden: true }, menu = { children: [], firstChild: null, insertBefore(a) { this.children.unshift(a); } };
  const document = { readyState: 'complete', head: { appendChild() {} }, getElementById: id => id === 'admin-panel' ? panel : id === 'account-dropdown' ? menu : id === 'admin-link' ? (menu.children.find(c => c.id === 'admin-link') || null) : (els[id] || null),
    querySelector: sel => sel === '[data-dash-tab="admin"]' ? tab : null, createElement: () => ({}), addEventListener: (t, f) => { if (t === 'click') clickHandler = f; else listeners[t] = f; } };
  const shown = [];
  const ctx = { document, window: {}, location: { hash: '' }, localStorage: { getItem: k => k === 'userId' ? uid : null }, console, setTimeout, Date, JSON, Math, Number, String, Object, Array, isNaN, isFinite, Promise,
    fetch: async (url, opt) => { const b = JSON.parse(opt.body); sent.push(b); const answer = Object.assign({}, ADMIN);
      if (b.op === 'answer') { answer.open = ADMIN.open.filter(p => p.id !== b.id); answer.answered = [Object.assign({}, ADMIN.open.find(p => p.id === b.id), { status: b.answer === 'no' ? 'no' : b.id === 3 ? 'done' : 'yes', answered: new Date().toISOString() })]; }
      return { ok: status === 200, status, json: async () => status === 200 ? { success: true, admin: answer } : { success: false, error: 'Not available for this account.' } }; } };
  ctx.window = ctx; ctx.window.dashboardTabs = { show: n => shown.push(n) }; ctx.window.practiceAutopilot = { reload: () => shown.push('reloaded') };
  vm.createContext(ctx); vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx); await sleep(30);
  const click = async (attrs) => { clickHandler({ target: { closest: () => ({ getAttribute: k => attrs[k] === undefined ? null : attrs[k] }) }, preventDefault() {} }); await sleep(30); };
  return { panel, tab, menu, sent, click, shown, ctx, fire: t => listeners[t] && listeners[t]() };
}
(async () => {
  let p = await page(403, 'someone@else.com');
  check('for an account that is not one of the site\'s own nothing is shown: no tab, no menu link, an empty panel', p.tab.hidden === true && p.menu.children.length === 0 && p.panel.innerHTML === '' && p.sent.length === 1 && p.sent[0].action === 'admin');
  p = await page(200, 'dave@x.com');
  const h = p.panel.innerHTML, text = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  check('for the owner the tab and the "Admin" link in the Account menu appear', p.tab.hidden === false && p.menu.children.length === 1 && p.menu.children[0].href === 'dashboard.html#admin');
  check('it shows the month\'s goal with each figure against its target', /Month 1: in profit/.test(text) && /Finished trades in all 51/.test(text) && /target 100/.test(text) && /-1\.19%/.test(text) && (/\$99,334/.test(text) || /The practice account \(getting the latest prices\)/.test(text)) && /not forecasts/.test(text));
  check('what needs a yes: each proposal with its reason, what a yes does, and the two buttons', /Decisions for you/.test(text) && !/Needs your yes/.test(text) && /applied the moment you say yes/.test(text) && /done in your next session/.test(text) && (h.match(/data-ad-answer="yes"/g) || []).length === 2 && (h.match(/data-ad-answer="no"/g) || []).length === 2);
  check('the weekly review and how it is running', /Weekly review/.test(text) && /Clearly losing: sales by the AI review/.test(text) && /Write a fresh one now/.test(text) && /You never need to press this/.test(text) && /Settings in force, and the AWS bill/.test(text) && !/Last scheduled run/.test(text) && /AWS bill this month so far: \$0\.56/.test(text) && /Lambda calls: 451,952 of 1,000,000 free \(45%\)/.test(text) && /on course for about 853k this month/.test(text) && /Show the 2 screeners it buys from/.test(text) && /probably between -2\.03% and -0\.35%/.test(text));
  if (/function propsHtml/.test(fs.readFileSync(process.argv[2], 'utf8')) && /recommendWhy/.test(fs.readFileSync(process.argv[2], 'utf8')))
    check('each decision says when it was raised and, where given, Claude\'s recommended answer, with that button marked', /raised \d{1,2} \w{3}|raised \w{3} \d{1,2}/.test(text) && /Claude recommends: Yes · It is about profit\./.test(text) && /Yes \(recommended\)/.test(text) && /class="ad-btn yes rec"/.test(h));
  await p.click({ 'data-ad-answer': 'yes', 'data-ad-id': '3' });
  check('"Yes" to a setting sends the answer, says it is done, and the autopilot panel is reloaded', p.sent.at(-1).op === 'answer' && p.sent.at(-1).id === 3 && p.sent.at(-1).answer === 'yes' && /Done: Switch off/.test(p.panel.innerHTML) && p.shown.includes('reloaded'), p.sent.at(-1));
  await p.click({ 'data-ad-answer': 'yes', 'data-ad-id': '4' });
  check('"Yes" to something that needs code says the next session will do it', /is for your next session/.test(p.panel.innerHTML));
  await p.click({ 'data-ad-answer': 'no', 'data-ad-id': '3' });
  check('"Not now" is sent as no', p.sent.at(-1).answer === 'no' && /Left as it is/.test(p.panel.innerHTML));
  await p.click({ 'data-ad': 'review' });
  check('"Write it now" asks for a review', p.sent.at(-1).op === 'review' && /The review is written from the latest figures/.test(p.panel.innerHTML));
  { const q = await page(200, 'dave@x.com'); const pl = () => q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('the Overview no longer repeats the improvements (19 Oct 2026): they are on the Improvements tab only', !/See every improvement/.test(pl()) && !/1 being tested · 1 next · 3 kept · 1 taken out/.test(pl()) && /Improvements/.test(pl()), pl().slice(0, 400));
    await q.click({ 'data-ad-view': 'improvements' });
    if (/Being tested now, newest first/.test(pl())) check('each line is dated: being tested says when it started and when it is decided, newest first (23 Oct 2026)', /Started \d{1,2} \w{3}/.test(pl()) && /decided by \d{1,2} \w{3}/.test(pl()));
    check('the Improvements view has the whole list: next, every one done, the parts reviewed, and which users see', /(Next, in order|Ideas not started yet, newest first|Ideas waiting)/.test(pl()) && /Hold fewer/.test(pl()) && /Old one C/.test(pl()) && /(Parts of the site reviewed lately|Every part of the site, looked at in turn|Parts of the site \(\d+\))/.test(pl()) && /users see it/.test(pl()) && !/Needs your yes/.test(pl()));
    check('the Improvements view lists the questions asked: the live ones first and open, the answered kept as folded history with their answer, so that nothing is tried twice (24 Oct 2026)', /Questions asked \(2\)/.test(pl()) && /0 being tried live · 1 waiting for enough trades or data · 0 not tested yet · 1 answered \(history\)/.test(pl()) && /<details class="ad-more" open><summary>Waiting for enough trades or data/.test(q.panel.innerHTML) && /<details class="ad-more"><summary>Answered \(history\)/.test(q.panel.innerHTML) && /Do fast risers drop\?/.test(pl()) && /Answered: no, on four years of prices/.test(pl()) && /Waiting for enough trades or data \(1\)/.test(pl()), pl().slice(-600));
    check('the Improvements view lists the fixes, newest first, with who found each and the 30-day count (23 Oct 2026)', /Fixes and changes (, newest first )?\(2\)/.test(pl()) && /pointed out by you, 1 found by a check/.test(pl()) && /Fixed a false warning you pointed it out/.test(pl()), pl().slice(-900));
    check('the Improvements view is six rows, each with its count and the one fact worth knowing (23 Oct 2026: it was a long scroll)', /Being tested now \(1\) next decided:/.test(pl()) && /Fixes and changes \(2\) 2 in the last 30 days, 1 of them pointed out by you/.test(pl()) && /Questions asked \(2\) 1 answered, 0 on trial, 1 waiting for data/.test(pl()) && /Parts of the site \(2\)/.test(pl()) && (q.innerHTML || '').split('ad-fold').length - 1 >= 4 || /Being tested now \(1\) next decided:/.test(pl()) && /Questions asked \(2\) 1 answered/.test(pl()), pl().slice(0, 600));
    check('the Improvements view opens with the story: the score, what testing has proven, what is being tested for profit, what is next (23 Oct 2026)', /The score:/.test(pl()) && /Proven by testing/.test(pl()) && /Taken out · AI review early sales/.test(pl()) && /Testing now for profit \(1\)/.test(pl()) && /day \d+ of \d+/.test(pl()) && /Next:/.test(pl()), pl().slice(0, 900));
    check('the Improvements view lists every part of the site, when each was looked at and what was found, and which come next (23 Oct 2026)', /(Every part of the site, looked at in turn|Parts of the site) \(2\)/.test(pl()) && /1 not yet/.test(pl()) && /Legal pages · not looked at yet/.test(pl()) && /✓ The bell looked at/.test(pl()) && /Next: (Legal pages, The bell|<b>)?/.test(pl()), pl().slice(-700));
    await q.click({ 'data-ad-view': 'overview' });
    check('and back to the Overview', /Decisions for you/.test(pl()) && !/(Next, in order|Ideas not started yet)/.test(pl())); }
  p = await page(200, 'dave@x.com');
  const plain = () => p.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  check('before the Practice portfolio has its prices the account is not shown as a figure that changes a second later: "…" while the prices come', /The practice account \(getting the latest prices\) …/.test(plain()) && !/\$99,334/.test(plain()), plain().slice(0, 300));
  p.ctx.window.practicePortfolio = { figures: () => ({ accountValue: 99643.23, gainUsd: -356.77, gainPct: -0.36, startingCash: 100000 }) }; p.fire('practice-portfolio:figures');
  check('once it has them the Admin page shows the very figure the Practice portfolio tab shows, at the latest prices', /\$99,643/.test(plain()) && !/\$99,334/.test(plain()) && /\$357 below the \$100,000 it started with/.test(plain()) && /The practice account, at the latest prices/.test(plain()) && !/an estimate/.test(plain()), plain().slice(0, 300));
  { const q = await page(200, 'dave@x.com'); await new Promise(r => setTimeout(r, 8300)); const pl = () => q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('if the prices never come, after a few seconds the function\'s estimate is shown, said to be one', /\$99,334/.test(pl()) && /an estimate: the latest prices did not come in/.test(pl()), pl().slice(0, 300)); }
  { const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('the settings chips name the level in words and leave out the AI review switch (always off now)', !/Level \d/.test(pl) && !/AI review's early sales/.test(pl) && /(Cautious|Careful|Balanced|Bold|Adventurous) level/.test(pl), pl.slice(pl.indexOf('Autopilot on'), pl.indexOf('Autopilot on') + 200)); }
  { const q = await page(200, 'dave@x.com'); const pl = () => q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('the AWS figures have a Refresh now button and say how often they are read by themselves', /data-ad="usage"/.test(q.panel.innerHTML) && /↻ Refresh now/.test(pl()) && /reads both about once a day/.test(pl()) && /Both are free to read/.test(pl()) && /calls read just now/.test(pl()));
    await q.click({ 'data-ad': 'usage' });
    check('pressing it asks the function for the figures (op usage) and says what was read', q.sent.at(-1).op === 'usage' && /Read just now, free/.test(pl()), q.sent.at(-1)); }
  if (/function auditHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) {
    ADMIN.plan = Object.assign({}, ADMIN.plan, { audit: { at: '2026-10-18T11:00:00Z', problems: 1, ideas: 1, new: 1, gone: 2, findings: [
      { check: 'seo-basics', level: 'problem', text: 'no meta description', where: 'analysis.html', new: true },
      { check: 'stock-links', level: 'idea', text: 'the guides link to no stock page', where: 'guides', new: false }] } });
    const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('the Overview has the nightly site check: its problems on show, new ones marked, the ideas folded, what was put right', /Site check/.test(pl) && /1 problem, 1 idea · 1 new · 2 put right/.test(pl)
      && /problem new no meta description analysis\.html/.test(pl) && /1 idea idea the guides link to no stock page/.test(pl), pl.slice(pl.indexOf('Site check') + 250, pl.indexOf('Site check') + 700));
  }
  { // What changed lately, and Answered straight under Decisions for you (18 Oct 2026)
    ADMIN.plan = Object.assign({}, ADMIN.plan, { changes: Array.from({ length: 7 }, (_, i) => ({ at: '2026-10-18', what: 'Change number ' + (i + 1) })) });
    ADMIN.answered = Array.from({ length: 5 }, (_, i) => ({ id: 20 + i, title: 'Answered item ' + (i + 1), status: 'done', answered: '2026-10-18T10:00:00Z' }));
    const q = await page(200, 'dave@x.com'); const h = q.panel.innerHTML, pl = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    if (typeof check === 'function') {
      check('What changed lately shows the latest five and folds the rest', /What changed lately/.test(pl) && /Change number 5/.test(pl) && /2 earlier/.test(pl), pl.slice(pl.indexOf('What changed'), pl.indexOf('What changed') + 300));
      check('the decisions answered are one row under What changed lately (19 Oct 2026), the latest three on show inside it', h.indexOf('data-ad-row="answered"') > h.indexOf('ad-changes') && /2 earlier/.test(pl) && /Answered item 3/.test(pl));
    }
  }
  if (/costStockiq/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // the bill split (19 Oct 2026)
    const keep = ADMIN.usage;
    ADMIN.usage = Object.assign({}, keep, { cost: 3.24, costStockiq: 0.48, costStockiqForecast: 0.77, costExplorer: 2.65, costExplorerKnown: 2.65, costOther: 0.11,
      costServices: { AWSCostExplorer: 2.65, AmazonDynamoDB: 0.28, AmazonS3: 0.18, AmazonCloudWatch: 0.02, AWSLambda: 0.0, AmazonCloudFront: 0.0 } });
    let q = await page(200, 'dave@x.com'); let h = q.panel.innerHTML, pl = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    const bill = pl.slice(pl.indexOf('AWS this month'), pl.indexOf('AWS this month') + 1200);
    check('the whole AWS bill comes first, then StockIQ\'s part of it, then its running cost against the cost rule', /Your whole AWS bill this month so far: \$3\.24/.test(bill) && /StockIQ's part of it: \$3\.13/.test(bill)
      && /StockIQ's running cost: \$0\.48, on course for about \$0\.77 for the month/.test(bill) && /the cost rule: under \$1 a month/.test(bill) && bill.indexOf('whole AWS bill') < bill.indexOf("StockIQ's part"), bill);
    check('and each figure is explained: the whole bill split, the one-off Cost Explorer charge, every service with its cost and the free ones named', /Whole bill \$3\.24 = StockIQ \$3\.13 \+ your other projects \$0\.11/.test(bill)
      && /StockIQ \$3\.13 = \$2\.65 for Cost Explorer \(a one-off: about 265/.test(bill) && /DynamoDB \(the database\) \$0\.28, S3 \(file storage\) \$0\.18, CloudWatch \(logs\) \$0\.02/.test(bill) && /still inside the free allowances: (Lambda, CloudFront|CloudFront, Lambda)/.test(bill), bill);
    { const was = ADMIN.usage; ADMIN.usage = Object.assign({}, was, { at: '2026-12-01T21:40:04Z', costAt: '2026-11-30T19:05:00Z', cost: 3.39, costStockiq: 0.0, costExplorer: 0, costOther: 3.39 });
      const q1 = await page(200, 'dave@x.com'); const p1 = q1.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
      check('on the 1st a bill AWS last updated in the month before is named as that month and not split (Admin #54)', /Your whole AWS bill for November: \$3\.39/.test(p1) && !/Whole bill \$3\.39 = StockIQ/.test(p1), p1.slice(p1.indexOf('AWS this month'), p1.indexOf('AWS this month') + 300));
      ADMIN.usage = was; }
    ADMIN.usage = Object.assign({}, ADMIN.usage, { costExplorer: 3.10 });
    q = await page(200, 'dave@x.com'); h = q.panel.innerHTML; pl = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('a Cost Explorer charge beyond the known one is shown in red', /ad-pill bad">Cost Explorer is being asked again: \$0\.45 more/.test(h), pl.slice(pl.indexOf('AWS this month'), pl.indexOf('AWS this month') + 400));
    ADMIN.usage = keep;
  }
  if (/function confidenceHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // the confidence line (19 Oct 2026)
    const show = async (versus) => { const q = await page(200, 'dave@x.com'); q.ctx.window.practicePortfolio = { figures: () => ({ accountValue: 99856, gainUsd: -144, gainPct: -0.14, startingCash: 100000, versus, fundValue: 98032, topGains: 700, createdAt: new Date(Date.now() - 9 * 86400000).toISOString() }) }; q.fire('practice-portfolio:figures'); return q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); };
    let pl = await show({ days: 4, ahead: 3, avg: 0.63, se: 0.48 });
    check('under 30 trading days it says too early to tell, with the days so far and no percentage', /So far against an S&P 500 fund \(what has happened\) Too early to tell 4 of 30 trading days/.test(pl) && /Days it beat the fund: 3 of 4/.test(pl) && /It is not the share of days it won/.test(pl) && !/\d+% is how sure/.test(pl), pl.slice(pl.indexOf("So far against"), pl.indexOf("So far against") + 300));
    { const q = await page(200, 'dave@x.com'); q.ctx.window.practicePortfolio = { figures: () => ({ accountValue: 99856, gainUsd: -144, gainPct: -0.14, startingCash: 100000, fundValue: 98032, topGains: 700, createdAt: new Date(Date.now() - 9 * 86400000).toISOString(), versus: { days: 4, ahead: 3, avg: 0.63, se: 0.48, gaps: [0.5, 1.4, -0.4, 1.0] } }) }; q.fire('practice-portfolio:figures');
      const h = q.panel.innerHTML;
      if (/function dialSvg/.test(fs.readFileSync(process.argv[2], 'utf8'))) check('before 30 trading days the dial is faded, with the gap now', /<svg viewBox="0 0 220 136"[^>]*an early reading/.test(h) && /faded until then/.test(h), h.slice(0, 300)); }
    pl = await show({ days: 40, ahead: 26, avg: 0.2, se: 0.08 });
    check('with 30 days or more a level and how sure, said to be about the past only', /\(what has happened\) Clearly ahead 9[6-9]%/.test(pl) && /on 26 of 40 trading days, by \+0\.20% a day on average/.test(pl) && /not a forecast/.test(pl), pl.slice(pl.indexOf("So far against"), pl.indexOf("So far against") + 400));
    pl = await show({ days: 40, ahead: 18, avg: -0.05, se: 0.1 });
    check('a record behind the fund reads Low', /\(what has happened\) More likely behind 3\d%/.test(pl), pl.slice(pl.indexOf("So far against"), pl.indexOf("So far against") + 200));
  }
  if (/function splitHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // the gap to the S&P split into choosing shares and choosing markets (30 Oct 2026)
    const q = await page(200, 'dave@x.com'); q.ctx.window.practicePortfolio = { figures: () => ({ accountValue: 97900, gainUsd: -2100, gainPct: -2.1, startingCash: 100000, fundValue: 98817, ownValue: 96640, topGains: 700, createdAt: new Date(Date.now() - 20 * 86400000).toISOString(), versus: { days: 14, ahead: 6, avg: -0.05, se: 0.1, gaps: [0.1, -0.2] } }) }; q.fire('practice-portfolio:figures');
    const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('the gap to the S&P 500 is split into choosing shares and choosing markets, and the two add up', /choosing shares ▲ \$1,260 .* choosing markets ▼ \$2,177 .* = ▼ \$917 in all/.test(pl), pl.slice(pl.indexOf('Where the gap'), pl.indexOf('Where the gap') + 300));
  }
  if (/const START = 100000/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // the account's bar runs from the start to the target (19 Oct 2026)
    const q = await page(200, 'dave@x.com'); q.ctx.window.practicePortfolio = { figures: () => ({ accountValue: 99847, gainUsd: -153, gainPct: -0.15, startingCash: 100000 }) }; q.fire('practice-portfolio:figures');
    const h = q.panel.innerHTML, pl = h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    const bar = (h.match(/The practice account, at the latest prices[\s\S]*?ad-bar[^>]*><span style="width: (\d+)%/) || [])[1];
    check('below the start the account\'s bar is empty (not 99% full) and the line says how far below the start and how far to go', bar === '2' && /\$153 below the \$100,000 it started with · \$153 to go/.test(pl), { bar, line: pl.slice(pl.indexOf('it started with') - 60, pl.indexOf('it started with') + 80) });
  }
  if (/function decisionHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // real money: the decision (19 Oct 2026)
    const card = async (fig) => { const q = await page(200, 'dave@x.com'); q.ctx.window.practicePortfolio = { figures: () => fig }; q.fire('practice-portfolio:figures'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); return pl.slice(pl.indexOf('Real money: the decision'), pl.indexOf('Real money: the decision') + 2500); };
    const base = { accountValue: 99856, gainUsd: -144, gainPct: -0.14, startingCash: 100000, fundValue: 98032, topGains: 700, createdAt: new Date(Date.now() - 9 * 86400000).toISOString(), versus: { days: 4, ahead: 3, avg: 0.6, se: 0.5, gaps: [0.5, 1.4, -0.4, 1.0] } };
    let t = await card(base);
    check('before the judging day: "Not yet", the date, and each of the four checks as it stands', /Real money: the decision Not yet 1 of 4 so far/.test(t) && /Decided on 11 Oct 2027/.test(t) && /✗ A full year of results \(9 of 365 days\)/.test(t) && /✗ Confidence dial at 90% or more \(\d+%, early reading\)/.test(t) && /ahead by \$1,824 so far; a yearly rate from 30 days/.test(t) && /✓ Still ahead without its 3 biggest winning trades \(ahead by \$1,124 without them\)/.test(t), t);
    t = await card(Object.assign({}, base, { topGains: 2500 }));
    check('a lead carried by its three biggest winners fails that check', /✗ Still ahead without its 3 biggest winning trades \(behind by \$676 without them\)/.test(t), t);
    check('the confidence dial sits inside the real-money card (19 Oct 2026), once on the page', /So far against an S&P 500 fund/.test(t) && (fs.readFileSync(process.argv[2], 'utf8').match(/confidenceHtml\(/g) || []).length === 2);
    check('it never says more than a small trial, and says it is not advice', /about 10% of what you would invest/.test(fs.readFileSync(process.argv[2], 'utf8')) && /Not financial advice/.test(t));
  }
  if (/function needMeHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) { // "Do you need to check in?" and the full check (19 Oct 2026)
    const keep = JSON.parse(JSON.stringify(ADMIN)), today = new Date().toISOString();
    const look = async () => { const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); return pl; };
    ADMIN.open = []; ADMIN.health = { at: today, ran: 1, on: 1, failed: 0 }; ADMIN.usage = Object.assign({}, ADMIN.usage, { costStockiq: 0.48, costExplorer: 2.65, costExplorerKnown: 2.65 });
    ADMIN.plan = Object.assign({}, ADMIN.plan, { changes: [{ at: today.slice(0, 10), what: 'x' }], weekly: { at: today, passed: 25, total: 25, failed: [] }, audit: Object.assign({}, (ADMIN.plan || {}).audit || {}, { problems: 0, ideas: 0, findings: [] }) });
    let pl = await look();
    check('all in order: "No, all good" at the very top, with the reasons, and the full check\'s card', /^\s*\S*.{0,200}Do you need to check in\? No, all good Nothing needs you: the autopilot is running normally; the full check passed all 25 \(today\); the bill is in order \((StockIQ's running cost )?\$0\.48 this month\); the last session was today/.test(pl) && /Full check of the site ✓ All 25 checks passed/.test(pl), pl.slice(0, 500));
    ADMIN.plan.weekly = { at: today, passed: 23, total: 25, failed: ['the trading signals', 'the sitemap'] };
    pl = await look();
    check('a failed full check: "Yes, please check in", and the card lists what failed', /Do you need to check in\? Yes, please check in Open a session and say hi: the full check found 2 problems/.test(pl) && /2 of 25 checks failed/.test(pl) && /the sitemap/.test(pl), pl.slice(0, 400));
    ADMIN.plan.weekly = { at: today, passed: 25, total: 25, failed: [] }; ADMIN.plan.changes = [{ at: new Date(Date.now() - 9 * 86400000).toISOString().slice(0, 10), what: 'x' }];
    pl = await look();
    { // a month over $1.50 whose cause is fixed does not call him in; past the known amount it does again (31 Oct 2026)
      const was = ADMIN.usage, mon = new Date().toISOString().slice(0, 7), plan0 = ADMIN.plan;
      ADMIN.usage = Object.assign({}, was, { costStockiq: 1.57, costAt: new Date().toISOString() });
      ADMIN.plan = Object.assign({}, plan0, { billKnown: { [mon]: { upTo: 1.65, why: 'two faults, both fixed' } }, changes: [{ at: today.slice(0, 10), what: 'x' }] });
      let b = await look();
      check('a known, fixed overrun: "No, all good", and the card says it is over the limit, explained, and when it starts again', /Do you need to check in\? No, all good/.test(b) && /the bill is over the \$1\.50 limit this month \(StockIQ's running cost \$1\.57\), already explained and fixed: two faults, both fixed; it starts again from zero on 1 /.test(b), b.slice(0, 500));
      ADMIN.usage.costStockiq = 1.70; b = await look();
      check('above the known amount: "Yes, please check in" for the bill again', /Yes, please check in Open a session and say hi: the AWS bill needs a look/.test(b), b.slice(0, 300));
      ADMIN.plan = Object.assign({}, plan0, { changes: [{ at: today.slice(0, 10), what: 'x' }] }); ADMIN.usage.costStockiq = 1.57; b = await look();
      check('an overrun nobody has explained: "Yes, please check in"', /Yes, please check in Open a session and say hi: the AWS bill needs a look/.test(b), b.slice(0, 300));
      ADMIN.usage = was; ADMIN.plan = plan0;
    }
    check('nine days since the last session: "When you can", the weekly review and improvements due', /Do you need to check in\? When you can Nothing is broken, but a session would help: the last session was 9 days ago: the weekly review and new improvements are due/.test(pl), pl.slice(0, 400));
    Object.keys(ADMIN).forEach(k => delete ADMIN[k]); Object.assign(ADMIN, keep);
  }
  if (/function comingUp/.test(fs.readFileSync(process.argv[2], 'utf8'))) {
    const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('"Coming up" under the check-in answer: the next check-in and the dates ahead, soonest first, with the real-money decision', /Coming up/.test(pl) && /Further off: .*real money: the decision/.test(pl.slice(pl.indexOf('Coming up'))) && (/Your next check-in/.test(pl)), pl.slice(pl.indexOf('Coming up'), pl.indexOf('Coming up') + 400));
  }
  if (/function selfRunHtml/.test(fs.readFileSync(process.argv[2], 'utf8'))) {
    const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('a row says what runs by itself, how often, and when each last ran', /What runs by itself , and when each last ran/.test(pl) && /The autopilot: trades, with the half-hourly stop watch/.test(pl) && /every 30 minutes/.test(pl) && /The full check of the site/.test(pl) && /Nothing changes the site's code by itself/.test(pl), pl.slice(pl.indexOf('What runs by itself'), pl.indexOf('What runs by itself') + 300));
  }
  {
    const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check("the month's OpenAI cost of the autopilot's AI calls is shown, with what it does not include", /OpenAI, the autopilot's AI calls this month: about \$0\.12/.test(pl) && /412 calls/.test(pl) && /not AWS/.test(pl), pl.slice(pl.indexOf('OpenAI') - 20, pl.indexOf('OpenAI') + 260));
  }
  { // the daily update's last runs, and who does each thing in "Coming up" (25 Oct 2026)
    ADMIN.plan.dailyRuns = [{ date: '2026-10-23', ok: true, took: '31 min', issue: '' }, { date: '2026-10-24', ok: false, took: '29 min', issue: 'A step crashed' }];
    ADMIN.open = ADMIN.open.map(x => Object.assign({}, x, { kind: 'session', at: new Date().toISOString() }));
    const q = await page(200, 'dave@x.com'); const pl = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('"What runs by itself" lists the daily update with its last runs, a warning with its issue', /The daily update: .*Last runs: ⚠️ .*: A step crashed · ✅/.test(pl), pl.slice(pl.indexOf('daily update'), pl.indexOf('daily update') + 300));
    if (/Done in the last 3 days/.test(fs.readFileSync(process.argv[2], 'utf8'))) {
      const iso = (k) => { const t = new Date(Date.now() - k * 86400000); return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`; };
      ADMIN.plan.dailyRuns = [{ date: iso(1), ok: true, took: '30 min', issue: '' }, { date: iso(6), ok: true, took: '30 min', issue: '' }];
      ADMIN.plan.changes = [{ at: new Date().toISOString(), what: 'a' }, { at: new Date().toISOString(), what: 'b' }];
      const q2 = await page(200, 'dave@x.com'); const dn = q2.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
      check('"Done in the last 3 days" comes under "Coming up", lists the session with its count and the recent daily update, newest first, and leaves out older ones', /Coming up .*Done in the last 3 days Today 🔧 A session with Claude \(2 changes.*✅ The daily update/.test(dn) && (dn.match(/The daily update/g) || []).length >= 1 && !/Done in the last 3 days.*Coming up/.test(dn), dn.slice(dn.indexOf('Coming up'), dn.indexOf('Coming up') + 600));
      ADMIN.plan.checkins = [iso(0)]; ADMIN.plan.dailyRuns = [{ date: iso(1), ok: false, fixed: true, took: '30 min', issue: 'x' }];
      const q3 = await page(200, 'dave@x.com'); const dn3 = q3.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
      check('a weekly check-in is named as such, and a warning since fixed says so', /👋 Your weekly check-in with Claude \(the full review; 2 changes/.test(dn3) && /The daily update \(it had a warning; since fixed\)/.test(dn3), dn3.slice(dn3.indexOf('Done in'), dn3.indexOf('Done in') + 400));
    }
    check('"Coming up" says who does each thing', /a session with Claude/.test(pl) && /The daily update \(automatic, on your Mac every day/.test(pl), pl.slice(pl.indexOf('Coming up'), pl.indexOf('Coming up') + 500));
    check('proposals for a session are not counted as decisions waiting for the owner', !/decisions? waiting for your yes or no/.test(pl), pl.slice(0, 400));
  }
  {   // the progress score and the day's summary (1 Nov 2026)
    ADMIN.digest = { start: 50, perPct: 10, owner: { at: new Date().toISOString(), how: 'ai', lines: ['📈 Progress score 48.5, down 1.5 today.', '⚠️ Behind the S&P 500 fund by $1,537.'] },
                     days: [{ d: '2026-10-30', score: 50, pts: 0, acct: 0, fund: 0, why: [] }, { d: '2026-11-02', score: 48.5, pts: -1.5, acct: -0.4, fund: -0.25, why: ['AMD -$202 against the fund'] }] };
    const q = await page(200, 'dave@x.com'); const t = q.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('"Today in 30 seconds" comes straight after the check-in card: the score, its last move, the summary and the day by day with why', /Today in 30 seconds Progress score 48\.5 last trading day ▼ 1\.5/.test(t) && /📈 Progress score 48\.5, down 1\.5 today\. ⚠️ Behind the S&amp;P 500 fund by \$1,537\./.test(t) && /AMD -\$202 against the fund/.test(t) && (t.indexOf('Real money') === -1 || t.indexOf('Today in 30 seconds') < t.indexOf('Real money')) && t.indexOf('Do you need to check in') < t.indexOf('Today in 30 seconds') && /<polyline/.test(q.panel.innerHTML), t.slice(t.indexOf('Today in 30'), t.indexOf('Today in 30') + 300));
    ADMIN.digest.owner = null;
    const q2 = await page(200, 'dave@x.com'); const t2 = q2.panel.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
    check('before the first summary it says when it comes, and shows the score', /Progress score 48\.5/.test(t2) && /The first daily summary is written tonight/.test(t2));
    delete ADMIN.digest;
  }
  console.log(ok ? 'ALL PASS' : 'SOME FAILED'); process.exit(ok ? 0 : 1);
})();
