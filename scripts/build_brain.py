"""Builds the "Mind Beta 1" Obsidian vault (the bot's second brain) into brain/.

Many small notes joined by [[links]] so Obsidian's graph view shows clusters:
Papers (red), Concepts (purple), Rules (green), Backtests (yellow), Tickers (cyan),
Layers (orange), hubs (white). Numbers come from results/research.json and results/backtest.json.
"""
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "brain"
R = json.loads((ROOT / "results" / "research.json").read_text())
BT = json.loads((ROOT / "results" / "backtest.json").read_text()) if (ROOT / "results" / "backtest.json").exists() else None

notes = {}


def note(folder, name, tags, body, links=(), meta=None):
    fm = ["---", f"tags: [{', '.join(tags)}]"]
    for k, v in (meta or {}).items():
        fm.append(f"{k}: {v}")
    fm.append("---")
    text = "\n".join(fm) + f"\n# {name}\n\n{body.strip()}\n"
    if links:
        text += "\n## Connected\n" + "\n".join(f"- [[{l}]]" for l in links) + "\n"
    notes[f"{folder}/{name}.md" if folder else f"{name}.md"] = text


def s(path):
    d = R
    for k in path.split("."):
        d = d[k]
    return d


def fmt(st):
    return f"avg {st['avg_pct']:+.2f}%, median {st['median_pct']:+.2f}%, up {st['win_rate_pct']:.0f}% of the time (n={st['n']})"


# ---------------------------------------------------------------- Papers (red)
PAPERS = [
    ("McLean and Pontiff 2016", "Does Academic Research Destroy Stock Return Predictability?", "Journal of Finance 71(1)",
     "https://www.gwern.net/doc/economics/2016-mclean.pdf",
     "Looked at 97 published return predictors. Returns were 26% lower after the original sample ended and 58% lower after the paper came out. The authors read the extra drop as investors trading the idea away once it is public.",
     "Every rule in this vault is a published idea, so assume it is weaker today than the paper says. That is why each one gets re-tested here on 2010 onward data before it can go live.",
     ["Publication decay", "Out-of-sample testing", "Rule - Only trade what survives 2010 on"]),
    ("Moreira and Muir 2017", "Volatility-Managed Portfolios", "Journal of Finance 72(4)", "https://www.nber.org/papers/w22208",
     "Scaling exposure down when recent volatility is high and up when it is low raised Sharpe ratios across many factors, including the market, because volatility predicts future volatility much better than it predicts returns.",
     "Basis for sizing leveraged ETFs by recent Nasdaq volatility.", ["Volatility targeting", "Rule - Vol target the leveraged sleeve", "Sharpe ratio"]),
    ("Harvey et al 2018", "The Impact of Volatility Targeting", "Journal of Portfolio Management, Fall 2018",
     "https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf",
     "Tested volatility targeting on more than 60 assets. For stocks it consistently reduced the chance of extreme returns and the worst drops.",
     "Supports using vol targeting mainly as a crash guard, which is exactly what the $920 floor needs.", ["Volatility targeting", "Max drawdown", "Rule - Account floor"]),
    ("Cederburg et al 2020", "On the Performance of Volatility-Managed Portfolios", "Journal of Financial Economics",
     "https://www.lehigh.edu/~xuy219/research/COWY.pdf",
     "Pushback on Moreira and Muir. In real time, volatility-managed portfolios do not reliably beat the plain versions on return.",
     "Keeps expectations honest: vol targeting is for safety, not for extra profit.", ["Volatility targeting", "Out-of-sample testing", "Publication decay"]),
    ("Lou Polk and Skouras 2019", "A Tug of War: Overnight versus Intraday Expected Returns", "Journal of Financial Economics 134",
     "https://personal.lse.ac.uk/polk/research/TugOfWar.pdf",
     "Split returns into the overnight part (close to next open) and the intraday part (open to close). Profits of 14 strategies landed almost entirely in one part or the other, with momentum and reversal earned overnight.",
     "Basis for the hold-overnight rule. Our own SPY and QQQ test since 2010 shows the same pattern.", ["Overnight drift", "Rule - Hold overnight", "Short-term reversal", "Time-series momentum"]),
    ("Moskowitz Ooi and Pedersen 2012", "Time Series Momentum", "Journal of Financial Economics 104(2)", "https://papers.ssrn.com/abstract=2089463",
     "Across 58 futures markets, an asset's own return over the last 1 to 12 months predicted its next month. The effect partly reverses over longer horizons.",
     "Behind the bot's trend filter and dual momentum rules.", ["Time-series momentum", "Rule - Trend filter", "Rule - Dual momentum"]),
    ("Hurst Ooi and Pedersen 2017", "A Century of Evidence on Trend-Following Investing", "Journal of Portfolio Management, Fall 2017",
     "https://fairmodel.econ.yale.edu/ec439/hurst.pdf",
     "Trend following worked in every decade since 1880 and did best in extreme up or down years.", "Long history behind the trend filter.",
     ["Time-series momentum", "Rule - Trend filter"]),
    ("Medhat and Schmeling 2021", "Short-term Momentum", "Review of Financial Studies (2021 working paper)",
     "https://repec.cepr.org/repec/cpr/ceprdp/DP15857.pdf",
     "Last month's losers bounce back only among thinly traded stocks. Heavily traded names keep going the same way instead, which they call short-term momentum.",
     "Explains why buying the worst sector ETFs failed in our test: sector ETFs are among the most heavily traded things there are.",
     ["Short-term reversal", "Short-term momentum", "Rule - Sector reversal"]),
    ("Haug and Hirschey 2006", "The January Effect", "Financial Analysts Journal 62(5)", "https://ideas.repec.org/a/taf/ufajxx/v62y2006i5p78-88.html",
     "Found small stocks still beating large ones in January through 2004.", "Our test from 2000 on with IWM vs SPY did not find it.",
     ["January effect", "Rule - Small cap January tilt", "Tax-loss selling"]),
    ("Keim 1983", "Size-Related Anomalies and Stock Return Seasonality", "Journal of Financial Economics",
     "(cited in) https://mba.ncsu.edu/2024/12/17/does-the-stock-market-feel-the-holiday-spirit",
     "Much of the small-stock premium showed up in January, concentrated in the first few trading days.", "Origin of the January effect.",
     ["January effect", "Calendar effects"]),
    ("Ritter and Chopra 1989", "Portfolio Rebalancing and the Turn-of-the-Year Effect", "Journal of Finance 44(1)",
     "https://site.warrington.ufl.edu/ritter/files/2017/07/RitterChopra.pdf",
     "Linked the turn-of-the-year effect to investors rebalancing into small, risky stocks in January.", "Explanation for the January effect.",
     ["January effect", "Window dressing"]),
    ("Hirsch Stock Traders Almanac", "Stock Trader's Almanac (Santa Claus rally)", "First recorded 1972",
     "https://www.wikipedia.org/wiki/Santa_Claus_rally",
     "Defined the Santa Claus rally as the last 5 trading days of December plus the first 2 of January, a window where the market has risen most years.",
     "Our test says it has faded since 2010, especially for the Nasdaq.", ["Santa Claus rally", "Rule - Santa rally"]),
    ("Ariel 1990", "High Stock Returns before Holidays", "Journal of Finance 45",
     "(cited in) https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/holiday-effects-and-stock-returns-further-evidence/7D99DF3FE94C1636B773FAFA751937C5",
     "Stocks earned unusually high returns on the trading day before market holidays.", "Basis for the pre-Christmas session rule.",
     ["Pre-holiday effect", "Rule - Pre-holiday session"]),
    ("Keef and Roush 2005", "Day-of-the-week effects in the pre-holiday returns of the S&P 500", "Applied Financial Economics 15(2)",
     "https://core.ac.uk/works/2843318",
     "The pre-holiday effect was strong up to 1987 and much weaker after.", "A warning that this edge is small now.",
     ["Pre-holiday effect", "Publication decay"]),
    ("Lakonishok and Smidt 1988", "Are Seasonal Anomalies Real? A Ninety-Year Perspective", "Review of Financial Studies",
     "(cited in) https://docs.lib.purdue.edu/ciberwp/43", "Found high returns from the last trading day of a month through the third day of the next.",
     "Origin of the turn-of-the-month effect.", ["Turn of the month", "Rule - Turn of month"]),
    ("McConnell and Xu 2008", "Equity Returns at the Turn of the Month", "Financial Analysts Journal",
     "https://docs.lib.purdue.edu/ciberwp/43",
     "From 1987 to 2005 essentially all of the market's excess return came in the four turn-of-the-month days.",
     "Our 2010 on test still shows turn-of-month days ahead, but by less.", ["Turn of the month", "Rule - Turn of month"]),
    ("Hsieh Chang and Chen 2025", "Compounding Effects in Leveraged ETFs", "arXiv 2504.20116", "https://arxiv.org/abs/2504.20116v1",
     "Leveraged ETF results depend on whether returns trend or chop, not only on volatility drag. Trending markets can help them, choppy ones hurt.",
     "Leveraged ETFs are fine for short holds in a trend, dangerous in chop.", ["Volatility drag", "TQQQ", "Rule - Vol target the leveraged sleeve"]),
]
for key, title, where, url, finding, use, links in PAPERS:
    note("Papers", key, ["paper"], f"**{title}**, {where}.\n\n**What it found:** {finding}\n\n**Why the bot cares:** {use}\n\nSource: {url}",
         links)

# ---------------------------------------------------------------- Concepts (purple)
CONCEPTS = {
    "Calendar effects": ("Return patterns tied to dates: holidays, month ends, the new year. Cheap to trade but often fade once published.",
                         ["Santa Claus rally", "January effect", "Turn of the month", "Pre-holiday effect", "Publication decay"]),
    "Santa Claus rally": ("The last 5 sessions of December and first 2 of January. This challenge sits right inside it (Dec 24 to Jan 5).",
                          ["Calendar effects", "Hirsch Stock Traders Almanac", "Backtest - Santa Claus rally", "Rule - Santa rally"]),
    "January effect": ("Small stocks beating large ones in early January, often blamed on tax-loss selling in December.",
                       ["Calendar effects", "Tax-loss selling", "Keim 1983", "Haug and Hirschey 2006", "Backtest - Small caps vs large caps"]),
    "Turn of the month": ("The last session of a month plus the first three of the next. Pension and payroll money tends to arrive then.",
                          ["Calendar effects", "Lakonishok and Smidt 1988", "McConnell and Xu 2008", "Backtest - Turn of the month"]),
    "Pre-holiday effect": ("The session right before a market holiday has tended to be stronger than a normal day.",
                           ["Calendar effects", "Ariel 1990", "Keef and Roush 2005", "Backtest - Pre-holiday sessions"]),
    "Overnight drift": ("Most of the stock market's long-run gain has come between the close and the next open, not during trading hours.",
                        ["Lou Polk and Skouras 2019", "Backtest - Overnight vs intraday", "Rule - Hold overnight"]),
    "Short-term reversal": ("Recent losers bounce and recent winners give back. Works in thinly traded stocks, not in big liquid ETFs.",
                            ["Medhat and Schmeling 2021", "Short-term momentum", "Backtest - Sector reversal", "Mean reversion"]),
    "Short-term momentum": ("Heavily traded names that rose last month tend to keep rising.", ["Medhat and Schmeling 2021", "Short-term reversal", "Time-series momentum"]),
    "Time-series momentum": ("An asset's own recent trend predicts its next move. The engine behind trend following.",
                             ["Moskowitz Ooi and Pedersen 2012", "Hurst Ooi and Pedersen 2017", "Rule - Trend filter", "Rule - Dual momentum", "Rule - Sector momentum"]),
    "Mean reversion": ("Prices that stretch too far tend to snap back. The RSI-2 dip rule is a mean reversion trade.",
                       ["Rule - RSI-2 dip buy", "Short-term reversal"]),
    "Volatility targeting": ("Size positions so the expected daily swing stays steady: smaller when markets are wild, bigger when calm.",
                             ["Moreira and Muir 2017", "Harvey et al 2018", "Cederburg et al 2020", "Backtest - Vol target 3x Nasdaq", "Rule - Vol target the leveraged sleeve", "Position sizing"]),
    "Volatility drag": ("A 3x fund resets daily, so in choppy markets it loses ground even if the index ends flat.",
                        ["Hsieh Chang and Chen 2025", "TQQQ", "SSO", "SQQQ"]),
    "Publication decay": ("Published anomalies lose about half their power after publication as traders pile in.",
                          ["McLean and Pontiff 2016", "Out-of-sample testing", "Calendar effects"]),
    "Out-of-sample testing": ("Judge a rule on data it was not built on. Here: compare up to 2009 with 2010 on.",
                              ["Publication decay", "Rule - Only trade what survives 2010 on", "Strategy lab"]),
    "Tax-loss selling": ("Investors sell December losers to cut taxes, then buy back in January.", ["January effect", "Window dressing"]),
    "Window dressing": ("Funds buy winners and dump losers before year-end reports.", ["Tax-loss selling", "Ritter and Chopra 1989"]),
    "Sharpe ratio": ("Return per unit of risk. Higher means a smoother ride for the same gain.", ["Volatility targeting", "Max drawdown", "Strategy lab"]),
    "Max drawdown": ("The worst drop from a peak. The number that decides whether the $920 floor gets hit.", ["Rule - Account floor", "Sharpe ratio", "Harvey et al 2018"]),
    "Position sizing": ("How much goes into each trade. The biggest lever on both profit and risk.",
                        ["Volatility targeting", "Rule - Risk limits", "Rule - Vol target the leveraged sleeve"]),
}
for k, (body, links) in CONCEPTS.items():
    note("Concepts", k, ["concept"], body, links)

# ---------------------------------------------------------------- Backtests (yellow)
santa = s("santa_claus_rally")
note("Backtests", "Backtest - Santa Claus rally", ["backtest"],
     f"""Window: hold from the close 6 sessions before year end to the close of the 2nd January session.

| | All years | Up to 2009 | 2010 on |
|---|---|---|---|
| SPY | {santa['SPY']['window']['all']['avg_pct']:+.2f}% | {santa['SPY']['window']['to_2009']['avg_pct']:+.2f}% | {santa['SPY']['window']['2010_on']['avg_pct']:+.2f}% |
| QQQ | {santa['QQQ']['window']['all']['avg_pct']:+.2f}% | {santa['QQQ']['window']['to_2009']['avg_pct']:+.2f}% | {santa['QQQ']['window']['2010_on']['avg_pct']:+.2f}% |
| IWM | {santa['IWM']['window']['all']['avg_pct']:+.2f}% | {santa['IWM']['window']['to_2009']['avg_pct']:+.2f}% | {santa['IWM']['window']['2010_on']['avg_pct']:+.2f}% |

SPY 2010 on: {fmt(santa['SPY']['window']['2010_on'])}. Any 7-session stretch of SPY averages {santa['SPY']['any_7_day_period']['avg_pct']:+.2f}%.
QQQ 2010 on is a coin flip ({santa['QQQ']['window']['2010_on']['win_rate_pct']:.0f}% up). The last three years were negative for SPY and QQQ.

**Verdict: faded.** Context only, not a reason to add risk.""",
     ["Santa Claus rally", "Rule - Santa rally", "SPY", "QQQ", "IWM", "Publication decay"])

ty = s("turn_of_year_small_vs_large")
note("Backtests", "Backtest - Small caps vs large caps", ["backtest"],
     f"""IWM minus SPY during the Santa window: {fmt(ty['santa_window_IWM_minus_SPY']['all'])}.
IWM minus SPY over the first 5 January sessions, 2010 on: {fmt(ty['first_5_jan_sessions_IWM_minus_SPY']['2010_on'])}.

**Verdict: rejected.** Small caps did not reliably beat large caps at the turn of the year in ETF data since 2000.""",
     ["January effect", "Rule - Small cap January tilt", "IWM", "SPY"])

ph = s("pre_holiday")
note("Backtests", "Backtest - Pre-holiday sessions", ["backtest"],
     f"""SPY on the session before Christmas, 2010 on: {fmt(ph['session_before_christmas_SPY']['2010_on'])}.
SPY on the last session of the year, all years: {fmt(ph['last_session_of_year_SPY']['all'])}.
A normal SPY session, 2010 on: {fmt(ph['any_session_SPY']['2010_on'])}.

**Verdict:** the pre-Christmas session leans positive (small edge). The last session of the year leans negative.""",
     ["Pre-holiday effect", "Rule - Pre-holiday session", "Rule - Last session of year", "SPY"])

tm = s("turn_of_month")
note("Backtests", "Backtest - Turn of the month", ["backtest"],
     f"""SPY daily return on turn-of-month days (last session + first 3), 2010 on: {fmt(tm['tom_days_SPY']['2010_on'])}.
Other days, 2010 on: {fmt(tm['other_days_SPY']['2010_on'])}.
Up to 2009 the gap was bigger ({tm['tom_days_SPY']['to_2009']['avg_pct']:+.3f}% vs {tm['other_days_SPY']['to_2009']['avg_pct']:+.3f}%).

**Verdict: mild.** Still positive, but smaller than it used to be. Dec 31, Jan 4, Jan 5 and Jan 6 are all turn-of-month days.""",
     ["Turn of the month", "Rule - Turn of month", "SPY", "Publication decay"])

on = s("overnight_vs_intraday")
note("Backtests", "Backtest - Overnight vs intraday", ["backtest"],
     f"""Since 2010, SPY gained {on['SPY']['cumulative_2010_on_overnight_pct']:.0f}% from closes to next opens vs {on['SPY']['cumulative_2010_on_intraday_pct']:.0f}% from opens to closes.
QQQ: {on['QQQ']['cumulative_2010_on_overnight_pct']:.0f}% overnight vs {on['QQQ']['cumulative_2010_on_intraday_pct']:.0f}% intraday.
SPY overnight, 2010 on: {fmt(on['SPY']['overnight']['2010_on'])}. Intraday: {fmt(on['SPY']['intraday']['2010_on'])}.

**Verdict: live.** Holding through the close has captured most of the gains.""",
     ["Overnight drift", "Rule - Hold overnight", "SPY", "QQQ", "Lou Polk and Skouras 2019"])

rv = s("sector_short_term_reversal")
note("Backtests", "Backtest - Sector reversal", ["backtest"],
     f"""Each week, buy the 3 worst sector ETFs of the last 5 sessions and hold 5 sessions.
Losers minus equal weight, 2010 on: {fmt(rv['losers_minus_equal']['2010_on'])}.
Losers minus winners, 2010 on: {fmt(rv['losers_minus_winners']['2010_on'])}.

**Verdict: rejected.** No edge in sector ETFs, as [[Medhat and Schmeling 2021]] would predict for heavily traded assets.""",
     ["Short-term reversal", "Rule - Sector reversal", "Sector ETFs"])

vt = s("vol_target_3x_nasdaq_30pct_sleeve")
note("Backtests", "Backtest - Vol target 3x Nasdaq", ["backtest"],
     f"""A 30% sleeve in synthetic 3x QQQ (daily reset, 0.95%/yr fee), fixed vs scaled by 18% / QQQ's 20-day volatility (capped at full size).

| 2005 on | Fixed | Vol targeted |
|---|---|---|
| Yearly return | {vt['fixed_2005_on']['cagr_pct']}% | {vt['managed_2005_on']['cagr_pct']}% |
| Sharpe | {vt['fixed_2005_on']['sharpe']} | {vt['managed_2005_on']['sharpe']} |
| Max drawdown | {vt['fixed_2005_on']['max_drawdown_pct']}% | {vt['managed_2005_on']['max_drawdown_pct']}% |
| Worst 8 sessions | {vt['fixed_2005_on']['worst_8_session_pct']}% | {vt['managed_2005_on']['worst_8_session_pct']}% |

2017 on: Sharpe {vt['fixed_2017_on']['sharpe']} vs {vt['managed_2017_on']['sharpe']}, worst 8 sessions {vt['fixed_2017_on']['worst_8_session_pct']}% vs {vt['managed_2017_on']['worst_8_session_pct']}%.
On Dec 23, 2026 QQQ's 20-day volatility was {vt['current_qqq_vol20_pct']}%, so the scale is {vt['current_scale']} and the leveraged cap is about {round(30 * vt['current_scale'], 1)}% of equity.

**Verdict: live.** Slightly less return, about half the worst 8-session loss. That protects the $920 floor.""",
     ["Volatility targeting", "Rule - Vol target the leveraged sleeve", "TQQQ", "QQQ", "Rule - Account floor"])

g = s("goal_check_8_sessions")
sw = s("santa_window_aggressive_mix")
note("Backtests", "Backtest - Can the bot make 500", ["backtest"],
     f"""QQQ over any 8 sessions since 2010: {fmt(g['qqq_8_session'])}.
Share of 8-session runs above +18.5% (what $1,500 needs at max legal risk): {g['share_of_8_session_runs_over_18_5pct']}%.
Share below -3% (enough to threaten the floor at max risk): {g['share_of_8_session_runs_under_minus_3pct']}%.
An aggressive mix (30% 3x QQQ, 65% QQQ, 5% cash) in the Santa window, 2010 on: {fmt(sw['2010_on'])}.

**Verdict:** $1,500 is a long shot. The floor is the real constraint, so the edge has to come from sizing and timing, not from swinging harder.""",
     ["Challenge 2", "Rule - Account floor", "Rule - Vol target the leveraged sleeve", "QQQ"])

if BT:
    rows = "\n".join(f"| {r['strategy']} | {r['test']['cagr_pct']}% | {r['test']['sharpe']} | {r['test']['max_drawdown_pct']}% |" for r in BT["summary"])
    note("Backtests", "Backtest - Core strategies", ["backtest"],
         f"Test period 2017 on (scripts/backtest.py).\n\n| Strategy | Yearly return | Sharpe | Max drawdown |\n|---|---|---|---|\n{rows}\n\n"
         "None beat buy-and-hold SPY on raw return, but the trend filter and the cake cut the worst drops roughly in half.",
         ["Rule - Trend filter", "Rule - Sector momentum", "Rule - Dual momentum", "Rule - RSI-2 dip buy", "Rule - The cake", "Strategy lab"])

# ---------------------------------------------------------------- Rules (green)
RULES = {
    "Rule - Vol target the leveraged sleeve": ("LIVE", "Keep everything in 2x/3x ETFs at or under 30% x min(1, 18% / QQQ 20-day vol) of equity. The bot computes it each run as signals.playbook.vol_target.max_leveraged_pct_of_equity.",
                                               ["Backtest - Vol target 3x Nasdaq", "Volatility targeting", "Moreira and Muir 2017", "TQQQ", "SSO", "Quant layer", "Playbook"]),
    "Rule - Hold overnight": ("LIVE", "Buy in the LATE run and hold through the close. Avoid buying at the open and selling the same day. Sell decisions on winners wait for the LATE run unless a stop is hit.",
                              ["Backtest - Overnight vs intraday", "Overnight drift", "Lou Polk and Skouras 2019", "Playbook"]),
    "Rule - Pre-holiday session": ("LIVE (small)", "On the session before Christmas (Dec 24 this year) lean toward staying invested rather than trimming. Small edge, never a reason to break a stop. Dec 31 is covered by [[Rule - Last session of year]] instead, because the last session of the year has leaned negative.",
                                   ["Backtest - Pre-holiday sessions", "Pre-holiday effect", "Ariel 1990", "Playbook"]),
    "Rule - Turn of month": ("LIVE (mild)", "Dec 31 through Jan 6 is a turn-of-month window. Mild reason to stay invested into the new year rather than sit in cash.",
                             ["Backtest - Turn of the month", "Turn of the month", "McConnell and Xu 2008", "Playbook"]),
    "Rule - Last session of year": ("CAUTION", "Dec 31 has leaned negative. Do not open new leveraged positions during Dec 31 just because of the calendar. If adding for the turn of the month, do it in the Dec 31 LATE run.",
                                    ["Backtest - Pre-holiday sessions", "Rule - Turn of month", "Playbook"]),
    "Rule - Santa rally": ("FADED", "Context only. Since 2010 the window barely beats a normal week for SPY and is a coin flip for QQQ, with three losing years in a row.",
                           ["Backtest - Santa Claus rally", "Santa Claus rally", "Publication decay", "Playbook"]),
    "Rule - Small cap January tilt": ("REJECTED", "Do not tilt to IWM for the new year based on the January effect.",
                                      ["Backtest - Small caps vs large caps", "January effect", "Playbook"]),
    "Rule - Sector reversal": ("REJECTED", "Do not buy the worst sectors of the week expecting a bounce.",
                               ["Backtest - Sector reversal", "Short-term reversal", "Playbook"]),
    "Rule - Only trade what survives 2010 on": ("META", "A published rule only goes live if it still works in data after 2010, because published edges fade.",
                                                ["McLean and Pontiff 2016", "Publication decay", "Out-of-sample testing", "Playbook"]),
    "Rule - Trend filter": ("CORE", "Hold SPY when it is above its 200-day average, else short-term Treasuries (SHY).",
                            ["Time-series momentum", "Backtest - Core strategies", "SPY", "SHY", "Quant layer"]),
    "Rule - Sector momentum": ("CORE", "Top 3 of 9 sector ETFs by 6-month return, rebalanced monthly.",
                               ["Time-series momentum", "Backtest - Core strategies", "Sector ETFs", "Quant layer"]),
    "Rule - Dual momentum": ("CORE", "Hold the best 12-month performer of SPY, QQQ, IWM if it beats SHY, else IEF.",
                             ["Time-series momentum", "Backtest - Core strategies", "SPY", "QQQ", "IWM", "IEF", "Quant layer"]),
    "Rule - RSI-2 dip buy": ("CORE", "Buy SPY, QQQ, IWM or a sector when 2-day RSI is under 10 and price is above its 200-day average. Exit above the 5-day average.",
                             ["Mean reversion", "Backtest - Core strategies", "Quant layer"]),
    "Rule - The cake": ("CORE", "Equal mix of trend filter, sector momentum and the dip sleeve. Best risk-adjusted result in the core backtest.",
                        ["Rule - Trend filter", "Rule - Sector momentum", "Rule - RSI-2 dip buy", "Backtest - Core strategies", "Quant layer"]),
    "Rule - Account floor": ("HARD", "If equity hits $920, sell all leveraged and inverse ETFs, cut to 50% invested, and only buy SHY or IEF after that.",
                             ["Max drawdown", "Challenge 2", "Risk layer", "Backtest - Can the bot make 500", "Harvey et al 2018"]),
    "Rule - Risk limits": ("HARD", "At least 5% cash, at most 30% in one name, $5 to $300 per order, 12 orders a day, no options, margin or shorts. Enforced by trader-risk check.py.",
                           ["Position sizing", "Risk layer", "Challenge 2"]),
}
for k, (status, body, links) in RULES.items():
    note("Rules", k, ["rule", status.split()[0].lower()], f"**Status: {status}**\n\n{body}", links, {"status": status})

# ---------------------------------------------------------------- Tickers (cyan)
TICK = {
    "SPY": "S&P 500 ETF. The benchmark.", "QQQ": "Nasdaq-100 ETF.", "IWM": "Russell 2000 small caps.",
    "TQQQ": "3x daily Nasdaq-100. Sized by [[Rule - Vol target the leveraged sleeve]].", "SSO": "2x daily S&P 500.",
    "SQQQ": "-3x daily Nasdaq-100 (inverse).", "SH": "-1x S&P 500 (inverse).", "SHY": "1 to 3 year Treasuries. The safe asset.",
    "IEF": "7 to 10 year Treasuries.", "Sector ETFs": "XLK, XLF, XLV, XLE, XLI, XLY, XLP, XLU, XLB.",
}
TLINK = {"SPY": ["Rule - Trend filter", "Benchmark"], "QQQ": ["TQQQ", "SQQQ"], "IWM": ["January effect"], "TQQQ": ["QQQ", "Volatility drag"],
         "SSO": ["SPY", "Volatility drag"], "SQQQ": ["QQQ", "Volatility drag", "Rule - Account floor"], "SH": ["SPY", "Rule - Account floor"],
         "SHY": ["Rule - Account floor", "Rule - Trend filter"], "IEF": ["Rule - Account floor", "Rule - Dual momentum"],
         "Sector ETFs": ["Rule - Sector momentum", "Rule - Sector reversal"]}
for k, v in TICK.items():
    note("Tickers", k, ["ticker"], v, TLINK.get(k, []))
note("Tickers", "Benchmark", ["ticker"], "SPY from its Dec 23, 2026 close of $734.44.", ["SPY", "Challenge 2"])

# ---------------------------------------------------------------- Layers (orange) = the cake layers
LAYERS = {
    "Quant layer": ("Backtested rules computed by the GitHub Action (data/signals/latest.json), plus the ten fundamental equations in [[Quant math]] (data/quant/latest.json) and the candle reads from Alpaca (data/candles/latest.json).",
                    ["Quant math", "Rule - The cake", "Rule - Trend filter", "Rule - Dual momentum", "Rule - Vol target the leveraged sleeve", "Strategy lab"]),
    "Second brain layer": ("This vault. Published research, tested on our own data, boiled down into [[Playbook]].",
                           ["Playbook", "Home", "Rule - Only trade what survives 2010 on"]),
    "Research and sentiment layer": ("One layer since Dec 26, 2026, because what the news says and how it feels go together. Each check-in finds the news (trader-news method: overnight news, earnings, macro events, Reddit trackers), scores those exact headlines with Robert's NLP_BERT_Model, and checks BERT against its own reading of the story. The GitHub Action also scores Yahoo Finance headlines every 15 minutes (data/sentiment/latest.json). "
                                     "BERT is trusted most on company results and price-move headlines and least on events and macro news, where Claude's reading wins (see [[Backtest - BERT spot check]]).",
                                     ["Home", "Backtest - BERT spot check", "Rule - Research and sentiment must agree"]),
    "Risk layer": ("trader-risk check.py, the risk limits and the $920 floor. Always wins.", ["Rule - Risk limits", "Rule - Account floor", "Position sizing"]),
}
for k, (body, links) in LAYERS.items():
    note("Layers", k, ["layer"], body, links)

note("Layers", "Strategy lab", ["layer"], "The backtests on the dashboard and in results/. Every rule is checked here before it goes live.",
     ["Backtest - Core strategies", "Out-of-sample testing", "Quant layer"])

# ---------------------------------------------------------------- Challenges
note("Challenges", "Challenge 1", ["challenge"],
     "$500 fake, Nov 25 to Dec 4, 2026. Ended at $497.60 (-0.48%) vs SPY +1.30%. Sat in 53 to 65% cash and defensive sectors during a rebound, used stale quotes, and BERT never loaded.",
     ["Challenge 2", "Research and sentiment layer"])
note("Challenges", "Challenge 2", ["challenge"],
     "$1,000 fake, 8 sessions, Dec 24, 2026 to Jan 6, 2027. Stretch goal $500 (end at $1,500). Hard floor $920. Benchmark SPY from the Dec 23 close.\n\n"
     "Sessions: Dec 24 (half day), Dec 28, 29, 30, 31, Jan 4, 5, 6. Calendar: the whole run sits in the [[Santa Claus rally]] window, Dec 24 and Dec 31 are pre-holiday sessions, Dec 31 to Jan 6 is a [[Turn of the month]] window.",
     ["Challenge 1", "Rule - Account floor", "Backtest - Can the bot make 500", "Playbook", "Benchmark"])

# ---------------------------------------------------------------- Equations (teal): the quant layer's math, added Dec 26, 2026
EQS = [
    ("Eq 01 - Time value of money", "FV = PV x (1 + r)^n", "Future value of money growing at rate r for n periods. The bot runs it backward to get the growth needed per close to reach the $1,500 goal (portfolio_risk.py tvm).",
     ["Challenge 2", "Backtest - Can the bot make 500"]),
    ("Eq 02 - Log return", "r_t = ln(P_t / P_t-1)", "Returns that add up over time, so a week is the sum of its days. Every other equation here is built on daily log returns (quant_math.py logret_1d, logret_5d).",
     ["Eq 08 - Standard deviation", "Eq 07 - Geometric Brownian motion"]),
    ("Eq 03 - Sharpe ratio", "SR = (Rp - Rf) / SD(Rp)", "Return earned per unit of risk. Used to compare tickers and to judge whether a strategy's gains are worth its swings (quant_math.py sharpe_1y).",
     ["Sharpe ratio", "Eq 08 - Standard deviation", "Strategy lab"]),
    ("Eq 04 - CAPM", "E(R) = Rf + Beta x (Rm - Rf)", "Expected return from market risk alone. Rf is the 13-week T-bill yield and Rm - Rf is SPY's yearly return over SHY since 2005. Used as the drift in the odds models (capm_er_ann).",
     ["Eq 09 - Beta", "Eq 07 - Geometric Brownian motion"]),
    ("Eq 05 - Black-Scholes N(d2)", "d2 = [ln(S/K) + (mu - vol^2/2) T] / (vol sqrt T), chance = N(d2)", "No options are traded here, but the N(d2) piece of Black-Scholes gives the chance a price ends above a level. The bot uses it for the chance of finishing above a target or below a stop by Jan 6 (p_end_above_target, p_up_horizon).",
     ["Eq 07 - Geometric Brownian motion", "Rule - Check the odds before entry"]),
    ("Eq 06 - Binomial model", "u = e^(vol sqrt dt), d = 1/u", "Builds a tree of up and down steps. With the stop and target as walls, it gives the chance the target is touched before the stop (p_target_first, p_stop_first).",
     ["Rule - Check the odds before entry", "Position sizing"]),
    ("Eq 07 - Geometric Brownian motion", "dS/S = mu dt + vol dW", "Prices as a random walk in percent terms. The bot runs 20,000 correlated paths of the whole portfolio to Jan 6 to get the chance of reaching $1,500 and of touching the $920 floor (gbm).",
     ["Rule - Account floor", "Backtest - Can the bot make 500", "Eq 04 - CAPM"]),
    ("Eq 08 - Standard deviation", "SD = sqrt(E[(R - mean)^2])", "The basic measure of how much a price swings. 20-day SD drives the vol target cap and every risk number (sd_ann_20).",
     ["Volatility targeting", "Rule - Vol target the leveraged sleeve", "Eq 10 - Value at Risk"]),
    ("Eq 09 - Beta", "Beta = Cov(Ri, Rm) / Var(Rm)", "How much a ticker moves with the market. SSO is about 2, QQQ about 1.45, XLE was slightly negative in 2026, which makes it a diversifier (beta_1y).",
     ["Eq 04 - CAPM", "SSO", "QQQ"]),
    ("Eq 11 - Expected value (edge)", "Edge (EV) = (P_win x Average win) - (P_loss x Average loss)", "The average profit per trade. Positive means a mathematical advantage, zero or negative means no edge. It only proves anything over a large sample, so scripts/edge.py also gives a bootstrap 90% interval: if that spans zero, the result could be luck. Run at the end of every challenge and logged in Backtests as Edge notes, so each new test can be compared.",
     ["Trade Journal", "Challenge 2", "Out-of-sample testing"]),
    ("Eq 10 - Value at Risk", "VaR95 = 1.645 x SD x sqrt(days) - drift", "The loss the portfolio should not exceed on 95% of days. The bot checks it to Jan 6 against the distance to the $920 floor before every trade (var95_horizon, floor_guard_ok).",
     ["Rule - VaR floor guard", "Rule - Account floor", "Max drawdown"]),
]
for k, formula, body, links in EQS:
    note("Equations", k, ["equation"], f"`{formula}`\n\n{body}", links + ["Quant math"])
note("Equations", "Quant math", ["hub", "equation"],
     "The fundamental equations in the quant layer. Code: scripts/quantlib.py. Per-ticker numbers refresh in data/quant/latest.json, and each check-in runs scripts/portfolio_risk.py on its planned portfolio.\n\n"
     + "\n".join(f"- [[{k}]]: `{f}`" for k, f, _, _ in EQS),
     ["Quant layer", "Playbook", "Rule - VaR floor guard", "Rule - Check the odds before entry"])
RULES2 = {
    "Rule - VaR floor guard": ("HARD", "Before any buy, run portfolio_risk.py on the planned portfolio. The 95% VaR to Jan 6 must stay at or under the distance from equity to $920 (floor_guard_ok true). If not, shrink or drop the riskiest buy first, starting with leveraged ETFs.",
                               ["Eq 10 - Value at Risk", "Rule - Account floor", "Risk layer", "Quant math"]),
    "Rule - Check the odds before entry": ("LIVE", "For each new position, set the stop and target first, then read p_target_first, p_stop_first and reward_to_risk. Prefer setups where the target is at least as likely as the stop or the reward is bigger than the risk. Odds are model estimates from past volatility, not promises.",
                                           ["Eq 06 - Binomial model", "Eq 05 - Black-Scholes N(d2)", "Position sizing", "Quant math"]),
}
for k, (status, body, links) in RULES2.items():
    note("Rules", k, ["rule", status.lower()], f"**Status: {status}**\n\n{body}", links + ["Playbook"], {"status": status})
note("Sessions", "Trade Journal", ["hub", "journal"],
     "Daily two-paragraph notes on the trades, why they were made, and how they went. Written after each session by the daily review and synced here from the dashboard. Each check-in reads the latest lessons before it trades.",
     ["Home", "Challenge 2", "Q&A Log"]) if False else None

note("Backtests", "Backtest - BERT spot check", ["backtest"],
     """Ten clear headlines run through NLP_BERT_Model on Dec 26, 2026, plus three news-style ones.

| Headline type | Example | BERT |
|---|---|---|
| Results with numbers | "Operating profit rose to EUR 13.1 mn from EUR 8.7 mn" | positive 0.98 (right) |
| Price move | "Shares soar 20% after earnings beat expectations" | positive 0.98 (right) |
| Price move | "The shares fell sharply after the profit warning" | negative 0.97 (right) |
| Results with numbers | "Net sales decreased to EUR 220.5 mn from EUR 470.0 mn" | negative 0.98 (right) |
| Event | "Firm files for bankruptcy as debt mounts" | neutral 0.99 (wrong) |
| Event | "Company announces layoffs of 10,000 workers" | neutral 0.98 (debatable) |
| Event | "Company reports record profits and raises full-year guidance" | neutral 0.98 (wrong) |
| Macro | "Fed signals more rate hikes as inflation stays hot" | positive 0.80 (wrong for stocks) |
| Commodity | "Oil falls 4% as Iran tensions ease" | negative 0.91 (bad for XLE, not for the market) |
| Mixed | "Nvidia shares jump after record data center revenue" | negative 0.75 (wrong) |

**Verdict:** BERT learned from short results-style sentences, so it reads numbers and price moves well and events, macro and longer news headlines poorly. Use it as a second opinion that has to agree with the research, never as the deciding vote.""",
     ["Research and sentiment layer", "Rule - Research and sentiment must agree"])
note("Rules", "Rule - Research and sentiment must agree", ["rule", "live"],
     "**Status: LIVE**\n\nFor any ticker you trade, read the news first, then score those headlines with BERT. Agree (both positive or both negative) adds conviction. Disagree means Claude's reading of the story wins and the position is sized down or skipped. BERT counts most on company results and price-move headlines and least on events, macro and commodity news (see [[Backtest - BERT spot check]]). A clearly bad event (downgrade, guidance cut, lawsuit, bankruptcy risk) tightens the stop whatever BERT says.",
     ["Research and sentiment layer", "Backtest - BERT spot check", "Playbook"], {"status": "LIVE"})

# ---------------------------------------------------------------- Roadmap: ideas recorded for later, not being worked on yet (Dec 26, 2026)
note("Concepts", "Forward testing", ["concept", "roadmap"],
     "**Status: not started. Recorded for later, Robert said we are not going into this right now.**\n\n"
     "Running a strategy live on new data, in real time, with its rules frozen, after the backtest is done. It is the next step past a backtest because nothing in the future can leak in and the rules cannot be tweaked to fit what already happened. Paper trading is a form of it, but only if the rules stay fixed for the whole run and the sample is big enough (many weeks and many trades) to tell skill from luck. The challenges so far changed the rules between runs, so they are closer to development than a true forward test.",
     ["Out-of-sample testing", "Eq 11 - Expected value (edge)", "Strategy lab", "Roadmap"])
note("Concepts", "Stress testing", ["concept", "roadmap"],
     "**Status: not started. Recorded for later, Robert said we are not going into this right now.**\n\n"
     "Checking how the strategy and the account would hold up in bad conditions: replaying crashes like 2008, the Feb to Mar 2020 drop and the 2022 rate shock, shocking prices by set amounts (for example the market down 10% in a day, VIX doubling, rates up 1%), and running Monte Carlo paths with fatter tails than normal. The goal is to see the worst likely loss and whether the $920 style floor and the VaR guard would actually protect the account.",
     ["Eq 10 - Value at Risk", "Eq 07 - Geometric Brownian motion", "Max drawdown", "Rule - Account floor", "Roadmap"])
note("", "Roadmap", ["hub", "roadmap"],
     "Ideas recorded for future tests. Nothing here is being worked on yet.\n\n- [[Forward testing]]: not started\n- [[Stress testing]]: not started",
     ["Home", "Challenge 2"])

# ---------------------------------------------------------------- Hubs (white)
note("", "Playbook", ["hub"],
     f"""The rules the bot reads first each run. Built from the papers in this vault and re-tested on Robert's price data (scripts/research_tests.py).

## Live
- [[Rule - Vol target the leveraged sleeve]]: cap 2x/3x ETFs at signals.playbook.vol_target.max_leveraged_pct_of_equity (about {round(30 * vt['current_scale'], 1)}% of equity on Dec 23).
- [[Rule - Hold overnight]]: do buys in the LATE run, hold through the close, no same-day round trips.
- [[Rule - Pre-holiday session]]: Dec 24 (before Christmas) leans positive for staying invested (small).
- [[Rule - Turn of month]]: Dec 31 to Jan 6, mild reason to be invested, not in cash.

## Caution
- [[Rule - Last session of year]]: no new leveraged buys during Dec 31 because of the calendar alone.

## Context only
- [[Rule - Santa rally]]: faded since 2010.

## Rejected
- [[Rule - Small cap January tilt]]
- [[Rule - Sector reversal]]

## Quant math (before every trade)
- [[Rule - VaR floor guard]]: 95% VaR to Jan 6 must fit inside the distance to $920 (hard).
- [[Rule - Check the odds before entry]]: stop and target first, then read the binomial and N(d2) odds.
- All ten equations: [[Quant math]].

## Research and sentiment together
- [[Rule - Research and sentiment must agree]]: find the news, score those exact headlines with BERT, act only when the two line up.

## Learn from the journal
- Read the last few session notes in [[Trade Journal]] before trading and avoid repeating a mistake they name.

## Always on
- [[Rule - Risk limits]], [[Rule - Account floor]] and [[Rule - VaR floor guard]] beat every other rule.
- Core quant rules: [[Rule - The cake]], [[Rule - Trend filter]], [[Rule - Sector momentum]], [[Rule - Dual momentum]], [[Rule - RSI-2 dip buy]].

## How to cite
In a trade's sources write "Mind Beta 1: <rule note name> (<what it said today>)".
Today's calendar flags are in data/signals/latest.json under playbook.calendar.""",
     ["Home", "Second brain layer", "Challenge 2", "Rule - Only trade what survives 2010 on"])

note("", "Home", ["hub"],
     "Mind Beta 1, the trading bot's second brain. Start at [[Playbook]].\n\n"
     "- Layers: [[Quant layer]], [[Second brain layer]], [[Research and sentiment layer]], [[Risk layer]]\n"
     "- Concepts: [[Calendar effects]], [[Volatility targeting]], [[Overnight drift]], [[Time-series momentum]], [[Publication decay]]\n"
     "- Evidence: [[Strategy lab]]\n- Quant math: [[Quant math]]\n- Daily trade notes: [[Trade Journal]]\n- Future ideas, not started: [[Roadmap]]\n- Challenges: [[Challenge 1]], [[Challenge 2]]\n- Conversations with Robert: [[Q&A Log]]\n\n"
     "Colors in graph view: red papers, purple concepts, green rules, yellow backtests, cyan tickers, orange layers, blue challenges, pink Q&A, teal equations, gray session notes.",
     [])

# ---------------------------------------------------------------- Obsidian config
GRAPH = {
    "collapse-filter": True, "search": "", "showTags": False, "showAttachments": False, "hideUnresolved": False, "showOrphans": True,
    "collapse-color-groups": False,
    "colorGroups": [
        {"query": "path:Papers", "color": {"a": 1, "rgb": 15095644}},      # red
        {"query": "path:Rules", "color": {"a": 1, "rgb": 4508800}},        # green
        {"query": "path:Backtests", "color": {"a": 1, "rgb": 15259755}},   # yellow
        {"query": "path:Concepts", "color": {"a": 1, "rgb": 10053375}},    # purple
        {"query": "path:Tickers", "color": {"a": 1, "rgb": 2346738}},      # cyan
        {"query": "path:Layers", "color": {"a": 1, "rgb": 16031806}},      # orange
        {"query": "path:Challenges", "color": {"a": 1, "rgb": 6583551}},   # blue
        {"query": "path:Equations", "color": {"a": 1, "rgb": 1752220}},    # teal
        {"query": "path:Sessions", "color": {"a": 1, "rgb": 11184810}},    # gray
    ],
    "collapse-display": False, "showArrow": False, "textFadeMultiplier": 0, "nodeSizeMultiplier": 1.2, "lineSizeMultiplier": 1,
    "collapse-forces": False, "centerStrength": 0.5, "repelStrength": 10, "linkStrength": 1, "linkDistance": 250, "scale": 1, "close": False,
}


def canvas():
    import math
    nodes, edges = [], []
    def fnode(i, path, x, y, w=260, h=120, color=None):
        n = {"id": i, "type": "file", "file": path, "x": int(x), "y": int(y), "width": w, "height": h}
        if color:
            n["color"] = color
        nodes.append(n)
    fnode("home", "Home.md", -130, -60, 260, 120)
    fnode("play", "Playbook.md", -160, 160, 320, 400, "4")
    layers = list(LAYERS)
    for i, l in enumerate(layers):
        a = -math.pi / 2 + i * 2 * math.pi / len(layers)
        fnode(f"L{i}", f"Layers/{l}.md", 900 * math.cos(a) - 130, 700 * math.sin(a) - 60, color="2")
        edges.append({"id": f"eh{i}", "fromNode": "home", "toNode": f"L{i}"})
    rules = [k for k, v in RULES.items() if v[0].split()[0] in ("LIVE", "CAUTION", "FADED", "REJECTED")]
    for i, r in enumerate(rules):
        fnode(f"R{i}", f"Rules/{r}.md", 500 + (i % 2) * 300, -300 + (i // 2) * 170, color="4")
        edges.append({"id": f"er{i}", "fromNode": "play", "fromSide": "right", "toNode": f"R{i}", "toSide": "left"})
    bts = [k for k in notes if k.startswith("Backtests/")]
    for i, b in enumerate(bts):
        fnode(f"B{i}", b, 1200, -400 + i * 160, color="3")
    for i, r in enumerate(rules):
        for j, b in enumerate(bts):
            if f"[[{b[10:-3]}]]" in notes[f"Rules/{r}.md"]:
                edges.append({"id": f"rb{i}_{j}", "fromNode": f"R{i}", "toNode": f"B{j}", "fromSide": "right", "toSide": "left"})
    papers = [k for k in notes if k.startswith("Papers/")]
    for i, p in enumerate(papers):
        fnode(f"P{i}", p, -1500 + (i % 3) * 300, -500 + (i // 3) * 160, color="1")
    edges.append({"id": "e_home_play", "fromNode": "home", "toNode": "play"})
    return {"nodes": nodes, "edges": edges}


def main():
    # Rebuild the generated folders only. Q&A and Sessions hold notes written from Robert's chats, so keep them.
    KEEP = {"Q&A", "Sessions", ".obsidian"}
    if OUT.exists():
        for child in OUT.iterdir():
            if child.name in KEEP:
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    for path, text in notes.items():
        p = OUT / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    (OUT / "Map.canvas").write_text(json.dumps(canvas(), indent=1))
    (OUT / ".obsidian").mkdir(exist_ok=True)
    GRAPH["colorGroups"].append({"query": "path:Q&A", "color": {"a": 1, "rgb": 16738740}})  # pink
    (OUT / ".obsidian" / "graph.json").write_text(json.dumps(GRAPH, indent=2))
    (OUT / ".obsidian" / "app.json").write_text(json.dumps({"alwaysUpdateLinks": True}, indent=2))
    # sanity: every link resolves
    names = {pathlib.Path(k).stem for k in notes} | {p.stem for p in (OUT / "Q&A").glob("*.md")} | {p.stem for p in (OUT / "Sessions").glob("*.md")}
    import re
    missing = sorted({m for t in notes.values() for m in re.findall(r"\[\[([^\]]+)\]\]", t) if m not in names})
    print(len(notes), "notes,", sum(t.count("[[") for t in notes.values()), "links, unresolved:", missing)


if __name__ == "__main__":
    main()
