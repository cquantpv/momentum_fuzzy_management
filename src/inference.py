"""Performance statistics and the paired circular block bootstrap.

Returns are self-financing long-short payoffs, so the Sharpe ratio subtracts no risk-free rate.
"""

import numpy as np
import pandas as pd

from src import settings as cfg

ANNUAL = cfg.MONTHS_PER_YEAR


def sharpe(returns: np.ndarray) -> float:
    return float(np.mean(returns) / np.std(returns, ddof=1) * np.sqrt(ANNUAL))


def drawdown(returns: pd.Series) -> pd.Series:
    """Signed fall of compounded wealth below its running peak; wealth and peak both start at one."""
    wealth = (1.0 + returns).cumprod()
    return wealth / np.maximum(wealth.cummax(), 1.0) - 1.0


def summary(path: pd.DataFrame, cost_bps: float = cfg.COST_BPS) -> pd.Series:
    """Statistics of one policy path (columns exposure, traded, gross, net); decimals, annualised."""
    gross, net = path["gross"].to_numpy(), path["net"].to_numpy()
    underwater = drawdown(path["net"])
    return pd.Series({
        "months": len(path),
        "gross_mean": np.mean(gross) * ANNUAL,
        "net_mean": np.mean(net) * ANNUAL,
        "cost": cost_bps / 1e4 * path["traded"].mean() * ANNUAL,
        "gross_volatility": np.std(gross, ddof=1) * np.sqrt(ANNUAL),
        "net_volatility": np.std(net, ddof=1) * np.sqrt(ANNUAL),
        "net_sharpe": sharpe(net),
        "mean_exposure": path["exposure"].mean(),
        "traded": path["traded"].mean(),            # dollars per month per dollar of capital
        "max_drawdown": underwater.min(),
        "worst_month": net.min(),
        "deep_drawdown_share": (underwater <= -cfg.DEEP_DRAWDOWN).mean(),
    })


def exposure_changes(exposure: pd.Series) -> pd.Series:
    """Month-to-month changes of held exposure over adjacent months of the given span."""
    change = exposure.diff().dropna().abs()
    return pd.Series({"transitions": len(change), "mean_change": change.mean(),
                      "large_changes": int((change >= cfg.LARGE_CHANGE - 1e-12).sum())})


def max_drawdown(returns: np.ndarray) -> float:
    """Largest signed fall of compounded wealth below its running peak, the peak starting at one."""
    wealth = np.cumprod(1.0 + returns)
    return float((wealth / np.maximum(np.maximum.accumulate(wealth), 1.0) - 1.0).min())


def paired_bootstrap(a: pd.Series, b: pd.Series, seed: int, statistic=sharpe) -> dict:
    """Difference a - b of a statistic, with a percentile interval and a centred two-sided p-value.

    Each replication draws block starts uniformly from the sample months, takes blocks of
    consecutive months that wrap from the last month to the first, joins them in the order drawn
    and keeps as many months as the sample has. The same months are used for both series, and a
    given seed draws the same months whatever the statistic.
    """
    if not a.index.equals(b.index):
        raise ValueError("paired series must cover the same months")
    x, y = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
    n = len(x)
    starts_per_draw = int(np.ceil(n / cfg.BLOCK_MONTHS))
    rng = np.random.default_rng(seed)
    draws = np.empty(cfg.DRAWS)
    for i in range(cfg.DRAWS):
        starts = rng.integers(0, n, size=starts_per_draw)
        months = ((starts[:, None] + np.arange(cfg.BLOCK_MONTHS)[None, :]) % n).ravel()[:n]
        draws[i] = statistic(x[months]) - statistic(y[months])
    estimate = statistic(x) - statistic(y)
    tail = (100 - cfg.CONFIDENCE) / 200
    lower, upper = np.quantile(draws, [tail, 1 - tail])
    p_value = (1 + np.sum(np.abs(draws - estimate) >= abs(estimate))) / (cfg.DRAWS + 1)
    return {"estimate": estimate, "lower": float(lower), "upper": float(upper), "p_value": float(p_value)}


def holm(p_values: list[float]) -> list[float]:
    """Holm step-down adjustment of a family of p-values."""
    order = np.argsort(p_values)
    adjusted = np.empty(len(p_values))
    running = 0.0
    for position, i in enumerate(order):
        running = max(running, (len(p_values) - position) * p_values[i])
        adjusted[i] = min(1.0, running)
    return adjusted.tolist()


COMPARATORS = ("E0/H0", "EV/HB")    # raw momentum; volatility scaling plus buy/hold


def headline_tests(paths: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """The paper's two tests: net Sharpe ratio of the fuzzy system minus each comparator, one Holm family."""
    tests = pd.DataFrame({code: paired_bootstrap(paths["EF/HF"]["net"], paths[code]["net"], cfg.SEED)
                          for code in COMPARATORS}).T
    tests["holm"] = holm(tests["p_value"].tolist())
    return tests


def period_stability(paths: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """The comparisons within three equal periods.

    The periods are slices of the continuous histories: holdings, earlier fees and expanding state
    histories are carried across the boundaries. Months are resampled within each period.
    """
    rows = {}
    for period, (first, last) in cfg.PERIODS.items():
        cut = {code: path.loc[first:last] for code, path in paths.items()}
        row = {"first": first, "last": last}
        for code in COMPARATORS:
            row[code] = paired_bootstrap(cut["EF/HF"]["net"], cut[code]["net"], cfg.PERIOD_SEEDS[period])
        row["large_graded"] = exposure_changes(cut["EF/HF"]["exposure"])["large_changes"]
        row["large_crisp"] = exposure_changes(cut["EC/HF"]["exposure"])["large_changes"]
        row["retention_traded_gap"] = cut["EF(H0)/HF"]["traded"].mean() - cut["EF(H0)/HB"]["traded"].mean()
        rows[period] = row
    return pd.DataFrame(rows).T


def design_row(variant: dict[str, pd.DataFrame], paths: dict[str, pd.DataFrame]) -> dict:
    """One design alternative against the two fixed comparators."""
    fuzzy = sharpe(variant["EF"]["net"].to_numpy())
    row = {code: fuzzy - sharpe(paths[code]["net"].to_numpy()) for code in COMPARATORS}
    row["large_graded"] = exposure_changes(variant["EF"]["exposure"])["large_changes"]
    row["large_crisp"] = exposure_changes(variant["EC"]["exposure"])["large_changes"]
    return row
