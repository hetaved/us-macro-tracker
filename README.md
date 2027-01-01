# US macro tracker

**This is a personal project.**

**Last refreshed:** 1 Jan 2027, 11:11 IST

It puts official US economic data on one page. For each Fed meeting, inflation, employment
or GDP report and Treasury auction, it shows **what was announced and how far
Treasury yields moved that day**. It is not investment advice and is not meant for trading decisions.

![The tracker page, with current figures at the top, then the dual mandate](docs/screenshot.png)

**See it live: https://hetaved.github.io/us-macro-tracker/**

## The problem

The official numbers are free, but they sit on separate websites: the Federal Reserve, the Bureau of
Labor Statistics, the Bureau of Economic Analysis and the Treasury. None of them shows what the
others announced or how the fixed income market moved that day. News coverage joins them up, but often
assumes you already know the terms.

This puts them on one page. Official words are in quotation marks with a link to the source. Anything
the page works out itself is labelled "Calculated here". It gives no opinion on what a figure means.

## What's in it

| Section | What it shows | Source |
|---|---|---|
| Dual mandate | The Fed's two goals, maximum employment and stable prices, with the latest figure for each | Federal Reserve |
| Fed projections | The median projections for rates, inflation, unemployment and GDP, with the ones before | Federal Reserve |
| Statement changes | Any two consecutive FOMC statements side by side, with the changed sentences highlighted | Federal Reserve |
| GDP | Real GDP growth, for each estimate of the quarter | BEA |
| Treasury bill auctions | The latest and previous result for each bill from 4 to 52 weeks | Treasury |
| Unemployment | The unemployment rate and the change in total nonfarm payroll employment | BLS |
| Fed rates | The target range and overnight rates | Federal Reserve, New York Fed |
| FOMC meetings | The Fed's decision, the vote and key points, for all eight meetings in 2026 | Federal Reserve |
| Inflation | PCE against the Fed's 2% goal, and CPI, each compared with the reading before | BEA, BLS |
| Treasury auctions | High yield, bid-to-cover ratio and who was awarded securities, for 2-year to 30-year securities | Treasury |
| Explanations | An "i" beside each heading opens the official definition | Linked official pages |
| Yield curve | Yields from one month to 30 years for any trading day you choose, compared with another day, and the 10-year minus 2-year gap. Every line chart shows exact values on hover, tap or arrow keys | Treasury |
| Yields | 2-year and 10-year, every trading day | Treasury |

The first version has 37 events from 2026, plus the bill auctions. Yields and FOMC meetings start in January, inflation and employment
reports in September, GDP in October, and auctions in November.

**One thing it shows:** on 9 December 2026 the Fed raised rates, yet the 10-year yield *fell* by 9
basis points (0.09%). On 10 November, when October's inflation report came out, the 2-year yield
rose by 17.

## Main decisions

| Decision | Why |
|---|---|
| "Yields moved that day", never "because of" | Several things happen on one day. The 10 November inflation report shared its day with a 10-year auction. |
| No market forecasts | They mostly come from paid services. |
| Missing figures stay missing | BLS couldn't publish a 12-month figure for October 2026. The page says why, instead of estimating one. |
| Figures are checked by code | Each inflation and Fed figure must appear in its official sentence, each "before" figure must match the last entry, and each auction's buyers must add up to the total. An auction's yield, bid-to-cover ratio and offering amount are recalculated from the price and amounts on the same results sheet. |
| Typing in a release is the main route, and AI is optional | It works with no paid account, and typing a number makes you read it. |

## After a big release

You need Python 3.10 or later.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m macro refresh                      # get the latest yields and overnight rates
python -m macro add cpi                      # type in the figures. Also: pce, jobs, gdp, fed, auction
python -m macro list                         # see the id of each release
python -m macro note cpi-2027-01-13 "..."    # add a one-line note in your own words
python -m macro checked cpi-2027-01-13       # mark that you compared it with the source
python -m macro build --refreshed            # after checking every source, save the time as the last refresh
```

The page updates each time. `add` looks up the earlier figures for you. If the download is blocked,
save Treasury's yield file yourself and use `refresh --file`.

The Refresh button on the public page works only for the owner. It opens a private page, where an AI assistant
reads the official sources, runs the checks and updates this repository. For everyone else it is disabled.

**Optional:** `python -m macro read cpi <address>` asks Claude to find the figures on the official
page. Code then checks that each quoted sentence is really there. It needs the Claude API, which is
paid: `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`.
Never put a key in a file in this repository.

After a Fed meeting, update the target range and the last three rates in `data/rates.json`. Upcoming
dates are in `data/coming.json`. Bill auctions, projections and statement sentences are in `data/bills.json`,
`data/projections.json` and `data/statements.json`, and are edited by hand.

## Current status

| Part | Status |
|---|---|
| Web page | Working, with real figures |
| Adding a release by hand | Working |
| Automated tests | 40 passing, without using the internet |
| `refresh` and `read` | Written, but not yet run against the live websites or the Claude API |
| Figures compared with the source by a person | **5 of 37 so far.** The bill auctions, projections and statement sentences haven't been checked by a person yet. `python -m macro list` shows which. |

An AI assistant collected all 37 events, and the quoted official wording, from the official pages. The code checks passed on all
of them, but they can't catch a sentence that was copied wrongly, so each still needs a person to
compare it with its source.

## Evals

Tests show that the code runs. Evals show how good the results are. Run both with `python -m evals`.
They need no internet and no paid account.

**1. Do the checks catch mistakes?** This plants 212 known mistakes in the saved entries, one at a
time, and counts how many the checks notice.

| Planted mistake | First run | After fixes |
|---|---|---|
| Slightly wrong figure | 20 of 65 | 26 of 65 |
| Last time's figure used | 12 of 32 | 13 of 32 |
| Wrong "before" figure | 0 of 44 | 38 of 44 |
| Rise and fall mixed up | 18 of 18 | 18 of 18 |
| Two figures swapped | 7 of 7 | 7 of 7 |
| Two figures swapped, with their sentences | 0 of 7 | 7 of 7 |
| Wrong auction buyer amount | 39 of 39 | 39 of 39 |
| **All** | **96 of 212 (45%)** | **148 of 212 (70%)** |

The table is for the first 29 entries. With the employment and GDP reports added, the checks caught 183 of 250 (73%).
After a further fix for auctions, and with one more auction added, they catch **248 of 261 (95%)**.
There were no false alarms on the 37 real entries. The fixes were made after seeing the first run, so
expect a lower score on kinds of mistake that aren't listed here. The auction fix recalculates the high yield with
Treasury's price formula (31 CFR 356, Appendix B), and the bid-to-cover ratio and offering amount from the
awarded amounts. Of the 13 still missed, 9 are "before" figures on the oldest entry of each kind, which has
nothing to be compared with. In the other 4, last time's figure is in the same official sentence as the new one.

**2. Does the AI copy the right figures?** An AI reader was given the official pages without the saved
figures, and its answers were compared with them.

| Run on 30 December 2026 | Entries fully right | Headline figures | Auction buyer amounts |
|---|---|---|---|
| First question, 21 entries | 15 of 21 | 59 of 59 | 40 of 52 |
| Clearer question, the 13 auctions | 13 of 13 | 39 of 39 | 52 of 52 |
| Rerun, 29 entries, now with FOMC meetings | 29 of 29 | 67 of 67 | 52 of 52 |

The employment and GDP reports, bill auctions and projections haven't been through this eval yet. In five of the six wrong entries, the AI had included small "noncompetitive" amounts that the first
question didn't rule out. In the sixth it answered in billions instead of dollars. The code checks
catch both kinds of mistake.

**What this doesn't prove:** the saved figures were collected by an AI too, so this shows two AI
readings agreeing. It becomes a measure of accuracy as a person checks entries against the source with
`python -m macro checked`. The reader was the web tool in Claude Code. The project's own `read`
command hasn't been measured yet: `python -m evals reading --live` does that with the paid Claude API.

## Limits

- Yields are one official rate a day, from about 3:30 pm in New York. Moves within the day don't show.
- "Previous" figures are the ones first published, and may have been revised since.
- This is for learning. It isn't investment advice and isn't meant for trading decisions.

## Sources and terms

- The figures and quotations come from the Federal Reserve Board, the New York Fed, the Treasury, the Bureau of
  Labor Statistics and the Bureau of Economic Analysis. Each is linked on the page.
- The EFFR and SOFR data is subject to the [Terms of Use](https://www.newyorkfed.org/privacy/termsofuse) posted at
  newyorkfed.org. The New York Fed is not responsible for publication of the EFFR and SOFR data by this project,
  does not sanction or endorse any particular republication, and has no liability for your use.
- This project is not affiliated with or endorsed by any of these agencies.

## How this was built

The code, the page and the first set of entries were made with Claude Code, an AI coding assistant.
