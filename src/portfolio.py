"""Holding books, exposure rules and the trading ledger.

Timing: everything dated by a formation date t uses information up to the close of t.
Weights and exposure set at t earn the return of holding month t + 1.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src import settings as cfg
from src.data import Inputs


@dataclass(frozen=True)
class Book:
    long: pd.DataFrame          # formation date x industry; weights within the leg, summing to one
    short: pd.DataFrame
    unit_return: pd.Series      # holding month -> long-leg minus short-leg return at unit exposure
    volatility: pd.Series       # formation date -> annualised volatility of the book's daily return


def side_ranks(signal: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ranks for the long and the short side; rank 1 is the most attractive industry for that side.

    Equal signals are ranked in the column order of the source file.
    """
    return (signal.rank(axis=1, ascending=False, method="first"),
            signal.rank(axis=1, ascending=True, method="first"))


def retention_grade(rank: np.ndarray, zero_rank: int = cfg.ZERO_RANK, smooth: bool = False) -> np.ndarray:
    """Share of an incumbent's weight that is kept: one within the entry set, zero from `zero_rank`."""
    grade = np.clip((zero_rank - rank) / (zero_rank - cfg.ENTRY_RANK), 0.0, 1.0)
    return 3.0 * grade ** 2 - 2.0 * grade ** 3 if smooth else grade


def buy_hold_grade(rank: np.ndarray) -> np.ndarray:
    return (rank <= cfg.HOLD_RANK).astype(float)


def entry_weights(rank: pd.DataFrame) -> pd.DataFrame:
    """Equal weights on the entry set, rebuilt at every formation date."""
    return (rank <= cfg.ENTRY_RANK).astype(float).div(cfg.ENTRY_RANK).where(rank.notna())


def retained_weights(rank: pd.DataFrame, forward_returns: pd.DataFrame, grade) -> pd.DataFrame:
    """Leg weights under a retention rule.

    The rule is recursive. Each month the grade multiplies the incumbent's drifted weight, which
    already reflects every earlier grade. The released weight is reinvested in the entry set,
    raising its industries towards the equal entry weight in proportion to their shortfall.
    """
    ranks, returns = rank.to_numpy(dtype=float), forward_returns.to_numpy(dtype=float)
    weights = np.full(ranks.shape, np.nan)
    entry_weight = 1.0 / cfg.ENTRY_RANK
    incumbent = None
    for t in range(len(ranks)):
        if np.isnan(ranks[t]).any():
            continue
        entry = ranks[t] <= cfg.ENTRY_RANK
        if incumbent is None:
            new = entry * entry_weight
        else:
            kept = incumbent * grade(ranks[t])
            released = 1.0 - kept.sum()
            shortfall = np.maximum(entry_weight - kept, 0.0) * entry
            filled = min(released, shortfall.sum())
            new = kept + (filled * shortfall / shortfall.sum() if shortfall.sum() > 0 else 0.0)
            # The shortfalls sum to at least the released weight, so this remainder is zero up to rounding.
            new = new + (released - filled) * entry * entry_weight
        if abs(new.sum() - 1.0) > 1e-12 or new.min() < -1e-12:
            raise ArithmeticError(f"invalid leg weights on {rank.index[t].date()}")
        weights[t] = new
        drifted = new * (1.0 + returns[t])
        incumbent = None if np.isnan(drifted).any() else drifted / drifted.sum()
    return pd.DataFrame(weights, index=rank.index, columns=rank.columns)


def _leg_return(weights: pd.DataFrame, inputs: Inputs) -> pd.Series:
    live = weights.notna().all(axis=1) & inputs.forward_returns.notna().all(axis=1)
    returns = (weights.loc[live] * inputs.forward_returns.loc[live]).sum(axis=1)
    return returns.set_axis(pd.PeriodIndex(inputs.holding_month[returns.index], name="holding_month"))


def _daily_volatility(long: pd.DataFrame, short: pd.DataFrame, inputs: Inputs) -> pd.Series:
    """Rolling volatility of the book's daily return, read at each formation date.

    Within a holding month each leg is held without rebalancing from its formation weights, at unit
    exposure. The daily book return is the long leg's daily return minus the short leg's; it is a
    volatility input and need not compound to the monthly payoff.
    """
    daily = inputs.daily_returns
    days_of_month = daily.groupby(daily.index.to_period("M")).indices
    pieces = []
    for date in long.index[long.notna().all(axis=1)]:
        month = inputs.holding_month[date]
        if month not in days_of_month:
            continue
        growth = (1.0 + daily.iloc[days_of_month[month]]).cumprod()
        legs = []
        for weights in (long.loc[date], short.loc[date]):
            value = growth.mul(weights, axis=1).sum(axis=1)
            legs.append(value / value.shift(1).fillna(1.0) - 1.0)
        pieces.append(legs[0] - legs[1])
    volatility = pd.concat(pieces).rolling(cfg.VOL_WINDOW_DAYS).std() * np.sqrt(cfg.TRADING_DAYS)
    return volatility.reindex(inputs.formation_dates)


def build_book(inputs: Inputs, rule: str, zero_rank: int = cfg.ZERO_RANK, smooth: bool = False) -> Book:
    """`rule`: "H0" entry set rebuilt monthly, "HB" buy/hold range, "HF" graded (fuzzy) retention."""
    if rule == "H0":
        long, short = (entry_weights(rank) for rank in side_ranks(inputs.signal))
    else:
        grade = buy_hold_grade if rule == "HB" else (lambda rank: retention_grade(rank, zero_rank, smooth))
        long, short = (retained_weights(rank, inputs.forward_returns, grade) for rank in side_ranks(inputs.signal))
    if ((long > 0) & (short > 0)).any().any():
        raise ArithmeticError("an industry is held in both legs")
    unit_return = _leg_return(long, inputs) - _leg_return(short, inputs)
    return Book(long, short, unit_return, _daily_volatility(long, short, inputs))


def market_state(inputs: Inputs) -> pd.Series:
    """Sum of log total-market returns over the most recent months, by formation date."""
    state = np.log1p(inputs.market_return).rolling(cfg.MARKET_WINDOW_MONTHS).sum()
    return pd.Series(state.reindex(inputs.formation_dates.to_period("M")).to_numpy(), index=inputs.formation_dates)


def membership(x, a: float, b: float, c: float) -> tuple:
    """Low, medium and high grades of x for knots a < b < c: linear ramps that sum to one."""
    low = np.clip((b - x) / (b - a), 0.0, 1.0)
    high = np.clip((x - b) / (c - b), 0.0, 1.0)
    return low, 1.0 - low - high, high


def grades(state: pd.Series, knots: tuple[float, float, float]) -> pd.DataFrame:
    """Membership grades of a state against its own expanding history.

    The knots are percentiles of the state's observations up to and including t, so the grade at t
    never uses later data. A date without strictly increasing knots has no grade.
    """
    values = state.to_numpy(dtype=float)
    out = np.full((len(values), 3), np.nan)
    for t, x in enumerate(values):
        history = values[: t + 1]
        history = history[~np.isnan(history)]
        if np.isnan(x) or len(history) < cfg.STATE_BURN_IN:
            continue
        a, b, c = np.quantile(history, knots)
        if a < b < c:
            out[t] = membership(x, a, b, c)
    return pd.DataFrame(out, index=state.index, columns=["low", "medium", "high"])


def crisp(grade: pd.DataFrame) -> pd.DataFrame:
    """The largest grade becomes one and the others zero; ties go to the lower term."""
    values = grade.to_numpy()
    out = np.zeros_like(values)
    out[np.arange(len(values)), np.argmax(values, axis=1)] = 1.0
    return pd.DataFrame(out, index=grade.index, columns=grade.columns).where(grade.notna().all(axis=1))


def rule_exposure(volatility: pd.DataFrame, market: pd.DataFrame, output_high: float = cfg.OUTPUT_HIGH,
                  weak_market_rule: bool = True) -> pd.Series:
    """Zero-order Takagi-Sugeno exposure: singleton outputs averaged with the rules' firing strengths.

    The zero-output rule (weak market and high volatility, product firing) enters the average, so it
    lowers exposure without liquidating the portfolio.
    """
    firing = [volatility["low"], volatility["medium"], volatility["high"]]
    outputs = [cfg.OUTPUT_LOW, cfg.OUTPUT_MEDIUM, output_high]
    if weak_market_rule:
        firing.append(volatility["high"] * market["low"])
        outputs.append(cfg.OUTPUT_WEAK_HIGH)
    strength = np.column_stack(firing)
    exposure = (strength / strength.sum(axis=1, keepdims=True)) @ np.array(outputs)
    return pd.Series(exposure, index=volatility.index)


def exposures(book: Book, inputs: Inputs, vol_knots=cfg.KNOTS, market_knots=cfg.KNOTS,
              output_high: float = cfg.OUTPUT_HIGH, weak_market_rule: bool = True) -> pd.DataFrame:
    """Exposure of a book by formation date from its own volatility: fuzzy (EF), crisp (EC), volatility-scaled (EV)."""
    volatility = grades(book.volatility, vol_knots)
    market = grades(market_state(inputs), market_knots)
    target = book.volatility.expanding(min_periods=cfg.STATE_BURN_IN).mean()
    return pd.DataFrame({
        "EF": rule_exposure(volatility, market, output_high, weak_market_rule),
        "EC": rule_exposure(crisp(volatility), crisp(market), output_high, weak_market_rule),
        "EV": (target / book.volatility).clip(upper=cfg.EXPOSURE_CAP),
    })


def carry(position: np.ndarray, returns: np.ndarray, fee: float) -> np.ndarray:
    """Positions after one month of returns, per dollar of the wealth they have become.

    `fee` is the cost of the previous trade per dollar of the previous wealth. Wealth grows by the
    gross payoff less that fee; a fee of zero gives gross sizing, where costs never leave the capital.
    """
    wealth_growth = 1.0 + float(position @ returns) - fee
    if not wealth_growth > 0:
        raise ArithmeticError("non-positive wealth")
    return position * (1.0 + returns) / wealth_growth


def dollars_traded(targets: np.ndarray, returns: np.ndarray, cost_rate: float, net_sizing: bool = True) -> np.ndarray:
    """Dollars traded on each date per dollar of pretrade wealth, both legs, full notional.

    `targets[t]` are the signed positions set on date t and `returns[t]` the returns they earn until
    date t + 1. Nothing is held before the first date with a target, so the first trade buys and
    sells the whole book. Under net sizing the trades depend on the cost rate, because every fee
    reduces the wealth on which later positions are sized.
    """
    traded = np.full(len(targets), np.nan)
    position, fee = None, 0.0
    for t, target in enumerate(targets):
        if np.isnan(target).any():
            if position is not None:
                raise ArithmeticError(f"the position history is interrupted at row {t}")
            continue
        carried = 0.0 if position is None else carry(position, returns[t - 1], fee if net_sizing else 0.0)
        traded[t] = np.abs(target - carried).sum()
        position, fee = target, cost_rate * traded[t]
    return traded


def policy_path(book: Book, exposure: pd.Series, inputs: Inputs, cost_bps: float = cfg.COST_BPS,
                net_sizing: bool = True) -> pd.DataFrame:
    """Monthly path of one policy over the evaluation sample, indexed by holding month.

    Signed targets are exposure times (long weights minus short weights). The fee of the trade at
    formation date t is charged once, to holding month t + 1. Positions opened before the sample
    are carried into it.
    """
    cost_rate = cost_bps / 1e4
    targets = (book.long - book.short).mul(exposure, axis=0).to_numpy(dtype=float)
    traded = dollars_traded(targets, inputs.forward_returns.to_numpy(dtype=float), cost_rate, net_sizing)
    by_formation = pd.DataFrame({"exposure": exposure, "traded": traded}, index=inputs.formation_dates)
    path = by_formation.set_axis(pd.PeriodIndex(inputs.holding_month)).reindex(book.unit_return.index)
    path["gross"] = path["exposure"] * book.unit_return
    path["net"] = path["gross"] - cost_rate * path["traded"]
    path = path.loc[cfg.SAMPLE_START:cfg.SAMPLE_END]
    if path.isna().any().any():
        raise ArithmeticError("the policy is undefined in part of the evaluation sample")
    return path


def policy_rules(inputs: Inputs, exposure: dict[str, pd.DataFrame]) -> dict[str, tuple[str, pd.Series]]:
    """Holding book and exposure by formation date of each policy, keyed by exposure/book code."""
    unit = pd.Series(1.0, index=inputs.formation_dates)
    return {
        "E0/H0": ("H0", unit),
        "EV/H0": ("H0", exposure["H0"]["EV"]),
        "EV/HB": ("HB", exposure["HB"]["EV"]),
        "EF/HF": ("HF", exposure["HF"]["EF"]),
        "EC/HF": ("HF", exposure["HF"]["EC"]),
        "EV/HF": ("HF", exposure["HF"]["EV"]),
        "E0/HF": ("HF", unit),
        "E0/HB": ("HB", unit),
        # One identical exposure path, computed from the H0 book, applied to both retention rules.
        "EF(H0)/HF": ("HF", exposure["H0"]["EF"]),
        "EF(H0)/HB": ("HB", exposure["H0"]["EF"]),
    }


def policy_paths(inputs: Inputs, books: dict[str, Book], exposure: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Paths of the four policies and of the component comparisons, keyed by exposure/book code."""
    rules = policy_rules(inputs, exposure)
    paths = {code: policy_path(books[book], e, inputs) for code, (book, e) in rules.items()}
    # Ex-post diagnostic: a comparator's exposure path is scaled by a full-sample constant down to
    # the fuzzy system's mean exposure and the ledger is run again on the scaled positions.
    fuzzy_mean = paths["EF/HF"]["exposure"].mean()
    for code in ("E0/H0", "EV/HB"):
        book, e = rules[code]
        paths[f"{code} matched"] = policy_path(books[book], e * (fuzzy_mean / paths[code]["exposure"].mean()), inputs)
    return paths


def design_system(inputs: Inputs, books: dict[str, Book], change: dict) -> tuple[Book, pd.DataFrame]:
    """Holding book and exposures of the fuzzy system with one design feature changed.

    A retention feature rebuilds both legs from the first formation date, with the book's own
    volatility, exposure and trades. An exposure feature leaves the holdings unchanged.
    """
    retention = {key: change[key] for key in ("zero_rank", "smooth") if key in change}
    controller = {key: value for key, value in change.items() if key not in retention}
    book = build_book(inputs, "HF", **retention) if retention else books["HF"]
    return book, exposures(book, inputs, **controller)


def design_paths(inputs: Inputs, books: dict[str, Book], change: dict) -> dict[str, pd.DataFrame]:
    """Graded and crisp fuzzy-system paths with one design feature changed."""
    book, exposure = design_system(inputs, books, change)
    return {code: policy_path(book, exposure[code], inputs) for code in ("EF", "EC")}


def ledger_example() -> pd.DataFrame:
    """Dollar account with one industry long and one short, unit exposure and unchanged prices."""
    cost_rate = cfg.COST_BPS / 1e4
    target = np.array([1.0, -1.0])              # positions per dollar of pretrade wealth
    returns = np.zeros((cfg.EXAMPLE_DATES, 2))
    holdings, cash, rows = np.zeros(2), 1.0, []
    for t in range(cfg.EXAMPLE_DATES):
        if t:
            holdings = holdings * (1.0 + returns[t - 1])
        wealth = cash + holdings.sum()
        orders = wealth * target - holdings
        fee = cost_rate * np.abs(orders).sum()
        rows.append({"wealth_before": wealth, "carried_long": holdings[0] / wealth,
                     "traded": np.abs(orders).sum() / wealth, "fee": fee, "wealth_after": wealth - fee})
        holdings, cash = holdings + orders, cash - orders.sum() - fee
    example = pd.DataFrame(rows)
    targets = np.tile(target, (cfg.EXAMPLE_DATES, 1))
    example["traded_gross_sizing"] = dollars_traded(targets, returns, cost_rate, net_sizing=False)
    if not np.allclose(example["traded"], dollars_traded(targets, returns, cost_rate), rtol=0, atol=1e-14):
        raise ArithmeticError("the dollar account and the ledger recurrence disagree")
    return example
