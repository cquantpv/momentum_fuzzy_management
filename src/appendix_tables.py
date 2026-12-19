"""Tables of the online appendix as self-contained LaTeX (packages: booktabs, array, longtable, amsmath).

Each panel is a longtable, so a table may run over several pages. Formatting follows `tables.py`.
"""

import pandas as pd

from src import settings as cfg
from src.tables import num, pct

FONT = [r"\begingroup", r"\fontsize{8}{9.5}\selectfont", r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{1.06}"]


def day(date) -> str:
    return pd.Timestamp(date).strftime("%d %b %Y").lstrip("0")


def month(period) -> str:
    return pd.Period(period, "M").strftime("%b %Y")


def panel(title: str, align: str, widths: list[float], header: list[str], rows: list[list[str]]) -> tuple:
    return title, align, widths, header, rows


def write(name: str, number: str, label: str, caption: str, panels: list[tuple], notes: str) -> None:
    lines = [f"% Table {number}. Requires the booktabs, array, longtable and amsmath packages."] + FONT
    side = {"L": "raggedright", "R": "raggedleft"}
    for i, (title, align, widths, header, rows) in enumerate(panels):
        n = len(header)
        usable = rf"\dimexpr\linewidth-{4 * (n - 1)}pt\relax"
        columns = "".join(rf">{{\{side[a]}\arraybackslash}}p{{{w:.4f}{usable}}}" for a, w in zip(align, widths))
        head = [r"\toprule", " & ".join(rf"\raggedright\arraybackslash {h}" for h in header) + r" \\", r"\midrule"]
        heading = rf"\multicolumn{{{n}}}{{@{{}}p{{\linewidth}}@{{}}}}{{\textbf{{{title}}}}}\\[3pt]"
        again = rf"\multicolumn{{{n}}}{{@{{}}p{{\linewidth}}@{{}}}}{{\textbf{{\tablename~\thetable\ (continued)}}}}\\[3pt]"
        lines += ([r"\addtocounter{table}{-1}"] if i else []) + [rf"\begin{{longtable}}{{@{{}}{columns}@{{}}}}"]
        lines += [rf"\caption{{{caption}}}\label{{{label}}}\\"] if i == 0 else []
        lines += ([heading] if title else []) + head + [r"\endfirsthead", again] + ([heading] if title else []) + head
        lines += [r"\endhead", r"\bottomrule", r"\endfoot"]
        lines += [row if isinstance(row, str) else " & ".join(row) + r" \\" for row in rows] + [r"\end{longtable}"]
    lines += [rf"{{\fontsize{{7}}{{8.5}}\selectfont\noindent \textit{{Notes.}} {notes}\par}}", r"\endgroup", ""]
    (cfg.APPENDIX_TABLE_DIR / f"{name}.tex").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def table_oa_a1(coverage: pd.DataFrame, facts: dict) -> None:
    identity = [[str(r.number), r.Index] for r in coverage.itertuples()]
    history = [a + [r.name.replace("&", r"\&"), day(r.first_observed), day(r.first_usable)]
               for a, r in zip(identity, coverage.itertuples())]
    statistics = [a + [f"{r.raw_missing:,}", f"{r.excluded_valid:,}", str(r.valid_months), pct(r.mean, 2), pct(r.volatility, 2)]
                  for a, r in zip(identity, coverage.itertuples())]
    gaps = " ".join(
        f"{g['industry']} is first observed on {day(g['first_observed'])} but has {g['later_missing']} later missing "
        f"day{'s' if g['later_missing'] > 1 else ''}, the last on {day(g['last_missing'])}, so its usable history starts "
        f"on {day(g['first_usable'])} and its {g['excluded']:,} valid returns from {day(g['first_excluded'])} to "
        f"{day(g['last_excluded'])} are excluded; they predate the first formation date." for g in facts["gaps"])
    missing, excluded = int(coverage["raw_missing"].sum()), int(coverage["excluded_valid"].sum())
    write("table_OA-A1", "OA-A.1", "tab:industry_coverage", "Industry definitions, coverage and returns.", [
        panel("Panel A: industry definitions and available history", "RLLLL", [0.06, 0.12, 0.44, 0.19, 0.19],
              ["No.", "Abbr.", "Industry", "First observed", "First usable"], history),
        panel("Panel B: unavailable observations and return statistics", "RLRRRRR", [0.07, 0.11, 0.15, 0.15, 0.16, 0.18, 0.18],
              ["No.", "Abbr.", "Raw missing days", "Excluded valid days", "Valid months", "Mean (\\%)", "Volatility (\\%)"],
              statistics)],
        f"Source-file order and names of the provider's SIC mapping file, {cfg.SIC_FILE} ({cfg.VINTAGE.split()[0]} release). "
        f"First observed: first non-missing return in the raw file ({day(facts['raw_first_day'])} onwards). First usable: "
        f"first day of the uninterrupted history inside the panel ({day(facts['panel_first_day'])} to "
        f"{day(facts['panel_last_day'])}), the day after the last missing value. Raw missing days: provider missing codes "
        f"on the panel's {facts['panel_days']:,} trading days. Excluded valid days: returns present in the raw file but "
        "observed before the last missing day, removed so that no return is compounded across a gap. An industry's "
        f"unavailable days in the usable panel are the sum of the two ({missing:,} + {excluded:,} = "
        f"{missing + excluded:,} in total), all before its first usable day. {gaps} Valid months, mean and volatility: "
        f"monthly returns over {month(cfg.SAMPLE_START)} to {month(cfg.SAMPLE_END)}; mean is 12 times the monthly mean and "
        "volatility is $\\sqrt{12}$ times the monthly standard deviation (one degree of freedom lost), in percent, before "
        "trading costs and without risk-free subtraction.")


POLICIES = {"E0/H0": "Raw momentum", "EV/H0": "Volatility scaling",
            "EV/HB": r"Vol.\ scaling + buy/hold", "EF/HF": "Fuzzy system"}
CONVENTIONS = ("gross sizing", "net capital")
SAMPLE = f"holding months {cfg.SAMPLE_START} to {cfg.SAMPLE_END}"


def long_month(period) -> str:
    return pd.Period(period, "M").strftime("%B %Y")


def group(title: str, columns: int) -> list[str]:
    """Sub-heading rows inside a panel."""
    return [r"\addlinespace[3pt]", rf"\multicolumn{{{columns}}}{{@{{}}p{{\linewidth}}@{{}}}}{{\textit{{{title}}}}}\\*"]


def table_oa_b1(first: dict) -> None:
    entry, hold, zero = cfg.ENTRY_RANK, cfg.HOLD_RANK, cfg.ZERO_RANK
    knots = [round(100 * q) for q in cfg.KNOTS]
    outputs = [cfg.OUTPUT_LOW, cfg.OUTPUT_MEDIUM, cfg.OUTPUT_HIGH, cfg.OUTPUT_WEAK_HIGH]
    floor = (cfg.OUTPUT_HIGH + cfg.OUTPUT_WEAK_HIGH) / 2       # both high-volatility rules fire fully
    months = len(pd.period_range(cfg.SAMPLE_START, cfg.SAMPLE_END, freq="M"))
    formation = pd.Timestamp(cfg.FIRST_FORMATION).strftime("%d %B %Y").lstrip("0")
    rows = group("(a) Universe, signal and timing", 3) + [
        [r"Industries\newline $i$", f"{cfg.N_INDUSTRIES} Fama--French industries, value-weighted daily returns", "Provider's value-weighted table"],
        [r"Signal\newline $m_{i,t}$", rf"$P_{{i,t-{cfg.SIGNAL_LAG}}}/P_{{i,t-{cfg.SIGNAL_LOOKBACK}}}-{{1}}$ on month-end total-return levels", "Known at the close of $t$"],
        ["Month end", "Last trading day of the month", "Labels formation dates"],
        [r"Holding month\newline $t+1$", "Return $P_{i,t+1}/P_{i,t}-{1}$", "Payoff of the book formed at $t$"],
        ["First formation", formation, f"Books start here; first month-end with {cfg.COVERAGE_MONTHS} months of every industry"],
        ["Evaluation window", f"{long_month(cfg.SAMPLE_START)}--{long_month(cfg.SAMPLE_END)}, {months} months", "Histories carried in, never restarted"],
    ] + group("(b) Ranks and holding books", 3) + [
        [r"Side ranks\newline $q$", "1 = highest signal (long) or lowest signal (short)", "Ties: fixed column order"],
        ["Entry set", f"Ranks 1 to {entry} on each side", "Every formation date"],
        [r"Raw book (H0)\newline $w$", f"$1/{entry}$ on each entry-set industry, rebuilt monthly", "First populated book: the same"],
        [r"Fuzzy retention (HF)\newline $\mu(q)$", rf"$\min\{{1,\max[0,({zero}-q)/{zero - entry}]\}}$", "Recursive, every month"],
        [r"Buy/hold range (HB)\newline $\mathbf{1}\{\mu(q)\geq 0.5\}$", rf"Keep while $q\leq{hold}$", "Same replenishment as HF"],
        ["Replenishment", f"Freed weight fills entry-set shortfalls below $1/{entry}$, in proportion to the shortfalls", "Legs sum to one"],
        ["Drift", "$w(1+r)$ renormalized within the leg", "Defines next month's incumbents"],
    ] + group("(c) Exposure states", 3) + [
        [r"Book return\newline $r^b_d$", "$V^L_d/V^L_{d-1}-V^S_d/V^S_{d-1}$; $V^L_d$, $V^S_d$: values of the legs held without rebalancing from the formation weights",
         "Leg values restart at one each month; unit exposure"],
        [r"Volatility\newline $\sigma^b_t$", rf"Sample s.d.\ of {cfg.VOL_WINDOW_DAYS} daily returns $\times\sqrt{{{cfg.TRADING_DAYS}}}$", "At the formation date"],
        [r"Market state\newline $z_t$", rf"Sum of $\log(1+\text{{Mkt-RF}}+\text{{RF}})$ over {cfg.MARKET_WINDOW_MONTHS} months",
         f"Months $t-{cfg.MARKET_WINDOW_MONTHS - 1}$ to $t$; first value {long_month(first['market'])}"],
        [r"Breakpoints\newline $a_t,b_t,c_t$", f"Expanding {knots[0]}th/{knots[1]}th/{knots[2]}th percentiles, linear interpolation", "Every valid observation up to and including $t$"],
        ["Burn-in", f"{cfg.STATE_BURN_IN} valid observations of each state",
         f"First volatility value {long_month(first['volatility'])}; first exposure {long_month(first['exposure'])}"],
        ["Missing state", "Breakpoints not strictly increasing, or fewer observations: no exposure", "Never inside the window"],
    ] + group("(d) Exposure rules", 3) + [
        [r"Memberships\newline $L,M,H$; $B$", "Ramps between the breakpoints; $M=1-L-H$; $B$ = low term of $z_t$", r"Eq.~(\ref{eq:method_membership})"],
        ["Rule outputs", ", ".join(f"{o:g}" for o in outputs), "Product firing, normalized average"],
        [r"Fuzzy exposure\newline $e^F_t$", rf"Eq.~(\ref{{eq:method_fuzzy_exposure}}); range [{floor:g}, {cfg.OUTPUT_LOW:g}]", "Closed form of the rule base"],
        [r"Crisp exposure\newline $e^C_t$", "Largest grade of each state set to one; ties to the lower term", r"Same rules; weak market when $B\geq 0.5$"],
        [r"Volatility scaling\newline $e^V_t$", rf"Expanding mean of $\sigma^b$ (min {cfg.STATE_BURN_IN}) / $\sigma^b_t$, capped at {cfg.EXPOSURE_CAP:.1f}", "No floor"],
    ] + group("(e) Positions, capital and costs", 3) + [
        [r"Target position\newline $x_{i,t}$", "$e_t w^L_{i,t}$ long, $-e_t w^S_{i,t}$ short", "Per dollar of pretrade net wealth $W_t$"],
        [r"Capital growth\newline $D_t$", "$W_t/W_{t-1}=1+r^g_t-cT_{t-1}$", "Net of the previous fee"],
        [r"Carried position\newline $\widetilde{x}_{i,t}$", "$x_{i,t-1}(1+r_{i,t})/D_t$", "Before trading at $t$"],
        [r"Dollars traded\newline $T_t$", r"$\sum_i|x_{i,t}-\widetilde{x}_{i,t}|$ over both legs", "Charged once, to month $t+1$"],
        [r"Cost\newline $c$", f"{', '.join(str(b) for b in cfg.COST_RATES_BPS)} basis points per dollar traded (headline {cfg.COST_BPS})", "$r^n=r^g-cT$; each rate run separately"],
        ["First entry", "Nothing held before the first exposure; first trade $2e_t$", "Before the window"],
        [r"Gross sizing\newline $G_t$", "$1+r^g_t$ in place of $D_t$ (alternative convention)", "Comparison only; fee as an overlay"],
    ]
    write("table_OA-B1", "OA-B.1", "tab:method_parameters", "Implementation settings of the portfolio algorithms.",
          [panel("", "LLL", [0.24, 0.45, 0.31], ["Object and symbol", "Definition and setting", "Timing and initialization"], rows)],
          "Settings of the study configuration. Ranks and books are computed for every formation date from the first "
          "formation. The market state and its expanding history start earlier, at the first value shown; the volatility "
          "state starts with the book. Exposure-dependent quantities exist from the first defined exposure.")


def table_oa_b2(example: pd.DataFrame) -> None:
    names = [f"{r.leg.capitalize()} {r.position}" for r in example.itertuples()]
    positions = [[name, num(abs(r.target), 2), pct(r._4, 0), num(r.carried, 3), num(r.target, 3)]
                 for name, r in zip(names, example.itertuples())]
    trades = [[name, num(r.trade, 3), num(r.drifted, 3), num(r.within_leg_trade, 3)] for name, r in zip(names, example.itertuples())]
    trades.append(["Total", num(example["trade"].sum(), 3), "", num(example["within_leg_trade"].sum(), 3)])
    leg_return = (example["target"].abs() * example["return"]).groupby(example["leg"]).sum()
    growth = 1.0 + leg_return["long"] - leg_return["short"]
    write("table_OA-B2", "OA-B.2", "tab:method_ledger_example", "Illustrative trading ledger with unequal leg returns.", [
        panel("Panel A: positions and returns", "LRRRR", [0.3, 0.175, 0.175, 0.175, 0.175],
              ["Position", "Weight at $t-1$", "Return (\\%)", r"Carried $\widetilde{x}$", "Target $x$"], positions),
        panel("Panel B: ledger and within-leg calculations", "LRRR", [0.4, 0.2, 0.2, 0.2],
              ["Position", "Ledger trade", "Within-leg drift", "Within-leg trade"], trades)],
        "Illustrative inputs chosen for exposition, not data. Exposure is one in both months, the target weights are "
        f"unchanged and no fee was paid in the previous month, so $D=G$. The long leg returns {pct(leg_return['long'], 0)}\\% "
        f"and the short leg {pct(leg_return['short'], 0)}\\%, so capital grows by $G={num(growth, 2)}$. The ledger total is "
        "computed by the trading ledger of equation (\\ref{eq:method_net}) and equals the sum of the rows. Renormalizing each "
        "leg separately (last two columns) removes the long leg's growth relative to the short leg and so misses part of the "
        "trade that restores one dollar long and one dollar short per dollar of capital.")


def table_oa_b3(conventions: pd.DataFrame) -> None:
    def cells(bps: int, code: str, key: str, show, decimals: int) -> list[str]:
        return [show(conventions.loc[(bps, code, c), key], decimals) for c in CONVENTIONS]

    costly = [bps for bps in cfg.COST_RATES_BPS if bps > 0]       # at zero cost the two conventions coincide
    trading = [[str(bps), label] + cells(bps, code, "traded", num, 4) + cells(bps, code, "cost", pct, 3)
               + cells(bps, code, "net_mean", pct, 3) for bps in costly for code, label in POLICIES.items()]
    risk = [[str(bps), label] + cells(bps, code, "net_sharpe", num, 4) + cells(bps, code, "max_drawdown", pct, 2)
            for bps in costly for code, label in POLICIES.items()]
    sharpe = conventions["net_sharpe"]
    gaps = [[str(bps)] + [num(sharpe[(bps, "EF/HF", c)] - sharpe[(bps, code, c)], 4) for code in ("E0/H0", "EV/HB") for c in CONVENTIONS]
            for bps in cfg.COST_RATES_BPS]
    write("table_OA-B3", "OA-B.3", "tab:method_capital_conventions", "Policy outcomes under the gross-sizing and net-capital conventions.", [
        panel("Panel A: trading, cost and net mean", "LRRRRRRR", [0.08, 0.26, 0.11, 0.11, 0.11, 0.11, 0.11, 0.11],
              ["Cost (bp)", "Policy", "Traded, gross sizing", "Traded, net capital", "Cost (\\%), gross sizing",
               "Cost (\\%), net capital", "Net mean (\\%), gross sizing", "Net mean (\\%), net capital"], trading),
        panel("Panel B: net Sharpe ratio and maximum drawdown", "LRRRRR", [0.10, 0.30, 0.14, 0.14, 0.16, 0.16],
              ["Cost (bp)", "Policy", "Sharpe, gross sizing", "Sharpe, net capital", "Max.\\ drawdown (\\%), gross sizing",
               "Max.\\ drawdown (\\%), net capital"], risk),
        panel("Panel C: headline net Sharpe differences", "LRRRR", [0.12, 0.20, 0.20, 0.24, 0.24],
              ["Cost (bp)", "Fuzzy minus raw, gross sizing", "Fuzzy minus raw, net capital",
               "Fuzzy minus vol.\\ scaling + buy/hold, gross sizing", "Fuzzy minus vol.\\ scaling + buy/hold, net capital"], gaps)],
        f"12--1 industry momentum, {SAMPLE}, actual exposure. Both conventions use the "
        "same holding books, exposure paths and gross payoffs. Net capital sizes each target on wealth after every earlier fee "
        "(equations (\\ref{eq:method_growth})--(\\ref{eq:method_net})) and is the convention of every other exhibit. Gross "
        "sizing carries positions on gross growth and subtracts the fee from the reported payoff only; it "
        "is a cost overlay, not the account of a self-funded investor. At zero cost the two coincide, so "
        "Panels A and B omit that level. Dollars traded are per month and per dollar of capital; cost and net mean are "
        "annual percentages; drawdowns are signed. Panel C: fuzzy system minus raw momentum, and fuzzy system minus "
        "volatility scaling plus buy/hold. Point estimates; no inference is attached to differences between conventions.")


# The comparisons of the paper: first policy minus comparator. A comparison of two books names both.
COMPARISONS = [  # id, question, first policy, comparator, exposure input, normalization, status
    ("F1", "Fuzzy system versus raw momentum", "EF/HF", "E0/H0", "own", "none", "Holm family (two tests)"),
    ("F2", "Fuzzy system versus complete conventional management", "EF/HF", "EV/HB", "own", "none", "Holm family (two tests)"),
    ("S1", "Volatility scaling alone versus raw", "EV/H0", "E0/H0", "own", "none", "Secondary, descriptive"),
    ("S2", "Complete conventional management versus raw", "EV/HB", "E0/H0", "own", "none", "Secondary, descriptive"),
    ("S3", "Fuzzy system versus volatility scaling alone", "EF/HF", "EV/H0", "own", "none", "Secondary, descriptive"),
    ("D1", "Grading the exposure controller, holding rule fixed", "EF/HF", "EC/HF", "own", "none", "Secondary, descriptive"),
    ("D2", "Retention at unit exposure", "E0/HF", "E0/HB", "own", "none", "Secondary, descriptive"),
    ("D3", "Retention under one identical exposure path", "EF/HF", "EF/HB", "common H0 path", "none", "Secondary, descriptive"),
    ("D4", "Fuzzy controller vs continuous conventional exposure, same book", "EF/HF", "EV/HF", "own", "none", "Secondary, descriptive"),
    ("T1", "Fuzzy exposure versus its constant mean, HF book", "EF/HF", "CONST/HF", "own",
     "Constant set to the fuzzy mean exposure", "Diagnostic, descriptive"),
    ("T2", "Volatility scaling versus the same constant, HF book", "EV/HF", "CONST/HF", "own",
     "Constant set to the fuzzy mean exposure", "Diagnostic, descriptive"),
    ("M1", "Fuzzy versus raw at the fuzzy mean exposure", "EF/HF", "E0/H0", "own",
     "Raw scaled down to the fuzzy mean exposure", "Diagnostic, descriptive"),
    ("M2", "Fuzzy versus conventional at the fuzzy mean exposure", "EF/HF", "EV/HB", "own",
     "Conventional scaled down to the fuzzy mean exposure", "Diagnostic, descriptive"),
    ("R1", "Fuzzy versus raw at raw momentum's gross volatility", "EF/HF", "E0/H0", "own",
     "Fuzzy scaled to the raw gross volatility", "Diagnostic, descriptive"),
    ("R2", "Fuzzy versus conventional at raw momentum's gross volatility", "EF/HF", "EV/HB", "own",
     "Both scaled to the raw gross volatility", "Diagnostic, descriptive"),
]


def table_oa_b4() -> None:
    def books(first: str, comparator: str) -> str:
        pair = list(dict.fromkeys(code.split("/")[1] for code in (first, comparator)))
        return " vs ".join(pair)

    write("table_OA-B4", "OA-B.4", "tab:method_comparisons", "Comparison definitions and their inferential status.", [
        panel("Panel A: policies and holding books", "LLLLL", [0.07, 0.41, 0.17, 0.17, 0.18],
              ["ID", "Question", "First policy", "Comparator", "Book(s)"],
              [[i, question, first, comparator, books(first, comparator)] for i, question, first, comparator, *_ in COMPARISONS]),
        panel("Panel B: exposure, normalization and inference", "LLLL", [0.07, 0.20, 0.40, 0.33],
              ["ID", "Exposure input", "Normalization", "Status"], [[c[0], c[4], c[5], c[6]] for c in COMPARISONS])],
        f"Each comparison is the first policy minus the comparator, net of {cfg.COST_BPS} basis points, on the common "
        "window. The statistic is the net Sharpe difference, with drawdown, worst-month, mean and volatility "
        "differences from the same bootstrap draws. Own: each book's exposure from its own volatility; common: "
        "the exposure path of the raw (H0) book applied to both books. Scaled arms rerun the trading ledger with "
        "full-window constants and are not re-capped. Only the first two comparisons receive the Holm adjustment.")


TRIO = {"E0/H0": "Raw momentum", "EF/HF": "Fuzzy system", "EV/HB": r"Vol.\ scaling + buy/hold"}
BOOTSTRAP = (f"Paired circular block bootstrap, {cfg.BLOCK_MONTHS}-month blocks, {cfg.DRAWS:,} draws (seed {cfg.SEED}), "
             f"months resampled jointly for both arms; {cfg.CONFIDENCE}\\% percentile intervals.")
NET = f"Net of {cfg.COST_BPS} basis points"


def month_or_open(period) -> str:
    return "Unrecovered" if pd.isna(period) else month(period)


def bracket(test, show=num, decimals: int = 2) -> str:
    return f"[{show(test['lower'], decimals)}, {show(test['upper'], decimals)}]"


def table_oa_c1(episodes: pd.DataFrame, own: pd.DataFrame) -> None:
    depth = f"{round(100 * cfg.EPISODE_DEPTH)}"
    dates = [[month(r.peak), month(r.trough), month_or_open(r.recovery), str(r.months)] for r in episodes.itertuples()]
    columns = ["E0/H0 return", "EF/HF return", "EV/HB return", "EF/HF exposure", "EV/HB exposure"]
    shows = [pct, pct, pct, lambda v: num(v, 2), lambda v: num(v, 2)]
    returns = [[month(r["peak"])] + [show(r[c]) for c, show in zip(columns, shows)] for _, r in episodes.iterrows()]
    returns.append(["Mean"] + [show(episodes[c].mean()) for c, show in zip(columns, shows)])
    depths = [[POLICIES[code], pct(r.max_drawdown), month(r.peak), month(r.trough), month_or_open(r.recovery)]
              for code, r in own.iterrows()]
    spans = [[POLICIES[code], str(r.peak_to_trough),
              "not observed" if pd.isna(r.trough_to_recovery) else str(r.trough_to_recovery), num(r.mean_exposure, 2)]
             for code, r in own.iterrows()]
    write("table_OA-C1", "OA-C.1", "tab:results_episode_detail", "Common adverse episodes and each portfolio's own maximum drawdown.", [
        panel(rf"Panel A1: raw-defined common episodes (depth $\geq${depth}\%)---dates and duration", "LLLR",
              [0.25, 0.25, 0.28, 0.22], ["Raw peak", "Raw trough", "Raw recovery", "Months"], dates),
        panel("Panel A2: common-episode returns and exposures", "LRRRRR", [0.19, 0.15, 0.15, 0.19, 0.16, 0.16],
              ["Raw peak", "Raw (\\%)", "Fuzzy (\\%)", "Conventional (\\%)", "Fuzzy exp.", "Conv.\\ exp."], returns),
        panel("Panel B1: each portfolio's own maximum drawdown---depth and dates", "LRLLL", [0.28, 0.18, 0.18, 0.18, 0.18],
              ["Policy", "Max.\\ drawdown (\\%)", "Peak", "Trough", "Recovery"], depths),
        panel("Panel B2: each portfolio's own maximum drawdown---duration and exposure", "LRRR", [0.37, 0.21, 0.23, 0.19],
              ["Policy", "Peak to trough", "Trough to recovery", "Mean exposure"], spans)],
        f"{NET}, {SAMPLE}. Panel A: raw momentum's drawdown episodes of at least {depth}\\%, ordered "
        "by peak; returns are compounded and exposures averaged over the months after the peak through the "
        "trough, for the three portfolios shown. Raw mean exposure is one. The mean row averages episode returns; it is not "
        "an annualized or loss-weighted figure. Panel B: durations in months; mean exposure "
        "is averaged over the months after the peak through the trough, not the exposure in the trough month. "
        "Different rows generally describe different historical episodes. A drawdown still open at the end of the "
        "sample is unrecovered, and its recovery time is not observed (right-censored). Descriptive only.")


def table_oa_c2(windows: dict) -> None:
    def rows(spans: list) -> list:
        out = []
        for name, label, first, last in spans:
            months = len(pd.period_range(first, last, freq="M"))
            inside = next((other for other, _, a, b in spans if other != name and a <= first and last <= b), None)
            title = (f"{name}: {label}, a month inside {inside}" if first == last else
                     f"{name}: {label}, {month(first)}--{month(last)} ({months} months)")
            out += group(title, 6)
            out += [[TRIO[code], pct(r["return"]), num(r.mean_exposure, 2), pct(r.drawdown), pct(r.worst_month), month(r.worst_date)]
                    for code, r in windows[name].iterrows()]
        return out

    header = ["Policy", "Cumulative net return (\\%)", "Mean exposure", "Drawdown in window (\\%)", "Worst month (\\%)", "Worst month"]
    widths = [0.28, 0.16, 0.13, 0.18, 0.13, 0.12]
    write("table_OA-C2", "OA-C.2", "tab:results_historical",
          "Momentum, fuzzy management and conventional management in selected adverse periods.", [
              panel("Panel A: raw-defined momentum drawdowns and April 2009", "LRRRRL", widths, header, rows(cfg.EPISODE_WINDOWS)),
              panel("Panel B: broader historical windows", "LRRRRL", widths, header, rows(cfg.CALENDAR_WINDOWS))],
          f"{NET}, actual exposure. Panel A: raw momentum's drawdown episodes, from the month "
          "after its peak through its trough. Panel B: calendar windows, not official crisis "
          "dates. Window drawdowns are measured from wealth rebased to one before the first month; books and "
          "controllers are carried, not restarted. Descriptive; the windows overlap.")


def table_oa_c3(statistics: pd.DataFrame, recovery: dict) -> None:
    keys = [(bps, code) for bps in cfg.COST_RATES_BPS for code in POLICIES]
    returns = [[str(bps), POLICIES[code], pct(statistics.at[(bps, code), "net_mean"]), pct(statistics.at[(bps, code), "net_volatility"]),
                num(statistics.at[(bps, code), "net_sharpe"]), pct(statistics.at[(bps, code), "cost"], 2)] for bps, code in keys]
    losses = [[str(bps), POLICIES[code], pct(statistics.at[(bps, code), "max_drawdown"]), pct(statistics.at[(bps, code), "worst_month"]),
               month_or_open(recovery[(bps, code)])] for bps, code in keys]
    write("table_OA-C3", "OA-C.3", "tab:results_cost_sensitivity", "Sensitivity of policy outcomes to transaction costs.", [
        panel("Panel A: returns, volatility and trading costs", "RLRRRR", [0.09, 0.31, 0.15, 0.15, 0.15, 0.15],
              ["Cost (bp)", "Policy", "Net mean (\\%)", "Net vol.\\ (\\%)", "Net Sharpe", "Annual cost (\\%)"], returns),
        panel("Panel B: losses and drawdown recovery", "RLRRL", [0.10, 0.30, 0.20, 0.17, 0.23],
              ["Cost (bp)", "Policy", "Max.\\ drawdown (\\%)", "Worst month (\\%)", "Drawdown recovery"], losses)],
        f"{SAMPLE[0].upper() + SAMPLE[1:]}, actual exposure. The same books, dates, controller paths and gross payoffs at "
        "every cost level; nothing is re-optimized for the cost level. Each cost level is a separate run of the net-capital "
        "ledger, because fees reduce the wealth on which later positions are sized, so dollars traded differ slightly across "
        "levels. The last column is the month in which the maximum drawdown is recovered, or Unrecovered within the sample. "
        "No inference is attached to cost-specific differences.")


def table_oa_c9(contrasts: pd.DataFrame) -> None:
    labels = {"D1": "Graded minus crisp exposure, fuzzy-retention book",
              "D4": "Graded exposure minus volatility scaling, fuzzy-retention book",
              "D2": "Fuzzy retention minus buy/hold, unit exposure",
              "D3": "Fuzzy retention minus buy/hold, common exposure path"}
    rows = [[label, num(contrasts.loc[(name, "sharpe"), "estimate"]), bracket(contrasts.loc[(name, "sharpe")])]
            for name, label in labels.items()]
    write("table_OA-C9", "OA-C.9", "tab:results_component_contrasts", "Net Sharpe contrasts of the component comparisons.", [
        panel("", "LRR", [0.52, 0.20, 0.28], ["Comparison", "Net Sharpe difference", f"{cfg.CONFIDENCE}\\% interval"], rows)],
        f"{NET}, {SAMPLE}. The comparisons are those of the article's component table. {BOOTSTRAP} "
        "The differences are descriptive; no significance stars.")


def table_oa_c11(statistics: pd.DataFrame, record: pd.DataFrame, contrasts: pd.DataFrame) -> None:
    """`statistics`: one row of summary statistics per path, with the largest held exposure."""
    cap = f"{cfg.EXPOSURE_CAP:.1f}"
    targets, outcomes = group("Equal gross volatility", 4), group("Equal gross volatility", 7)
    for code, label in TRIO.items():
        r, s = record.loc[f"{code} equal risk"], statistics.loc[f"{code} equal risk"]
        targets.append([label, num(r.scale, 3), f"gross vol.\\ (\\%) {pct(r.target)}", pct(r.achieved)])
        outcomes.append([label, num(s.mean_exposure), num(s.max_exposure), pct(r.above_cap), pct(s.max_drawdown), pct(s.cost, 2), num(s.net_sharpe)])
    targets += group("Matched mean exposure", 4)
    outcomes += group("Matched mean exposure", 7)
    for code, label in TRIO.items():
        if code == "EF/HF":
            s = statistics.loc[code]
            targets.append([label, num(1.0, 3), "reference (unscaled)", num(s.mean_exposure)])
            share = "--"
        else:
            r, s = record.loc[f"{code} matched"], statistics.loc[f"{code} matched"]
            targets.append([label, num(r.scale, 3), f"mean exposure {num(r.target)}", num(r.achieved)])
            share = pct(r.above_cap)
        outcomes.append([label, num(s.mean_exposure), num(s.max_exposure), share, pct(s.max_drawdown), pct(s.cost, 2), num(s.net_sharpe)])
    constant = statistics.loc["CONST/HF"]
    books = {"EF/HF": "Fuzzy exposure (EF/HF)", "EV/HF": "Volatility scaling (EV/HF)",
             "CONST/HF": f"Constant exposure {num(constant.mean_exposure, 3)} (CONST/HF)"}
    one_book = [[label, num(statistics.at[code, "mean_exposure"], 3), pct(statistics.at[code, "gross_volatility"]),
                 num(statistics.at[code, "net_sharpe"]), pct(statistics.at[code, "max_drawdown"]), pct(statistics.at[code, "cost"], 2)]
                for code, label in books.items()]
    labels = {"R1": "Fuzzy scaled to raw momentum's gross risk, minus raw momentum",
              "R2": "Fuzzy minus conventional, both scaled to raw momentum's gross risk",
              "M1": "Fuzzy minus raw momentum scaled to the fuzzy mean exposure",
              "M2": "Fuzzy minus conventional scaled to the fuzzy mean exposure",
              "T1": "Fuzzy minus constant exposure, fuzzy-retention book"}
    diagnostic = [[label, num(contrasts.loc[(name, "sharpe"), "estimate"]), bracket(contrasts.loc[(name, "sharpe")]),
                   pct(contrasts.loc[(name, "max_drawdown"), "estimate"]), bracket(contrasts.loc[(name, "max_drawdown")], pct, 1)]
                  for name, label in labels.items()]
    interval = f"{cfg.CONFIDENCE}\\% interval"
    write("table_OA-C11", "OA-C.11", "tab:results_matching_detail", "Matching diagnostics and the constant-exposure reference.", [
        panel("Panel A1: scaling and constraints---targets", "LRLR", [0.30, 0.13, 0.40, 0.17], ["Policy", "Scale", "Target", "Achieved"], targets),
        panel("Panel A2: scaling and constraints---outcomes", "LRRRRRR", [0.28, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12],
              ["Policy", "Mean exp.", "Max.\\ exp.", f"Months $>${cap} (\\%)", "Max.\\ drawdown (\\%)", "Annual cost (\\%)", "Net Sharpe"], outcomes),
        panel("Panel B: one holding book, different exposure policies", "LRRRRR", [0.32, 0.13, 0.15, 0.12, 0.15, 0.13],
              ["Exposure policy", "Mean exposure", "Gross volatility (\\%)", "Net Sharpe", "Max.\\ drawdown (\\%)", "Annual cost (\\%)"], one_book),
        panel("Panel C: diagnostic contrasts", "LRRRR", [0.35, 0.12, 0.205, 0.12, 0.205],
              ["Comparison", "Net Sharpe difference", interval, "Max.\\ drawdown difference (pp)", interval], diagnostic)],
        f"{NET}, {SAMPLE}. Ex-post diagnostics, not executable strategies: exposure paths are "
        "frozen, scaled on formation dates by full-window constants, and the trading ledger is rerun; equal-risk "
        "paths are not re-capped. In the matched-mean-exposure block the fuzzy system is the unscaled reference. "
        "Panel B: the constant reference matches the fuzzy system's mean exposure only; volatility scaling has a "
        f"mean exposure of {num(statistics.at['EV/HF', 'mean_exposure'], 3)}, so this is not a three-way matched comparison. "
        f"Panel C: {BOOTSTRAP} Intervals are conditional on the built paths and the fixed matching constants; bootstrap "
        "drawdown paths splice historical blocks and do not reproduce a realized crisis sequence. A positive "
        "drawdown difference means the fuzzy system's loss is shallower. Descriptive; no significance stars.")


def table_oa_c4(grid: pd.DataFrame, break_even: pd.DataFrame) -> None:
    def rows(key: str, show, decimals: int) -> list:
        value = grid[key].unstack(0)
        return [[str(bps)] + [show(value.at[bps, code], decimals) for code in POLICIES]
                + [show(value.at[bps, "EF/HF"] - value.at[bps, code], decimals) for code in ("E0/H0", "EV/HB")]
                for bps in cfg.COST_GRID_SHOWN]

    header = ["Cost (bp)"] + list(POLICIES.values()) + ["Fuzzy minus raw", "Fuzzy minus vol.\\ scaling + buy/hold"]
    widths = [0.10, 0.14, 0.14, 0.17, 0.13, 0.14, 0.18]
    first, last, step = cfg.COST_GRID_BPS[0], cfg.COST_GRID_BPS[-1], cfg.COST_GRID_SHOWN[1] - cfg.COST_GRID_SHOWN[0]
    rate = break_even["rate"]
    write("table_OA-C4", "OA-C.4", "tab:results_cost_grid",
          f"Net mean returns and net Sharpe ratios at transaction costs from {first} to {last} basis points.", [
              panel("Panel A: annualized net mean return (\\%)", "RRRRRRR", widths, header, rows("net_mean", pct, 2)),
              panel("Panel B: net Sharpe ratio", "RRRRRRR", widths, header, rows("net_sharpe", num, 3))],
          f"12--1 industry momentum, {SAMPLE}, actual exposure. The net-capital ledger is run "
          f"separately at every rate from {first} to {last} basis points per dollar traded, in steps of one; rows are shown "
          f"every {('zero one two three four five').split()[step]}. Signals, "
          "holdings and exposure paths are unchanged, and nothing is re-optimized for the rate. The rows at "
          f"{', '.join(str(b) for b in cfg.COST_RATES_BPS[:-1])} and {cfg.COST_RATES_BPS[-1]} equal "
          "Table~\\ref{tab:results_cost_sensitivity}. Mean net returns are equal at "
          f"{rate[('EF/HF', 'E0/H0')]:.1f} basis points for the fuzzy system and raw momentum, at "
          f"{rate[('EF/HF', 'EV/H0')]:.1f} for the fuzzy system and volatility scaling, and at "
          f"{rate[('EV/HB', 'E0/H0')]:.1f} for volatility scaling plus buy/hold and raw momentum (bisection on a continuous "
          "rate). The fuzzy system's mean net return is below that of volatility scaling plus buy/hold at every rate examined. "
          "The rows are descriptive; no inference is attached.")


LEDGER = f"net of {cfg.COST_BPS} basis points on the net-capital ledger"


def design_label(change: dict) -> str:
    def knots(values) -> str:
        return "/".join(str(round(100 * q)) for q in values)

    if "vol_knots" in change:
        return f"Volatility knots {knots(change['vol_knots'])}"
    if "market_knots" in change:
        return f"Market knots {knots(change['market_knots'])}"
    if "output_high" in change:
        return f"High-volatility output {change['output_high']:g}"
    if "weak_market_rule" in change:
        return "No weak-market rule"
    if "zero_rank" in change:
        return f"Retention endpoint {change['zero_rank']}"
    return "Smooth retention grade" if change else "Baseline"


def design_names(rows: pd.DataFrame) -> list[str]:
    return [f"{name} {design_label(change)}" for name, change in rows["change"].items()]


def table_oa_c5(rows: pd.DataFrame, paths: dict) -> None:
    from src.inference import sharpe
    names = design_names(rows)
    outcomes = [[name, pct(r.net_mean, 2), pct(r.net_volatility, 2), num(r.net_sharpe, 3), num(r.mean_exposure), num(r.traded, 3),
                 pct(r.cost, 2), pct(r.max_drawdown)] for name, r in zip(names, rows.itertuples())]
    mechanisms = [[name, num(r.minus_raw, 3), num(r.minus_conventional, 3), num(r.graded_minus_crisp, 3),
                   f"{int(r.large_graded)} / {int(r.large_crisp)}", num(r.traded_graded_minus_crisp, 3), num(r.retention_gap_unit, 3),
                   num(r.retention_gap_common, 3)] for name, r in zip(names, rows.itertuples())]
    controller = [name for name, change in rows["change"].items() if change and not {"zero_rank", "smooth"} & set(change)]
    own = rows.loc[controller, "retention_gap_own_controller"]
    endpoints = sorted(change["zero_rank"] for change in rows["change"] if "zero_rank" in change)
    transitions = len(paths["EF/HF"]) - 1
    write("table_OA-C5", "OA-C.5", "tab:results_design_sensitivity", "Sensitivity of the fuzzy system to its design.", [
        panel("Panel A: outcomes of the fuzzy system under each specification", "LRRRRRRR", [0.31, 0.09, 0.09, 0.09, 0.10, 0.10, 0.09, 0.13],
              ["Specification", "Net mean (\\%)", "Net vol.\\ (\\%)", "Net Sharpe", "Mean exposure", "Dollars traded", "Cost (\\%)",
               "Max.\\ drawdown (\\%)"], outcomes),
        panel("Panel B: differences from the benchmarks and trading mechanisms", "LRRRRRRR", [0.25, 0.09, 0.12, 0.10, 0.11, 0.10, 0.12, 0.11],
              ["Specification", "Sharpe minus raw", "Sharpe minus vol.\\ scaling + buy/hold", "Graded minus crisp Sharpe",
               "Large changes, graded / crisp", "Traded, graded minus crisp", "Traded, retention minus buy/hold, unit exposure",
               "Same, common exposure path"], mechanisms)],
        f"12--1 industry momentum, {SAMPLE}, {LEDGER}. Each row changes one feature of the fuzzy system and keeps the rest at "
        f"the baseline; {rows.index[0]} is the system of the main text. Knots are expanding percentiles of the state's own "
        "history. Removing the weak-market rule leaves three rules and a divisor of one. The retention endpoint is the first "
        f"rank with zero grade ({cfg.ZERO_RANK} at baseline); the smooth grade is $3\\mu^2-2\\mu^3$. Both benchmarks are held "
        f"fixed in every row: raw momentum (net Sharpe {sharpe(paths['E0/H0']['net'].to_numpy()):.3f}) and volatility scaling "
        f"plus the rank-{cfg.HOLD_RANK} buy/hold range ({sharpe(paths['EV/HB']['net'].to_numpy()):.3f}). For endpoints "
        f"{endpoints[0]} and {endpoints[1]} that range is not the crisp counterpart of the row's grade. Panel B: Sharpe "
        "differences are the row's fuzzy system minus each benchmark, and its graded minus its crisp controller on the same "
        f"holdings; large changes are month-to-month exposure changes of at least {cfg.LARGE_CHANGE} among {transitions}, which "
        "is one step of the crisp controller in most rows (Table~\\ref{tab:results_exposure_changes}); traded differences are "
        "dollars per month. Retention comparisons use unit exposure and one common path: the fuzzy exposure of the raw book "
        f"under the baseline controller, the same series in every row. Rows {controller[0]} to {controller[-1]} change only the "
        "controller of the fuzzy-retention book, so they repeat the baseline in those two columns. With each row's own "
        f"controller on the raw book instead, the common-path gap in those rows lies between {own.min():.3f} and "
        f"{own.max():.3f}. The rows are descriptive: no inference is attached, and no row replaces the baseline.")


SAME_INFORMATION = {  # policy: label, market state, exposure bounds, exposure rule, retention
    "EV/HB": ("Vol. scaling + buy/hold", "No", "at most", "Inverse volatility", "Binary"),
    "EVB/HB": ("Bounded vol. scaling + buy/hold", "No", "range", "Inverse volatility", "Binary"),
    "EM/HB": ("Market-aware vol. scaling + buy/hold", "Yes", "range", "market-aware", "Binary"),
    "EC/HB": ("Crisp rules + buy/hold", "Yes", "range", "Crisp rule table", "Binary"),
    "EF/HB": ("Fuzzy exposure + buy/hold", "Yes", "range", "Fuzzy inference", "Binary"),
    "EM/HF": ("Market-aware vol. scaling + fuzzy retention", "Yes", "range", "market-aware", "Graded"),
    "EF/HF": ("Fuzzy system", "Yes", "range", "Fuzzy inference", "Graded")}
STEPS = {"M1": "Step 1: market state and bounds added to volatility scaling", "M2": "Step 2: fuzzy inference in place of that rule",
         "M3": "Step 3: graded in place of binary retention", "F2": "Sum of the three steps",
         "M4": "Like for like: the same information on both sides", "M5": "Against the crisp rule table with binary retention",
         "M6": "Exposure rule alone, on the fuzzy-retention book", "M7": "Bounds alone"}


def table_oa_c6(statistics: pd.DataFrame, differences: pd.DataFrame, pairs: dict, facts: dict) -> None:
    """`statistics`: summary statistics of each policy, with its count of large exposure changes."""
    floor, cap = f"{cfg.MARKET_AWARE_FLOOR:g}", f"{cfg.EXPOSURE_CAP:g}"
    bounds = {"at most": f"at most {cap}", "range": f"{floor} to {cap}"}
    rule = {"market-aware": "Inverse volatility, halved when the market is weak and volatility is high"}
    uses = [[label, market, bounds[bound], rule.get(exposure, exposure), retention]
            for label, market, bound, exposure, retention in SAME_INFORMATION.values()]
    outcomes = [[SAME_INFORMATION[code][0], pct(r.net_mean), pct(r.net_volatility), num(r.net_sharpe), num(r.mean_exposure), num(r.traded),
                 pct(r.max_drawdown), str(int(r.large_changes))] for code, r in statistics.loc[list(SAME_INFORMATION)].iterrows()]

    def lower(label: str) -> str:
        return label[0].lower() + label[1:]

    steps = [[STEPS[name], f"{SAME_INFORMATION[pairs[name][0]][0]} minus {lower(SAME_INFORMATION[pairs[name][1]][0])}",
              f"{num(r.estimate)} \\mbox{{{bracket(r)}}}"] for name, r in differences.loc[list(STEPS)].iterrows()]
    months = int(statistics.at["EF/HF", "months"])
    write("table_OA-C6", "OA-C.6", "tab:results_matched_benchmark", "Benchmarks with the same information as the fuzzy system.", [
        panel("Panel A: what each policy uses", "LLLLL", [0.31, 0.10, 0.14, 0.33, 0.12],
              ["Policy", "Market state", "Exposure bounds", "Exposure rule", "Retention"], uses),
        panel("Panel B: net outcomes", "LRRRRRRR", [0.28, 0.09, 0.09, 0.09, 0.11, 0.10, 0.13, 0.11],
              ["Policy", "Net mean (\\%)", "Net vol.\\ (\\%)", "Net Sharpe", "Mean exposure", "Dollars traded", "Max.\\ drawdown (\\%)",
               "Large changes"], outcomes),
        panel("Panel C: differences in net Sharpe ratio", "LLR", [0.36, 0.40, 0.24], ["Comparison", "Policies", "Difference"], steps)],
        f"12--1 industry momentum, {LEDGER}, {SAMPLE}. Every policy sizes exposure from its own book's volatility history. "
        "Market-aware volatility scaling multiplies the inverse-volatility exposure by one half when the market state is weak "
        "and volatility is high, both read as the crisp states of the fuzzy system's inputs and knots, and limits the result to "
        f"{floor} and {cap}; the cut is active in {facts['cut_months']} of {months} months on the buy/hold book. Volatility "
        f"scaling alone never falls below {facts['lowest_volatility_scaling']:.2f} in the sample. Large changes are monthly "
        f"exposure changes of at least {cfg.LARGE_CHANGE}. Panel C: differences of net Sharpe ratios with {cfg.CONFIDENCE}\\% "
        "percentile intervals from the paired circular block bootstrap of the study (six-month blocks, "
        f"{cfg.DRAWS:,} draws). The three steps sum to the difference tested in Table~\\ref{{tab:results_performance}}. The "
        "market-aware rule was defined after the main results were known; all rows are descriptive and none enters the Holm "
        "adjustment.")


def table_oa_c7(distribution: pd.DataFrame, rows: pd.DataFrame, crisp_sizes: pd.Series) -> None:
    """`distribution`: change statistics of four controllers on the fuzzy-retention book; `crisp_sizes`: months by size."""
    counts = [[label] + [str(int(r[key])) for key in ("none", "ge_025", "ge_050", "eq_050", "gt_050", "ge_075")]
              for label, r in distribution.iterrows()]
    sizes = [[label] + [num(r[key], 3) for key in ("median", "p90", "p95", "mean", "rms")] + [num(r["largest"], 2)]
             for label, r in distribution.iterrows()]
    design = [[name, f"{r.ge_050_graded} / {r.ge_050_crisp}", f"{r.gt_050_graded} / {r.gt_050_crisp}",
               f"{r.ge_075_graded} / {r.ge_075_crisp}", f"{num(r.rms_graded, 3)} / {num(r.rms_crisp, 3)}"]
              for name, r in zip(design_names(rows), rows.itertuples())]
    parts = [f"{months} of {size:.2f}" for size, months in crisp_sizes.items() if size > 0]
    levels = sorted({(cfg.OUTPUT_HIGH + cfg.OUTPUT_WEAK_HIGH) / 2, cfg.OUTPUT_HIGH, cfg.OUTPUT_MEDIUM, cfg.OUTPUT_LOW})
    outputs = {name: change["output_high"] for name, change in rows["change"].items() if "output_high" in change}
    names, steps = list(outputs), [f"{cfg.OUTPUT_MEDIUM - value:g}" for value in outputs.values()]
    transitions = int(distribution["none"].iloc[0] + (distribution["transitions"].iloc[0] - distribution["none"].iloc[0]))
    write("table_OA-C7", "OA-C.7", "tab:results_exposure_changes", "Distribution of monthly exposure changes.", [
        panel("Panel A: number of months by size of the change", "LRRRRRR", [0.40, 0.12, 0.10, 0.10, 0.09, 0.09, 0.10],
              ["Controller", "No change", "$\\geq$0.25", "$\\geq$0.50", "$=$0.50", "$>$0.50", "$\\geq$0.75"], counts),
        panel("Panel B: size of the change", "LRRRRRR", [0.40, 0.10, 0.10, 0.10, 0.10, 0.11, 0.09],
              ["Controller", "Median", "90th pct.", "95th pct.", "Mean abs.", "Root mean sq.", "Largest"], sizes),
        panel("Panel C: design rows, graded / crisp", "LRRRR", [0.40, 0.14, 0.14, 0.14, 0.18],
              ["Specification", "$\\geq$0.50", "$>$0.50", "$\\geq$0.75", "Root mean sq."], design)],
        f"Absolute month-to-month changes of held exposure over the {transitions} adjacent months of {cfg.SAMPLE_START} to "
        f"{cfg.SAMPLE_END}, on the fuzzy-retention book. The crisp exposure takes only the values "
        f"{', '.join(str(v) for v in levels[:-1])} and {levels[-1]}, so a threshold of {cfg.LARGE_CHANGE} equals one step "
        f"between adjacent values: its nonzero changes are {', '.join(parts[:-1])} and {parts[-1]}. Counts at 0.25, 0.50 and "
        "0.75 are inclusive; the strict count excludes changes equal to 0.50. Panel C: graded / crisp exposure in each design "
        "row of Table~\\ref{tab:results_design_sensitivity}, on that row's fuzzy-retention book; in rows "
        f"{names[0]} and {names[1]} the step between medium and high volatility is {steps[0]} and {steps[1]}. The market-aware "
        "rule is that of Table~\\ref{tab:results_matched_benchmark}. The rows are descriptive.")


def table_oa_c8(periods: pd.DataFrame, details: pd.DataFrame, without: dict, tests: pd.DataFrame) -> None:
    """`periods` and `tests` are the period and full-sample comparisons of the article's tables."""
    names = {period: f"{period} ({r['first']} to {r['last']})" for period, r in periods.iterrows()}

    def gap(test: dict) -> str:
        return f"{num(test['estimate'])}\\newline\\mbox{{{bracket(test)}}}"

    def trio(period: str, key: str) -> str:
        return " / ".join(pct(details.at[period, f"{key} {code}"]) for code in ("E0/H0", "EV/HB", "EF/HF"))

    ratios = [[names[p]] + [num(details.at[p, f"sharpe {code}"]) for code in POLICIES] + [gap(periods.at[p, "E0/H0"]), gap(periods.at[p, "EV/HB"])]
              for p in names]
    outcomes = [[names[p], trio(p, "mean"), trio(p, "volatility"), trio(p, "drawdown")] for p in names]
    mechanisms = [[names[p], f"{int(periods.at[p, 'large_graded'])} / {int(periods.at[p, 'large_crisp'])}",
                   num(details.at[p, "traded_graded_minus_crisp"], 3), num(details.at[p, "graded_minus_crisp"], 3),
                   num(details.at[p, "retention_gap_unit"], 3), num(periods.at[p, "retention_traded_gap"], 3),
                   pct(details.at[p, "net_mean_gap_common"], 2)] for p in names]
    months = [len(pd.period_range(first, last, freq="M")) for first, last in cfg.PERIODS.values()]
    blocks = -(-months[0] // cfg.BLOCK_MONTHS)
    influence = pd.Period(cfg.INFLUENCE_MONTH, "M")
    period = next(p for p, r in periods.iterrows() if pd.Period(r["first"], "M") <= influence <= pd.Period(r["last"], "M"))
    write("table_OA-C8", "OA-C.8", "tab:results_period_stability", "Stability of the comparisons over three equal periods.", [
        panel("Panel A: net Sharpe ratios and differences", "LRRRRRR", [0.22, 0.09, 0.10, 0.13, 0.09, 0.185, 0.185],
              ["Period", "Raw", "Vol.\\ scaling", "Vol.\\ scaling + buy/hold", "Fuzzy", "Fuzzy minus raw",
               "Fuzzy minus vol.\\ scaling + buy/hold"], ratios),
        panel("Panel B: net mean, net volatility and local maximum drawdown (\\%)", "LRRR", [0.28, 0.22, 0.22, 0.28],
              ["Period", "Net mean", "Net volatility", "Local maximum drawdown"], outcomes),
        panel("Panel C: trading mechanisms", "LRRRRRR", [0.24, 0.13, 0.12, 0.12, 0.14, 0.12, 0.13],
              ["Period", "Large changes, graded / crisp", "Traded, graded minus crisp", "Graded minus crisp Sharpe",
               "Traded, retention minus buy/hold, unit exposure", "Same, common exposure path", "Net mean, same path"], mechanisms)],
        f"12--1 industry momentum, {LEDGER}. The {sum(months)} holding months are "
        f"split into three consecutive periods of {months[0]} months; the boundaries follow from the observation count. "
        "The periods are slices of the continuous histories: holdings, earlier fees, "
        "expanding state histories and controller states are carried across the boundaries and nothing is restarted. Only the "
        "wealth index is rebased to one at the start of each period for the local maximum drawdown. Panel A: bracketed values "
        f"are {cfg.CONFIDENCE}\\% percentile intervals from a paired circular block bootstrap within the period ({blocks} "
        f"six-month blocks, {cfg.DRAWS:,} draws). They are descriptive; the only tests are the two full-sample comparisons of "
        f"Table~\\ref{{tab:results_performance}}, where the differences are {tests.at['E0/H0', 'estimate']:.2f} and "
        f"{tests.at['EV/HB', 'estimate']:.2f}. Without {influence.strftime('%B %Y')} the {period.lower()}-period differences are "
        f"{without['E0/H0']:.2f} and {num(without['EV/HB'])} (influence check; the holdings history is unchanged). Panel B: each "
        "cell lists raw momentum, volatility scaling plus buy/hold and the fuzzy system, in that order. Panel C: graded against "
        "crisp exposure on the fuzzy-retention book, with large changes counted among "
        f"{int(details['transitions'].iloc[0])} monthly changes per period; graded retention against the buy/hold range at unit "
        "exposure and under the fuzzy exposure path of the raw book, in dollars per month, and their net-mean difference in "
        "percentage points per year. Sharpe ratios of the periods are not averaged.")


def table_oa_c10(trades: dict, categories: tuple) -> None:
    by_category, by_side, ledger = trades["categories"], trades["sides"], trades["ledger"]
    names = list(ledger)
    paths = list(dict.fromkeys(name for name, _ in names))
    common, unit = paths
    counts = [[c] + [f"{int(by_category.at[(common, book, c), key]):,}" for key in ("position_months", "spells") for book in ("graded", "buy/hold")]
              for c in categories]

    def traded(path: str) -> list:
        rows = [[c] + [num(by_category.at[(path, book, c), key], 3) for key in ("cut", "added", "total") for book in ("graded", "buy/hold")]
                + [num(by_category.at[(path, "graded", c), "total"] - by_category.at[(path, "buy/hold", c), "total"], 3)] for c in categories]
        sums = [num(by_category.loc[[(path, book, c) for c in categories], key].sum(), 3)
                for key in ("cut", "added") for book in ("graded", "buy/hold")]
        totals = [ledger[(path, "graded")], ledger[(path, "buy/hold")]]
        return rows + [["All trades (ledger total)"] + sums + [num(totals[0], 3), num(totals[1], 3), num(totals[0] - totals[1], 3)]]

    sides = [[f"{path}, {side} side", num(by_side[(path, side, "graded")], 3), num(by_side[(path, side, "buy/hold")], 3),
              num(by_side[(path, side, "graded")] - by_side[(path, side, "buy/hold")], 3)] for path in paths for side in ("long", "short")]
    returns = [[path, num(r.traded, 3), pct(r.gross_mean, 2), pct(r.cost, 2), pct(r.net_mean, 2)] for path, r in trades["returns"].iterrows()]
    header = ["Rank category", "Cut, graded", "Cut, buy\\slash hold", "Added, graded", "Added, buy\\slash hold", "Total, graded",
              "Total, buy\\slash hold", "Total, diff."]
    widths = [0.335] + [0.095] * 7
    entry, hold, zero = cfg.ENTRY_RANK, cfg.HOLD_RANK, cfg.ZERO_RANK
    months = len(pd.period_range(cfg.SAMPLE_START, cfg.SAMPLE_END, freq="M"))
    write("table_OA-C10", "OA-C.10", "tab:results_retention_trades",
          "Executed trades of graded retention and of the buy/hold range, by rank category.", [
              panel("Panel A: observations (the same on both exposure paths)", "LRRRR", [0.44, 0.14, 0.14, 0.14, 0.14],
                    ["Rank category at the formation date", "Months, graded", "Months, buy/hold", "Spells, graded", "Spells, buy/hold"], counts),
              panel("Panel B: dollars traded a month under the common exposure path", "LRRRRRRR", widths, header, traded(common)),
              panel("Panel C: dollars traded a month at unit exposure", "LRRRRRRR", widths, header, traded(unit)),
              panel("Panel D: dollars traded a month by side", "LRRR", [0.49, 0.17, 0.17, 0.17],
                    ["Exposure path and side", "Graded", "Buy/hold", "Difference"], sides),
              panel("Panel E: return differences of the two retention comparisons", "LRRRR", [0.36, 0.16, 0.16, 0.16, 0.16],
                    ["Exposure path", "Dollars traded", "Gross mean", "Paid cost", "Net mean"], returns)],
          f"12--1 industry momentum, {LEDGER}, {SAMPLE} ({months} months). Dollars are per month and per dollar of capital, "
          "averaged over all months. Each traded position is assigned to one category by its side-specific rank at the formation "
          f"date, both sides pooled except in Panel D. The buy/hold range retains an incumbent through rank {hold}; the retention "
          f"grade is positive through rank {zero - 1} and zero from rank {zero}. A first month is the first formation date after "
          f"the industry left the entry set; a repeated month follows another month at ranks {entry + 1} to {zero - 1}. Positions "
          f"at rank {zero} or worse are classified by the previous month's rank: directly from the entry set, a first-month "
          f"liquidation, or from ranks {entry + 1} to {zero - 1}. Months are position-months: one industry on one side at one "
          "formation date. Cut and added are reductions and increases of the absolute position, so covering part of a short "
          "position is a cut. A spell is a run of consecutive months of one industry on one side in one category. The categories "
          "are exhaustive: in every month they sum to the ledger's dollars traded, and the last row of Panels B and C equals the "
          "totals of Table~\\ref{tab:results_components}. The common exposure path is the raw book's fuzzy exposure path applied "
          "to both holding rules. Panel E: graded retention minus the buy/hold range; means and cost in annual percentage points; "
          "net mean = gross mean $-$ paid cost. The table describes executed trades and is not a counterfactual.")
