# Lambda Reference

## Overview
- 1,056 functions (1,041 with Function URLs; 984 / 969 before the 72 workers of the twelve screeners added on 13 Oct 2026): ~50 named functions, ~650 stock screener workers, 54 crypto workers, plus old/unused ones
- **The share-screener workers' code is in git: `stockiq/workers/`** (one file, `stock_worker.py`, for all 669 workers in 13 groups since 11 Oct 2026; build, proof and deploy tools beside it; `site-overview.md` section 8b, "The worker groups"). Change it there, never in the console or in `lambda-sync/`.
- **Other Lambda code is not in git, and the daily backup leaves `lambda-sync/` out** (`site-overview.md` section 3). A full copy of all 984 functions as they were on 11 Oct 2026 (12:20 UTC) is in `~/VSCODE/backup/lambda_full_20261011_before_one_worker_code/`.
- **Other Lambda code is not in git.** `lambda-sync/` is a gitignored mirror that keeps one copy per worker group. Before changing a Lambda, download the live code, diff it with the mirror, and keep the old zip in `~/VSCODE/backup/`
- All use **Function URLs** (no API Gateway) called directly from frontend JS
- All in `us-east-1`, IAM role: `arn:aws:iam::114366766218:role/acp-lambda-role`
- Runtime: Python 3.x, `$LATEST` version (no aliases)
- Local mirror: `/Users/dave/VSCODE/stockiq/lambda-sync/` (refreshed hourly by deploy)
- URL map: `/Users/dave/VSCODE/stockiq/lambda-url-mapping.json`

---

## Function Groups

### Market Data (index.html widgets, sidebar)
| Function | Purpose |
|---|---|
| `stockiq-market-data-us` | US market overview (indices, movers) |
| `stockiq-market-data-europe` | European market data |
| `stockiq-market-data-asia` | Asian market data |
| `stockiq-market-data-crypto` | Crypto prices |
| `stockiq-market-data-commodities` | Commodities |
| `stockiq-market-data-rates` | Interest rates |
| `stockiq-market-data-currencies` | FX rates |
| `gainers-scraper` | Top gainers |
| `losers-scraper` | Top losers |
| `most-active-scraper` | Most active stocks |
| `trending-scraper` | Trending stocks |
| `stockiq-price-proxy` | Price of one symbol (`?symbol=X`; 500 for an unknown one), with a month of daily prices; an optional `&range=` (`3mo, 6mo, 1y, 2y, 5y`; since 13 Oct 2026, for the S&P 500 fund's line on the practice portfolio's graph) gives more, and anything else is answered with the month as before. Since 23 Oct 2026 also `?symbols=A,B,C` (up to 40, fetched 10 side by side; answers `{"results": {symbol: <the same answer or null>}}`), which the practice portfolio uses: a browser sends only six requests at a time to one function address. 256 MB. Used by the practice portfolio, the autopilot, the dashboard tracker and for checking symbols |
| `stockiq-popular-prices` | Live prices for a list of symbols: the ticker and "People also watch" cards on stock pages (`stock-prices.js`, refreshed every 5 s) |
| `ticker-data-fetcher` | Prices of a list of symbols (POST `{tickers, spark}`): shares, indices, coins, currencies. Since 18 Oct 2026 fetched side by side, at most 40, five-minute day charts, 512 MB; `spark: true` adds today's prices thinned to about 30 points (`spark`, `prev`) for the side panel's charts. Asked every 6 to 10 s by `live-market.js` while someone is on a page with market data, and by the pages' own loops every 5 minutes |

### Analysis (analysis.html)
| Function | Purpose |
|---|---|
| `stockiq-option-1-1-custom-analysis` | Single stock report + 0-100 score (Option 1). File `lambda_function2.py`. Rebuilt 11 Oct 2026 (`site-overview.md` section 7, "The single-stock report and its chart"): prices in the share's own currency, one bar a day, Wilder's RSI, a graded trend factor (`trend_points`), company figures from Finnhub and, for what it lacks (everything outside the US), from the private file `s3://stockiq-dynamic-stock-lists/site-data/company_figures.json` that `publish_company_figures.py` publishes daily. Sends its own prices to the chart function. **Holds the Finnhub key in its code, so the code is not in git**; changes are kept as scripts in `check-tools/report/changes-2026-10-11/`. Also reports on a coin (`{"symbols": ["SUI"], "asset": "crypto"}`: the single-coin button and the dashboard's background single-coin run). A call with no `userId` is saved to history: test with `userId` and `skipHistorySave: true`. Tests: `check-tools/report/report_test.py` |
| `stockiq-option-2-trading-signals` | "Enter Symbols for Live Signals" (Option 2): a short-term technical reading (RSI, MACD, Bollinger bands) for up to 10 symbols, with its reasons, currency and the 20-day high and low. Runs `signals/lambda_function.py` from git (one file for both signals functions; `site-overview.md` 8b "Trading signals and the presets"). 512 MB. Tests: `signals/test_signals.py` |
| `stockiq-option-2-2-auto-signals` | "Auto-detect Top 5 Signals": the same file; scans the screener's S&P 100 list (`signals/sp100.txt`) and returns the five strongest readings in either direction. 1024 MB (33 s at 128 MB, 5 s now) |
| `stockiq-option-3-1-us-screener` | US stock screener coordinator (Option 3) |
| `stockiq-option-3-dynamic-coordinator` | Dynamic screener coordinator |
| `stockiq-option-3-1-sp100` | S&P 100 screener |
| `stockiq-option-7-1-orchestrator` | Crypto screener (Option 7). Holds the coin list (`COINS`) and calls the 54 `stockiq-option-7-1-worker-N` functions ten coins a call (`{"coin_list": [...]}`, 54 calls a run; it was one call per coin, 540, on 10-11 Oct 2026). 2,048 MB. Also invoked every 30 minutes by EventBridge rule `stockiq-coinspot-predictions-schedule` to record the top 10 (history and entry log, see `site-overview.md` 8b); user calls only read that history. Handler `orchestrator.lambda_handler`; the zip must contain `orchestrator.py`, `orchestrator_simple.py`, `prediction_memory.py` |
| `stockiq-screener-coordinator` | Main screener coordinator |
| `stockiq-chart-generator` | The single-stock report's chart as an SVG (`lambda_function_simple.py`, redrawn 11 Oct 2026): price with 20-, 50- and 200-day averages, support and resistance, volume, RSI. Draws the prices the report sends it (`series`, `currency`, `support`, `resistance`); asked by itself (`{"symbol": "MSFT"}` from `analysis-functions.js`) it fetches its own. Output must stay plain ASCII (the pages use `btoa()`). Tests: `check-tools/report/chart_test.py` |
| `stockiq-validate-symbol` | Validates stock symbols across exchanges |
| `StockIQ-StockUpdater` | Stock data updater |

### Screener Workers (~650 functions)
Parallel workers called from the browser (`analysis-functions.js`) for on-page runs and by
`stockiq-screener-coordinator` for background runs. Each receives a `stock_batch` (10 symbols, a few
more if the list is long) and returns 48 data fields per stock: no report text. Facts that matter
(full detail in `site-overview.md` section 8b):
- Codes returned: `STRONG_BUY, BUY, MODERATE_BUY, HOLD, MODERATE_SELL, SELL, STRONG_SELL`. Never shown raw.
- **One package in all 669 share workers** (`stock_worker.py`, two two-line handler files, `lists.txt`), built by `workers/build.py`; its fingerprint is in `workers/live.txt`. The same stock scores the same in every screener; RSI is Wilder's everywhere.
- **No real fundamentals**: P/E, beta, dividend, size and sector are hard-coded guesses/defaults.
- An empty batch returns nothing. A Russell 1000 / 2000 worker called with a `worker_id` and no `stock_batch` (the page does this) takes its own ten stocks from `lists.txt` in the package, which holds the coordinator's lists.
- Each stock carries `currency` as Yahoo gives it (`USD`, `AUD`, `JPY`, `GBp` = pence). 48 fields in all.
- Fixed in the one file on 11 Oct 2026: the ASX 24-hour change of 0 after its close (Yahoo sends the last session twice); a latest session that arrives empty (London prices a day old; not yet seen live).
- Handlers: `advanced_lambda.lambda_handler` on the ten `stockiq-option-3-1-worker-N`, `lambda_function.lambda_handler` on every other share worker; both names are in the package. Settings (runtime 3.11 to 3.13, memory, timeout) differ a little by group and were left alone.

| Group | Functions | Screener | Stocks |
|---|---|---|---|
| `stockiq-asia-5-1-worker-1..5` | 5 | ASX 50 | 49 |
| `stockiq-asia-5-2-worker-1..10` | 10 | ASX 100 | 99 |
| `stockiq-asia-5-3-worker-1..20` | 20 | ASX 200 | 195 |
| `stockiq-asia-5-4-worker-1..30` | 30 | ASX 300 | 294 |
| `stockiq-asia-5-5-worker-1..21` | 21 | **Japan Nikkei 225** | 225 |
| `stockiq-europe-4-1-worker-1..10` | 10 | UK FTSE 100 | 100 |
| `stockiq-europe-4-2-worker-1..4` | 4 | **Germany DAX 40** (created 13 Oct 2026 by `workers/create_group.py`) | 40 |
| `stockiq-europe-4-3-worker-1..4` | 4 | **France CAC 40** (13 Oct 2026) | 40 |
| `stockiq-europe-4-4-worker-1..3` | 3 | **Netherlands AEX** (13 Oct 2026) | 30 |
| `stockiq-americas-6-1-worker-1..6` | 6 | **Canada TSX 60** (13 Oct 2026) | 60 |
| `stockiq-europe-4-5-worker-1..4` | 4 | **Italy FTSE MIB** (13 Oct 2026) | 40 |
| `stockiq-europe-4-6-worker-1..4` | 4 | **Spain IBEX 35** (13 Oct 2026) | 35 |
| `stockiq-asia-5-8-worker-1..10` | 10 | **Hong Kong Hang Seng** (13 Oct 2026) | 95 |
| `stockiq-asia-5-9-worker-1..3` | 3 | **Singapore STI** (13 Oct 2026) | 30 |
| `stockiq-europe-4-7-worker-1..2` | 2 | **Switzerland SMI** (13 Oct 2026) | 20 |
| `stockiq-asia-5-6-worker-1..3` | 3 | **India Sensex** (13 Oct 2026; NSE listings) | 30 |
| `stockiq-asia-5-7-worker-1..21` | 21 | **South Korea KOSPI 200** (13 Oct 2026) | 200 |
| `stockiq-americas-6-2-worker-1..8` | 8 | **Brazil Bovespa** (13 Oct 2026) | 76 |
| `stockiq-europe-4-8-worker-1..5` | 5 | **Euro Stoxx 50** (17 Oct 2026) | 50 |
| `stockiq-europe-4-9-worker-1..3` | 3 | **Sweden OMX Stockholm 30** (17 Oct 2026) | 30 |
| `stockiq-asia-5-10-worker-1..30` | 30 | **China CSI 300** (17 Oct 2026) | 300 |
| `stockiq-asia-5-11-worker-1..5` | 5 | **Taiwan 50** (17 Oct 2026) | 50 |
| `stockiq-asia-5-12-worker-1..5` | 5 | **New Zealand NZX 50** (17 Oct 2026) | 47 |
| `stockiq-americas-6-3-worker-1..4` | 4 | **Mexico IPC** (17 Oct 2026) | 35 |
| `stockiq-option-3-1-worker` (10), `3-2` (100), `3-4` (150), `3-5` (100), `3-6` (200), `3-7` (10), `3-8` (3) | ~570 | S&P 100, S&P 400+600, S&P 1500, Russell 1000 (its first 50 also serve S&P 500), Russell 2000, NASDAQ 100, Dow 30 | see `site-overview.md` 8b |
| `stockiq-option-7-1-worker-1..54` | 54 | Crypto (since 11 Oct 2026 each asks for 90 days of prices so that MACD can be worked out: `site-overview.md` 8b). Takes `{"coin_list": [...]}` (ten coins a call from the orchestrator) or `{"single_coin": "..."}`; with neither it answers that there is nothing to analyse (the old built-in list is gone). | 540 coins |
| `stockiq-option-7-2-worker-1` | 1 | **Unused since 12 Oct 2026**: single-coin analysis now comes from `stockiq-option-1-1-custom-analysis` (`"asset": "crypto"`) | – |

**Coordinator key format:** `{option}-{subOption}` e.g. `4-200` (ASX 200), `5-nikkei225` (Japan), `5-ftse100` (UK).
New screeners: use `5-<subOption>`.

**Workers for a new screener** get the same package as every other share worker (`workers/build.py`), a line in `workers/groups.py`, and are created and deployed through a packaged script: `add-new-screener.md`. Yahoo suffixes (`.T`, `.AX`, `.L`, `.DE`) need nothing special in the code.

### Auth & Users
| Function | Purpose |
|---|---|
| `stockiq-user-trial-manager` | Registration, trial status, usage tracking |
| `stockiq-cognito-email-sender` | Verification emails via Cognito |
| `stockiq-payment-handler` | Stripe payment processing |
| `stockiq-ip-blocking-service` | Registration abuse prevention (5/hr, 1 per IP per 4 days) |
| `stockiq-trial-cleanup` | Daily cron, removes abandoned trials |

### Usage Tracking
| Function | Purpose |
|---|---|
| `stockiq-daily-usage-tracker` | Per-user daily usage |
| `stockiq-daily-usage-tracker-anonymous` | Anonymous usage + bot/subnet blocking |
| `stockiq-usage-counter` | Usage counting |
| `stockiq-usage-report-emailed` | Daily usage email at 03:00 AEST |

### Dashboard
| Function | Purpose |
|---|---|
| `stockiq-dashboard` | Dashboard data (history, favourites) |
| `stockiq-csv-export-proxy` | CSV export of analysis history |
| `stockiq-auto-delete-scheduler` | Schedules S3 data deletion |
| `stockiq-auto-delete-cleanup` | Cleans up S3 user data |
| `stockiq-ai-trader` | AI autopilot for the practice portfolio (fake money). Every 30 minutes from EventBridge rule `stockiq-ai-trader-schedule`, or `run` through its Function URL; actions `get`, `save`, `run`, `sellall` (sell everything it holds), `tune` (put back a rule it changed, or stop its trial), `mailtest` (one test email to the account's own address), `bell` (read-only: the latest buys and sells for the notification bell on every page, asked by `autopilot-bell.js`; answered only when the question carries `list: 2`, so that an older copy of that script in a browser's store is told nothing; `belllog` is answered and ignored, a leftover of 11 Oct 2026). Every answer also says what happens next (`coming`) and what needs the owner (`needs`). Buys from any of the site's 27 screeners (`SCREENERS`, since 13 Oct 2026), grouped for the budget as the Screeners menu is: US, Europe, Asia-Pacific and Americas markets, and Coins. Reads screener results from the coordinator, asks the AI model (GPT-6 Luna since 22 Dec 2026, with the separate rank-pick trial) to choose from a shortlist, writes practice buys/sells into `stockiq-paper-portfolios`. The budget is spread over the markets ticked (`market_slots`: whole holdings per market, even on automatic or as set by the user) and cannot be more than the practice money there is. A share market is only traded while it is open, on the schedule and by hand (`MARKET_HOURS`; coins at any time). The hours know no public holidays, so a share is bought or sold only at a price that has traded in the last 3 hours (`fresh`, since 12 Oct 2026). A market in which only old prices were seen stays due at the next half-hourly run. The number of holdings is the level's or the user's own (`settings.holdings`, 2 to 50; `holdings_of`, `buys_per_check`). Every activity line, finished trade and change of settings is also written, untrimmed, to table `stockiq-ai-trader-journal` (`keep_diary`), which `check-tools/autopilot_review.py` reads for the review every week or two. The AI model's notes are written only from 30 finished trades (`LESSONS_MIN`); each buy remembers how many headlines the model was shown (`heads`, `headAge`). While "Try changes to its own rules" is on, every second pair of shares bought is "patient" (`pt`; `PATIENT`): sold by price or time only, never on the screener's signal, and not put to the AI review, to be compared with the others at a review. While the holding time is automatic, shares tagged 0, 1, 1, 0 are kept up to 20 days (`lh`, `LONGER`; the longer-holds trial, 30 Oct 2026). When the build-up of the budget begins again (the budget or the build-up time was changed), what is invested already is left out of the pacing (`already_in`), so buying carries on. A new holding's own stop is kept with the buy. **The themes part, a trial since 18 Oct 2026** (`THEMES`, `run_themes`, `theme_view`, `theme_review_lines`; `site-overview.md` 8c, "THE THEMES PART"): while "Try changes to its own rules" is on and a share screener is ticked, 20% of the budget is held in the 3 strongest of 14 sector and theme funds (XLK, XLE, SMH, GLD, TLT and others) by their past year without the last month, changed every 28 days while the US market is open; the shares get the other 80% (`share_part`). Its trades are kept in `state.themes`, apart from the share record. Once a week the AI model reads the market's headlines and makes calls on the funds, scored a week later and never acted on. At each check-in it could also ask the model to review each holding and sell early (**off for every account since 17 Oct 2026, `AI_SELL = False`: those sales lost money**; the code stays for a future trial) with the screener's figures now and recent headlines (fetched from Google News / Yahoo Finance RSS) (the usual model; gpt-4o when a gain is at stake, at most 8 times a day). It runs its own trial of which share to buy (as ranked, or the one furthest above its 52-week low: `apply_order`, `review_order`). After every 20 finished trades it compares them with the 20 before (`review_progress`: if no better it looks into why, may put back a change of its own, and starts a trial the AI model picks from candidates). Every 20 finished trades it reviews its own selling and buying rules in a bounded trial and emails the account's address through SES (from `autopilot@stockiq.tech`; invoke with `{"mail_test": true}` to send one test email). **Learning is shared by every account** (`CENTRAL`; `share_trades`, `gather`, `think`, `adopt`; item `_brain`): the reviews above run once per scheduled run on every account's trades together, and each account takes over the result. Table `stockiq-ai-trader`. A scheduled check-in leaves an account alone until its settings have gone 10 minutes without a change (`SETTLE_MINUTES`, since 13 Oct 2026; "Check in now" does not wait). An account whose dashboard has not been opened for 14 days is paused and switches back on at its next visit; the schedule runs up to 4 accounts side by side; at most 120 AI calls a day per account. **Open to every account on a paid plan, and to a free trial up to its `trialEndDate`** (24 Oct 2026; `plan_of` answers `trial`; paused when it ends) (`plan_of` reads `stockiq-user-tracking`, `<email>#registration`: `subscriptionStatus` active, or cancelled and not yet expired); others get `locked: 'plan'` on `get` and HTTP 402 on anything else. Env `OPENAI_API_KEY`, `AI_TRADER_USERS` (accounts that may use it without a paid plan). Python 3.12, 300 s, 512 MB. Created 10 Oct 2026. See `site-overview.md` section 8c |
| `stockiq-paper-portfolio` | Stores each user's practice portfolio (fake money) for the dashboard: actions `get`, `save` (with `expectedVersion`), `reset`. Table `stockiq-paper-portfolios`. Python 3.12, role `acp-lambda-role`, CORS set on the Function URL (POST only). Created 10 Oct 2026. See `site-overview.md` section 8c |

### Other
| Function | Purpose |
|---|---|
| `stockiq-dynamic-stock-lists` | Dynamic stock list API |
| `stockiq-stock-list-api` | Stock list API |
| `stockiq-email-capture` | Home page email list: saves to `stockiq-email-subscribers`, emails the owner (SES, from and to `noreply@stockiq.tech`) on each new signup. Handler file is `email-capture-with-count.py`; role `mylambdafunction-role-haabf70x`; **no CloudWatch log group exists**, so errors are not logged |
| `stockiq-ai-chat` | GPT-6 Luna chat since 22 Dec 2026 (128MB, 30s, 300 words and 1,500 tokens of thinking room; 400 on the dashboard, where it is also given `DASHBOARD_GUIDE` and the user's own dashboard summary from `pageContext.dashboard`; the guide was brought up to date on 12 Oct 2026). Test: `check-tools/ai_chat_test.py` (22 checks) |
| `stockiq-ai-chat-reporter` | Daily AI usage email at 5pm UTC |

### NO_URL (event-driven, no public URL)
`stockiq-auto-delete-scheduler`, `stockiq-coinspot-predictions-updater` (unused since 10 Oct 2026: its schedule now runs the orchestrator),
`stockiq-daily-user-notification`, `stockiq-lambda-usage-reporter`, `stockiq-lambda-version-manager`,
`stockiq-payment-notification`, `stockiq-usage-report-emailed`, `stockiq-stock-analysis`,
`PostReader_*` (unused old functions), `test-matplotlib` (an old test)

Listed here until 11 Oct 2026 but no longer on AWS: `stockiq-acp-checkout`, `stockiq-acp-webhook`,
`stockiq-market-data-sidebar`. Checked that day: every other function named in this file exists.

---

## Code Patterns

### Standard Lambda handler structure
```python
import json
import boto3

def lambda_handler(event, context):
    try:
        # Parse body (Function URL sends body as string)
        if 'body' in event:
            body = json.loads(event['body']) if isinstance(event['body'], str) else event['body']
        else:
            body = event

        # ... logic ...

        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(result)
        }
    except Exception as e:
        print(f"Error: {str(e)}")
        return error_response(500, f'Internal server error: {str(e)}')

def error_response(status_code, message):
    return {
        'statusCode': status_code,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps({'error': message})
    }
```

### Bot blocking (used in public-facing functions)
```python
headers = event.get('headers', {})
user_agent = headers.get('User-Agent', '') or headers.get('user-agent', '')
bot_patterns = ['bot', 'crawler', 'spider', 'google', 'bing', 'yahoo', 'baidu']
if any(pattern in user_agent.lower() for pattern in bot_patterns):
    return {'statusCode': 403, 'body': json.dumps({'error': 'Bot access denied'})}
```

### DynamoDB access
```python
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('stockiq-user-tracking')

# Read
response = table.get_item(Key={'user_date': f'{email}#registration'})
item = response.get('Item')

# Write
table.put_item(Item={'user_date': f'{email}#registration', 'email': email, ...})

# Update
table.update_item(
    Key={'user_date': key},
    UpdateExpression='SET #field = :val',
    ExpressionAttributeNames={'#field': 'fieldName'},
    ExpressionAttributeValues={':val': value}
)
```

### Multi-action pattern (single function handles multiple actions)
```python
action = body.get('action')
if action == 'register':
    return register_user(body)
elif action == 'check_trial_status':
    return check_trial_status(body)
```

---

## Frontend Wiring

Lambda URLs are **hardcoded** in these JS/HTML files:
- `analysis-functions.js` — all analysis, screener, signal calls (169 KB, main logic)
- `screeners.js` — the share screeners' lists and their 777 worker addresses, one entry a screener (since 13 Oct 2026; they stood inside `runAnalysis`)
- `js/analysis-core.js` — core analysis helpers
- `auth.js` — usage tracking, trial checks, Cognito auth
- `ai-chat.js` — AI chat
- `site-header.js` — no function addresses of its own: fills in the header parts a page lacks (phone menu, bell, `auth.js`, swipe); loaded by `theme.js`
- `stock-prices.js` — live prices on stock pages (`stockiq-popular-prices` for a list of symbols)
- `market-panel.js` — the market panel on the right of the home page, the dashboard and the 25 daily screener pages (its tabs and figures: the seven `stockiq-market-data-*` functions; the four lists: `trending-scraper`, `gainers-scraper`, `losers-scraper`, `most-active-scraper`; their prices: `ticker-data-fetcher`)
- `live-market.js` — keeps the figures on show moving while someone is on the page (`ticker-data-fetcher`, every 6 to 10 s; loaded by `theme.js`)
- `sidebar.js` — empty since 18 Oct 2026 (it was an older copy of the market panel's code); the stock pages still ask for it until they are next regenerated
- `dashboard.html` — dashboard data, CSV export, payment
- `practice-portfolio.js` — practice portfolio storage (`stockiq-paper-portfolio`), prices, symbol lookup
- `practice-autopilot.js` — the AI autopilot (`stockiq-ai-trader`)
- `autopilot-bell.js` — the autopilot's buys and sells in the notification bell on every page (`stockiq-ai-trader`, action `bell`); fetched by `theme.js`
- `login.html` / `signup.html` — auth flow
- `index.html` — market data widgets, email signup

To find which JS calls a specific function: `grep -r "lambda-url-fragment" /Users/dave/VSCODE/website/`

---

## Deploy Workflow for a New Lambda

### 1. Write the function
```bash
mkdir /Users/dave/VSCODE/stockiq/lambda-sync/my-new-function
# create lambda_function.py following the standard pattern above
```

### 2. Create on AWS
```bash
cd /Users/dave/VSCODE/stockiq/lambda-sync/my-new-function
zip lambda_function.zip lambda_function.py

aws lambda create-function \
  --function-name stockiq-my-new-function \
  --runtime python3.12 \
  --role arn:aws:iam::114366766218:role/acp-lambda-role \
  --handler lambda_function.lambda_handler \
  --zip-file fileb://lambda_function.zip \
  --timeout 30 \
  --memory-size 128 \
  --profile default --region us-east-1
```

### 3. Add a Function URL
```bash
aws lambda create-function-url-config \
  --function-name stockiq-my-new-function \
  --auth-type NONE \
  --cors '{"AllowOrigins":["*"],"AllowMethods":["*"],"AllowHeaders":["*"]}' \
  --profile default --region us-east-1
```

### 4. Update an existing function
```bash
cd /Users/dave/VSCODE/stockiq/lambda-sync/my-function
zip lambda_function.zip *.py
aws lambda update-function-code \
  --function-name stockiq-my-function \
  --zip-file fileb://lambda_function.zip \
  --profile default --region us-east-1
rm lambda_function.zip
```

### 5. Wire to frontend
- Add the Function URL to the relevant JS file
- Update `lambda-url-mapping.json`: `bash /Users/dave/VSCODE/stockiq/generate-lambda-url-mappings.sh` (a few minutes; read-only on AWS)

### 6. Check logs
```bash
aws logs tail /aws/lambda/stockiq-my-function --since 5m --profile default --region us-east-1
```

---

## Key DynamoDB Tables Used by Lambdas

| Table | Key format | Used by |
|---|---|---|
| `stockiq-user-tracking` | `user_date`: `email#registration` or `email#date` | trial-manager, usage-tracker, payment-handler (plan: `subscriptionStatus`, `planType`, `expiryDate`), ai-chat and ai-trader (read the plan) |
| `stockiq-usage-tracker` | varies | usage-counter, daily-usage-tracker |
| `stockiq-dashboard-analysis-history` | userId + analysisId | dashboard, option-1 |
| `stockiq-email-subscribers` | email | email-capture |
| `stockiq-paper-portfolios` | userId (one item per user: `data` JSON, `version`) | paper-portfolio, ai-trader |
| `stockiq-ai-trader` | userId (one item per user: `data` JSON with settings, state, log and history; `enabled` flag). Items `_snapshot#<screener key>` hold screener results for 20 minutes. **`_brain`** is the record every account learns from (finished trades of all accounts without anything that says whose, the rules, trials, rests and notes worked out from them); `_pool#…` items are finished trades waiting to be taken into it by the next scheduled run | ai-trader |
| `stockiq-ai-trader-journal` | userId + `at` (time, kind and a short key). Rows `kind` `log` / `trade` / `settings`, `data` JSON. Written once by `keep_diary` at every save of an account's record; never trimmed, never read while trading | ai-trader (writes), `check-tools/autopilot_review.py` (reads) |
| `stockiq-ai-chat-limits` | userId (TTL 2h) | ai-chat |
| `stockiq-ai-chat-stats` | userId+date (TTL 90d) | ai-chat, ai-chat-reporter |

---

## Before Editing Any Lambda

Always check AWS version vs local before editing:
```bash
# Check AWS last modified
aws lambda get-function --function-name <name> --profile default --region us-east-1 \
  --query 'Configuration.LastModified' --output text

# Compare to local
ls -lh /Users/dave/VSCODE/stockiq/lambda-sync/<name>/
```
If AWS is newer, download it first before editing.
