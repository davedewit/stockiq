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
- **Review:** 22 Dec: all 31 payment regression checks passed. No payment-handler events since 2 Dec; await the next real checkout before enforcing the signature.
- **Remove after:** 2027-01-12

### 2026-12-02 · Sign-up and chat functions: the duplicate-trial check runs (log only), the chat has a ceiling, the usage email pages its scan
- **Changed:** `stockiq-user-trial-manager` (one query on `ipAddress-index`; it had always failed on the reserved word "name"; it now logs
  "WOULD HAVE BLOCKED" and blocks nobody, `BLOCK_DUPLICATE_TRIALS = False`); `stockiq-ai-chat` (a limit per source address, 6 an hour anonymous and 60
  signed in, and 500 messages a day for the whole site, row `_day#<date>`; no account exempt); `stockiq-usage-report-emailed` (one paged scan, paced);
  `stockiq-cognito-email-sender` (the address in the link is encoded) and `signup.html` (a space in a link's address is read as +; Cognito's messages in plain words).
- **Could break:** a sign-up refused (it must not be: look for 429 "Free trial limit" in the trial manager's log); a chat user told "opens again at
  00:00 UTC" on a normal day, or a busy office address refused; the daily usage email missing (timeout: 30 s); an activation link failing.
- **Undo:** the zips `~/VSCODE/backup/<function>_before_dec02_20261202.zip`; `signup.html` from git.
- **Review:** 22 Dec: chat regression checks passed, daily usage email sent 22 times since 2 Dec without errors; no trial-manager events in that interval. Check the next live signup.
- **Remove after:** 2027-01-05

### 2026-12-02 · Analysis page: a typed company name is turned into its code before a use is counted
- **Changed:** `analysis-functions.js` (`resolveTypedSymbols`, #46; a term the lookup cannot place stops with a plain line, nothing counted); the home
  page's first button for signed-out visitors is "Start free for 3 days" (#41, experiment `hero-start-free`).
- **Could break:** a real code refused ("No stock or fund was found for …": the lookup `stockiq-validate-symbol` did not know it); a report slower by
  about a second (one lookup a typed term).
- **Undo:** `git revert` the website commit of 2 Dec 2026.
- **Remove after:** 2027-01-05

### 2026-12-22 · Facebook Login restored for Meta review
- **Changed:** `login.html` and `signup.html`: restored the Facebook SDK and visible buttons; updated the Graph API version from `v18.0` to `v26.0`; removed Facebook profile details from console logging. Only `public_profile` is requested.
- **Review:** the 7.a response was submitted successfully on 22 Dec, with a Meta test user and exact steps. Meta shows it In review; the separate 7.e.i.1 response is paused. The app is restricted until Meta accepts the response.
- **Could break:** login is rejected by Meta while the app remains restricted; check the login dialog and Lambda registration logs.
- **Undo:** set `FACEBOOK_OFF` again in `website/login.html` and `website/signup.html`; the previous files are in git history.
- **Remove after:** 2027-01-05

### 2026-12-22 · Accurate trial wording, stock freshness, screener comparisons and trader reporting
- **Changed:** signup explains the permanently free practice portfolio and the 3-day trial. The stock snapshot updater expires prices after 14 days even when an upstream feed returns old bars, removes expired scores from page metadata, and uses the actual close date. AES and TECH were removed from the indexed list for now; neither answered with current prices. The public directory and sitemap now contain 942 stocks. The screener hub labels its percentage-point change explicitly; the generator treats a change of exchange trading day as a new session even on the same publication date, and describes CSV coverage without promising the full index count.
- **Trader:** `account_value` estimates sector funds at the most recent saved ranking price when live quotes are missing. The real record's estimate fell from $90,945 to $89,043 after this correction. GPT-6 Luna uses the large incentive group and $0.10 input / $0.50 output per million tokens before free credits; the older price record is retained. `GAP_WAIT` is off after 37 cases averaged -0.13% from waiting (SE 1.91 percentage points), below the trial's acceptance bar.
- **Could break:** look for an expired stale snapshot returning to the index, incorrect hub comparison after an exchange opens, layout changes to sign-up, wrong values when prices arrive, new loss-limit sales after crossing the floor, or unexpected AI costs.
- **Undo:** the trader rollback is `~/VSCODE/backup/stockiq-ai-trader_before_dec22_reporting_20261222.zip`. Chat dashboard guidance now names GPT-6 Luna; rollback `~/VSCODE/backup/stockiq-ai-chat_before_dec22_chat_guidance_20261222.zip`. Site changes are in the generators and sign-up page.
- **Remove after:** 2027-01-05

### 2026-12-04 · The report function logs every run with no account against a counted free analysis (Admin #59, log-only)
- **Changed:** `stockiq-option-1-1-custom-analysis` (`anon_gate`, `ANON_GATE_ENFORCE = False`): a run with no account (no `userId`, not a background run) is matched to the
  anonymous tracker's row for its source address (`fp_<sha256 of the address, 16>#<UTC date>`, counted in the last 30 minutes, at most 3 runs a counted use) and prints
  `ANON-GATE ok|no-row|stale|over|error tz=… symbols=…`; nothing is refused yet. Found because on 3 Dec all 304 runs had no account, a UTC+8 clock and no counted use (the tracker
  counted 1): bots call the function's open address, skipping the page. New tools: `check-tools/anon_gate_report.py` (free log read; part 4b of `session_start.py`),
  `check-tools/report/anon_gate_test.py` (18 checks), experiment `anon-gate` (decide 5 Jan 2027).
- **Could break:** once enforced (a deploy that sets `ANON_GATE_ENFORCE = True`): a real visitor refused with "This free analysis was not counted" because the tracker saw another address
  than the function (IPv4 against IPv6, a phone changing address between two requests); an extra read of `stockiq-user-tracking` for each run with no account (about 30 a day). In log-only
  mode nothing can break but the log line.
- **Undo:** `~/VSCODE/backup/stockiq-option-1-1-custom-analysis_before_anongate_20261204.zip`; or leave it log-only.
- **The code** is not in git (the function holds the Finnhub key): the change is `check-tools/report/changes-2026-12-04/anon_gate.patch` (applies to the rollback zip's file and rebuilds the live one). A staged copy of the whole function must never be committed: the commit check refused it.
- **Review:** 22 Dec: 53 no-account runs in 7 full days, 45 unmatched UTC+8, 6 matched. Below the 90% acceptance bar for enforcing; log-only continues.
- **Remove after:** 2027-01-05

