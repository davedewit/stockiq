// How long does a link that starts a report take to start it, and how many times does the page try? (Admin #61, 4 Dec 2026)
// Opens analysis.html with the kind of link the daily screener pages, the market panel and the dashboard use, in headless Chrome under an
// ordinary browser name, and times: every runAnalysis call (the page logs one), and the first request to the single-stock report function.
// Read-only: files are served from a folder, GETs go through, every POST is answered here (the tracker says 0 uses so far, the report is a stub).
//   WEB=<folder> node check-tools/autorun_check.js [query]        the files of that folder (default: ../website); query default
//                                                                   symbol=AAPL&option=1&subOption=custom&autorun=true
//   Other kinds of link to try:  option=3&subOption=8&autorun=true   (a screener)   option=72&coinSymbol=BTC&autorun=true   (a coin)
// Passes when the run with the symbol starts within 1000 ms of the page opening, the report is asked for once and within 3 s (stand-in answers).
const { spawn } = require('child_process'); const os = require('os'), fs = require('fs'), path = require('path'), http = require('http');
const WEB = process.env.WEB || path.join(__dirname, '..', '..', 'website'), PORT = 9352, HTTP = 8794;
const QUERY = process.argv[2] || 'symbol=AAPL&option=1&subOption=custom&autorun=true';
const MAP = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'lambda-url-mapping.json'), 'utf8')); const url = n => Object.keys(MAP).find(k => k === n) ? MAP[n] : null;
const TRACKER = url('stockiq-daily-usage-tracker-anonymous'), REPORT = url('stockiq-option-1-1-custom-analysis');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const server = http.createServer((q, r) => {
  const name = decodeURIComponent(q.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  fs.readFile(path.join(WEB, name), (err, body) => { if (err || name.includes('..')) { r.writeHead(404); r.end(''); return; } r.writeHead(200, { 'Content-Type': TYPES[path.extname(name)] || 'application/octet-stream' }); r.end(body); });
});
(async () => {
  await new Promise(r => server.listen(HTTP, '127.0.0.1', r));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'autorun-'));
  const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${dir}`, '--no-first-run', '--window-size=1440,900', 'about:blank'], { stdio: 'ignore' });
  let bad = 0;
  try {
    let targets = null;
    for (let i = 0; i < 40 && !targets; i++) { await sleep(250); try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json(); } catch (e) { /* not up yet */ } }
    const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => { ws.onopen = r; });
    let id = 0; const waiting = {}; let t0 = 0; const calls = [], posts = [];
    const send = (method, params = {}) => new Promise(r => { waiting[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (d.id && waiting[d.id]) { waiting[d.id](d.result || d.error); delete waiting[d.id]; return; }
      if (d.method === 'Runtime.consoleAPICalled') {
        const text = d.params.args.map(a => a.value).join(' ');
        if (process.env.DEBUG) console.log('  console:', text.slice(0, 160));
        if (/runAnalysis called with/.test(text)) calls.push({ at: Math.round(performance.now() - t0), text: text.replace('🔍 ', '') });
      }
      if (d.method === 'Fetch.requestPaused') {
        const q = d.params.request;
        if (q.method === 'GET' || !/^https:/.test(q.url) && q.method !== 'POST') { send('Fetch.continueRequest', { requestId: d.params.requestId }); return; }
        const which = TRACKER && q.url.startsWith(TRACKER) ? 'tracker' : REPORT && q.url.startsWith(REPORT) ? 'report' : 'other';
        if (q.method === 'POST') posts.push({ at: Math.round(performance.now() - t0), which });
        let sym = null; try { sym = JSON.parse(q.postData || '{}').symbol; } catch (e) { /* not JSON */ }
        const reply = which === 'tracker' ? { usage: 0 } : which === 'report' ? { error: 'stand-in' } : sym ? { suggestions: [{ symbol: String(sym).toUpperCase() }] } : {};   // the lookup of a typed name knows every code
        send('Fetch.fulfillRequest', { requestId: d.params.requestId, responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Access-Control-Allow-Origin', value: '*' }, { name: 'Access-Control-Allow-Headers', value: '*' }, { name: 'Access-Control-Allow-Methods', value: '*' }], body: Buffer.from(JSON.stringify(reply)).toString('base64') });
      }
    };
    await send('Page.enable'); await send('Runtime.enable'); await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
    await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36' });
    // note, with each runAnalysis call the page logs, whether the symbol box already holds the symbol (a call with an empty box stops at once)
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `(function () { var l = console.log; console.log = function () { try { if (String(arguments[0]).indexOf('runAnalysis called with') >= 0) { var e = document.getElementById('symbols-input'); arguments[0] += ' [box: ' + (e && e.value ? e.value : 'empty') + ']'; } } catch (x) {} return l.apply(console, arguments); }; })();` });
    t0 = performance.now(); await send('Page.navigate', { url: `http://127.0.0.1:${HTTP}/analysis.html?${QUERY}` });
    await sleep(6000);
    console.log('link:', QUERY);
    console.log('runAnalysis calls:', calls.length, calls.map(c => c.at + 'ms ' + (c.text.match(/\[box: [^\]]*\]/) || [''])[0]).join(', '));
    const rep = posts.filter(p => p.which === 'report'); const first = rep.length ? rep[0].at : null;
    console.log('requests to the report function:', rep.length, 'first at', first === null ? 'never' : first + 'ms', '| tracker requests:', posts.filter(p => p.which === 'tracker').length);
    const wantsReport = /subOption=custom/.test(QUERY) && /symbol=/.test(QUERY);
    if (wantsReport) {
      // What counts is when the run that really starts does so (the first call whose symbol box is filled): the earlier calls with an empty
      // box stop at once, and one that comes while a run is going is ignored ("Analysis already in progress"). 4 Dec 2026: the daily review had
      // proposed (#61) that a link waits 3 s; measured, the real run starts at about 0.55 s (the page fills the box at 0.5 s) and the call at
      // 3 s is ignored, so what is guarded here is that it stays quick and runs once.
      const real = calls.find(c => !/\[box: empty\]/.test(c.text));
      if (!real) { console.log('FAIL: no runAnalysis call ever had the symbol in its box'); bad = 1; }
      else if (real.at > 1000) { console.log(`FAIL: the run with the symbol starts only at ${real.at} ms (it should be within 1000 ms)`); bad = 1; }
      if (first === null || first > 3000) { console.log(`FAIL: the report was asked for ${first === null ? 'never' : 'only at ' + first + ' ms'} (within 3000 ms with these stand-ins)`); bad = 1; }
      if (rep.length > 1) { console.log(`FAIL: the report function was asked ${rep.length} times for one link`); bad = 1; }
    }
    if (!bad) console.log('PASS');
  } finally { chrome.kill(); server.close(); }
  process.exit(bad);
})().catch(e => { console.error(e); process.exit(2); });
