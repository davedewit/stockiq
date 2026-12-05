#!/usr/bin/env python3
"""What AWS costs, looked at every day, for free (25 Oct 2026; the owner: "if no cost probably no harm you doing a quick check on the
scripted runs daily? just to see if we have anomolies or higher cost"). Run by site_audit.py in the daily update, so a finding reaches
the daily email and the Admin page; also by hand: python3 check-tools/cost_check.py

Only CloudWatch's figures (GetMetricStatistics and ListMetrics: about 40 requests a day, inside its free million). NEVER Cost Explorer
(a cent a question: the owner's rule). What it flags:
  - a service whose spend yesterday was well above its usual day (the bill's own figures, by service)
  - the month's running cost over, or on course for over, the owner's $1 (Cost Explorer's known charge of 17 Oct left out)
  - any new Cost Explorer charge
  - a table whose reads or writes jumped, or that reads more than 40,000 units a day (25 Oct: a cleanup scanning a table 64 times a day)
  - Lambda calls jumping, or on course for the free million a month
"""
import datetime as dt
import statistics

ACCOUNT = '114366766218'
LIMIT, HARD = 1.00, 1.50              # the owner's monthly target for StockIQ's running cost, and his most in a heavy month
KNOWN_CE = {'2026-10': 2.65}          # Cost Explorer charge already explained (the session's tests of 17 Oct 2026)
# a finding already fixed, left out until its old days have passed (then checked again as usual)
FIXED_UNTIL = {'stockiq-dashboard-analysis-history': '2026-11-04',   # scans of the 1,195 deleted reports (31 Oct, 1 Nov), removed 1 Nov: 14 rows left
               'AmazonCloudFront': '2026-11-02',                     # one path per file, fixed 26 Oct; then each '/*' cost $0.005 while October was over the free 1,000 (KNOWN_PATHS)
               'AmazonS3': '2026-10-28',
               'stockiq-ai-trader': '2026-12-04',                    # 2 Dec 04:00-06:00 UTC: 11,000 write units in two hours while the session deployed and tried the function on copies of the record; ordinary (about 100-600 an hour) since
               'AmazonDynamoDB': '2026-11-23'}                        # 18-19 Nov: two small provisioned tables began to bill (the organisation's shared free allowance used up by another account); on demand since 20 Nov                             # the one-off re-upload of ~3,000 stock pages on 24 Oct
# A month over the owner's $1.50 whose cause is found and fixed: known up to this amount, so it stops calling him in (31 Oct 2026, the owner:
# "seems suddenly alot to check on admin dashboard especially the bill?"). Beyond the amount it is a problem again. admin.py sync copies
# this to the Admin page, whose "Do you need to check in?" card reads it. Add a month only when its cause is fixed, with the reason.
KNOWN_OVER = {'2026-10': {'upTo': 1.65, 'why': "two faults of 23-26 Oct, both fixed: a cleanup that read the whole reports table 64 times a day, "
                                               "and a cache clear for every file deployed (125 paths over the free 1,000)"}}
# A table's reads with a known cause, as a note rather than a problem up to this many units a day
# The report history's reads (1 Nov 2026): 99% of its rows were reports deleted but never removed, read again on every dashboard visit;
# deleted reports are now removed a week after deletion and the old ones by the owner's run of pending-expire-deleted (#19). Lowered
# from 150,000: if the reads stay above this after mid-November, something keeps them (the old rows not cleared, or a new reader)
KNOWN_READS = {'stockiq-dashboard-analysis-history': (40000, 'a dashboard visit reads the user\'s reports with their text (idea history-light); '
                                                              'deleted reports are removed a week after deletion since 1 Nov 2026')}
POOL_MINE = 25        # all of the organisation's free 25 read / 25 write provisioned units since 22 Nov 2026 (the owner's other account gave back its 12)
TABLE_FLOOR = 0.10    # a table matters from about 10 cents a month: below that a busy day of page refreshes is not a problem
KNOWN_PATHS = {'2026-10': 1125}     # cache-clear paths already explained for the month (the per-file clears of 23-25 Oct, then one '/*' a deploy; resets 1 Nov)
TABLES = ['stockiq-dashboard-analysis-history', 'stockiq-ai-trader', 'stockiq-user-tracking', 'stockiq-paper-portfolios',
          'stockiq-ai-trader-journal', 'stockiq-coinspot-prediction-status', 'stockiq-coinspot-predictions', 'stockiq-usage-tracker',
          'stockiq-email-subscribers', 'stockiq-ai-chat-limits', 'stockiq-ai-chat-stats']


def daily(cw, ns, metric, dims, days=9, stat='Sum'):
    end = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    pts = cw.get_metric_statistics(Namespace=ns, MetricName=metric, Dimensions=dims, StartTime=end - dt.timedelta(days=days),
                                   EndTime=end, Period=86400, Statistics=[stat])['Datapoints']
    return [p[stat] for p in sorted(pts, key=lambda p: p['Timestamp'])]     # whole days, oldest first, yesterday last


def jumped(series, floor):
    """yesterday against the days before: True when well above the usual and above a floor that matters"""
    if len(series) < 4:
        return False
    last, usual = series[-1], statistics.median(series[:-1])
    return last >= floor and last > max(2.5 * usual, usual + floor)


def run():
    import boto3
    cw = boto3.Session(profile_name='default', region_name='us-east-1').client('cloudwatch')
    out = []
    now = dt.datetime.now(dt.timezone.utc)

    # 1. the bill by service (cumulative over the month, so a day's spend is the rise from one day to the next)
    running, ce, stamps, figures = 0.0, 0.0, [], []
    for mt in cw.list_metrics(Namespace='AWS/Billing', MetricName='EstimatedCharges')['Metrics']:
        d = {x['Name']: x['Value'] for x in mt['Dimensions']}
        if d.get('LinkedAccount') != ACCOUNT or 'ServiceName' not in d:
            continue
        cum = daily(cw, 'AWS/Billing', 'EstimatedCharges', mt['Dimensions'], days=10, stat='Maximum')
        if not cum:
            continue
        latest = cw.get_metric_statistics(Namespace='AWS/Billing', MetricName='EstimatedCharges', Dimensions=mt['Dimensions'],
                                          StartTime=now - dt.timedelta(days=2), EndTime=now, Period=21600, Statistics=['Maximum'])['Datapoints']
        if latest:
            pt = max(latest, key=lambda p: p['Timestamp'])
            stamps.append(pt['Timestamp'])
        if latest:
            fig_stamp = pt['Timestamp']
        else:        # no recent figure: it is the last day it was sent, and that day's month decides whether it counts (2 Nov and 6 Nov 2026: October's $2.65 read as November's)
            old_pts = cw.get_metric_statistics(Namespace='AWS/Billing', MetricName='EstimatedCharges', Dimensions=mt['Dimensions'],
                                               StartTime=now - dt.timedelta(days=10), EndTime=now, Period=86400, Statistics=['Maximum'])['Datapoints']
            fig_stamp = max(old_pts, key=lambda p: p['Timestamp'])['Timestamp'] if old_pts else None
        figures.append((d['ServiceName'], pt['Maximum'] if latest else cum[-1], fig_stamp))
        rises = [b - a for a, b in zip(cum, cum[1:]) if b >= a]          # a fall is the month starting again
        if jumped(rises, 0.02) and now.strftime('%Y-%m-%d') >= FIXED_UNTIL.get(d['ServiceName'], ''):
            out.append(('problem', f"{d['ServiceName']} cost ${rises[-1]:.2f} yesterday, against about ${statistics.median(rises[:-1]):.2f} a day "
                                   f"before: find what changed (CloudWatch usage of that service, the day's deploys)"))
    # the month the figures belong to: in the first hours of a month AWS still serves the last month's totals (1 Nov 2026: October's
    # explained bill was read against November's lists and called in as two problems)
    bill_month = max(stamps).astimezone(dt.timezone.utc).strftime('%Y-%m') if stamps else now.strftime('%Y-%m')
    # a service with no charge yet this month sends no new figure, so its latest one is still last month's total (2 Nov 2026: Cost
    # Explorer's $2.65 of October read as a November charge): count a figure only in the month it was sent
    for name, value, stamp in figures:
        if stamp is not None and stamp.astimezone(dt.timezone.utc).strftime('%Y-%m') != bill_month:
            continue
        if name == 'AWSCostExplorer':
            ce = value
        else:
            running += value
    # the other accounts on the same bill (the owner's other projects): not StockIQ's cost, but his bill and his anomaly emails. 6 Nov 2026:
    # AWS's anomaly email named API Gateway and DynamoDB in account 506092802627; this check had looked at StockIQ's account only
    others = {}
    for mt in cw.list_metrics(Namespace='AWS/Billing', MetricName='EstimatedCharges')['Metrics']:
        d = {x['Name']: x['Value'] for x in mt['Dimensions']}
        if d.get('LinkedAccount') in (None, ACCOUNT) or 'ServiceName' not in d:
            continue
        cum = daily(cw, 'AWS/Billing', 'EstimatedCharges', mt['Dimensions'], days=10, stat='Maximum')
        if len(cum) >= 2 and cum[-1] >= cum[-2] and cum[-1] - cum[-2] >= 0.10:
            others[(d['LinkedAccount'], d['ServiceName'])] = (cum[-1] - cum[-2], cum[-1])
    for (acct, svc), (rise, total) in sorted(others.items()):
        out.append(('idea', f"another account on the bill ({acct}): {svc} rose ${rise:.2f} yesterday (${total:.2f} this month). Not StockIQ's; "
                            f"look in that account (its API Gateway / DynamoDB / a loop?)"))
    # the free 25 read / 25 write provisioned units are one pool for the whole organisation (20 Nov 2026: another account used them up and two
    # StockIQ tables began to bill). StockIQ may use up to POOL_MINE of it: ai-trader 11 read / 15 write, paper-portfolios 6/6, user-tracking 7/3 + its index 1/1
    try:
        import boto3
        ddb = boto3.Session(profile_name='default', region_name='us-east-1').client('dynamodb')
        rcu = wcu = 0
        for t in ddb.list_tables()['TableNames']:
            d = ddb.describe_table(TableName=t)['Table']
            if d.get('BillingModeSummary', {}).get('BillingMode') != 'PAY_PER_REQUEST':
                pt = [d['ProvisionedThroughput']] + [g['ProvisionedThroughput'] for g in d.get('GlobalSecondaryIndexes', [])]
                rcu += sum(x['ReadCapacityUnits'] for x in pt); wcu += sum(x['WriteCapacityUnits'] for x in pt)
        if rcu > POOL_MINE or wcu > POOL_MINE:
            out.append(('problem', f"StockIQ's provisioned DynamoDB capacity is {rcu} read / {wcu} write units, over the {POOL_MINE} it may use of the free 25 shared with the owner's other accounts : lower it or switch tables to pay-per-request"))
        for t in ('ReadThrottleEvents', 'WriteThrottleEvents'):
            for tn in ('stockiq-ai-trader', 'stockiq-paper-portfolios', 'stockiq-user-tracking'):
                th = daily(cw, 'AWS/DynamoDB', t, [{'Name': 'TableName', 'Value': tn}], stat='Sum')
                if th and th[-1] > 0:
                    out.append(('problem', f"table {tn}: {th[-1]:.0f} throttled requests yesterday: its provisioned units are too low (raise it, or switch it back to pay-per-request)"))
    except Exception:
        pass
    known = KNOWN_CE.get(bill_month, 0)
    if ce > known + 0.01:
        out.append(('problem', f"Cost Explorer has been charged ${ce - known:.2f} this month beyond the known amount: something asks it "
                               f"(aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventSource,AttributeValue=ce.amazonaws.com)"))
    days_in = now.day + now.hour / 24
    month_days = ((now.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)).day
    on_course = running / max(days_in, 1) * month_days
    over = KNOWN_OVER.get(bill_month)
    if running >= HARD and over and running <= over['upTo']:
        out.append(('idea', f"StockIQ's running AWS cost this month is ${running:.2f}, over the owner's ${HARD:.2f}: known ({over['why']}); "
                            f"a problem again above ${over['upTo']:.2f}"))
    elif running >= HARD:
        out.append(('problem', f"StockIQ's running AWS cost this month is ${running:.2f}, over the owner's ${HARD:.2f} at most"))
    elif running >= LIMIT:
        out.append(('idea', f"StockIQ's running AWS cost this month is ${running:.2f}, over the owner's ${LIMIT:.2f} target (his most is ${HARD:.2f})"))
    elif now.day >= 7 and on_course > LIMIT * 1.1:
        out.append(('idea', f"StockIQ's running AWS cost is on course for about ${on_course:.2f} this month (${running:.2f} so far), over the owner's ${LIMIT:.2f}"))

    # AWS's own forecast (the budget's free figure, what its "forecast over $1.50" email quotes) against what has really been spent (4 Dec 2026: the
    # email said $4.17 for a month with $0.09 spent in four days; AWS's forecast is a statistical guess early in the month, so say so here)
    try:
        b = boto3.Session(profile_name='default', region_name='us-east-1').client('budgets').describe_budget(AccountId='114366766218', BudgetName='stockiq-monthly')['Budget']
        fc, sp = float(b['CalculatedSpend'].get('ForecastedSpend', {}).get('Amount', 0)), float(b['CalculatedSpend']['ActualSpend']['Amount'])
        if fc > HARD and sp / max(days_now := (now.day + now.hour / 24), 1) * 30 < HARD:
            out.append(('idea', f"AWS's budget forecast is ${fc:.2f} (its email says so), but only ${sp:.2f} has been spent in {days_now:.0f} days, about "
                                f"${sp / max(days_now, 1) * 30:.2f} for the month at that rate: AWS's forecast is a guess early in a month; watch the spent figure"))
    except Exception:
        pass

    # 2. the database, table by table
    for t in TABLES:
        for metric, word in (('ConsumedReadCapacityUnits', 'read'), ('ConsumedWriteCapacityUnits', 'write')):
            s = daily(cw, 'AWS/DynamoDB', metric, [{'Name': 'TableName', 'Value': t}])
            if not s or now.strftime('%Y-%m-%d') < FIXED_UNTIL.get(t, ''):
                continue
            price = 0.125 if word == 'read' else 0.625
            floor = TABLE_FLOOR * 1e6 / 30 / price           # units a day that cost TABLE_FLOOR a month
            if jumped(s, floor) or (word == 'read' and s[-1] > 40000) or (word == 'write' and s[-1] > 20000):
                known_r = KNOWN_READS.get(t) if word == 'read' else None
                level = 'idea' if known_r and s[-1] <= known_r[0] else 'problem'
                cause = f"known: {known_r[1]}" if level == 'idea' else 'find what does it (a scan in a loop?)'
                out.append((level, f"table {t}: {s[-1]:,.0f} {word} units yesterday (usual about {statistics.median(s[:-1] or [0]):,.0f}), "
                                   f"about ${s[-1] * 30 * price / 1e6:.2f} a month at that rate: {cause}"))

    # 3. Lambda calls for the whole account (one figure, no dimension)
    s = daily(cw, 'AWS/Lambda', 'Invocations', [], days=9)
    if s:
        if jumped(s, 5000):
            out.append(('problem', f"Lambda calls jumped to {s[-1]:,.0f} yesterday (usual about {statistics.median(s[:-1]):,.0f}): find which function"))
        if statistics.mean(s[-3:]) * 30 > 900000:
            out.append(('problem', f"Lambda calls on course for about {statistics.mean(s[-3:]) * 30:,.0f} a month, near the free million"))
    # 3b. Free analyses run by bots (2 Dec 2026: the owner found a residential-proxy bot farm in his daily usage email before any check did:
    # 166 and 179 anonymous analyses a day on 26-27 Nov against 1 to 13). The single-stock report runs a day, from CloudWatch (free).
    r = daily(cw, 'AWS/Lambda', 'Invocations', [{'Name': 'FunctionName', 'Value': 'stockiq-option-1-1-custom-analysis'}], days=9)
    if r and r[-1] >= 25:
        # What a run costs, worked out from yesterday's real figures (5 Dec 2026, the owner: "make sure these don't happen if they drive up cost"):
        # compute (the report function plus the chart function it calls, memory x seconds) and two requests, at the full price with no free
        # allowance counted, so the figure is the most it could add. A run with no account saves nothing (the page sets skipHistorySave; the
        # history table held 2 rows on 5 Dec), so Lambda is the whole of it. Only from this figure does it call the owner in.
        per_run, usual = 0.0000078, statistics.median(r[:-1] or [0])           # about 0.44 GB-s: 3.5 s at 128 MB + the chart, and 2 requests
        try:
            lam = boto3.Session(profile_name='default', region_name='us-east-1').client('lambda')
            gbs = 0.0
            for fn in ('stockiq-option-1-1-custom-analysis', 'stockiq-chart-generator'):
                mem = lam.get_function_configuration(FunctionName=fn)['MemorySize'] / 1024
                d = daily(cw, 'AWS/Lambda', 'Duration', [{'Name': 'FunctionName', 'Value': fn}], days=1)
                gbs += (d[-1] / 1000 * mem) if d else 0
            per_run = gbs / r[-1] * 0.0000166667 + 2 * 0.0000002
        except Exception:
            pass
        month = r[-1] * 30 * per_run
        extra = max(r[-1] - usual, 0) * 30 * per_run
        level = 'problem' if month >= TABLE_FLOOR else ('idea' if jumped(r, 25) else None)
        if level:
            out.append((level, f"the single-stock report ran {r[-1]:,.0f} times yesterday (usual about {usual:,.0f}): at this rate about ${month:.2f} a month at the full "
                        f"price (about ${extra:.2f} of it above the usual), and inside Lambda's free allowance it costs nothing; it becomes a cost problem at about "
                        f"{TABLE_FLOOR / per_run / 30:,.0f} runs a day. Most of the extra runs are bots calling the function's open address, not the page "
                        "(python3 check-tools/anon_gate_report.py; experiment anon-gate decides when it refuses them): the real harm is the shared Yahoo and Finnhub allowances"))
    # 4. CloudFront cache clears: 1,000 paths a month free, then $0.005 a path ("/*" is one). 25 Oct 2026: one path per file in the
    # one-off deploys cost $0.39. Listing and reading clears is free; a clear never changes, so its count is kept (audit/cf_paths.json)
    try:
        import json, os
        keep = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'audit', 'cf_paths.json')
        known = json.load(open(keep)) if os.path.exists(keep) else {}
        cf = boto3.Session(profile_name='default', region_name='us-east-1').client('cloudfront')
        month, paths = now.strftime('%Y-%m'), 0
        for page in cf.get_paginator('list_invalidations').paginate(DistributionId='EHXV50CPHY07R'):
            for i in page['InvalidationList'].get('Items', []):
                if i['CreateTime'].strftime('%Y-%m') != month:
                    continue
                if i['Id'] not in known:
                    known[i['Id']] = cf.get_invalidation(DistributionId='EHXV50CPHY07R', Id=i['Id'])['Invalidation']['InvalidationBatch']['Paths']['Quantity']
                paths += known[i['Id']]
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        json.dump(known, open(keep, 'w'))
        # beyond what is already explained, by more than a few deploys' '/*' (20 paths, 10 cents): it fired at exactly the known 1,125,
        # then at 1,126 for one deploy's half cent (31 Oct 2026). What it is for is a deploy clearing file by file again.
        if paths >= 700 and paths > KNOWN_PATHS.get(month, 0) + (20 if month in KNOWN_PATHS else 0):
            out.append(('problem' if paths >= 1000 else 'idea', f"{paths:,} CloudFront cache-clear paths this month (1,000 are free, then $0.005 each): "
                        f"a deploy should clear '/*' once, not each file (web_deploy.sh)"))
    except Exception as e:
        out.append(('idea', f'could not count the CloudFront cache clears: {e}'))
    return out, running


if __name__ == '__main__':
    found, running = run()
    print(f"StockIQ's running AWS cost this month: ${running:.2f}")
    for level, text in found:
        print(f'  [{level}] {text}')
    if not found:
        print('  nothing unusual')
