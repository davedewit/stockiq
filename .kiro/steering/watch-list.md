# Watch list: recent changes that could still break something

Short-lived notes (the owner, 25 Oct 2026: a temporary note of what a session did, in case it breaks something later, removed once
it has proved itself). **Read this when anything misbehaves: the cause is often a recent change.** One entry per change that touches
live behaviour: what changed, what could break and how it would show, how to undo it, and a date to remove the entry.

Rules:
- A session that changes live behaviour adds an entry here (in the same commit). Plain fixes of wording or layout with nothing to
  break need none.
- `session_start.py` lists entries past their "remove after" date. The session checks that nothing in "could break" happened
  (the daily emails, the opening check, the Admin page), then deletes the entry. If it did break: fix it, and move what was learned
  into site-overview.md (a pitfall in section 9, or the part of the site it concerns) before deleting the entry.
- Permanent facts belong in site-overview.md, not here. Keep each entry to a few lines.

---

### 2026-11-14 · Payments: Stripe events believed only when Stripe confirms them; cancelling needs proof (Admin #15)
- **Changed:** `stockiq-payment-handler`, `stockiq-dashboard` (no subscription ids handed out), the dashboard's cancel flow, "Email support" on the plan cards.
- **Could break:** a real purchase not turning the member's plan on (look at the first real checkout's log: "Webhook signature: ok", and the plan on the
  account); a member refused when cancelling ("sign out and sign in again": Google sign-ins last an hour). Not done: a plan change is still a new checkout and
  the old subscription deleted (a downgrade loses the rest of the month); enforce the webhook signature once a real event shows it passing.
- **Undo:** the zips `~/VSCODE/backup/stockiq-{payment-handler,dashboard}_before_payments_20261112.zip`; the pages from git.
- **Remove after:** 2026-12-14

### 2026-11-20 · The two coin-history tables are pay-per-request
- **Changed:** `stockiq-coinspot-predictions` (was 23 read / 2 write units provisioned) and `stockiq-coinspot-prediction-status` (2 / 2) switched to on-demand. Reason: on 18-19 Nov StockIQ's DynamoDB bill rose $0.15 with flat usage while another account in the organisation rose $0.09: the shared free provisioned allowance (25 units for the whole organisation) is gone, so those 25 read units began to bill (about $0.08 a day).
- **Could break:** the coin top-10 history (orchestrator's 30-minute run) failing on a throttle (it cannot: on demand); the DynamoDB cost not falling by 22 Nov (look at the Admin page's bill and `cost_check.py`).
- **Undo:** `aws dynamodb update-table --table-name <t> --billing-mode PROVISIONED --provisioned-throughput ReadCapacityUnits=23,WriteCapacityUnits=2` (once a day at most).
- **Remove after:** 2026-12-04


### 2026-11-20 · The news summaries use GPT-5.4 mini (small models: 2.5 million free tokens a day; Luna 250,000)
- **Changed:** `update_news.py` (two calls) and `update_stock_news.py` (one call) on this Mac: model `gpt-5.4-mini` (same parameters; tested). The chat and the autopilot stay on Luna.
- **Could break:** more "Rejected (" lines in the daily email (summaries with figures not in the article); a summary that reads worse.
- **Undo:** put `gpt-5.6-luna` back in those three places.
- **Remove after:** 2026-12-04

### 2026-11-20 · GPT-6 Luna replaces GPT-5.6 Luna (chat, autopilot's usual model and the buys' choosing)
- **Changed:** `stockiq-ai-chat` (`CHAT_MODEL`) and `stockiq-ai-trader` (`USUAL_MODEL`, so `CHOOSE_MODELS` is GPT-6 Luna and GPT-5). The comparison of the two restarts; never pool trades from before 20 Nov 14:00 UTC with after. The price in `AI_PRICES` for GPT-6 Luna is a copy of 5.6's (unknown).
- **Could break:** "AI model gpt-6-luna not used" in the trader's log (check after the 15:10 and 15:40 UTC runs); an empty chat reply (the live chat answered after the deploy); a charge on OpenAI's usage page (Luna's free pool is 250,000 a day).
- **Undo:** the zips `~/VSCODE/backup/stockiq-{ai-trader,ai-chat}_before_luna6_20261120.zip`.
- **Remove after:** 2026-12-04

### 2026-11-20 · The autopilot's usual model is GPT-5.4 mini (was GPT-6 Luna the same day)
- **Changed:** `stockiq-ai-trader` `USUAL_MODEL = 'gpt-5.4-mini'` (small pool: 2.5 million free tokens a day; Luna 250,000). The chat stays on GPT-6 Luna (few tokens). `CHOOSE_MODELS` is now GPT-5.4 mini and GPT-5: a new comparison; never pool with Luna's trades (GPT-5.6 Luna to 20 Nov 14:00 UTC, GPT-6 Luna to the deploy of this entry). AI_PRICES for it is a guess ($0.25/$2.00).
- **Could break:** "AI model gpt-5.4-mini not used" in the trader's log after the 15:10 UTC run; worse choices (watch `choose-models`, decide 20 Dec); an OpenAI charge.
- **Undo:** `~/VSCODE/backup/stockiq-ai-trader_before_mini_20261120.zip`.
- **Remove after:** 2026-12-04

### 2026-11-20 · Every AI job on GPT-5.4 mini (chat, the autopilot's choosing and its daily summary, the news summaries)
- **Changed:** `stockiq-ai-chat` `CHAT_MODEL`, `stockiq-ai-trader` `CHOOSE_MODELS` (one model, no GPT-5 turns) and `DIGEST_MODEL`; the news scripts were already on it. The owner's rule: one model, 2.5 million free tokens a day; **use `gpt-5.4-mini` for any new AI job unless a test shows it cannot do it**. Experiment `choose-models` removed.
- **Could break:** the chat's answers thinner or cut (read a few), the daily summary rejected by the figure check (it then shows the facts: `how: 'facts'`), "AI model gpt-5.4-mini not used" in the trader's log, an OpenAI charge.
- **Undo:** `~/VSCODE/backup/stockiq-{ai-trader,ai-chat}_before_allmini_20261120.zip`.
- **Remove after:** 2026-12-04

### 2026-11-20 · Three StockIQ tables use the free provisioned units (13 read / 13 write of the organisation's shared 25)
- **Changed:** `stockiq-ai-trader` 6/6, `stockiq-paper-portfolios` 4/4, `stockiq-user-tracking` 2/2 plus its `ipAddress-index` 1/1 (the owner's other account uses 12/12; all other StockIQ tables, the two coin tables included, are pay-per-request). `cost_check.py` flags more than `POOL_MINE` (13) or any throttled request on the three.
- **Could break:** the autopilot or the dashboard slowed or failing on a throttle (a 69 KB record write is 69 units: it lives on burst credit): look for "ProvisionedThroughputExceeded" in the trader's and portfolio function's logs and `ReadThrottleEvents` / `WriteThrottleEvents` in CloudWatch; the cost check's throttle line.
- **Undo (one switch per table per 24 h):** `aws dynamodb update-table --table-name <t> --billing-mode PAY_PER_REQUEST`.
- **Remove after:** 2026-12-04

### 2026-11-20 · Patient retries on a throttled table (autopilot and portfolio functions)
- **Changed:** environment `AWS_MAX_ATTEMPTS=20`, `AWS_RETRY_MODE=adaptive` on `stockiq-ai-trader` and `stockiq-paper-portfolio` (the owner: a delay of seconds is fine, a skipped job is not). A throttled DynamoDB call now waits and retries instead of failing; the other functions keep boto3's default of 10 retries.
- **Could break:** nothing known; a function that always waits long would show as longer run times (the trader has 300 s).
- **Undo:** remove the two variables (`aws lambda update-function-configuration`, keep the others: the trader also has `OPENAI_API_KEY` and `AI_TRADER_USERS`).
- **Remove after:** 2026-12-04

### 2026-11-22 · StockIQ now uses all 25/25 free provisioned units (the owner's other account gave back its 12)
- **Changed:** `stockiq-ai-trader` 6/6 to 11 read / 15 write, `stockiq-paper-portfolios` 4/4 to 6/6, `stockiq-user-tracking` 2/2 to 7/3 (index stays 1/1): 25 read / 25 write in all. Reason: user-tracking throttled 3 reads at about 17:00 UTC on 20 and 21 Nov; the trader's 69 KB record writes burst. `cost_check.py` `POOL_MINE` is 25.
- **Could break:** the free pool is organisation-wide: if the owner's other account raises its units again, StockIQ's tables bill (look at the cost check's capacity line and DynamoDB on the Admin bill); throttles at 17:00 UTC returning.
- **Undo:** lower the units (once a day at most) or `--billing-mode PAY_PER_REQUEST`.
- **Remove after:** 2026-12-06

### 2026-11-24 · Every AI job is back on GPT-5.6 Luna (the 20 Nov note "Luna 250,000" was wrong for it)
- **Changed:** `stockiq-ai-trader` `USUAL_MODEL` (so `CHOOSE_MODELS` and `DIGEST_MODEL`), `stockiq-ai-chat` `CHAT_MODEL`, and the three news calls on this Mac. OpenAI's data-sharing page (help.openai.com article 10306912) puts **gpt-5.6-luna in the small-model group (2.5M a day on Build, 10M above), with gpt-5.4-mini, -nano and gpt-5.6-terra; gpt-6-luna is in the large group (250K)**. The groups' quotas are shared across their models. Read the page again before changing models. The autopilot's choosing restarts on a new model: never pool trades from 20 Nov (GPT-5.4 mini) with after the deploy of this entry (about 08:10 UTC, 24 Nov).
- **Could break:** "AI model gpt-5.6-luna not used" in the trader's log; an empty chat reply; more "Rejected (" in the daily email (news); an OpenAI charge (the small pool being used up).
- **Undo:** `~/VSCODE/backup/stockiq-{ai-trader,ai-chat}_before_luna56_20261124.zip`; the news scripts from git.
- **Remove after:** 2026-12-08

### 2026-12-02 · Autopilot: the patient-shares trial ended; four wording faults; the summaries
- **Changed:** `stockiq-ai-trader` (`PATIENT = False`: new shares are all ordinary, the 30 patient ones held keep their rule; a buy taken by rank says so,
  #37; an email SES refuses for an unverified address is no "Needs you" item, #40; the sector funds have no "sold at the latest" row and the nightly
  summary names no next check-in, #52; it counts the funds, #49; a member's summary keeps the account value and the fund price as a pair, #53).
  `practice-autopilot.js` v80 (the trial shown as ended; the month's percentage says what it is of).
- **Could break:** a "Needs you" mail item gone for the owner's own refusals (it stays unless the reason says "not verified"); a stale day comparison.
- **Undo:** `~/VSCODE/backup/stockiq-ai-trader_before_dec02_20261202.zip`; the page from git.
- **Remove after:** 2026-12-16

### 2026-12-02 · Sign-up and chat functions: the duplicate-trial check runs (log only), the chat has a ceiling, the usage email pages its scan
- **Changed:** `stockiq-user-trial-manager` (one query on `ipAddress-index`; it had always failed on the reserved word "name"; it now logs
  "WOULD HAVE BLOCKED" and blocks nobody, `BLOCK_DUPLICATE_TRIALS = False`); `stockiq-ai-chat` (a limit per source address, 6 an hour anonymous and 60
  signed in, and 500 messages a day for the whole site, row `_day#<date>`; no account exempt); `stockiq-usage-report-emailed` (one paged scan, paced);
  `stockiq-cognito-email-sender` (the address in the link is encoded) and `signup.html` (a space in a link's address is read as +; Cognito's messages in plain words).
- **Could break:** a sign-up refused (it must not be: look for 429 "Free trial limit" in the trial manager's log); a chat user told "opens again at
  00:00 UTC" on a normal day, or a busy office address refused; the daily usage email missing (timeout: 30 s); an activation link failing.
- **Undo:** the zips `~/VSCODE/backup/<function>_before_dec02_20261202.zip`; `signup.html` from git.
- **Remove after:** 2026-12-16

### 2026-12-02 · Scripts of the daily update: never back a day; one trading day per market; the hub's words; Coming up
- **Changed:** `update_stock_analysis.py` (a page keeps a newer snapshot than the prices given: "kept a newer snapshot" in the daily log, #47);
  `update_screener_pages.py` (`session_day`: a market's trading day on its own clock, so Friday's part-day prices and Saturday's close are one
  session, #36; the hub's words true at any hour, #48 #55; "Coming up" and "Just out" sorted by the page when read, #43).
- **Could break:** stock pages stuck on an old date while prices are fresh (the guard compares dates: a page dated in the future would freeze; look at
  the daily log's count); "days in the top 10" not rising on a real new session (a market whose `EXCHANGE` hours are wrong).
- **Undo:** `git revert` the commits of 2 Dec 2026 that touch those two scripts.
- **Remove after:** 2026-12-16

### 2026-12-02 · Analysis page: a typed company name is turned into its code before a use is counted
- **Changed:** `analysis-functions.js` (`resolveTypedSymbols`, #46; a term the lookup cannot place stops with a plain line, nothing counted); the home
  page's first button for signed-out visitors is "Start free for 3 days" (#41, experiment `hero-start-free`).
- **Could break:** a real code refused ("No stock or fund was found for …": the lookup `stockiq-validate-symbol` did not know it); a report slower by
  about a second (one lookup a typed term).
- **Undo:** `git revert` the website commit of 2 Dec 2026.
- **Remove after:** 2026-12-16

### 2026-12-02 · A site-wide ceiling on free analyses (visitors not signed in)
- **Changed:** `stockiq-daily-usage-tracker-anonymous`: past 8 free analyses site-wide in 10 minutes, or 40 in a day, a visitor not signed in is told
  the free analysis is used and offered the trial (a residential-proxy bot farm ran 44 in one minute). (Its debug prints did not go that day: they stayed until the entry below; the function has no log group, so they wrote nowhere.)
- **Could break:** real visitors refused on a normal day (the daily usage email's "likely people" count near 8 in one window, or a sign-up drop);
  the counters not expiring (rows `anonwin@`, `anonday@` with `ttl`).
- **Undo:** `~/VSCODE/backup/stockiq-daily-usage-tracker-anonymous_before_dec02_20261202.zip`, or raise `ANON_WINDOW_LIMIT` / `ANON_DAY_LIMIT`.
- **Remove after:** 2026-12-16

### 2026-12-02 · The anonymous tracker keys its counts on the server's own day
- **Changed:** `stockiq-daily-usage-tracker-anonymous`: the date of the per-address count, the network count and the site-wide ceiling is the server's UTC
  day, not the `date` the request names (a caller sending a new date each time had a fresh count every time: the ceiling could be walked round). Three
  `DEBUG:` prints out. `check-tools/anon_tracker_test.py` has a date check and a burst check (it failed on the old code).
- **Could break:** a real visitor told their free analysis is used when it is not, or given a second: only across midnight UTC, or with a clock far out (the
  page sends the browser's own UTC date, which now only matters for the browser's local count). Look at the usage email's "likely people" count.
- **Undo:** `~/VSCODE/backup/stockiq-daily-usage-tracker-anonymous_before_anonceiling_20261202.zip`.
- **Remove after:** 2026-12-16

### 2026-12-02 · The owner's daily score drivers by holding (function), the daily pages' tie order (script)
- **Changed:** `stockiq-ai-trader` `holding_values` keeps one entry for each holding (`SYMBOL#id`), so a second buy of a share already held is no longer shown as the share
  beating the fund (Admin #53); the first night after the deploy has no drivers (the stored figures are by symbol; flag `hk`). `update_screener_pages.py` lists shares tied at
  the top score by the year's rise without the last month, then by name, and says how many share the top score (Admin #33; `check-tools/screener_pages_test.py`).
- **Could break:** the Admin page's day-by-day "what moved the score" empty for one day (expected); tomorrow's daily pages show "New in the top 10" and "Dropped out" for the
  ten shares of every market with ties (the Russell 2000, S&P 500, S&P 400+600, ASX 200, Nikkei 225 and more): a one-off, not a fault; the hub's "leader" and days-in-top-10 counts
  restart for those; the owner's daily summary line made up of two figures that disagree.
- **Undo:** `~/VSCODE/backup/stockiq-ai-trader_before_driversbyholding_20261202.zip`; `git revert` the script's commit.
- **Remove after:** 2026-12-16


### 2026-12-03 · The daily usage email lists automated rows as one line each kind; the new-user email reads the whole table
- **Changed:** `stockiq-usage-report-emailed` (people one line each; crawlers and bursts one line per kind with their time span; a line for the site-wide ceiling's count);
  `stockiq-daily-user-notification` (its table scan pages, 300 rows at a time, 0.8 s apart: one unpaged scan saw only the table's first 1 MB, so a social-login sign-up
  beyond it would never have been mentioned); `investment-research-tools.html` (no "Professional" in its title and description; its two-column box fits a phone: it
  stuck out to 419px); `phone_check.js` lists nine more pages.
- **Could break:** the 17:00 UTC emails missing or empty (look at both functions' logs and the inbox); a new-user email naming nobody on a day with a sign-up.
- **Undo:** `~/VSCODE/backup/stockiq-usage-report-emailed_before_shortlist_20261203.zip`, `stockiq-daily-user-notification_before_paged_20261203.zip`; the page from git.
- **Remove after:** 2026-12-17

### 2026-12-03 · Facebook sign-in hidden; a failed trial-status call is not "Trial expired"
- **Changed:** `login.html` and `signup.html` (Facebook button `display:none`, SDK tag commented out, both marked `FACEBOOK_OFF`); `auth.js` (`data.success !== true` gives
  "Status unavailable", not "Trial expired"; the owner's address out of it and `dashboard.html`); `site_audit.py` `owner-address`.
- **Could break:** a real Facebook login no longer reachable (by design until Meta lifts the restriction: idea `fb-login-restore`); a member shown "Status unavailable" (and not
  allowed an analysis) when the trial function errs, where before they were shown "Trial expired" (look at `check_trial_status` errors in `stockiq-user-trial-manager`'s log).
- **Undo:** `git revert` the website commit of 3 Dec 2026.
- **Remove after:** 2026-12-17

