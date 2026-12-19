"""Inputs: daily industry returns, month-end index levels, the momentum signal and the market return."""

import hashlib
import io
import re
from dataclasses import dataclass

import pandas as pd

from src import settings as cfg


class InputError(RuntimeError):
    """A raw input is missing, is not the archived vintage, or violates an expected property."""


@dataclass(frozen=True)
class Inputs:
    daily_returns: pd.DataFrame     # trading day x industry, decimal
    formation_dates: pd.DatetimeIndex  # last trading day of every month of the panel
    holding_month: pd.Series        # formation date -> the month in which its positions are held
    signal: pd.DataFrame            # formation date x industry
    forward_returns: pd.DataFrame   # formation date x industry: return of the holding month
    market_return: pd.Series        # calendar month -> total market return (Mkt-RF + RF), decimal


def _verified_text(name: str) -> str:
    path = cfg.RAW_DIR / name
    how = (f"Restore '{name}' in {cfg.RAW_DIR} from this repository; it is a file of the "
           f"Kenneth R. French Data Library ({cfg.DATA_LIBRARY_URL}).")
    if not path.exists():
        raise InputError(f"Missing input {path}. {how}")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != cfg.SHA256[name]:
        raise InputError(
            f"{path} is not the archived vintage ({cfg.VINTAGE}): SHA-256 {digest}, expected "
            f"{cfg.SHA256[name]}. The provider revises historical returns, so a current download "
            f"cannot reproduce the paper; restore the file from this repository.")
    return raw.decode("utf-8")


def raw_industry_table() -> pd.DataFrame:
    """The provider's value-weighted daily table in percent, full history, missing codes as NaN."""
    lines = _verified_text(cfg.INDUSTRY_FILE).splitlines()
    header = next(i for i, line in enumerate(lines) if line.strip() == cfg.INDUSTRY_TABLE) + 1
    end = next(i for i in range(header + 1, len(lines)) if not lines[i].strip())
    table = pd.read_csv(io.StringIO("\n".join(lines[header:end])), index_col=0)
    table.index = pd.to_datetime(table.index.astype(str), format="%Y%m%d")
    table.index.name = "date"
    table.columns = table.columns.str.strip()
    if table.shape[1] != cfg.N_INDUSTRIES or not table.index.is_monotonic_increasing or table.index.has_duplicates:
        raise InputError(f"{cfg.INDUSTRY_FILE}: unexpected layout of the value-weighted table")

    return table.astype(float).mask(table <= cfg.MISSING_BELOW)


def load_daily_returns() -> pd.DataFrame:
    """Value-weighted daily returns in decimals, each industry starting after its last missing day."""
    percent = raw_industry_table().loc[cfg.PANEL_START:]
    # No return is compounded across a gap: a series starts after its last missing observation.
    usable = percent.isna()[::-1].cummax()[::-1].eq(False)
    returns = (percent / 100.0).where(usable)
    if returns.iloc[-1].isna().any() or returns.abs().max().max() >= 0.5:
        raise InputError(f"{cfg.INDUSTRY_FILE}: missing final observation or implausible daily return")
    return returns


def industry_names(industries: pd.Index) -> pd.DataFrame:
    """Number and full name of each industry from the provider's SIC mapping file, in the file's order."""
    heads = [re.match(r"^\s*(\d+)\s+(\w+)\s+(.+?)\s*$", line) for line in _verified_text(cfg.SIC_FILE).splitlines()
             if not re.match(r"^\s+\d{4}-\d{4}\b", line)]
    names = pd.DataFrame([(m.group(2), int(m.group(1)), m.group(3)) for m in heads if m],
                         columns=["industry", "number", "name"]).set_index("industry")
    if list(names.index) != list(industries):
        raise InputError(f"{cfg.SIC_FILE}: the industries are not the columns of {cfg.INDUSTRY_FILE} in the same order")
    return names


def load_market_return() -> pd.Series:
    """Monthly total market return, Mkt-RF plus RF, from the monthly block of the five-factor file."""
    rows = []
    for line in _verified_text(cfg.FACTOR_FILE).splitlines():
        fields = [field.strip() for field in line.split(",")]
        if len(fields[0]) == 6 and fields[0].isdigit():
            rows.append(fields)
        elif rows:
            break                   # the annual block follows the monthly one
    names = ["month", "Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]
    factors = pd.DataFrame(rows, columns=names).set_index("month").astype(float) / 100.0
    factors.index = pd.PeriodIndex(pd.to_datetime(factors.index, format="%Y%m"), freq="M")
    expected = pd.period_range(factors.index[0], factors.index[-1], freq="M")
    if not factors.index.equals(expected) or factors.isna().any().any():
        raise InputError(f"{cfg.FACTOR_FILE}: the monthly block has gaps")
    return (factors["Mkt-RF"] + factors["RF"]).rename("market")


def month_end_levels(daily_returns: pd.DataFrame) -> pd.DataFrame:
    """Total-return index (base 100) on the last trading day of each month."""
    levels = pd.DataFrame({name: 100.0 * (1.0 + column.dropna()).cumprod()
                           for name, column in daily_returns.items()}).reindex(daily_returns.index)
    last_day = daily_returns.index.to_series().groupby(daily_returns.index.to_period("M")).max()
    return levels.loc[last_day.to_numpy()]


def load() -> Inputs:
    daily_returns = load_daily_returns()
    levels = month_end_levels(daily_returns)
    dates = levels.index
    holding_month = pd.Series(dates.to_period("M") + 1, index=dates)
    forward_returns = levels.shift(-1) / levels - 1.0
    signal = levels.shift(cfg.SIGNAL_LAG) / levels.shift(cfg.SIGNAL_LOOKBACK) - 1.0
    signal = signal.where(pd.Series(dates >= pd.Timestamp(cfg.FIRST_FORMATION), index=dates), axis=0)

    live = signal.loc[cfg.FIRST_FORMATION:]
    if live.isna().any().any() or forward_returns.loc[cfg.FIRST_FORMATION:].iloc[:-1].isna().any().any():
        raise InputError("an industry lacks a signal or a holding-month return after the first formation date")
    sample = pd.period_range(cfg.SAMPLE_START, cfg.SAMPLE_END, freq="M")
    if not sample.isin(holding_month[forward_returns.notna().all(axis=1)]).all():
        raise InputError("the daily panel does not cover the evaluation sample")
    return Inputs(daily_returns, dates, holding_month, signal, forward_returns, load_market_return())
