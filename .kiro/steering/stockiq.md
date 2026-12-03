# Session Rules

## Gemini MCP Trigger
When Dave starts a message with "gemini", "gem", or "gem hi" — or addresses Gemini directly — use the Gemini MCP tool (`gemini::gemini_chat`) for that request. Load it and call it rather than responding as Kiro alone. This applies every session.

---

# StockIQ Project Documentation

## Overview
- **Website:** https://stockiq.tech
- **Purpose:** Professional stock analysis platform with AI-powered investment research tools
- **Tech Stack:** Static website (HTML/CSS/JS) + AWS Lambda + DynamoDB + S3
- **Authentication:** AWS Cognito (email/password, Google OAuth, Facebook OAuth)
- **Payment:** Stripe integration, monthly plans billed in **USD**: Starter $4.99 (15 analyses/day), Pro $14.99 (50/day), Elite $49.99 (unlimited). Every paid plan, and the free 3-day trial (since 24 Oct 2026), includes the practice portfolio's AI autopilot (fake money; `site-overview.md` section 8c); the practice portfolio by hand is free for every account. Live price IDs are in `stockiq-payment-handler`; currency lives on the Stripe price, not in the code
- **Business:** "StockIQ", online-only, no physical address, no financial services licence (stated in terms.html and about.html)
- **Email:** AWS Cognito default sender (no-reply@verificationemail.com) - plain text only

## Rules Reference
Start with **`site-overview.md`**: how the whole site works, what is generated vs hand-edited,
**how GitHub pushes work (daily and manual)**, current SEO setup, pitfalls and open ideas
(full sweep 11 Oct 2026).

Detailed docs live in separate files — check these first:
- **`script-reference.md`** — All Python scripts, what they do, how to run them, workflow
- **`stocks-txt-csv-format.md`** — CSV format rules, parsing, sector distribution, workflow
- **`stock-matching-system.md`** — How news matches to stocks (US + non-US)
- **`roadmap-to-9.md`** — Current score (8.7/10), priorities, timeline
- **`backlinks-progress.md`** — Backlink strategy and progress
- **`future-work.md`** — People Also Watch fixes, crypto news integration
- **`add-new-screener.md`** — Full step-by-step for adding a regional screener (India/Korea next); read before starting one
- **`site-overview.md` section 8c** — the dashboard's practice portfolio (fake money), its AI autopilot (Beta) and the notification bell: what the owner sees, how a check-in works, how it learns (one record shared by every account), who can use it, and the routine for changing and deploying them. **A new session starts at its part "Start here when resuming".** Read before any dashboard work
- **`site-overview.md` section 8b** — how the screeners, trading signals and crypto really work (lists, batching, what workers return, output wording, access checks, how to test every button)

## Key Files
- **`/Users/dave/VSCODE/website/stocks.txt`** — Source of truth (3,467 stocks: SYMBOL, Company Name, Sector)
- **`/Users/dave/VSCODE/website/stocks/*.html`** — Generated stock pages (3,467 files; ~957 large caps indexed, rest noindex)
- **`/Users/dave/VSCODE/website/news.html`** — Recent news (newest 240 stock + 60 general articles, noindex; trimmed by finalize_news_html.py)
- **`/Users/dave/VSCODE/stockiq/indexable_stocks.txt`** — Stock pages that are indexed and in the sitemap (written daily by update_stock_analysis.py)
- **`/Users/dave/VSCODE/website/news.js`** — Sidebar (100-item pool, displays 5)
- **`/Users/dave/VSCODE/stockiq/update_stock_news.py`** — Contains NUMERIC_COMPANY_NAMES (144 non-US stocks)
- **`/Users/dave/VSCODE/stockiq/lambda-sync/`** — Lambda function backups
- **`/Users/dave/VSCODE/stockiq/workers/`** — the one source file every share-screener worker runs (669 functions), with its build, proof and deploy tools (`site-overview.md` section 8b, "The worker groups")

## Scheduled Task (Automated Daily Deploy)

### Files
- **Bash script:** `/Users/dave/stockiq-daily.sh` (logic: Mon-Sat, 7am-10pm by the Mac's clock, once/day; its email gives the run's duration and ⚠️ on an error line)
- **Launchd plist:** `~/Library/LaunchAgents/com.stockiq.reminder.plist` (StartInterval 600 = checks every 10 min)
- **Lock file:** `~/.stockiq-locks/deploy-YYYYMMDD.lock` (prevents a second run the same day; in `/tmp` until 30 Oct 2026, which a restart empties, so a restart after the day's run let it run again). The daily Claude review keeps `review-YYYYMMDD.lock` beside it
- **Log:** `~/stockiq-daily.log`
- **GitHub:** each run ends by committing and pushing both repos (stockiq + website), unless
  the deploy script already pushed within the last 23h. No run on Sunday. Details and timing
  examples: `site-overview.md` section 5b

### Change Schedule
Edit plist: `StartInterval` (seconds) for periodic, or `StartCalendarInterval` for specific time. Then reload:
```bash
launchctl unload ~/Library/LaunchAgents/com.stockiq.reminder.plist
launchctl load ~/Library/LaunchAgents/com.stockiq.reminder.plist
```

### Quick Commands
```bash
bash ~/stockiq-daily.sh                        # Test now
tail -50 ~/stockiq-daily.log                   # View log
ls -la ~/.stockiq-locks/                       # Check if ran today
rm ~/.stockiq-locks/deploy-$(date +%Y%m%d).lock   # Force a second run today (its email then says so)
```

## Quick Reference Commands

```bash
# Daily deploy (news update + S3 sync)
cd /Users/dave/VSCODE/stockiq && ./deploy.sh

# Preview what a deploy would upload/push (no S3 or GitHub changes)
DRY_RUN=true ./deploy-to-s3.sh

# Deploy website only (no news update)
./deploy-to-s3.sh

# Update stock news manually
python3 update_stock_news.py

# Generate/regenerate stock pages
python3 generate-stock-pages.py

# Sync news if out of sync
python3 Sync_stock_to_news.py

# Clear all news (start fresh)
python3 clear_stock_news.py

# Check daily cron logs
tail -f /Users/dave/stockiq-daily.log

# Invalidate CloudFront cache
aws cloudfront create-invalidation --distribution-id EHXV50CPHY07R --paths "/*" --profile default
```

## Project Structure
- **Scripts:** `/Users/dave/VSCODE/stockiq/`
- **Website:** `/Users/dave/VSCODE/website/`
- **Lambda:** `/Users/dave/VSCODE/stockiq/lambda-sync/`
- **Python:** 3.14 (`/opt/homebrew/bin/python3`)

## AWS Resources

### Account
- **Profile:** `default` | **Account:** `114366766218` | **Region:** `us-east-1`

### S3 Buckets
- `stockiq-final-websitebucket-vqekic7enf9h` — Website hosting
- `stockiq-dashboard-analysis-history` — User analysis reports/CSV (auto-delete 30/90 days)
- `stockiq-option-1-1-custom-analysis` — Custom analysis charts (auto-delete 30/90 days)
- `stockiq-dynamic-stock-lists` (private) — also holds `site-data/company_figures.json`, the company figures the single-stock report reads for shares outside the US (written daily by `publish_company_figures.py`)
- `stockiq-stock-lists`, `stockiq-prod-1756902871` (`stockiq-acp` no longer exists, checked 11 Oct 2026)

### CloudFront
- **Distribution ID:** `EHXV50CPHY07R`
- **Function:** `stockiq-www-redirect` — www→non-www redirect + lowercase symbols→uppercase
- **Its code** (the local backup folder no longer exists, checked 25 Oct 2026): read the live one with `aws cloudfront get-function --name stockiq-www-redirect --stage LIVE --profile default /tmp/cf.js` (free)

### DynamoDB Tables
- `stockiq-dashboard-analysis-history` — Analysis history
- `stockiq-email-subscribers` — Email list
- `stockiq-usage-tracker` — Usage tracking
- `stockiq-user-tracking` — User activity (key: `user_date`, format: `email#date` or `email#registration`)
- `stockiq-coinspot-prediction-status` — crypto top-10 history (how long each coin has been in the top 10); `stockiq-coinspot-predictions` — permanent log of top-10 entries for measuring the track record. Both written only by the orchestrator's scheduled run (`site-overview.md` 8b)
- `stockiq-paper-portfolios` — practice portfolio (fake money) per user, dashboard (`site-overview.md` section 8c)
- `stockiq-ai-trader` — the practice portfolio's AI autopilot: per user its settings, state, activity list and record of finished trades; `_snapshot#<key>` items are screener results kept 20 minutes; `state.themes` inside a user's record holds the themes part (a trial since 18 Oct 2026: 20% of the budget in sector and theme funds, and the AI model's weekly calls on them); `_brain` is the one record every account's autopilot learns from, `_pool#…` items wait to be folded into it (`site-overview.md` section 8c)
- `stockiq-ai-trader-journal` — the autopilot's diary, never trimmed (key `userId` + `at`): every activity line, finished trade and change of settings, for the review every week or two (`site-overview.md` section 8c; read with `check-tools/autopilot_review.py`)
- `stockiq-ai-chat-limits` — AI chat rate limiting (TTL 2h)
- `stockiq-ai-chat-stats` — AI chat usage tracking (TTL 90 days)

### Cognito
- **User Pool ID:** `us-east-1_P4lqPzrlY` | **Client ID:** `6s3i43db9g6jlgjisr0b3blh56`
- **Trigger:** CustomMessage Lambda (`stockiq-cognito-email-sender`)
- **Email:** no-reply@verificationemail.com — plain text only (HTML not supported)

### Key Lambda Functions
- `stockiq-cognito-email-sender` — Verification emails with activation links
- `stockiq-user-trial-manager` — Trial management and registration
- `stockiq-payment-handler` — Stripe payment processing
- `stockiq-validate-symbol`, `stockiq-dashboard`, `stockiq-chart-generator`, `stockiq-screener-coordinator`
- `stockiq-market-data-{us,europe,asia,crypto,commodities,rates,currencies}`
- `stockiq-trial-cleanup` — Daily cron, removes abandoned trials
- `stockiq-auto-delete-scheduler`, `stockiq-auto-delete-cleanup` — S3 data cleanup
- `stockiq-ai-chat` — GPT-5.6 Luna chat since 14 Nov 2026 (128MB, 30s timeout; 300 words of reply cap plus 1,500 tokens of thinking room: `max_completion_tokens`)
- `stockiq-ai-chat-reporter` — Daily usage email at 5pm UTC
- 1,056 functions in total (1,041 with URLs); `-worker-` functions are parallel workers. See `lambda-reference.md`

### IAM
- **Lambda Role:** `arn:aws:iam::114366766218:role/acp-lambda-role`

## Lambda Backup & Deployment

### Local Backups
- **Location:** `/Users/dave/VSCODE/stockiq/lambda-sync/`
- **Auto-sync:** Runs during `deploy-to-s3.sh` (1-hour cooldown)
- **Manual sync:** `/Users/dave/VSCODE/stockiq/sync-all-lambdas.sh`

### Deploy Lambda
```bash
# 1. Check AWS version first (compare timestamps)
aws lambda get-function --function-name <function-name> --profile default --query 'Configuration.LastModified' --output text
ls -lh /Users/dave/VSCODE/stockiq/lambda-sync/<function-name>/

# 2. If AWS is newer, download it first
aws lambda get-function --function-name <function-name> --profile default --query 'Code.Location' --output text | xargs curl -s -o /tmp/check.zip && unzip -p /tmp/check.zip *.py | head -20

# 3. Deploy your changes
cd /Users/dave/VSCODE/stockiq/lambda-sync/<function-name>
zip lambda_function.zip *.py
aws lambda update-function-code --function-name <function-name> --zip-file fileb://lambda_function.zip --profile default
rm lambda_function.zip
```

### Notes
- Check AWS version before first edit (steps 1-2) to avoid overwriting newer code
- Skip check if you just deployed - local is already newest
- All functions use `$LATEST` version (no aliases)

## User Authentication

### Email Registration Flow
1. User registers → Cognito triggers `stockiq-cognito-email-sender`
2. Email sent: `"Your verification code is {code}. Verify: https://stockiq.tech/signup.html?activate=true&code={code}&email={email}"`
3. User clicks link → auto-activates → redirects to login.html with email pre-filled

### Known Issues
- **Cognito bug:** Manual code entry unreliable; activation link works 100%
- **CustomMessage trigger:** Only provides `{####}` placeholder — blocks third-party email services
- **AWS SES:** Production access permanently denied by AWS Trust & Safety

### Social Login
- **Google OAuth:** `851713356105-bm61s5e7qf0tkn5ll8jvslhg98ce6pe9.apps.googleusercontent.com`
- **Facebook OAuth:** App ID `1125324569571529`

## Trial System
- **Free Trial:** 15 analyses/screeners, 3 days
- `stockiq-user-trial-manager` handles registration; `stockiq-trial-cleanup` runs daily

## Common AWS Commands
```bash
# List Cognito users
aws cognito-idp list-users --user-pool-id us-east-1_P4lqPzrlY --profile default --region us-east-1

# Delete Cognito user
aws cognito-idp admin-delete-user --user-pool-id us-east-1_P4lqPzrlY --username <username> --profile default --region us-east-1

# Check DynamoDB table
aws dynamodb scan --table-name stockiq-user-tracking --profile default --region us-east-1

# Delete DynamoDB record
aws dynamodb delete-item --table-name stockiq-user-tracking --key '{"user_date":{"S":"email@example.com#registration"}}' --profile default --region us-east-1

# List Lambda functions
aws lambda list-functions --profile default --region us-east-1 --query 'Functions[?contains(FunctionName, `stockiq`)].FunctionName'

# Check Lambda logs
aws logs tail /aws/lambda/<function-name> --since 5m --profile default --region us-east-1

# Delete user S3 data
aws s3 rm s3://stockiq-dashboard-analysis-history/csv/email@example.com/ --recursive --profile default
aws s3 rm s3://stockiq-option-1-1-custom-analysis/charts/email@example.com/ --recursive --profile default
```

## Troubleshooting
- **CloudFront not updating:** `aws cloudfront create-invalidation --distribution-id EHXV50CPHY07R --paths "/*" --profile default`
- **Lambda not updating:** Check directory, function name, zip created, profile is `default`
- **Password not clearing after activation:** login.html clears on `?pwd=clear` (50/100/200ms delays)
- **"Already activated" error:** signup.html detects "already confirmed" → shows message → redirects to login
- **News out of sync:** `python3 Sync_stock_to_news.py` (re-adds old articles to news.html; the next deploy trims them again)
- **Sidebar shows no news:** `node -c /Users/dave/VSCODE/website/news.js`

## AI Chat System (Updated Oct 9, 2026)
- **Lambda:** `stockiq-ai-chat` | **Model:** GPT-5.6 Luna (since 14 Nov 2026; GPT-4o mini is retired by OpenAI on 14 Jan 2027) | **Cost:** about $0.03/month
- **Frontend:** `ai-chat.js` (about 24 KB) on the pages that load it: the home page, blog, the dashboard and the stock pages (not the analysis page, the guides or the legal pages)
- **Features:** 3-message conversation memory, live stock prices, links to stock pages
- **On the dashboard (11 Oct 2026):** `dashboard.html` loads the chat too; there it is told how the dashboard works (`DASHBOARD_GUIDE`) and what the user's own practice portfolio and AI autopilot show (a summary built by the page, sent as `pageContext.dashboard`). It explains and points to controls; it cannot change settings. Detail and the rules: `site-overview.md` section 8c, "The AI chat on the dashboard"
- **No advice rule (Oct 9, 2026):** the system prompt tells the model never to give buy/sell/hold calls, price targets, predictions or picks. Asked "should I buy X?" it says it can't make that call, then gives the price, what the score looks at, and links. Suggested questions in `ai-chat.js` are "What does the data say about X?", not "Should I buy X?". Don't loosen this
- **Rate limits:** Anonymous: 3 msg/hr | Trial/free: 10 msg/hr | Paid: 50 msg/hr | @dewit.com.au: unlimited
- **Positioning:** bottom-right, 20px from the edge on every page. Only on pages that have the `#news-panel` sidebar (home page) and only from 1401px wide, it moves to right 370px to clear the panel (`body.has-news-panel`, set in ai-chat.js)
- **UI:** 380x600px desktop, gradient header, message bubbles with tails, input font-size 16px (prevents mobile zoom)
- **Conversation history:** Last 6 messages (3 exchanges) sent as context, stored in sessionStorage
- **Token usage:** about 1,300 tokens a message off the dashboard (system prompt + history + current) and about 5,300 on it (the dashboard guide adds about 4,250; measured 3 Dec 2026)
- **Cost per message:** about $0.0003 off the dashboard, $0.0011 on it (Luna, $0.20 / $1.20 a million tokens; 3 Dec 2026) | 100 msgs a month is under a dime, and the tokens come from OpenAI's free small-model pool
- **Reports:** `stockiq-ai-chat-reporter` emails daily at 5pm UTC to `openai-usage@stockiq.tech`
- **Tables:** `stockiq-ai-chat-limits` (rate limiting, TTL 2h), `stockiq-ai-chat-stats` (usage tracking, TTL 90d)

## Email Signup List (home page, updated Oct 9, 2026)
- **What it is:** the "Get Screener Highlights by Email" block on `index.html` (`<section class="email-capture-section">`,
  input `#email-capture`, button calls `captureEmail()`). **No email is sent to subscribers yet** - it is an
  early-interest list. The owner will send something manually if it passes ~5 real signups.
- **Flow:** `captureEmail()` (the `async` one near the end of `index.html`; an older same-named function
  earlier in the file is overridden and unused) POSTs `{action:'subscribe', email, source:'homepage'}` to the
  Lambda Function URL -> Lambda saves the row -> Lambda emails the owner.
- **Lambda:** `stockiq-email-capture` | URL `https://r5aierjvyfe2kdjoql5p23jmuy0rtisk.lambda-url.us-east-1.on.aws/`
  | handler file `email-capture-with-count.py` (zip that file, not `lambda_function.py`) | Python 3.11
  | role `mylambdafunction-role-haabf70x` (has DynamoDB + `ses:SendEmail`).
- **Actions:** `subscribe` (new, duplicate, or resubscribe) and `get_count` (number with status `subscribed`).
- **Storage:** DynamoDB `stockiq-email-subscribers`, key `email`. Fields: `status`, `source`, `subscribed_at`,
  `ip_address` (real request IP), `user_agent`, `subscriber_id`. No S3.
- **Owner notification:** SES, from `noreply@stockiq.tech` to `noreply@stockiq.tech` (constants
  `NOTIFICATION_EMAIL` / `ADMIN_EMAIL` at the top of the file). Sent on new signup and resubscribe, not on
  duplicates. A failed email never fails the signup. Subject: `StockIQ: New signup (N total) - <email>`.
- **Don't promise what doesn't exist:** the block used to say "daily picks at 6 AM EST" and "5 winners get
  1 YEAR FREE". Both were removed Oct 2026. Only add such wording back if the owner is actually running it.
- **Known gaps:** the Function URL is public (a bot could flood signups and notification emails; no cap yet);
  the Lambda has **no CloudWatch log group**, so errors leave no trace; there is no unsubscribe link or
  sending job.
- **Commands:**
  ```bash
  # List signups
  aws dynamodb scan --table-name stockiq-email-subscribers --profile default --region us-east-1 \
    --query 'Items[].{email:email.S,at:subscribed_at.S,source:source.S,status:status.S}' --output table
  # Deploy after editing lambda-sync/stockiq-email-capture/email-capture-with-count.py
  cd /Users/dave/VSCODE/stockiq/lambda-sync/stockiq-email-capture
  zip -j /tmp/email-capture.zip email-capture-with-count.py
  aws lambda update-function-code --function-name stockiq-email-capture \
    --zip-file fileb:///tmp/email-capture.zip --profile default --region us-east-1
  ```
