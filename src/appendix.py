"""Calculations of the online appendix that the article's tables and figures do not need."""

import numpy as np
import pandas as pd

from src import data
from src import settings as cfg
from src.data import Inputs

ANNUAL = cfg.MONTHS_PER_YEAR


def industry_coverage(inputs: Inputs) -> tuple[pd.DataFrame, dict]:
    """History and return statistics of each industry, and the facts quoted in the notes of Table OA-A.1.

    Three objects are kept apart: missing codes of the provider inside the panel, valid returns that
    the usable-history rule removes because a later day is missing, and their sum, the days that are
    unavailable in the usable panel.
    """
    raw = data.raw_industry_table()
    panel = raw.loc[cfg.PANEL_START:]
    usable = inputs.daily_returns.notna()
    excluded = panel.notna() & ~usable
    monthly = inputs.forward_returns.set_axis(pd.PeriodIndex(inputs.holding_month)).loc[cfg.SAMPLE_START:cfg.SAMPLE_END]
    table = data.industry_names(raw.columns)
    table["first_observed"] = raw.apply(pd.Series.first_valid_index)
    table["first_usable"] = usable.idxmax()
    table["raw_missing"] = panel.isna().sum()
    table["excluded_valid"] = excluded.sum()
    table["valid_months"] = monthly.notna().sum()
    table["mean"] = ANNUAL * monthly.mean()
    table["volatility"] = np.sqrt(ANNUAL) * monthly.std(ddof=1)
    if not (table["raw_missing"] + table["excluded_valid"]).equals((~usable).sum()):
        raise ArithmeticError("unavailable days are not the raw missing days plus the excluded valid days")

    gaps = []                       # industries with a missing day after their first return inside the panel
    for industry in table.index[table["excluded_valid"] > 0]:
        missing = panel[industry].isna()
        removed = excluded.index[excluded[industry]]
        gaps.append({"industry": industry, "first_observed": table.at[industry, "first_observed"],
                     "later_missing": int(missing.loc[panel[industry].first_valid_index():].sum()),
                     "last_missing": missing.index[missing].max(), "first_usable": table.at[industry, "first_usable"],
                     "excluded": int(table.at[industry, "excluded_valid"]),
                     "first_excluded": removed.min(), "last_excluded": removed.max()})
    month = inputs.daily_returns.index.to_period("M")
    facts = {"raw_first_day": raw.index[0], "panel_first_day": panel.index[0], "panel_last_day": panel.index[-1],
             "panel_days": len(panel), "gaps": gaps,
             "usable_industries": usable.groupby(month).any().sum(axis=1)}       # by calendar month of the panel
    return table, facts


def first_dates(inputs: Inputs, books: dict, exposure: dict) -> dict:
    """First month of each state history and of the exposure, common to the three holding books."""
    from src import portfolio
    volatility = {book.volatility.first_valid_index() for book in books.values()}
    defined = {frame[rule].first_valid_index() for frame in exposure.values() for rule in ("EF", "EC", "EV")}
    levels = data.month_end_levels(inputs.daily_returns)
    covered = (levels / levels.shift(cfg.COVERAGE_MONTHS)).dropna().index[0]
    if len(volatility) != 1 or len(defined) != 1 or covered != pd.Timestamp(cfg.FIRST_FORMATION):
        raise ArithmeticError("the books start on different dates, or the first formation date is not the first "
                              "month-end with the stated history of every industry")
    return {"market": portfolio.market_state(inputs).first_valid_index().to_period("M"),
            "volatility": volatility.pop().to_period("M"), "exposure": defined.pop().to_period("M")}


def ledger_example() -> pd.DataFrame:
    """One month of trading with unequal leg returns, exposure one and unchanged target weights.

    The ledger trade restores the targets per dollar of grown capital. The within-leg calculation
    renormalises each leg on its own and so misses the trade between the legs.
    """
    from src import portfolio
    rows = [(leg, name, sign * weight, r) for leg, sign in (("long", 1.0), ("short", -1.0))
            for name, (weight, r) in cfg.EXAMPLE_LEGS[leg].items()]
    table = pd.DataFrame(rows, columns=["leg", "position", "target", "return"])
    table["carried"] = portfolio.carry(table["target"].to_numpy(), table["return"].to_numpy(), fee=0.0)
    table["trade"] = (table["target"] - table["carried"]).abs()
    weight = table["target"].abs()
    leg_growth = (weight * (1.0 + table["return"])).groupby(table["leg"]).transform("sum")
    table["drifted"] = weight * (1.0 + table["return"]) / leg_growth
    table["within_leg_trade"] = (weight - table["drifted"]).abs()
    targets = np.tile(table["target"].to_numpy(), (2, 1))
    returns = np.vstack([table["return"].to_numpy(), np.zeros(len(table))])
    if abs(portfolio.dollars_traded(targets, returns, cost_rate=0.0)[1] - table["trade"].sum()) > 1e-12:
        raise ArithmeticError("the position-by-position trades do not sum to the ledger's dollars traded")
    return table


def capital_conventions(inputs: Inputs, books: dict, rules: dict, policies: tuple) -> pd.DataFrame:
    """Each policy at every cost rate under net capital and under gross sizing (a cost overlay)."""
    from src import inference, portfolio
    rows = {}
    for bps in cfg.COST_RATES_BPS:
        for code in policies:
            book, e = rules[code]
            for convention, net_sizing in (("net capital", True), ("gross sizing", False)):
                path = portfolio.policy_path(books[book], e, inputs, bps, net_sizing)
                rows[(bps, code, convention)] = inference.summary(path, bps)
    return pd.DataFrame(rows).T


# ---- Run-level results ---------------------------------------------------------------------------

MAIN = ("E0/H0", "EV/H0", "EV/HB", "EF/HF")      # raw momentum, volatility scaling, conventional, fuzzy system
TRIO = ("E0/H0", "EF/HF", "EV/HB")               # the three portfolios followed through adverse periods


def cost_rate_paths(inputs: Inputs, books: dict, rules: dict) -> dict:
    """Net-capital path of each main policy at every cost rate; each rate is its own run of the ledger."""
    from src import portfolio
    return {(bps, code): portfolio.policy_path(books[rules[code][0]], rules[code][1], inputs, bps)
            for bps in cfg.COST_RATES_BPS for code in MAIN}


def drawdown_dates(net: pd.Series) -> dict:
    """Maximum drawdown of compounded wealth with its peak, trough and recovery months."""
    wealth = (1.0 + net).cumprod()
    peak_level = np.maximum(wealth.cummax(), 1.0)
    underwater = wealth / peak_level - 1.0
    trough = underwater.idxmin()
    level = peak_level.loc[trough]
    before, after = wealth.loc[:trough], wealth.loc[trough:]
    at_peak, recovered = before[before >= level - 1e-15], after[after >= level - 1e-15]
    peak = at_peak.index[-1] if len(at_peak) else net.index[0] - 1          # the starting capital
    recovery = recovered.index[0] if len(recovered) else None
    return {"max_drawdown": float(underwater.min()), "peak": peak, "trough": trough, "recovery": recovery,
            "peak_to_trough": (trough - peak).n, "trough_to_recovery": (recovery - trough).n if recovery else None}


def episodes(net: pd.Series) -> pd.DataFrame:
    """Peak-to-trough drawdown episodes of compounded wealth, the peak starting at one."""
    wealth = (1.0 + net).cumprod()
    level = pd.concat([pd.Series([1.0], index=[net.index[0] - 1]), wealth])
    values, rows, i = level.to_numpy(), [], 1
    while i < len(values):
        peak_level = values[:i].max()
        if values[i] >= peak_level:
            i += 1
            continue
        peak = int(np.flatnonzero(values[:i] >= peak_level)[-1])
        j = i
        while j < len(values) and values[j] < peak_level:
            j += 1
        trough = i + int(np.argmin(values[i:j]))
        rows.append({"peak": level.index[peak], "trough": level.index[trough],
                     "recovery": level.index[j] if j < len(values) else None,
                     "depth": float(values[trough] / peak_level - 1.0)})
        i = j
    return pd.DataFrame(rows)


def window_outcomes(paths: dict, first, last) -> pd.DataFrame:
    """The three portfolios over one span of holding months, wealth rebased to one before its first month."""
    rows = {}
    for code in TRIO:
        net = paths[code]["net"].loc[first:last]
        rows[code] = {"return": float((1.0 + net).prod() - 1.0), "mean_exposure": float(paths[code]["exposure"].loc[first:last].mean()),
                      "drawdown": drawdown_dates(net)["max_drawdown"], "worst_month": float(net.min()), "worst_date": net.idxmin()}
    return pd.DataFrame(rows).T


def adverse_episodes(paths: dict) -> pd.DataFrame:
    """Raw momentum's drawdown episodes of the stated depth, with the three portfolios over the same months."""
    found = episodes(paths["E0/H0"]["net"])
    found = found[found["depth"] <= -cfg.EPISODE_DEPTH].sort_values("peak")
    rows = []
    for episode in found.itertuples():
        outcome = window_outcomes(paths, episode.peak + 1, episode.trough)
        rows.append({"peak": episode.peak, "trough": episode.trough, "recovery": episode.recovery,
                     "months": (episode.trough - episode.peak).n,
                     **{f"{code} return": outcome.at[code, "return"] for code in TRIO},
                     **{f"{code} exposure": outcome.at[code, "mean_exposure"] for code in TRIO}})
    table = pd.DataFrame(rows)
    spans = {(str(r.peak + 1), str(r.trough)) for r in table.itertuples()}
    declared = {(first, last) for _, _, first, last in cfg.EPISODE_WINDOWS if first != last}
    if not declared <= spans:
        raise ArithmeticError("a declared episode window is not a drawdown episode of raw momentum")
    return table


def own_drawdowns(paths: dict) -> pd.DataFrame:
    """Each policy's own maximum drawdown and its mean exposure from the month after the peak to the trough."""
    rows = {}
    for code in MAIN:
        dates = drawdown_dates(paths[code]["net"])
        dates["mean_exposure"] = float(paths[code]["exposure"].loc[dates["peak"] + 1:dates["trough"]].mean())
        rows[code] = dates
    return pd.DataFrame(rows).T


def scaled_paths(inputs: Inputs, books: dict, rules: dict, paths: dict) -> tuple[dict, pd.DataFrame]:
    """Ex-post diagnostics: exposure paths multiplied by a full-sample constant, with the ledger run again.

    Equal risk scales each policy to raw momentum's gross volatility over the sample and is not
    capped again. The constant-exposure policy holds the fuzzy system's mean exposure on its book.
    """
    from src import portfolio
    target = paths["E0/H0"]["gross"].std(ddof=1)
    out, record = {}, {}
    for code in ("E0/H0", "EF/HF", "EV/HB"):
        book, e = rules[code]
        scale = target / paths[code]["gross"].std(ddof=1)
        out[f"{code} equal risk"] = portfolio.policy_path(books[book], e * scale, inputs)
        record[f"{code} equal risk"] = {"scale": scale, "target": target * np.sqrt(ANNUAL),
                                        "achieved": out[f"{code} equal risk"]["gross"].std(ddof=1) * np.sqrt(ANNUAL)}
    fuzzy_mean = paths["EF/HF"]["exposure"].mean()
    for code in ("E0/H0", "EV/HB"):
        out[f"{code} matched"] = paths[f"{code} matched"]
        record[f"{code} matched"] = {"scale": fuzzy_mean / paths[code]["exposure"].mean(), "target": fuzzy_mean,
                                     "achieved": paths[f"{code} matched"]["exposure"].mean()}
    book, e = rules["EF/HF"]
    out["CONST/HF"] = portfolio.policy_path(books[book], e.where(e.isna(), fuzzy_mean), inputs)
    record = pd.DataFrame(record).T
    for name, path in out.items():
        if name in record.index:
            record.at[name, "above_cap"] = (path["exposure"] > cfg.EXPOSURE_CAP + 1e-12).mean()
    return out, record


def contrasts(paths: dict, scaled: dict) -> pd.DataFrame:
    """Paired bootstrap of the component and diagnostic comparisons: net Sharpe and maximum drawdown."""
    from src import inference
    pairs = {"D1": (paths["EF/HF"], paths["EC/HF"]), "D2": (paths["E0/HF"], paths["E0/HB"]),
             "D3": (paths["EF(H0)/HF"], paths["EF(H0)/HB"]), "D4": (paths["EF/HF"], paths["EV/HF"]),
             "R1": (scaled["EF/HF equal risk"], scaled["E0/H0 equal risk"]),
             "R2": (scaled["EF/HF equal risk"], scaled["EV/HB equal risk"]),
             "M1": (paths["EF/HF"], scaled["E0/H0 matched"]), "M2": (paths["EF/HF"], scaled["EV/HB matched"]),
             "T1": (paths["EF/HF"], scaled["CONST/HF"])}
    rows = {}
    for name, (first, second) in pairs.items():
        rows[(name, "sharpe")] = inference.paired_bootstrap(first["net"], second["net"], cfg.SEED)
        if name[0] != "D":
            rows[(name, "max_drawdown")] = inference.paired_bootstrap(first["net"], second["net"], cfg.SEED, inference.max_drawdown)
    return pd.DataFrame(rows).T


# ---- Cost grid -----------------------------------------------------------------------------------

BREAK_EVEN_PAIRS = (("EF/HF", "E0/H0"), ("EF/HF", "EV/H0"), ("EV/HB", "E0/H0"))


def cost_grid(inputs: Inputs, books: dict, rules: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Net mean and Sharpe ratio of the main policies at every cost rate, and break-even rates.

    A break-even rate equates the mean net returns of two policies. It is found by bisection on a
    continuous rate inside the one grid interval where the difference changes sign.
    """
    from src import inference, portfolio

    def net(code: str, bps: float) -> np.ndarray:
        return portfolio.policy_path(books[rules[code][0]], rules[code][1], inputs, bps)["net"].to_numpy()

    def mean(code: str, bps: float) -> float:
        return float(net(code, bps).mean() * ANNUAL)

    rows = {}
    for code in MAIN:
        for bps in cfg.COST_GRID_BPS:
            returns = net(code, bps)
            rows[(code, bps)] = {"net_mean": float(returns.mean() * ANNUAL), "net_sharpe": inference.sharpe(returns)}
    grid = pd.DataFrame(rows).T

    points = {}
    for first, second in BREAK_EVEN_PAIRS:
        gap = (grid.loc[first, "net_mean"] - grid.loc[second, "net_mean"]).to_numpy()
        changes = np.flatnonzero(gap[:-1] * gap[1:] < 0)
        if len(changes) != 1:
            raise ArithmeticError(f"{first} minus {second}: the mean net returns do not cross exactly once on the grid")
        low, high = float(cfg.COST_GRID_BPS[changes[0]]), float(cfg.COST_GRID_BPS[changes[0] + 1])
        gap_low = mean(first, low) - mean(second, low)
        while high - low > cfg.BREAK_EVEN_TOLERANCE:
            middle = 0.5 * (low + high)
            gap_middle = mean(first, middle) - mean(second, middle)
            if gap_low * gap_middle <= 0:
                high = middle
            else:
                low, gap_low = middle, gap_middle
        rate = 0.5 * (low + high)
        points[(first, second)] = {"rate": rate, "net_mean": mean(first, rate)}
    return grid, pd.DataFrame(points).T


# ---- Design rows, exposure changes and benchmarks with the same information -----------------------

def design_rows(inputs: Inputs, books: dict, exposure: dict, paths: dict) -> pd.DataFrame:
    """The baseline and each design alternative: outcomes, benchmark gaps and trading mechanisms.

    The two benchmarks and the buy/hold range are those of the baseline in every row. The common
    exposure path is the fuzzy exposure of the raw book under the baseline controller.
    """
    from src import inference, portfolio
    unit = pd.Series(1.0, index=inputs.formation_dates)
    rows = {}
    changes = [{}] + [change for _, alternatives in cfg.DESIGN_ALTERNATIVES for change in alternatives]
    for number, change in enumerate(changes):
        book, rule = portfolio.design_system(inputs, books, change)
        graded, crisp = (portfolio.policy_path(book, rule[code], inputs) for code in ("EF", "EC"))
        row = inference.summary(graded).to_dict()
        row["change"] = change
        row["minus_raw"] = row["net_sharpe"] - inference.sharpe(paths["E0/H0"]["net"].to_numpy())
        row["minus_conventional"] = row["net_sharpe"] - inference.sharpe(paths["EV/HB"]["net"].to_numpy())
        row["graded_minus_crisp"] = row["net_sharpe"] - inference.sharpe(crisp["net"].to_numpy())
        row["traded_graded_minus_crisp"] = graded["traded"].mean() - crisp["traded"].mean()
        row["retention_gap_unit"] = portfolio.policy_path(book, unit, inputs)["traded"].mean() - paths["E0/HB"]["traded"].mean()
        row["retention_gap_common"] = (portfolio.policy_path(book, exposure["H0"]["EF"], inputs)["traded"].mean()
                                       - paths["EF(H0)/HB"]["traded"].mean())
        for name, path in (("graded", graded), ("crisp", crisp)):
            row[f"large_{name}"] = inference.exposure_changes(path["exposure"])["large_changes"]
            row.update({f"{key}_{name}": value for key, value in change_distribution(path["exposure"]).items()})
        # The alternative common path: the row's own controller applied to the raw book.
        own = portfolio.exposures(books["H0"], inputs, **{k: v for k, v in change.items() if k not in ("zero_rank", "smooth")})["EF"]
        row["retention_gap_own_controller"] = (portfolio.policy_path(books["HF"], own, inputs)["traded"].mean()
                                               - portfolio.policy_path(books["HB"], own, inputs)["traded"].mean())
        rows[f"S{number:02d}"] = row
    return pd.DataFrame(rows).T


def change_distribution(exposure: pd.Series) -> dict:
    """Counts and sizes of the absolute month-to-month changes of a held exposure path."""
    change, tolerance = exposure.diff().dropna().abs(), cfg.CHANGE_TOLERANCE
    return {"none": int((change < tolerance).sum()), "ge_025": int((change >= 0.25 - tolerance).sum()),
            "ge_050": int((change >= 0.5 - tolerance).sum()), "eq_050": int(((change - 0.5).abs() < tolerance).sum()),
            "gt_050": int((change > 0.5 + tolerance).sum()), "ge_075": int((change >= 0.75 - tolerance).sum()),
            "median": float(change.median()), "p90": float(change.quantile(0.90)), "p95": float(change.quantile(0.95)),
            "mean": float(change.mean()), "rms": float(np.sqrt((change ** 2).mean())), "largest": float(change.max())}


def market_aware_exposures(book, inputs: Inputs) -> pd.DataFrame:
    """Volatility scaling with the fuzzy system's bounds (EVB) and with its market information (EM).

    The cut applies when the crisp market state is weak and the crisp volatility state is high, both
    read from the fuzzy system's own inputs and knots.
    """
    from src import portfolio
    volatility = portfolio.crisp(portfolio.grades(book.volatility, cfg.KNOTS))
    market = portfolio.crisp(portfolio.grades(portfolio.market_state(inputs), cfg.KNOTS))
    ratio = book.volatility.expanding(min_periods=cfg.STATE_BURN_IN).mean() / book.volatility
    defined = volatility.notna().all(axis=1) & market.notna().all(axis=1) & ratio.notna()
    cut = (volatility["high"] == 1.0) & (market["low"] == 1.0)
    bounds = {"lower": cfg.MARKET_AWARE_FLOOR, "upper": cfg.EXPOSURE_CAP}
    scaled = ratio * np.where(cut, cfg.MARKET_AWARE_MULTIPLIER, 1.0)
    return pd.DataFrame({"EVB": ratio.clip(**bounds).where(defined), "EM": scaled.clip(**bounds).where(defined),
                         "cut": cut.where(defined)})


SAME_INFORMATION = {  # comparison: (first policy, comparator), net Sharpe ratio
    "M1": ("EM/HB", "EV/HB"), "M2": ("EF/HB", "EM/HB"), "M3": ("EF/HF", "EF/HB"), "F2": ("EF/HF", "EV/HB"),
    "M4": ("EF/HF", "EM/HB"), "M5": ("EF/HF", "EC/HB"), "M6": ("EF/HF", "EM/HF"), "M7": ("EVB/HB", "EV/HB")}


def same_information(inputs: Inputs, books: dict, exposure: dict, paths: dict) -> tuple[dict, pd.DataFrame, dict]:
    """Policies that use the fuzzy system's information, their differences and two facts for the notes."""
    from src import inference, portfolio
    aware = {name: market_aware_exposures(books[name], inputs) for name in ("HB", "HF")}
    out = {"EV/HB": paths["EV/HB"], "EF/HF": paths["EF/HF"],
           "EVB/HB": portfolio.policy_path(books["HB"], aware["HB"]["EVB"], inputs),
           "EM/HB": portfolio.policy_path(books["HB"], aware["HB"]["EM"], inputs),
           "EC/HB": portfolio.policy_path(books["HB"], exposure["HB"]["EC"], inputs),
           "EF/HB": portfolio.policy_path(books["HB"], exposure["HB"]["EF"], inputs),
           "EM/HF": portfolio.policy_path(books["HF"], aware["HF"]["EM"], inputs)}
    differences = pd.DataFrame({name: inference.paired_bootstrap(out[a]["net"], out[b]["net"], cfg.SEED)
                                for name, (a, b) in SAME_INFORMATION.items()}).T
    cut = aware["HB"]["cut"].set_axis(pd.PeriodIndex(inputs.holding_month)).loc[cfg.SAMPLE_START:cfg.SAMPLE_END]
    facts = {"cut_months": int(cut.sum()), "lowest_volatility_scaling": float(paths["EV/HB"]["exposure"].min())}
    return out, differences, facts


# ---- Periods -------------------------------------------------------------------------------------

def period_details(paths: dict) -> tuple[pd.DataFrame, dict]:
    """Outcomes and trading mechanisms within the three periods, and the influence of one month.

    The periods are slices of the continuous histories; only the wealth index of the local maximum
    drawdown restarts at one. The influence check drops one month from the paired series of its period
    and leaves holdings, exposures and trades unchanged.
    """
    from src import inference
    rows = {}
    for period, (first, last) in cfg.PERIODS.items():
        cut = {code: path.loc[first:last] for code, path in paths.items()}
        net = {code: path["net"].to_numpy() for code, path in cut.items()}
        row = {f"sharpe {code}": inference.sharpe(net[code]) for code in MAIN}
        for code in ("E0/H0", "EV/HB", "EF/HF"):
            row[f"mean {code}"] = net[code].mean() * ANNUAL
            row[f"volatility {code}"] = net[code].std(ddof=1) * np.sqrt(ANNUAL)
            row[f"drawdown {code}"] = inference.max_drawdown(net[code])
        row["traded_graded_minus_crisp"] = cut["EF/HF"]["traded"].mean() - cut["EC/HF"]["traded"].mean()
        row["graded_minus_crisp"] = inference.sharpe(net["EF/HF"]) - inference.sharpe(net["EC/HF"])
        row["retention_gap_unit"] = cut["E0/HF"]["traded"].mean() - cut["E0/HB"]["traded"].mean()
        row["net_mean_gap_common"] = (net["EF(H0)/HF"].mean() - net["EF(H0)/HB"].mean()) * ANNUAL
        row["transitions"] = len(cut["EF/HF"]) - 1
        rows[period] = row
    month = pd.Period(cfg.INFLUENCE_MONTH, "M")
    first, last = next(span for span in cfg.PERIODS.values() if pd.Period(span[0], "M") <= month <= pd.Period(span[1], "M"))
    kept = paths["EF/HF"].loc[first:last].index.drop(month)
    without = {code: inference.sharpe(paths["EF/HF"]["net"].loc[kept].to_numpy()) - inference.sharpe(paths[code]["net"].loc[kept].to_numpy())
               for code in inference.COMPARATORS}
    return pd.DataFrame(rows).T, without


# ---- Executed trades by rank category --------------------------------------------------------------

CATEGORIES = ("Entry set, new entries", "Entry set, existing entrants",
              "Ranks 6--13, first month outside the entry set", "Ranks 6--13, repeated month",
              "Ranks 14--20, first month outside the entry set", "Ranks 14--20, repeated month",
              "Rank 21 or worse, directly from the entry set", "Rank 21 or worse, from ranks 6--20")
RETENTION_PATHS = {"Common exposure path": ("EF(H0)/HF", "EF(H0)/HB"), "Unit exposure": ("E0/HF", "E0/HB")}


def trade_categories(book, exposure: pd.Series, inputs: Inputs) -> tuple[pd.DataFrame, dict]:
    """The ledger's trades position by position, each assigned to one category by its side rank.

    A position is one industry on one side at one formation date. Its category depends on the rank
    at that date and, outside the entry set, on whether the previous month's rank was also between
    the entry set and the last rank with a positive retention grade. Returns the reductions and
    increases of the absolute positions by date, side and category, and the category of every
    position for counting spells. The first trade, before the sample, buys the whole book at once;
    its positions outside the entry set belong to no category.
    """
    from src import portfolio
    entry, hold, last_graded = cfg.ENTRY_RANK, cfg.HOLD_RANK, cfg.ZERO_RANK - 1
    cost_rate = cfg.COST_BPS / 1e4
    weights = {"long": book.long.to_numpy(dtype=float), "short": book.short.to_numpy(dtype=float)}
    ranks = dict(zip(("long", "short"), (rank.to_numpy(dtype=float) for rank in portfolio.side_ranks(inputs.signal))))
    returns, e = inputs.forward_returns.to_numpy(dtype=float), exposure.to_numpy(dtype=float)
    periods, industries = weights["long"].shape
    category = {side: np.full((periods, industries), -1) for side in weights}
    previous, fee, rows = None, 0.0, []
    for t in range(periods):
        if np.isnan(e[t]) or np.isnan(weights["long"][t]).any() or np.isnan(weights["short"][t]).any():
            if previous is not None:
                raise ArithmeticError(f"the position history is interrupted at row {t}")
            continue
        if previous is None:
            carried = {side: np.zeros(industries) for side in weights}
        else:
            growth = 1.0 + float((previous["long"] - previous["short"]) @ returns[t - 1]) - fee
            carried = {side: previous[side] * (1.0 + returns[t - 1]) / growth for side in weights}
        target = {side: e[t] * weights[side][t] for side in weights}
        traded = 0.0
        for side in weights:
            change = target[side] - carried[side]
            traded += float(np.abs(change).sum())
            rank = ranks[side][t]
            before = ranks[side][t - 1] if t else np.full(industries, np.nan)
            held = carried[side] > 1e-12                      # weights of 1e-18 left by the recursion are not holdings
            was_outside = (before > entry) & (before <= last_graded)
            near, far, beyond = (rank > entry) & (rank <= hold), (rank > hold) & (rank <= last_graded), rank > last_graded
            masks = [(rank <= entry) & ~held, (rank <= entry) & held, near & held & ~was_outside, near & held & was_outside,
                     far & held & ~was_outside, far & held & was_outside, beyond & held & ~was_outside, beyond & held & was_outside]
            covered = np.zeros(industries, dtype=bool)
            for k, mask in enumerate(masks):
                covered |= mask
                category[side][t, mask] = k
                rows.append((inputs.formation_dates[t], side, CATEGORIES[k], int(mask.sum()),
                             float(-change[mask & (change < 0)].sum()), float(change[mask & (change > 0)].sum())))
            if previous is not None and np.abs(change[~covered]).sum() > 1e-12:
                raise ArithmeticError(f"a trade on {inputs.formation_dates[t].date()} falls outside the rank categories")
        previous, fee = target, cost_rate * traded
    return pd.DataFrame(rows, columns=["formation", "side", "category", "positions", "cut", "added"]), category


def retention_trades(inputs: Inputs, books: dict, rules: dict, paths: dict) -> dict:
    """Trades of graded retention and of the buy/hold range by category, on two exposure paths."""
    month = pd.PeriodIndex(inputs.holding_month)
    in_sample = np.asarray((month >= pd.Period(cfg.SAMPLE_START, "M")) & (month <= pd.Period(cfg.SAMPLE_END, "M")))
    by_category, by_side, returns = {}, {}, {}
    for path_name, codes in RETENTION_PATHS.items():
        for label, code in zip(("graded", "buy/hold"), codes):
            book, e = rules[code]
            e = e.where(books[book].long.notna().all(axis=1))
            trades, category = trade_categories(books[book], e, inputs)
            trades["month"] = inputs.holding_month.reindex(trades["formation"]).to_numpy()
            trades = trades[trades["month"].between(pd.Period(cfg.SAMPLE_START, "M"), pd.Period(cfg.SAMPLE_END, "M"))]
            months = trades["month"].nunique()
            monthly = trades.groupby("month")[["cut", "added"]].sum().sum(axis=1)
            if months != len(paths[code]) or (monthly - paths[code]["traded"]).abs().max() > 1e-12:
                raise ArithmeticError(f"{code}: the categories do not sum to the ledger's dollars traded in every month")
            totals = trades.groupby("category")[["positions", "cut", "added"]].sum().reindex(CATEGORIES)
            for k, name in enumerate(CATEGORIES):
                starts = 0
                for side in category:
                    inside = (category[side] == k) & in_sample[:, None]
                    starts += int((inside[1:] & ~inside[:-1]).sum() + inside[0].sum())
                by_category[(path_name, label, name)] = {
                    "position_months": int(totals.at[name, "positions"]), "spells": starts, "cut": totals.at[name, "cut"] / months,
                    "added": totals.at[name, "added"] / months, "total": (totals.at[name, "cut"] + totals.at[name, "added"]) / months}
            for side, total in trades.groupby("side")[["cut", "added"]].sum().sum(axis=1).items():
                by_side[(path_name, side, label)] = total / months
        graded, buy_hold = (paths[code] for code in codes)
        cost = cfg.COST_BPS / 1e4 * ANNUAL
        returns[path_name] = {"traded": graded["traded"].mean() - buy_hold["traded"].mean(),
                              "gross_mean": (graded["gross"].mean() - buy_hold["gross"].mean()) * ANNUAL,
                              "cost": cost * graded["traded"].mean() - cost * buy_hold["traded"].mean(),
                              "net_mean": (graded["net"].mean() - buy_hold["net"].mean()) * ANNUAL}
    return {"categories": pd.DataFrame(by_category).T, "sides": pd.Series(by_side), "returns": pd.DataFrame(returns).T,
            "ledger": {(name, label): paths[code]["traded"].mean() for name, codes in RETENTION_PATHS.items()
                       for label, code in zip(("graded", "buy/hold"), codes)}}
