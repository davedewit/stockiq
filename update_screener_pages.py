#!/usr/bin/env python3
"""Daily public screener pages (24 Oct 2026; the traffic plan's first build, item #9 the owner said yes to on the Admin page).

One indexable page a screener, at the top of the site (website/screener-<slug>.html), plus a hub (website/screeners-today.html):
the day's top 10 by the trend score with why each ranks there, how the whole list stands, the lowest 5 and the full ranking,
each share linked to its stock page when it has one. Meant to answer searches like "ASX 200 top momentum stocks today".

Where the figures come from: the screener coordinator on AWS (the same function the dashboard's "Run in Background" uses),
called without an account, so nothing is saved to anyone's history. No call to Yahoo from this Mac.
A screener that fails, or returns fewer than half its list, keeps yesterday's page. Refuses to write anything when fewer than
half the screeners answer.

Run by the daily deploy (deploy-to-s3.sh, the UPDATE_STOCK_NEWS block). By hand:
    python3 update_screener_pages.py               all of them
    python3 update_screener_pages.py 3-8 5-dax40   only these (the hub is still rewritten)
    python3 update_screener_pages.py --dry-run     fetch and build, write nothing
    PAGES_OUT=<folder> python3 update_screener_pages.py   write into a staged copy instead of website/

Wording rule (site-overview.md section 8b): describe, never advise. No "buy", "sell", "picks", "target".
"""
import csv, html, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
WEBSITE = '/Users/dave/VSCODE/website'
OUT = os.environ.get('PAGES_OUT') or WEBSITE
STATE = os.path.join(HERE, 'screener_pages_state.json')      # yesterday's top 10s (gitignored, like every *.json here)
COORD = 'https://ls6j5jqwl5iitwjt5va3jd6mbm0zhgyr.lambda-url.us-east-1.on.aws/'
SITE = 'https://stockiq.tech/'

# key: (slug, name, region, about the index)
SCREENERS = {
    '3-8': ('dow-jones-30', 'Dow Jones 30', 'US', 'the 30 large US companies of the Dow Jones Industrial Average'),
    '3-7': ('nasdaq-100', 'NASDAQ 100', 'US', 'the 100 largest non-financial companies listed on the Nasdaq'),
    '3-3': ('sp-500', 'S&P 500', 'US', 'the 500 large US companies of the S&P 500'),
    '3-6': ('russell-2000', 'Russell 2000', 'US', 'about 1,800 smaller US companies of the Russell 2000 (the list is not refreshed by its provider: a few members have since changed)'),
    '5-tsx60': ('tsx-60', 'TSX 60', 'Americas', 'the 60 largest companies on the Toronto Stock Exchange'),
    '5-bovespa': ('bovespa', 'Bovespa (Ibovespa)', 'Americas', "the main index of Brazil's São Paulo exchange (B3)"),
    '5-ipc': ('mexico-ipc', 'Mexico IPC', 'Americas', "the main index of the Mexican Stock Exchange"),
    '5-ftse100': ('ftse-100', 'FTSE 100', 'Europe', 'the 100 largest companies on the London Stock Exchange'),
    '5-dax40': ('dax-40', 'DAX 40', 'Europe', "Germany's 40 largest listed companies"),
    '5-cac40': ('cac-40', 'CAC 40', 'Europe', "France's 40 largest listed companies"),
    '5-sx5e': ('euro-stoxx-50', 'Euro Stoxx 50', 'Europe', '50 of the largest companies of the euro area'),
    '5-aex': ('aex', 'AEX', 'Europe', 'the 30 largest companies on Euronext Amsterdam'),
    '5-smi': ('smi', 'SMI', 'Europe', "Switzerland's 20 largest listed companies"),
    '5-ftsemib': ('ftse-mib', 'FTSE MIB', 'Europe', "Italy's 40 largest listed companies"),
    '5-ibex35': ('ibex-35', 'IBEX 35', 'Europe', "Spain's 35 largest listed companies"),
    '5-omx30': ('omx-stockholm-30', 'OMX Stockholm 30', 'Europe', 'the 30 most traded shares in Stockholm'),
    '4-200': ('asx-200', 'ASX 200', 'Asia-Pacific', "Australia's 200 largest listed companies"),
    '5-nikkei225': ('nikkei-225', 'Nikkei 225', 'Asia-Pacific', '225 large companies on the Tokyo Stock Exchange'),
    '5-hangseng': ('hang-seng', 'Hang Seng', 'Asia-Pacific', 'the largest companies on the Hong Kong exchange'),
    '5-csi300': ('csi-300', 'CSI 300', 'Asia-Pacific', 'the 300 largest shares of the Shanghai and Shenzhen exchanges'),
    '5-kospi200': ('kospi-200', 'KOSPI 200', 'Asia-Pacific', "200 large companies of South Korea's main market"),
    '5-tw50': ('taiwan-50', 'Taiwan 50', 'Asia-Pacific', 'the 50 largest companies on the Taiwan Stock Exchange'),
    '5-sensex': ('sensex', 'BSE Sensex', 'Asia-Pacific', "30 large Indian companies (the BSE Sensex, priced on the NSE)"),
    '5-sti': ('sti', 'Straits Times Index (STI)', 'Asia-Pacific', "Singapore's 30 largest listed companies"),
    '5-nzx50': ('nzx-50', 'NZX 50', 'Asia-Pacific', "New Zealand's 50 largest listed companies"),
}
BIG_LIST, HEAD_ROWS, TAIL_ROWS = 600, 250, 50     # a list over 600 shares shows its top 250 and lowest 50 in the folded ranking
REGIONS = ('US', 'Americas', 'Europe', 'Asia-Pacific')
SECTION = {'US': 3, 'Europe': 4, 'Asia-Pacific': 5, 'Americas': 6}      # the analysis page's section for each region (its Screeners menu)
# the number runAnalysis knows a screener by, where it is not the coordinator key's first part (the ASX is 4-… there and 5 on the page,
# the FTSE 100 the other way round)
RUN_AS = {'4-200': 5, '5-ftse100': 4}


def run_link(key):
    """The analysis page, opened on the screener's own section and running it at once (24 Oct 2026, the owner: the button "just
    takes me to the page where i can click to run it", and to the Asia-Pacific section for Mexico)."""
    option, sub = key.split('-', 1)
    run = RUN_AS.get(key, int(option))
    section = SECTION[SCREENERS[key][2]]
    return f'analysis.html?option={section}' + (f'&run={run}' if run != section else '') + f'&subOption={sub}&autorun=true'



LABELS = {'STRONG_BUY': 'Strongly positive', 'BUY': 'Positive', 'MODERATE_BUY': 'Slightly positive', 'HOLD': 'Mixed',
          'MODERATE_SELL': 'Slightly negative', 'SELL': 'Negative', 'STRONG_SELL': 'Strongly negative'}
SIGNS = {'USD': '$', 'AUD': 'A$', 'CAD': 'C$', 'EUR': '€', 'JPY': '¥', 'HKD': 'HK$', 'SGD': 'S$', 'NZD': 'NZ$', 'INR': '₹',
         'KRW': '₩', 'GBP': '£'}


def esc(s):
    return html.escape(str(s), quote=True)


def money(price, cur):
    try:
        p = float(price)
    except (TypeError, ValueError):
        return '–'
    if cur == 'GBp':
        return f'{p:,.2f}p'
    places = 0 if cur in ('JPY', 'KRW') else 2
    sign = SIGNS.get(cur)
    return f'{sign}{p:,.{places}f}' if sign else f'{cur or ""} {p:,.{places}f}'.strip()


def pct(v, places=1):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return '–'
    return f'{v:+.{places}f}%'


NAMES_CACHE = os.path.join(HERE, 'screener_names.json')       # names asked of the price function once (gitignored)
PROXY = 'https://dohdeb4vpu67fa2tq3ax56ls4i0rshvm.lambda-url.us-east-1.on.aws/'


def load_names():
    """Company names: stocks.txt, then the analysis page's own name tables (screeners.js, the Nikkei table), then the names
    asked of the price function before."""
    names = {}
    for src in ('screeners.js', 'analysis-functions.js'):
        try:
            text = open(os.path.join(WEBSITE, src), encoding='utf-8').read()
        except OSError:
            continue
        for sym, nm in re.findall(r"""['"]([A-Z0-9][A-Z0-9.&-]{0,14})['"]\s*:\s*['"]([^'"\n]{2,60})['"]""", text):
            if '.' in sym or sym.isalpha():
                names.setdefault(sym.upper(), nm)
    with open(os.path.join(WEBSITE, 'stocks.txt'), newline='') as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[0].strip():
                names[row[0].strip().upper()] = row[1].strip()
    try:
        for k, v in json.load(open(NAMES_CACHE)).items():
            names.setdefault(k, v)
    except (OSError, ValueError):
        pass
    return names


def fill_names(names, symbols, dry):
    """Ask the price function (on AWS) for the names still missing, once each; remembered in screener_names.json."""
    missing = sorted({s.upper() for s in symbols} - set(names))
    if not missing:
        return

    def one(sym):
        try:
            with urllib.request.urlopen(PROXY + '?symbol=' + urllib.parse.quote(sym), timeout=20) as r:
                meta = json.loads(r.read())['chart']['result'][0]['meta']
            return sym, (meta.get('longName') or meta.get('shortName') or '').strip()
        except Exception:
            return sym, ''
    with ThreadPoolExecutor(max_workers=8) as pool:
        found = {s: n for s, n in pool.map(one, missing) if n}
    names.update(found)
    print(f'   names: {len(found)} of {len(missing)} missing names found')
    if found and not dry:
        try:
            cache = json.load(open(NAMES_CACHE))
        except (OSError, ValueError):
            cache = {}
        cache.update(found)
        with open(NAMES_CACHE, 'w') as f:
            json.dump(cache, f, sort_keys=True)


def fetch(key):
    option, sub = key.split('-', 1)
    body = json.dumps({'option': option, 'subOption': sub}).encode()
    for attempt in range(2):
        try:
            req = urllib.request.Request(COORD, data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read())
            if d.get('success') and d.get('results'):
                return d
        except Exception as e:
            err = f'{type(e).__name__}: {e}'
            time.sleep(5)
    return None


def reasons(stock):
    out = []
    for line in stock.get('score_breakdown') or []:
        line = str(line).strip()
        if not line or line.upper().startswith('TREND SCORE') or 'PRE-SCALE' in line.upper():
            continue
        out.append(line)
    return out


def stock_link(sym, names, pages):
    name = names.get(sym.upper(), '')
    if sym.upper() in pages:
        return f'<a href="stocks/{esc(sym)}.html"><strong>{esc(sym)}</strong></a>', name
    # no stock page on the site: the share's full analysis instead (24 Oct 2026, the owner: some shares were not clickable). nofollow, so
    # that a search engine's crawler does not set off an analysis
    q = urllib.parse.quote(sym)
    return f'<a href="analysis.html?symbol={q}&amp;option=1&amp;subOption=custom&amp;autorun=true" rel="nofollow" title="Run the full analysis of {esc(sym)}"><strong>{esc(sym)}</strong></a>', name


HEAD = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <meta name="description" content="{desc}">
    <meta name="robots" content="index, follow">
    <link rel="canonical" href="{url}">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{desc}">
    <meta property="og:url" content="{url}">
    <meta property="og:type" content="website">
    <link rel="icon" type="image/png" href="stockiq-logo.png">
    <style>
        html, body {{ background: #0f0f0f !important; transition: none !important; }}
        [data-theme="light"] html, [data-theme="light"] body {{ background: #ffffff !important; }}
        .top-nav {{ top: 0 !important; }}
        body {{ padding-top: 64px !important; }}
        .mobile-menu {{ top: 64px !important; height: calc(100vh - 64px) !important; }}
        .sp-wrap {{ max-width: 960px; margin: 20px auto; padding: 30px 20px; color: var(--text-primary); }}
        .sp-wrap h1 {{ font-size: 1.9rem; margin: 0 0 10px; }}
        .sp-wrap h2 {{ font-size: 1.35rem; margin: 34px 0 12px; }}
        .sp-muted {{ color: var(--text-secondary); }}
        .sp-card {{ background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px; padding: 18px 20px; margin: 16px 0; line-height: 1.6; }}
        .sp-table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; font-variant-numeric: tabular-nums; }}
        .sp-table th, .sp-table td {{ padding: 8px 6px; border-bottom: 1px solid var(--border-color); text-align: left; vertical-align: top; }}
        .sp-table th {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: .04em; color: var(--text-secondary); }}
        .sp-table td.n, .sp-table th.n {{ text-align: right; white-space: nowrap; }}
        .sp-hub {{ table-layout: fixed; }} .sp-hub col.c1 {{ width: 26%; }} .sp-hub col.c3 {{ width: 24%; }} .sp-hub col.c4 {{ width: 17%; }}
        .sp-table a {{ color: #3b82f6; text-decoration: none; }}
        .sp-up {{ color: #16a34a; }} .sp-down {{ color: #dc2626; }}
        .sp-why {{ margin: 4px 0 0; padding-left: 18px; color: var(--text-secondary); font-size: 0.85rem; }}
        .sp-tag {{ display: inline-block; font-size: 0.72rem; padding: 1px 7px; border-radius: 10px; border: 1px solid var(--border-color); color: var(--text-secondary); margin-left: 6px; }}
        .sp-links a {{ display: inline-block; margin: 0 8px 8px 0; padding: 6px 10px; border: 1px solid var(--border-color); border-radius: 6px; text-decoration: none; color: #3b82f6; font-size: 0.9rem; }}
        .sp-cta {{ display: inline-block; background: #007bff; color: #fff !important; padding: 12px 26px; border-radius: 8px; text-decoration: none; font-weight: 700; margin: 6px 8px 6px 0; }}
        .sp-scroll {{ overflow-x: auto; }}
        @media (max-width: 640px) {{ .sp-hide {{ display: none; }} .sp-wrap h1 {{ font-size: 1.5rem; }}
            /* the tables fit a phone, so they do not shift sideways and a swipe brings out the market panel (24 Oct 2026) */
            .sp-table {{ font-size: 0.85rem; }} .sp-table th, .sp-table td {{ padding: 7px 4px; }}
            .sp-table th {{ letter-spacing: 0; white-space: normal !important; }} .sp-hub td.n {{ white-space: normal; }} }}
    </style>
    <script>
        const savedTheme = localStorage.getItem('theme');
        const manualOverride = localStorage.getItem('manualOverride');
        const hour = new Date().getHours();
        const autoTheme = (hour >= 18 || hour < 6) ? 'dark' : 'light';
        const theme = (manualOverride === 'true' && savedTheme) ? savedTheme : autoTheme;
        document.documentElement.setAttribute('data-theme', theme);
    </script>
    <link rel="stylesheet" href="styles.css">
    <script src="theme.js"></script>
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-WVETNMPF8V"></script>
    <script>window.dataLayer = window.dataLayer || []; function gtag(){{dataLayer.push(arguments);}} gtag('js', new Date()); gtag('config', 'G-WVETNMPF8V');</script>
<!-- AUTOPILOT_BELL_START: the AI autopilot's practice buys and sells in the notification bell, for signed-in visitors only --><script>(function(){{try{{var u=localStorage.getItem('userId');if(u&&u!=='anonymous'&&!window.autopilotBell){{var s=document.createElement('script');s.src='autopilot-bell.js?h='+Math.floor(Date.now()/36e5);s.async=true;document.head.appendChild(s);}}}}catch(e){{}}}})();</script><!-- AUTOPILOT_BELL_END -->
    <script type="application/ld+json">{ld}</script>
</head>
<body>
'''


# The market panel on the right (24 Oct 2026; experiment market-panel-pages): the dashboard's arrangement, without its news
# section. On a desktop 1401px and wider it stays in view beside the list and scrolls by itself; on a phone the green button or a
# swipe from the right brings it out (mobile-sidebar.js). market-panel.js fills it; live-market.js (loaded by theme.js) keeps it moving.
PANEL = """
    <!-- MARKET_PANEL_START -->
    <div id="news-panel" style="position: fixed; right: 20px; top: 84px; bottom: 20px; width: 330px; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px; padding: 15px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); z-index: 99; overflow-y: auto;">
        <div style="border-radius: 8px; padding: 8px 4px; margin-bottom: 20px;">
            <div style="text-align: center; padding: 8px; background: #000; border-radius: 6px; margin-bottom: 10px;">
                <span style="color: #4ade80; font-size: 12px;"><span id="market-status-sidebar">● U.S. markets open in</span> <span id="market-countdown-sidebar">--</span></span>
            </div>
            <div id="market-tabs-sidebar" style="display: flex; gap: 5px; margin-bottom: 10px; overflow-x: auto; overflow-y: hidden; white-space: nowrap; scrollbar-width: thin;">
                <button class="market-tab-sidebar active" data-tab="us">US</button>
                <button class="market-tab-sidebar" data-tab="europe">Europe</button>
                <button class="market-tab-sidebar" data-tab="asia">Asia</button>
                <button class="market-tab-sidebar" data-tab="cryptocurrencies">Crypto</button>
                <button class="market-tab-sidebar" data-tab="rates">Rates</button>
                <button class="market-tab-sidebar" data-tab="commodities">Commodities</button>
                <button class="market-tab-sidebar" data-tab="currencies">Currencies</button>
            </div>
            <div id="market-data-sidebar-container" style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; max-width: 100%;"></div>
            <div style="display: flex; justify-content: center; gap: 10px; margin-top: 10px;">
                <button id="nav-left-sidebar" aria-label="Previous market" style="background: rgba(0,0,0,0.5); border: 1px solid var(--border-color); color: white; width: 32px; height: 32px; border-radius: 50%; cursor: pointer; font-size: 18px; display: flex; align-items: center; justify-content: center; touch-action: manipulation;">&lsaquo;</button>
                <button id="nav-right-sidebar" aria-label="Next market" style="background: rgba(0,0,0,0.5); border: 1px solid var(--border-color); color: white; width: 32px; height: 32px; border-radius: 50%; cursor: pointer; font-size: 18px; display: flex; align-items: center; justify-content: center; touch-action: manipulation;">&rsaquo;</button>
            </div>
            <div id="loading-sidebar" style="padding: 20px;" aria-label="Getting the market data"><div class="spinner" style="width: 24px; height: 24px; border-width: 3px; margin: 0 auto;"></div></div>
        </div>
        <div style="padding: 8px; margin-bottom: 20px;"><h4 style="color: var(--text-primary); margin: 0 0 6px 0; font-size: 0.8rem;">🔥 Trending Tickers</h4><div id="trending-tickers-container"></div></div>
        <div style="padding: 20px 8px 8px; margin-bottom: 20px; border-top: 2px solid var(--border-color);"><h4 style="color: var(--text-primary); margin: 0 0 6px 0; font-size: 0.8rem;">🚀 Top Gainers</h4><div id="gainers-tickers-container"></div></div>
        <div style="padding: 20px 8px 8px; margin-bottom: 20px; border-top: 2px solid var(--border-color);"><h4 style="color: var(--text-primary); margin: 0 0 6px 0; font-size: 0.8rem;">📉 Top Losers</h4><div id="losers-tickers-container"></div></div>
        <div style="padding: 20px 8px 8px; border-top: 2px solid var(--border-color);"><h4 style="color: var(--text-primary); margin: 0 0 6px 0; font-size: 0.8rem;">🔥 Most Active</h4><div id="active-tickers-container"></div></div>
    </div>
    <button id="mobile-sidebar-toggle" onclick="toggleMobileSidebar()" aria-label="Market data" style="display: none; position: fixed; bottom: 20px; right: 20px; background: #22c55e; color: white; border: none; border-radius: 50%; width: 56px; height: 56px; box-shadow: 0 4px 12px rgba(34,197,94,0.4); z-index: 9999; cursor: pointer; align-items: center; justify-content: center;">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line></svg>
    </button>
    <div id="mobile-sidebar-overlay" onclick="closeMobileSidebar()" style="display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.7); z-index: 10000; opacity: 0; transition: opacity 0.3s ease;"></div>
    <div id="mobile-sidebar-modal" style="display: none; position: fixed; top: 0; right: -100%; width: 90%; max-width: 400px; height: 100%; background: var(--card-bg); z-index: 10001; overflow-y: auto; -webkit-overflow-scrolling: touch; transition: right 0.3s ease; box-shadow: -4px 0 20px rgba(0,0,0,0.3);">
        <div style="position: sticky; top: 0; background: var(--card-bg); padding: 15px; border-bottom: 1px solid var(--border-color); display: flex; justify-content: space-between; align-items: center; z-index: 1;">
            <h3 style="margin: 0; color: var(--text-primary);">Market Data</h3>
            <button onclick="closeMobileSidebar()" aria-label="Close" style="background: none; border: none; font-size: 28px; cursor: pointer; color: var(--text-primary);">&times;</button>
        </div>
        <div id="mobile-sidebar-content" style="padding: 15px;"></div>
    </div>
    <script>
        // The panel moves into the phone sidebar and back (mobile-sidebar.js calls these; it replaces the two below it).
        function fillMobileSidebar() {
            var content = document.getElementById('mobile-sidebar-content'), panel = document.getElementById('news-panel');
            if (!content || !panel || panel.parentElement === content) return;
            content.appendChild(panel);
            if (window.marketPanel) window.marketPanel.refresh();
        }
        function emptyMobileSidebar() {
            var content = document.getElementById('mobile-sidebar-content'), panel = document.getElementById('news-panel'), modal = document.getElementById('mobile-sidebar-modal');
            if (!panel || panel.parentElement !== content) return;
            document.body.insertBefore(panel, modal);
            if (window.marketPanel) window.marketPanel.refresh();
        }
        function toggleMobileSidebar() {
            var overlay = document.getElementById('mobile-sidebar-overlay'), modal = document.getElementById('mobile-sidebar-modal');
            fillMobileSidebar(); overlay.style.display = 'block'; modal.style.display = 'block';
            requestAnimationFrame(function () { overlay.style.opacity = '1'; modal.style.right = '0'; });
        }
        function closeMobileSidebar() {
            var overlay = document.getElementById('mobile-sidebar-overlay'), modal = document.getElementById('mobile-sidebar-modal');
            overlay.style.opacity = '0'; modal.style.right = '-100%';
            setTimeout(function () { overlay.style.display = 'none'; modal.style.display = 'none'; emptyMobileSidebar(); }, 300);
        }
    </script>
    <script src="market-panel.js?v=3"></script>
    <script src="mobile-sidebar.js?v=2"></script>
    <!-- MARKET_PANEL_END -->
"""
# The panel's layout, in the page's head (24 Oct 2026, the owner: on a first visit the page "loads without the right side bar for
# extremely brief period then adjust[s]": the room for the panel was made by a style at the end of the page, so the content was
# first drawn at full width and then moved left)
PANEL_CSS = """
    <style>
        #news-panel { position: fixed; right: 20px; top: 84px; bottom: 20px; width: 330px; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px; padding: 15px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); z-index: 99; overflow-y: auto; }
        @media (max-width: 1400px) { #news-panel { display: none; } }
        @media (min-width: 1401px) { body { padding-right: 350px; } }
        @media (max-width: 768px) { #news-panel { display: none !important; } #mobile-sidebar-toggle { display: flex !important; } }
        @media (min-width: 769px) { #mobile-sidebar-toggle { display: none !important; } }
        #mobile-sidebar-content #news-panel { display: block !important; position: static !important; width: 100% !important; box-shadow: none; border: none; padding: 0; }
        #market-tabs-sidebar { scrollbar-width: none; }
        #market-tabs-sidebar::-webkit-scrollbar { display: none; }
        @media (min-width: 1401px) { #market-tabs-sidebar { mask-image: linear-gradient(to right, black calc(100% - 30px), transparent 100%); -webkit-mask-image: linear-gradient(to right, black calc(100% - 30px), transparent 100%); padding-right: 40px; } }
        .market-tab-sidebar { padding: 4px 10px; background: transparent; border: 1px solid var(--border-color); color: var(--text-secondary); cursor: pointer; border-radius: 4px; font-size: 11px; white-space: nowrap; transition: all 0.2s; }
        .market-tab-sidebar:hover { background: rgba(255,255,255,0.05); }
        .market-tab-sidebar.active { background: #3b82f6; color: white; border-color: #3b82f6; }
        .market-item-sidebar { padding: 6px 4px; background: rgba(255,255,255,0.02); border: 1px solid var(--border-color); border-radius: 6px; display: flex; flex-direction: column; min-width: 0; transition: background 0.2s; }
        .market-item-sidebar:hover { background: var(--hover-bg); }
        .market-item-sidebar-name { font-size: 10px; color: var(--text-secondary); margin-bottom: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .market-item-sidebar-value { font-size: 14px; font-weight: 600; color: var(--text-primary); margin-bottom: 2px; }
        .market-item-sidebar-chart { height: 24px; margin: 2px 0; width: 100%; }
        .market-item-sidebar-change { font-size: 10px; font-weight: 500; white-space: nowrap; overflow: hidden; }
        .market-item-sidebar-change.positive { color: #22c55e; }
        .market-item-sidebar-change.negative { color: #ef4444; }
    </style>
"""



def shell_parts():
    """The menu and the footer (with its scripts), taken from the screener guide so the pages look like the rest of the site."""
    guide = os.path.join(OUT, 'stock-screener-guide.html')
    with open(guide if os.path.exists(guide) else os.path.join(WEBSITE, 'stock-screener-guide.html'), encoding='utf-8') as f:
        page = f.read()
    strip = page.find('<!-- SHARED_STRIP_START')        # the trial strip (shared_parts.py) comes just before the menu
    end = page.find('<!-- SHARED_PHONE_BLOCK_END -->')         # the phone menu (shared_parts.py) follows the header bar
    end = end + len('<!-- SHARED_PHONE_BLOCK_END -->') if end >= 0 else page.index('</nav>') + len('</nav>')
    nav = page[strip if strip >= 0 else page.index('<nav class="top-nav">'):end]
    start = page.find('<!-- SHARED_FOOTER_START')      # the shared footer (shared_parts.py) with its markers, or an older footer
    foot = page[start if start >= 0 else page.index('<footer'):page.index('</body>')] + PANEL
    return nav, foot


def session_sig(rows):
    """A fingerprint of a market's prices: the same until a new session trades. A run at a weekend or a holiday, or a second
    run the same day, then compares with the last real trading session instead of with itself (31 Oct 2026, the owner: "Since
    last update says no change ... it should stick to the last business day as the last day of change")."""
    import hashlib
    return hashlib.sha1('|'.join(f"{r.get('symbol')}:{r.get('current_price')}" for r in sorted(rows, key=lambda r: str(r.get('symbol')))).encode()).hexdigest()[:16]


# Each market's exchange: its time zone and the minute it opens (2 Dec 2026, Admin #36). A run on Friday afternoon UTC sees the
# Americas mid-session, Saturday's run sees Friday's close: different prices, so the fingerprint alone took them for two sessions
# and "days in the top 10" went up by one with no trading in between. The trading day the prices belong to settles it.
EXCHANGE = {'us': ('America/New_York', 570), '5-tsx60': ('America/Toronto', 570), '5-bovespa': ('America/Sao_Paulo', 600),
            '5-ipc': ('America/Mexico_City', 510), '5-ftse100': ('Europe/London', 480), '5-omx30': ('Europe/Stockholm', 540),
            'eu': ('Europe/Berlin', 540), 'au': ('Australia/Sydney', 600), '5-nikkei225': ('Asia/Tokyo', 540),
            '5-hangseng': ('Asia/Hong_Kong', 570), '5-sti': ('Asia/Singapore', 540), '5-sensex': ('Asia/Kolkata', 555),
            '5-kospi200': ('Asia/Seoul', 540), '5-csi300': ('Asia/Shanghai', 570), '5-tw50': ('Asia/Taipei', 540), '5-nzx50': ('Pacific/Auckland', 600)}


def session_day(key, now=None):
    """The trading day a market's latest prices belong to: today on its own clock once it has opened on a weekday, otherwise the
    weekday before (public holidays are not known: a holiday's prices are unchanged, which the fingerprint already catches)."""
    from zoneinfo import ZoneInfo
    tz, opens = EXCHANGE.get(key) or EXCHANGE['us' if key.startswith('3-') else 'au' if key.startswith('4-') else 'eu']
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(tz))
    d = local.date()
    if local.weekday() >= 5 or local.hour * 60 + local.minute < opens:
        d -= timedelta(days=1)
        while d.weekday() >= 5:
            d -= timedelta(days=1)
    return d.isoformat()


def same_session(old, sig, today, sday=None):
    """Keep the comparison for unchanged prices or the same market trading day, including part-day prices and the close.
    Use the publication date only for older state without a trading-day field."""
    if not old:
        return False
    if old.get('sig') == sig:
        return True
    if sday and old.get('sday'):
        return old['sday'] == sday
    return old.get('day') == today


def rise(r):
    """The year's rise without the last month, uncapped: the part of the trend score that its 60% cap cuts off (a share needs no more than
    +60% for the full mark). Shares tied at the top score are listed by it, then by name (2 Dec 2026, Admin #33: they were listed by name
    alone, so the Russell 2000's top 10 was ten A-names; `check-tools/scoring/tie_study.py`: no tie-break clears the bar for what to
    BUY, and the alphabet does no harm to returns, so this is about what a page shows)."""
    y, m = r.get('change_1yr'), r.get('change_30d')
    if not isinstance(y, (int, float)): return -1e9
    return ((1 + y / 100) / (1 + m / 100) - 1) * 100 if isinstance(m, (int, float)) and m > -100 else y


def ranked(results):
    rows = [r for r in results if isinstance(r.get('score'), (int, float))]
    rows.sort(key=lambda r: (-r['score'], -rise(r), r.get('symbol', '')))
    return rows


def tie_note(rows):
    """One sentence when more shares than the top 10 hold have the highest score: how many, and what orders them."""
    if not rows: return ''
    top = rows[0]['score']; tied = sum(1 for r in rows if r['score'] == top)
    if tied <= 10: return ''
    return (f'<p class="sp-muted">{tied} of the {len(rows)} shares share the highest score ({top:+.1f}); the score stops there, so they are listed '
            f'by their rise over the year without the last month.</p>')


def breadth(rows):
    n = len(rows)
    pos = sum(1 for r in rows if r['score'] > 0)
    near_high = sum(1 for r in rows if isinstance(r.get('distance_from_52w_high'), (int, float)) and r['distance_from_52w_high'] > -5)
    up_day = sum(1 for r in rows if isinstance(r.get('change_24h'), (int, float)) and r['change_24h'] > 0)
    yr = sorted(r['change_1yr'] for r in rows if isinstance(r.get('change_1yr'), (int, float)))
    med = yr[len(yr) // 2] if yr else None
    above200 = sum(1 for r in rows if isinstance(r.get('price_vs_ma200'), (int, float)) and r['price_vs_ma200'] > 0)
    return n, pos, near_high, up_day, med, above200


def page_for(key, data, names, pages, prev, today, made):
    slug, name, region, about = SCREENERS[key]
    rows = ranked(data['results'])
    size = data.get('universe_size') or len(rows)
    top = rows[:10]
    n, pos, near_high, up_day, med, above200 = breadth(rows)
    url = f'{SITE}screener-{slug}.html'
    top3 = ', '.join(f"{names.get(r['symbol'].upper(), r['symbol'])}" for r in top[:3])
    title = f'{name} stocks ranked today: the top 10 by trend | StockIQ'
    desc = (f'The {n} shares of the {name} ranked by trend on {today}: {top3} lead. Why each ranks there, how the whole list '
            f'stands, and the {"ranking" if n > BIG_LIST else "full ranking"}, updated every trading day. General information, not advice.')
    ld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': title, 'url': url, 'description': desc,
          'dateModified': made, 'isPartOf': {'@type': 'WebSite', 'name': 'StockIQ', 'url': SITE},
          'mainEntity': {'@type': 'ItemList', 'name': f'{name}: top 10 by trend score, {today}', 'numberOfItems': len(top),
                         'itemListElement': [{'@type': 'ListItem', 'position': i + 1,
                                              'name': f"{names.get(r['symbol'].upper(), r['symbol'])} ({r['symbol']})",
                                              **({'url': f"{SITE}stocks/{r['symbol']}.html"} if r['symbol'].upper() in pages else {})}
                                             for i, r in enumerate(top)]}}
    stored, sig, sday = prev.get(key) or {}, session_sig(rows), session_day(key)
    # compare with the last session before the one on show: the stored one, or what it was itself compared with when it is the
    # same session; the count of days in the top 10 goes up once a trading session, never once a run
    before = (stored.get('base') or {}) if same_session(stored, sig, today, sday) else stored
    base = {x: before.get(x) for x in ('top', 'streak', 'day') if before.get(x) is not None}
    streak = before.get('streak') or {}
    # never more days than there were weekdays since the pages began (15 Nov 2026: Hang Seng read 17 days after 16 weekdays: a run made while
    # an Asian market was still trading, then one after its close, counted one session twice; the data carries no session date to tell them apart)
    import datetime as _dt
    most = sum(1 for i in range((_dt.datetime.utcnow().date() - _dt.date(2026, 10, 23)).days + 1) if (_dt.date(2026, 10, 23) + _dt.timedelta(i)).weekday() < 5)
    new_streak = {r['symbol']: min(streak.get(r['symbol'], 0) + 1, most) for r in top}
    had = set(before.get('top') or [])
    entered = [r['symbol'] for r in top if had and r['symbol'] not in had]
    left = [s for s in (before.get('top') or []) if s not in new_streak]

    out = [HEAD.format(title=esc(title), desc=esc(desc), url=url, ld=json.dumps(ld, ensure_ascii=False).replace('</', '<\\/'))]
    out.append('{nav}')
    out.append('<main class="sp-wrap">')
    out.append(f'<p class="sp-muted" style="margin:0 0 6px;"><a href="screeners-today.html" style="color:#3b82f6;text-decoration:none;">Screeners today</a> › {esc(region)} › {esc(name)}</p>')
    out.append(f'<h1>{esc(name)} stocks ranked today</h1>')
    out.append(f'<p class="sp-muted">The {n} shares of the {esc(name)} ({esc(about)}), ranked by StockIQ\'s trend score on '
               f'<strong>{esc(today)}</strong> with the latest available prices. Updated every trading day.</p>')

    # how the whole list stands, in words
    s = [f'<strong>{pos} of {n}</strong> shares have a positive trend score (above zero)',
         f'{above200} trade above their 200-day average', f'{near_high} ' + ('is within 5% of its' if near_high == 1 else 'are within 5% of their') + ' 52-week high',
         f'{up_day} rose on the latest trading day']
    if med is not None:
        s.append(f'the typical share is {pct(med)} over the past year')
    lead = '; '.join(s) + '.'
    if entered:
        lead += ' New in the top 10 since the last update: ' + ', '.join(esc(x) for x in entered) + '.'
    if left:
        lead += ' Dropped out: ' + ', '.join(esc(x) for x in left) + '.'
    out.append(f'<div class="sp-card"><strong>How the {esc(name)} stands today.</strong> {lead}</div>')

    # the top 10 with their reasons
    out.append(f'<h2>The top 10 by trend score</h2>')
    out.append(tie_note(rows))
    out.append('<div class="sp-scroll"><table class="sp-table"><thead><tr><th>#</th><th>Share</th><th class="n">Price</th>'
               '<th class="n">Day</th><th class="n sp-hide">1 year</th><th class="n">Score</th><th class="sp-hide">Reading</th></tr></thead><tbody>')
    for i, r in enumerate(top, 1):
        link, nm = stock_link(r['symbol'], names, pages)
        days = new_streak[r['symbol']]
        tag = f'<span class="sp-tag">{days} days in the top 10</span>' if days >= 2 else ''
        why = ''.join(f'<li>{esc(x)}</li>' for x in reasons(r))
        day = r.get('change_24h')
        cls = 'sp-up' if isinstance(day, (int, float)) and day > 0 else 'sp-down' if isinstance(day, (int, float)) and day < 0 else ''
        out.append(f'<tr><td>{i}</td><td>{link} <span class="sp-muted">{esc(nm)}</span>{tag}'
                   f'{f"<ul class=sp-why>{why}</ul>" if why else ""}</td>'
                   f'<td class="n">{esc(money(r.get("price"), r.get("currency")))}</td><td class="n {cls}">{pct(day, 2)}</td>'
                   f'<td class="n sp-hide">{pct(r.get("change_1yr"))}</td><td class="n">{r["score"]:+.1f}</td>'
                   f'<td class="sp-hide">{esc(LABELS.get(r.get("recommendation"), "Unrated"))}</td></tr>')
    out.append('</tbody></table></div>')

    # what the score is
    out.append('<div class="sp-card"><strong>What the trend score measures.</strong> Points for how far a share stands above its '
               'lowest price of the past year, for its rise over the year (leaving out the latest month), and for its price '
               'and 50-day average being above the 200-day average; points off when its RSI is over 80 (a very fast run-up). '
               'Tested on five years of daily prices in nine markets, the top 10 changed weekly beat simply holding the whole '
               'list in 13 of 18 half-periods, with deeper falls along the way. That is past performance on past data, not a '
               'forecast. <a href="about.html" style="color:#3b82f6;">How the scores work</a>.</div>')

    # the lowest 5
    low = rows[-5:][::-1] if n > 15 else []
    if low:
        out.append(f'<h2>The lowest 5 today</h2><div class="sp-scroll"><table class="sp-table"><thead><tr><th>Share</th>'
                   '<th class="n">Price</th><th class="n">1 year</th><th class="n">Score</th></tr></thead><tbody>')
        for r in low:
            link, nm = stock_link(r['symbol'], names, pages)
            out.append(f'<tr><td>{link} <span class="sp-muted">{esc(nm)}</span></td><td class="n">{esc(money(r.get("price"), r.get("currency")))}</td>'
                       f'<td class="n">{pct(r.get("change_1yr"))}</td><td class="n">{r["score"]:+.1f}</td></tr>')
        out.append('</tbody></table></div>')

    # call to action
    out.append(f'<div class="sp-card" style="border:2px solid #007bff;text-align:center;"><p style="margin:0 0 10px;">'
               f'The full screener adds each available share\'s RSI, MACD, volume and reference levels, with a CSV of the results.</p>'
               f'<a class="sp-cta" href="{esc(run_link(key))}">Run the {esc(name)} screener</a>'
               f'<a class="sp-cta only-signed-out" href="signup.html" style="background:#16a34a;">Free 3-day trial (15 analyses)</a></div>')

    # the full ranking. A list over BIG_LIST shares (the Russell 2000: 1,829 rows, 444 KB, the one page over the site check's 250 KB) shows
    # its top HEAD_ROWS and lowest TAIL_ROWS and says how many sit between (12 Nov 2026); the CSV of the screener has them all
    cut = n > BIG_LIST
    shown = list(enumerate(rows, 1)) if not cut else list(enumerate(rows, 1))[:HEAD_ROWS] + [None] + list(enumerate(rows, 1))[-TAIL_ROWS:]
    title = f'The full ranking ({n} shares)' if not cut else f'The ranking: the top {HEAD_ROWS} and lowest {TAIL_ROWS} of {n:,} shares'
    out.append(f'<h2>{title}</h2><details><summary style="cursor:pointer;color:#3b82f6;">Show {"all " + str(n) if not cut else "the " + str(HEAD_ROWS + TAIL_ROWS)}</summary>'
               '<div class="sp-scroll"><table class="sp-table"><thead><tr><th>#</th><th>Share</th><th class="n">Score</th>'
               '<th class="sp-hide">Reading</th><th class="n">1 year</th></tr></thead><tbody>')
    for item in shown:
        if item is None:
            out.append(f'<tr><td colspan="5" class="sp-muted" style="text-align:center;">{n - HEAD_ROWS - TAIL_ROWS:,} shares between, in the screener\'s CSV</td></tr>')
            continue
        i, r = item
        link, nm = stock_link(r['symbol'], names, pages)
        out.append(f'<tr><td>{i}</td><td>{link} <span class="sp-muted">{esc(nm)}</span></td><td class="n">{r["score"]:+.1f}</td>'
                   f'<td class="sp-hide">{esc(LABELS.get(r.get("recommendation"), "Unrated"))}</td><td class="n">{pct(r.get("change_1yr"))}</td></tr>')
    out.append('</tbody></table></div></details>')
    if n < size:
        out.append(f'<p class="sp-muted" style="font-size:.85rem;">{size - n} of the {size} shares in the list returned no usable prices today.</p>')

    # other screeners
    others = ''.join(f'<a href="screener-{SCREENERS[k][0]}.html">{esc(SCREENERS[k][1])}</a>' for k in SCREENERS if k != key)
    out.append(f'<h2>Other markets today</h2><div class="sp-links">{others}</div>')
    out.append('<p class="sp-muted" style="font-size:.85rem;margin-top:24px;">General information only, not financial advice. '
               'Scores and readings are automated model outputs from price data that may be delayed or wrong.</p>')
    out.append('</main>')
    out.append('{foot}')
    return '\n'.join(out), {'top': [r['symbol'] for r in top], 'streak': new_streak, 'day': today, 'sig': sig, 'sday': sday, 'base': base}


def hub(results, names, today, made, pages=frozenset(), before=None, before_date=None):
    url = f'{SITE}screeners-today.html'
    title = f"Today's stock rankings for {len(SCREENERS)} markets: top 10 by trend | StockIQ"
    desc = (f'Every trading day, the shares of {len(SCREENERS)} major indexes (S&P 500, NASDAQ 100, FTSE 100, DAX 40, ASX 200, Nikkei 225 and '
            'more) ranked by trend, with the leader of each. General information, not advice.')
    ld = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': title, 'url': url, 'description': desc, 'dateModified': made}
    out = [HEAD.format(title=esc(title), desc=esc(desc), url=url, ld=json.dumps(ld))]
    out.append('{nav}')
    out.append('<main class="sp-wrap"><h1>Stock rankings today, market by market</h1>')
    before = before or {}
    since = f' (compared with {esc(before_date)})' if before_date else ''
    # say what the prices are (31 Oct 2026): the daily update runs about 17:00 UTC, when Asia and Europe have closed and the Americas
    # are partway through their day; "latest close" was untrue for them then
    # 2 Dec 2026 (Admin #55): the update runs whenever the Mac is on, so no fixed hour tells which markets are trading: say what is
    # true at any hour
    basis = "each market's latest available prices (a market still trading at the time shows part-day prices)"
    out.append(f'<p style="margin:0 0 8px;font-size:1.02rem;">📅 <strong>Updated {esc(today)}</strong>, from {basis}{since}.</p>')
    out.append(f'<p class="sp-muted">Each index\'s shares ranked by StockIQ\'s trend score: '
               'points for standing well above its lowest price of the year, for its rise over the year (leaving out the latest month) and for holding above its long average. '
               'Open a market for its top 10, why each ranks there and the full list.</p>')
    out.append('<p class="sp-muted" style="font-size:.9rem;">"Positive trend score" counts the shares whose trend score is above zero: they stand '
               'well above their lowest price of the year, and a share can have one while it is lower than a year ago. It describes the year\'s trend, not today\'s price move, '
               'so a market can have many of them on a day its leaders fall.</p>')
    for region in REGIONS:
        out.append(f'<h2>{esc(region)}</h2><div class="sp-scroll"><table class="sp-table sp-hub"><colgroup><col class="c1"><col class="c2"><col class="c3"><col class="c4"></colgroup>'
                   '<thead><tr><th>Market</th><th>Leader today</th><th class="n">Shares with a positive trend score</th><th class="n">Change in % positive</th></tr></thead><tbody>')
        for k, (slug, name, reg, _) in SCREENERS.items():
            if reg != region:
                continue
            info = results.get(k) or {}
            lead = info.get('lead')
            if lead:
                link, nm = stock_link(lead, names, pages)
                leader = f"{link} <span class='sp-muted'>{esc(nm)}</span>"
            else:
                leader = '<span class="sp-muted">–</span>'
            share = f"{info['pos']} of {info['n']} ({round(100 * info['pos'] / info['n'])}%)" if info.get('n') else '–'
            # against the last update (30 Oct 2026, the owner: "should it have an up or down arrow to compare the previous day"): the
            # change in the share of the market rising, in points, and a new leader marked
            was = before.get(k) or {}
            if info.get('n') and was.get('n'):
                pts = round(100 * info['pos'] / info['n']) - round(100 * was['pos'] / was['n'])
                unit = 'pt' if abs(pts) == 1 else 'pts'
                move = (f'<span style="color:#16a34a;font-weight:700;">▲ {pts} {unit}</span>' if pts > 0 else
                        f'<span style="color:#dc2626;font-weight:700;">▼ {-pts} {unit}</span>' if pts < 0 else '<span class="sp-muted">0 pts</span>')
            else:
                move = '<span class="sp-muted">–</span>'
            if lead and was.get('lead') and was['lead'] != lead:
                leader += ' <span style="font-size:.75rem;font-weight:700;color:#3b82f6;border:1px solid #3b82f6;border-radius:4px;padding:0 4px;">new</span>'
            out.append(f'<tr><td><a href="screener-{slug}.html"><strong>{esc(name)}</strong></a></td><td>{leader}</td><td class="n">{share}</td><td class="n">{move}</td></tr>')
        out.append('</tbody></table></div>')
    out.append('<p class="sp-muted" style="font-size:.85rem;margin-top:24px;">General information only, not financial advice.</p></main>')
    out.append('{foot}')
    return '\n'.join(out)


# ---- the home page's "This week in the markets" (24 Oct 2026, the owner: the home page should show it is an active site, aware of what
# is happening today and what big things are coming). Written between <!-- MARKET_WEEK_START/END --> in index.html, from the same day's
# screener results and the week's high-impact announcements (the free ForexFactory calendar the autopilot also reads).
CALENDARS = ('https://nfs.faireconomy.media/ff_calendar_thisweek.json', 'https://nfs.faireconomy.media/ff_calendar_nextweek.json')
PLACES = {'USD': 'US', 'EUR': 'Euro area', 'GBP': 'UK', 'JPY': 'Japan', 'AUD': 'Australia', 'CAD': 'Canada', 'NZD': 'New Zealand', 'CNY': 'China', 'CHF': 'Switzerland'}
WORDS = {'Federal Funds Rate': 'Fed interest-rate decision', 'FOMC Statement': 'Fed statement', 'FOMC Press Conference': 'Fed press conference',
         'Main Refinancing Rate': 'ECB interest-rate decision', 'Official Bank Rate': 'Bank of England rate decision', 'BOJ Policy Rate': 'Bank of Japan rate decision',
         'Cash Rate': 'RBA rate decision', 'Overnight Rate': 'Bank of Canada rate decision', 'Non-Farm Employment Change': 'jobs report',
         'CPI m/m': 'inflation (month)', 'CPI y/y': 'inflation (year)', 'CPI q/q': 'inflation (quarter)', 'Trimmed Mean CPI q/q': 'core inflation (quarter)', 'Core CPI m/m': 'core inflation (month)', 'Advance GDP q/q': 'growth (GDP)'}
HOME_START, HOME_END = '<!-- MARKET_WEEK_START -->', '<!-- MARKET_WEEK_END -->'
# an announcement's market, linked to that market's daily top 10 (30 Oct 2026, the owner: "should i be able to click these things")
PLACE_PAGE = {'USD': '3-3', 'EUR': '5-sx5e', 'GBP': '5-ftse100', 'JPY': '5-nikkei225', 'AUD': '4-200', 'CAD': '5-tsx60', 'NZD': '5-nzx50',
              'CNY': '5-csi300', 'CHF': '5-smi'}


def week_events():
    out, seen = [], set()
    for url in CALENDARS:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; StockIQ)'})
            with urllib.request.urlopen(req, timeout=15) as r:
                rows = json.loads(r.read())
        except Exception:
            continue
        for e in rows if isinstance(rows, list) else []:
            if not isinstance(e, dict) or e.get('impact') != 'High':
                continue
            try:
                t = datetime.fromisoformat(str(e.get('date'))).astimezone(timezone.utc)
            except ValueError:
                continue
            key = (t.isoformat(), e.get('country'), e.get('title'))
            if key not in seen:
                seen.add(key)
                out.append({'t': t, 'cur': str(e.get('country') or '')[:3], 'title': str(e.get('title') or '')[:60],
                            'forecast': str(e.get('forecast') or '')[:12], 'previous': str(e.get('previous') or '')[:12]})
    return sorted(out, key=lambda e: e['t'])


def home_section(summary, events, now, today, names=None, overall=None):
    names = names or {}
    def ev_line(e):
        place, what = PLACES.get(e['cur'], e['cur']), WORDS.get(e['title'], e['title'])
        k = PLACE_PAGE.get(e['cur'])
        where = (f"<a href=\"screener-{SCREENERS[k][0]}.html\" title=\"{esc(SCREENERS[k][1])}: the top 10 today\">{esc(place)}</a>"
                 if k in SCREENERS else esc(place))
        figs = f" <span class=\"sp-muted\">expected {esc(e['forecast'])} · last time {esc(e['previous'])}</span>" if e['forecast'] and e['previous'] else ''
        when = e['t'].strftime('%a %d %b, %H:%M UTC')
        return f"<li><time datetime=\"{e['t'].strftime('%Y-%m-%dT%H:%M:%SZ')}\">{esc(when)}</time> · <strong>{where}: {esc(what)}</strong>{figs}</li>"
    ahead = [e for e in events if now <= e['t'] <= now + timedelta(days=8)][:6]
    past = [e for e in events if now - timedelta(days=4) <= e['t'] < now][-4:]
    # Both lists are written; the page's own script moves an announcement more than an hour past into "Just out" when it is read
    # (Admin #43, 2 Dec 2026: written at the update, it said "Coming up" for figures already out by the next morning, or days later
    # when the Mac was off). With nothing ahead it says so and points to the weekend's new calendar.
    cal = (f"<h3 class=\"mw-ahead-h\">Coming up</h3><ul class=\"mw-list mw-ahead\">{''.join(ev_line(e) for e in ahead)}</ul>"
           f"<p class=\"sp-muted mw-none\" style=\"font-size:.85rem;{'' if not ahead else 'display:none;'}\">No more high-impact announcements in this week's calendar; next week's is published at the weekend.</p>"
           f"<h3 class=\"mw-past-h\" style=\"{'' if past else 'display:none;'}\">Just out</h3><ul class=\"mw-list mw-past sp-muted\">{''.join(ev_line(e) for e in past)}</ul>")
    rows = [(k, v) for k, v in summary.items() if isinstance(v, dict) and v.get('n') and k in SCREENERS]
    total_pos, total_n = sum(v['pos'] for _, v in rows), sum(v['n'] for _, v in rows)
    rows.sort(key=lambda kv: -kv[1]['pos'] / kv[1]['n'])
    def mk(kv):
        k, v = kv
        return (f"<li><a href=\"screener-{SCREENERS[k][0]}.html\"><strong>{esc(SCREENERS[k][1])}</strong></a> "
                f"{round(100 * v['pos'] / v['n'])}% positive trend score <span class=\"sp-muted\">· leader {esc(short(names.get(v['lead'].upper(), v['lead'])))}</span></li>")
    # each share counted once (24 Oct 2026, the owner queried the total: the Dow 30 sits inside the S&P 500, the Euro Stoxx 50 inside the
    # national lists, so adding the markets up counted about 160 shares twice)
    if overall and overall[1]:
        total_pos, total_n = overall[0], overall[1]
    breadth = (f"<p style=\"margin:0 0 8px;\"><strong>{round(100 * total_pos / total_n) if total_n else 0}%</strong> of the {total_n:,} shares in "
               f"{len(rows)} main indexes have a positive trend score (StockIQ's trend score above zero).</p>") if rows else ''
    strong = f"<h4>Strongest trend</h4><ul class=\"mw-list\">{''.join(mk(kv) for kv in rows[:3])}</ul>" if rows else ''
    weak = f"<h4>Weakest trend</h4><ul class=\"mw-list\">{''.join(mk(kv) for kv in rows[-3:][::-1])}</ul>" if len(rows) > 5 else ''
    return f'''{HOME_START}
<section id="market-week" style="background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px; padding: 24px 22px; margin: 30px 0; text-align: left;">
<style>#market-week h2{{margin:0 0 4px;font-size:1.4rem;color:var(--text-primary);}}#market-week h3{{font-size:1rem;margin:14px 0 8px;color:var(--text-primary);}}#market-week h4{{font-size:.85rem;margin:10px 0 6px;color:var(--text-secondary);text-transform:uppercase;letter-spacing:.04em;}}#market-week .mw-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px 30px;}}#market-week .mw-list{{list-style:none;padding:0;margin:0;}}#market-week .mw-list li{{padding:5px 0;border-bottom:1px solid var(--border-color);color:var(--text-primary);font-size:.92rem;line-height:1.45;}}#market-week a{{color:#3b82f6;text-decoration:none;}}#market-week .sp-muted{{color:var(--text-secondary);}}#market-week time{{color:var(--text-secondary);}}@media(max-width:700px){{#market-week .mw-grid{{grid-template-columns:1fr;}}}}</style>
<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;"><h2>This week in the markets</h2><a href="screeners-today.html" style="display:inline-block;background:#007bff;color:#fff;padding:9px 16px;border-radius:8px;font-weight:700;font-size:.92rem;">See every market&rsquo;s top 10 today &rarr;</a></div>
<p class="sp-muted" style="margin:0 0 6px;font-size:.88rem;">Updated {esc(today)}: the scheduled announcements that can move whole markets, and where the trend stands in {len(SCREENERS)} markets today. General information, not advice.</p>
<div class="mw-grid"><div>{cal}</div><div><h3>Today across the markets</h3>{breadth}{strong}{weak}</div></div>
<script>(function(){{try{{var W=document.getElementById('market-week'),A=W.querySelector('.mw-ahead'),P=W.querySelector('.mw-past'),now=Date.now();W.querySelectorAll('time[datetime]').forEach(function(t){{var d=new Date(t.getAttribute('datetime'));if(isNaN(d))return;t.textContent=d.toLocaleString(undefined,{{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}});var li=t.closest('li');if(A&&P&&li&&li.parentNode===A&&d.getTime()+36e5<now)P.appendChild(li);}});if(A&&P){{var a=A.querySelectorAll('li').length,ps=P.querySelectorAll('li');for(var i=0;i<ps.length-4;i++)ps[i].style.display='none';W.querySelector('.mw-ahead-h').style.display=a?'':'none';W.querySelector('.mw-none').style.display=a?'none':'';W.querySelector('.mw-past-h').style.display=ps.length?'':'none';}}}}catch(e){{}}}})();</script>
</section>
{HOME_END}'''


def short(name):
    """A company name without its legal form, 28 characters at most."""
    n = re.sub(r'[,.]?\s+(Inc|Incorporated|Corporation|Corp|Ltd|Limited|plc|PLC|SE|S\.A|SA|AG|N\.V|NV|AB|Co|Company|Group Limited|Holdings Limited)\.?$', '', str(name)).strip()
    return n[:28]


def write_home(summary, now, today, dry, names=None, overall=None):
    path = os.path.join(OUT, 'index.html') if os.path.exists(os.path.join(OUT, 'index.html')) else os.path.join(WEBSITE, 'index.html')
    page = open(path, encoding='utf-8').read()
    if HOME_START not in page or HOME_END not in page:
        print('⚠️  index.html has no MARKET_WEEK markers: the home page section is not written')
        return
    block = home_section(summary, week_events(), now, today, names, overall)
    new = page[:page.index(HOME_START)] + block + page[page.index(HOME_END) + len(HOME_END):]
    if dry:
        print(f'   (dry run) index.html: This week in the markets, {len(block) // 1024} KB')
    elif new != page:
        with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(new)
        print('✅ Home page: This week in the markets written')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv or os.environ.get('DRY_RUN') == 'true'
    keys = [k for k in SCREENERS if not args or k in args]
    names = load_names()
    pages = {f[:-5].upper() for f in os.listdir(os.path.join(WEBSITE, 'stocks')) if f.endswith('.html')}
    prev = {}
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE))
        except ValueError:
            prev = {}
    now = datetime.now(timezone.utc)
    today, made = f'{now.day} {now.strftime("%B %Y")}', now.strftime('%Y-%m-%d')
    nav, foot = shell_parts()

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as pool:
        got = dict(zip(keys, pool.map(fetch, keys)))
    ok = {k: d for k, d in got.items() if d and len(ranked(d['results'])) >= 0.5 * (d.get('universe_size') or 1)}
    print(f'📊 Screener pages: {len(ok)} of {len(keys)} screeners answered in {time.time() - t0:.0f} s')
    if len(ok) < 0.5 * len(keys):
        print('⚠️  Fewer than half answered: no page written (yesterday\'s stay)')
        return 1
    fill_names(names, [r.get('symbol', '') for d in ok.values() for r in d['results']], dry)
    summary = {k: dict(v) for k, v in (prev.get('_hub') or {}).items()}
    # each market against its own last trading session (31 Oct 2026): a market whose prices have not moved (a weekend, a holiday) or
    # a re-run the same day keeps the comparison it had; a market not run this time keeps both. Until then one date and one copy of
    # every market was moved on each run, so a weekend or a run for one market showed "no change" everywhere.
    bases = {k: dict(v) for k, v in (prev.get('_hubBase') or {}).items()}
    if '_hubBase' not in prev:                                   # the state as it was before 31 Oct 2026
        for k, v in (prev.get('_hubPrev') or {}).items():
            bases[k] = dict(v, day=prev.get('_hubPrevDate'))
        for v in summary.values():
            v.setdefault('day', prev.get('_hubDate'))
    state = dict(prev)
    for k, d in ok.items():
        text, st = page_for(k, d, names, pages, prev, today, made)
        text = text.replace('{nav}', nav).replace('{foot}', foot).replace('</head>', PANEL_CSS + '</head>', 1)
        rows = ranked(d['results'])
        now_k = {'lead': rows[0]['symbol'], 'pos': sum(1 for r in rows if r['score'] > 0), 'n': len(rows), 'sig': session_sig(rows), 'day': today, 'sday': session_day(k)}
        if not same_session(summary.get(k), now_k['sig'], today, now_k['sday']) and summary.get(k):
            bases[k] = dict(summary[k])
        summary[k] = now_k
        state[k] = st
        path = os.path.join(OUT, f'screener-{SCREENERS[k][0]}.html')
        if dry:
            print(f'   (dry run) {os.path.basename(path)}: {len(text) // 1024} KB, leader {rows[0]["symbol"]}')
        else:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
    for k in keys:
        if k not in ok:
            print(f'⚠️  {SCREENERS[k][1]}: no answer, yesterday\'s page kept')
    state['_hub'], state['_hubBase'] = summary, bases
    for gone in ('_hubDate', '_hubPrev', '_hubPrevDate'):
        state.pop(gone, None)
    days = {bases[k].get('day') for k in summary if k in bases and k in SCREENERS}
    before_date = days.pop() if len(days) == 1 else ('each market\'s previous trading session' if days else None)
    text = hub(summary, names, today, made, pages, bases, before_date).replace('{nav}', nav).replace('{foot}', foot).replace('</head>', PANEL_CSS + '</head>', 1)
    if not dry:
        with open(os.path.join(OUT, 'screeners-today.html'), 'w', encoding='utf-8') as f:
            f.write(text)
        with open(STATE, 'w') as f:
            json.dump(state, f)
        print(f'✅ Screener pages written: {len(ok)} and the hub')
    shares = {}
    for d in ok.values():
        for r in ranked(d['results']):
            shares[r['symbol']] = r['score'] > 0
    overall = (sum(shares.values()), len(shares)) if len(ok) == len(keys) == len(SCREENERS) else None
    write_home(summary, now, today, dry, names, overall)
    return 0


if __name__ == '__main__':
    sys.exit(main())
