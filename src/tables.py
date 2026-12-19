"""Tables 1 to 5 and Table A.1 as self-contained LaTeX (packages: booktabs, array).

Numbers are rounded here and nowhere else. Returns, volatilities, costs and drawdowns are printed
in percent; drawdowns and worst months keep their sign.
"""

import pandas as pd

from src import settings as cfg

POLICIES = {"E0/H0": "Raw momentum", "EV/H0": "Volatility scaling",
            "EV/HB": r"Vol.\ scaling + buy/hold", "EF/HF": "Fuzzy system"}
COMPARISONS = {"E0/H0": "Fuzzy minus raw momentum", "EV/HB": r"Fuzzy minus vol.\ scaling + buy/hold"}
SAMPLE = f"holding months {cfg.SAMPLE_START} to {cfg.SAMPLE_END}"


def num(value: float, decimals: int = 2) -> str:
    text = f"{value:.{decimals}f}"
    if text.startswith("-") and float(text) == 0:
        text = text[1:]
    return text.replace("-", "$-$")


def pct(value: float, decimals: int = 1) -> str:
    return num(100 * value, decimals)


def p_value(p: float) -> str:
    if p < 0.001:
        return "$<$0.001"
    return f"{p:.3f}" if float(f"{p:.2f}") == 0 else f"{p:.2f}"


def interval(test: dict) -> str:
    return f"[{num(test['lower'])}, {num(test['upper'])}]"


def plain(x: float) -> str:
    return f"{x:g}"


def panel(title: str, align: str, widths: list[float], header: list[str], rows: list[list[str]]) -> list[str]:
    """One panel: columns are fixed fractions of the line width, `align` holds L or R per column."""
    side = {"L": "raggedright", "R": "raggedleft"}
    usable = rf"\dimexpr\linewidth-{4 * (len(header) - 1)}pt\relax"
    columns = "".join(rf">{{\{side[a]}\arraybackslash}}p{{{w:.4f}{usable}}}" for a, w in zip(align, widths))
    lines = [rf"\textbf{{{title}}}\par\vspace{{3pt}}"] if title else []
    lines += [rf"\begin{{tabular}}{{@{{}}{columns}@{{}}}}", r"\toprule",
              " & ".join(rf"\raggedright\arraybackslash {h}" for h in header) + r" \\", r"\midrule"]
    lines += [" & ".join(row) + r" \\" for row in rows]
    lines += [r"\bottomrule", r"\end{tabular}"]
    return lines


def write(name: str, number: str, label: str, caption: str, panels: list[list[str]], notes: str) -> None:
    lines = [f"% Table {number}. Requires the booktabs and array packages.",
             r"\begin{table}[htbp]", r"\fontsize{8}{9.5}\selectfont", r"\setlength{\tabcolsep}{2pt}",
             r"\renewcommand{\arraystretch}{1.06}", r"\raggedright",
             rf"\caption{{{caption}}}", rf"\label{{{label}}}"]
    for i, body in enumerate(panels):
        lines += ([r"\par\medskip"] if i else []) + body
    lines += [r"\par\vspace{2pt}", rf"{{\fontsize{{7}}{{8.5}}\selectfont \textit{{Notes.}} {notes}\par}}", r"\end{table}", ""]
    (cfg.TABLE_DIR / f"{name}.tex").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def table_1() -> None:
    entry, hold, cap = cfg.ENTRY_RANK, cfg.HOLD_RANK, plain(cfg.EXPOSURE_CAP)
    rebuilt = f"Top/bottom {entry} rebuilt each month"
    floor = plain((cfg.OUTPUT_HIGH + cfg.OUTPUT_WEAK_HIGH) / 2)   # both high-volatility rules fire fully
    policies = [
        [r"Raw momentum\newline E0/H0", rf"{rebuilt}\newline \textit{{Volatility:}} none", r"$e_t=1$\newline Baseline"],
        [r"Volatility scaling\newline EV/H0", rf"{rebuilt}\newline \textit{{Volatility:}} own unscaled H0 book",
         rf"Eq.~(\ref{{eq:method_vol_scaling}}), cap {cap}\newline Exposure management alone"],
        [r"Vol.\ scaling + buy/hold\newline EV/HB",
         rf"Enter at rank $\leq${entry}, keep while rank $\leq${hold}\newline \textit{{Volatility:}} own unscaled HB book",
         rf"Eq.~(\ref{{eq:method_vol_scaling}}), cap {cap}\newline Complete conventional management"],
        [r"Fuzzy system\newline EF/HF",
         r"Recursive fuzzy retention, Eq.~(\ref{eq:method_retention})\newline \textit{Volatility:} own unscaled HF book",
         r"Eq.~(\ref{eq:method_fuzzy_exposure})\newline Complete fuzzy management"],
    ]
    rules = [["Low volatility", "$L_t$", plain(cfg.OUTPUT_LOW)],
             ["Medium volatility", "$M_t$", plain(cfg.OUTPUT_MEDIUM)],
             ["High volatility", "$H_t$", plain(cfg.OUTPUT_HIGH)],
             ["Weak market and high volatility", "$B_tH_t$", plain(cfg.OUTPUT_WEAK_HIGH)]]
    write("table_1", "1", "tab:method_policies", "Portfolio-management policies and the fuzzy exposure rules.", [
        panel("Panel A: the four main policies", "LLL", [0.23, 0.40, 0.37],
              ["Policy and code", "Holding rule and volatility input", "Exposure rule and purpose"], policies),
        panel("Panel B: the four exposure rules", "LLR", [0.54, 0.23, 0.23],
              ["Condition", "Firing weight", "Singleton output"], rules)],
        "E0 is unit exposure; EF, EV and EC are fuzzy, volatility-scaled and crisp exposure; H0, HF and HB are the "
        "raw, fuzzy-retained and buy/hold holding books. Exposure one means one dollar long and one dollar short "
        "per dollar of capital. Panel B: product firing weights; the four outputs are averaged with weights "
        f"proportional to the firing weights, so the last rule lowers exposure towards {floor} but never forces it "
        "to zero. The crisp (EC) and constant-exposure arms are diagnostics (Appendix Table~\\ref{tab:method_comparisons}). Costs "
        f"({cfg.COST_BPS} basis points per dollar traded) and the holding months are common to the four policies.")


def table_2(stats: pd.DataFrame, tests: pd.DataFrame) -> None:
    rows = [("Annual gross mean return (\\%)", "gross_mean", pct, 1), ("Annual net mean return (\\%)", "net_mean", pct, 1),
            ("Annual net volatility (\\%)", "net_volatility", pct, 1), ("Net Sharpe ratio", "net_sharpe", num, 2),
            ("Mean exposure", "mean_exposure", num, 2), ("Dollars traded per month", "traded", num, 2),
            ("Annual paid cost (\\%)", "cost", pct, 2)]
    outcomes = [[label] + [show(stats.loc[key, code], d) for code in POLICIES] for label, key, show, d in rows]
    inference = [[label, num(tests.loc[code, "estimate"]), interval(tests.loc[code]),
                  p_value(tests.loc[code, "p_value"]), p_value(tests.loc[code, "holm"])]
                 for code, label in COMPARISONS.items()]
    decomposition = [[label] + [pct(stats.loc[key, "EF/HF"] - stats.loc[key, code], 2)
                                for key in ("gross_mean", "cost", "net_mean")] for code, label in COMPARISONS.items()]
    write("table_2", "2", "tab:results_performance", "Performance of industry momentum under alternative management policies.", [
        panel("Panel A: policy outcomes", "LRRRR", [0.34, 0.15, 0.15, 0.20, 0.16],
              ["Statistic", *POLICIES.values()], outcomes),
        panel("Panel B: headline inference", "LRRRR", [0.35, 0.16, 0.23, 0.14, 0.12],
              ["Comparison", "Net Sharpe difference", f"{cfg.CONFIDENCE}\\% interval", "Two-sided $p$", "Holm $p$"], inference),
        panel("Panel C: arithmetic decomposition (percentage points per year)", "LRRR", [0.49, 0.17, 0.17, 0.17],
              ["Comparison", "Gross mean", "Cost", "Net mean"], decomposition)],
        f"12--1 industry momentum, {cfg.N_INDUSTRIES} industries, {SAMPLE} ({int(stats.loc['months', 'EF/HF'])} months), "
        f"{cfg.COST_BPS} basis points per dollar traded for every policy. Means are arithmetic (12 $\\times$ monthly mean); "
        "volatility is $\\sqrt{12}$ $\\times$ the monthly standard deviation. The Sharpe ratio uses the self-financing "
        "long-short payoff with no further risk-free subtraction. Dollars traded is the full traded notional per dollar "
        f"of capital, not half-turnover. Panel B: Paired circular block bootstrap, {cfg.BLOCK_MONTHS}-month blocks, "
        f"{cfg.DRAWS:,} draws (seed {cfg.SEED}), months resampled jointly for both arms; {cfg.CONFIDENCE}\\% percentile "
        "intervals. The Holm adjustment covers these two comparisons. Panel C: fuzzy minus comparator; "
        "net = gross $-$ cost, and a negative cost difference is a saving.")


def table_3(stats: pd.DataFrame) -> None:
    actual = [[label, pct(stats.loc["max_drawdown", code]), pct(stats.loc["worst_month", code]),
               pct(stats.loc["deep_drawdown_share", code])] for code, label in POLICIES.items()]
    matched = [[POLICIES[label], num(stats.loc["mean_exposure", code]), pct(stats.loc["gross_volatility", code]),
                pct(stats.loc["max_drawdown", code]), pct(stats.loc["worst_month", code])]
               for label, code in (("E0/H0", "E0/H0 matched"), ("EF/HF", "EF/HF"), ("EV/HB", "EV/HB matched"))]
    deep = f"{100 * cfg.DEEP_DRAWDOWN:.0f}"
    write("table_3", "3", "tab:results_downside", "Downside outcomes at actual exposure and at matched mean exposure.", [
        panel("Panel A: actual exposure", "LRRR", [0.34, 0.22, 0.19, 0.25],
              ["Policy", "Maximum drawdown (\\%)", "Worst month (\\%)", f"Months $\\geq${deep}\\% below peak (\\%)"], actual),
        panel("Panel B: matched mean exposure", "LRRRR", [0.32, 0.16, 0.17, 0.19, 0.16],
              ["Policy", "Mean exposure", "Gross volatility (\\%)", "Maximum drawdown (\\%)", "Worst month (\\%)"], matched)],
        f"Net of {cfg.COST_BPS} basis points, {SAMPLE}. Drawdowns are measured on compounded net wealth with the running "
        "peak initialized at one; drawdowns and worst months are signed. The last column of Panel A is a share of months, "
        "not an episode count. Panel B is an ex-post diagnostic, not an executable strategy: raw and conventional exposure "
        "paths are scaled by a full-window constant down to the fuzzy system's mean exposure, the fuzzy path is left "
        "unchanged, and the trading ledger is rerun; gross volatility is an outcome there. The same comparison at equal "
        "gross volatility is in Table~\\ref{tab:results_matching_detail}. No significance tests.")


def table_4(stats: pd.DataFrame, changes: pd.DataFrame) -> None:
    controllers = {"EF/HF": "Graded exposure (EF/HF)", "EC/HF": "Crisp exposure (EC/HF)",
                   "EV/HF": "Volatility scaling (EV/HF)"}
    exposure = [[label, num(stats.loc["mean_exposure", code]), num(changes.loc["mean_change", code], 3),
                 f"{int(changes.loc['large_changes', code])} of {int(changes.loc['transitions', code])}"]
                for code, label in controllers.items()]
    trading = [[label, num(stats.loc["traded", code]), pct(stats.loc["cost", code], 2), num(stats.loc["net_sharpe", code])]
               for code, label in controllers.items()]
    holding = [[treatment, rule, num(stats.loc["mean_exposure", code]), num(stats.loc["traded", code]),
                pct(stats.loc["cost", code], 2), num(stats.loc["net_sharpe", code])]
               for code, treatment, rule in (("E0/HF", "Unit exposure", "Fuzzy retention"),
                                             ("E0/HB", "Unit exposure", "Buy/hold range"),
                                             ("EF(H0)/HF", "Common fuzzy path", "Fuzzy retention"),
                                             ("EF(H0)/HB", "Common fuzzy path", "Buy/hold range"))]
    write("table_4", "4", "tab:results_components", "Exposure adjustments, trading and performance in the component comparisons.", [
        panel("Panel A1: controllers on the same fuzzy-retention book---exposure", "LRRL", [0.38, 0.18, 0.20, 0.24],
              ["Controller", "Mean exposure", "Mean $|\\Delta e|$", f"Changes $\\geq${plain(cfg.LARGE_CHANGE)}"], exposure),
        panel("Panel A2: controllers on the same fuzzy-retention book---trading and performance", "LRRR",
              [0.40, 0.20, 0.20, 0.20], ["Controller", "Dollars traded", "Annual cost (\\%)", "Net Sharpe"], trading),
        panel("Panel B: holding rules at fixed exposure", "LLRRRR", [0.22, 0.23, 0.14, 0.14, 0.14, 0.13],
              ["Exposure treatment", "Holding rule", "Mean exposure", "Dollars traded", "Annual cost (\\%)", "Net Sharpe"],
              holding)],
        f"Net of {cfg.COST_BPS} basis points, {SAMPLE}. Exposure changes are month-to-month changes of held exposure over "
        "adjacent valid months. Dollars traded is the executed notional per month per dollar of capital (trading ledger), "
        "not the change in target weights. Panel A applies each controller to the same holding book; its mean exposures "
        "need not match. In Panel B the common path is the hard-selection book's fuzzy exposure path, applied to both "
        "holding rules. The net Sharpe contrasts of these comparisons, with their intervals, are in Table~\\ref{tab:results_component_contrasts}; they "
        "are descriptive.")


def table_5(periods: pd.DataFrame, designs: list[tuple[str, list[dict]]], baseline: dict) -> None:
    def gap(test: dict) -> str:
        return rf"{num(test['estimate'])} \mbox{{{interval(test)}}}"

    def jumps(row: dict) -> str:
        return f"{int(row['large_graded'])} / {int(row['large_crisp'])}"

    stability = [[f"{name} ({row['first']} to {row['last']})", gap(row["E0/H0"]), gap(row["EV/HB"]), jumps(row),
                  num(row["retention_traded_gap"], 3)] for name, row in periods.iterrows()]
    sensitivity = [[label, "; ".join(num(r["E0/H0"]) for r in rows), "; ".join(num(r["EV/HB"]) for r in rows),
                    "; ".join(jumps(r) for r in rows)] for label, rows in designs]
    months = len(pd.period_range(*cfg.PERIODS["Early"], freq="M"))
    write("table_5", "5", "tab:results_stability", "Stability over time and sensitivity to the fuzzy design.", [
        panel("Panel A: three equal periods", "LRRRR", [0.24, 0.245, 0.245, 0.12, 0.15],
              ["Period", "Fuzzy minus raw", r"Fuzzy minus vol.\ scaling + buy/hold", "Large changes, graded / crisp",
               "Retention minus buy/hold, traded"], stability),
        panel("Panel B: design alternatives", "LRRR", [0.37, 0.19, 0.22, 0.22],
              ["Feature changed", "Fuzzy minus raw", r"Fuzzy minus vol.\ scaling + buy/hold",
               "Large changes, graded / crisp"], sensitivity)],
        f"Net of {cfg.COST_BPS} basis points. Differences are net Sharpe ratios of the fuzzy system minus raw momentum and "
        f"minus volatility scaling plus buy/hold, both held fixed. Panel A: periods of {months} months sliced from the "
        f"continuous histories; brackets are descriptive {cfg.CONFIDENCE}\\% bootstrap intervals, not tests. Large changes "
        f"are monthly exposure changes of at least {plain(cfg.LARGE_CHANGE)}, one step of the crisp controller "
        "(Table~\\ref{tab:results_exposure_changes}); the last column is graded retention minus the buy/hold range under a common exposure path, in "
        "dollars traded per month. Panel B: each alternative changes one feature of the baseline "
        f"({num(baseline['E0/H0'])}, {num(baseline['EV/HB'])}, {jumps(baseline)}); a semicolon separates two alternatives. "
        "Full results: Tables~\\ref{tab:results_period_stability} and~\\ref{tab:results_design_sensitivity}.")


def table_a1(example: pd.DataFrame) -> None:
    steps = ["Opening from cash", "First rebalance"]
    rows = [[step] + [num(v, 6) for v in row] for step, row in zip(steps, example.to_numpy())]
    write("table_A1", "A.1", "tab:method_ledger_net_example", "Illustrative net-capital ledger with unchanged prices.", [
        panel("", "LRRRRRR", [0.19] + [0.135] * 6,
              ["Step", "Wealth before trade $W$ (\\$)", "Carried long position", "Dollars traded $T$", "Fee (\\$)",
               "Wealth after fee (\\$)", "$T$ under gross sizing"], rows)],
        "Illustrative inputs chosen for exposition, not data. One dollar of capital, one industry held long and one "
        f"short, exposure of one on both dates, unchanged prices and {cfg.COST_BPS} basis points per dollar traded. Target "
        "positions are $+1$ and $-1$ per dollar of pretrade wealth on both dates; the carried short position mirrors the "
        "long one; carried positions and dollars traded are stated per dollar of pretrade wealth, fees and wealth in "
        "dollars. The opening trade buys one dollar and sells short one dollar. Its fee leaves the account, so the "
        "unchanged positions exceed the targets per dollar of remaining wealth and restoring them requires a trade. The "
        "last column applies gross sizing to the same inputs, replacing $D_t$ in equation (\\ref{eq:method_carry}) by "
        "$G_t=1+r^g_t$: that capital factor does not include the fee, so no trade is recorded on the second date. The "
        "numbers are produced by a dollar account with explicit holdings, cash and fees and agree with the recurrence.")
