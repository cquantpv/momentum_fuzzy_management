"""Figures of the online appendix as vector PDF, in the style of `figures.py`."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src import settings as cfg
from src.figures import STYLE, WIDTH_IN, save

INK, MUTED, EVENT = "#404040", "#707070", {"color": "#3a3a3a", "lw": 0.8, "zorder": 1}
SIZES = {"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
         "legend.fontsize": 7}
NOTE = 7                                       # size of labels written inside the axes


def style(scale: float) -> dict:
    """The shared style with every font enlarged by `scale`."""
    return {**STYLE, **{key: round(size * scale, 2) for key, size in SIZES.items()}}


def reference(ax, x=None, y=None, dashes=(0, (1.2, 1.6))) -> None:
    """Reference line in neutral ink; a vertical one stops below labels placed at the top of the axes."""
    ax.axvline(x, ymax=0.93, ls=dashes, **EVENT) if x is not None else ax.axhline(y, ls=dashes, **EVENT)


def figure_oa_a1(coverage: pd.DataFrame, facts: dict) -> None:
    """Annual mean against volatility of each industry, and usable industries per month of the panel."""
    scale = 1.2
    note = round(NOTE * scale, 2)
    mean, volatility = 100 * coverage["mean"], 100 * coverage["volatility"]
    extremes = {series.idxmin() for series in (volatility, mean)} | {series.idxmax() for series in (volatility, mean)}
    usable = facts["usable_industries"]
    with plt.rc_context(style(scale)):
        fig, (ax1, ax2) = plt.subplots(figsize=(WIDTH_IN, 5.0), nrows=2, ncols=1, gridspec_kw={"height_ratios": [1.45, 1]})
        reference(ax1, x=volatility.median())
        reference(ax1, y=mean.median())
        ax1.scatter(volatility, mean, s=16, color=INK, linewidths=0.5, edgecolors="#ffffff", zorder=3)
        low, high = mean.min(), mean.max()
        ax1.set_ylim(low - 0.12 * (high - low), high + 0.06 * (high - low))
        for industry in [name for name in coverage.index if name in extremes]:
            if coverage.at[industry, "mean"] <= coverage["mean"].min() + 1e-12:         # lowest mean: label below
                left = coverage.at[industry, "volatility"] < coverage["volatility"].median()
                offset, ha, va = ((-1, -3), "right", "top") if left else ((1, -3), "left", "top")
            elif coverage.at[industry, "volatility"] >= coverage["volatility"].max() - 1e-12:
                offset, ha, va = (-2, -3), "right", "top"
            else:
                offset, ha, va = (3, 2), "left", "bottom"
            ax1.annotate(industry, (volatility[industry], mean[industry]), xytext=offset, textcoords="offset points",
                         ha=ha, va=va, fontsize=note, color="#000000")
        ax1.text(volatility.median(), ax1.get_ylim()[1], "median ", fontsize=note, va="top", ha="right", color=MUTED)
        ax1.set_xlabel("Annualized volatility (%)")
        ax1.set_ylabel("Annualized mean return (%)")
        ax1.grid(axis="x")
        ax1.set_title("A. Mean and volatility", loc="left")

        top = cfg.N_INDUSTRIES
        marks = ((pd.Timestamp(cfg.FIRST_FORMATION), "first\nformation", "--", top + 0.5, "right"),
                 (pd.Period(cfg.SAMPLE_START, "M").to_timestamp(), "evaluation start", (0, (1.2, 1.6)), top - 1.35, "left"))
        for when, label, dashes, y, ha in marks:
            reference(ax2, x=when, dashes=dashes)
            ax2.annotate(label, (when, y), xytext=(-3 if ha == "right" else 3, 0), textcoords="offset points",
                         fontsize=note, va="center", ha=ha, multialignment=ha, linespacing=1.0, color=INK)
        ax2.step(usable.index.to_timestamp(), usable.to_numpy(), where="post", color=INK, lw=1.3, zorder=3)
        ax2.set_ylim(int(usable.min()) - 1, top + 1)
        ax2.set_yticks(range(int(usable.min()), top + 1))
        ax2.set_xticks([pd.Timestamp(f"{year}-01-01") for year in range(1970, 2030, 10)])
        ax2.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
        ax2.set_ylabel("Usable industries")
        ax2.set_title("B. Industries with a usable daily return", loc="left")
        fig.tight_layout(h_pad=1.4)
        save(fig, "figure_OA-A1", cfg.APPENDIX_FIGURE_DIR)


def figure_oa_c1(paths: dict) -> None:
    """Rebased net wealth and held exposure of three portfolios in the calendar windows."""
    import matplotlib.dates as mdates
    from src.figures import LINE
    scale = 1.15
    lines = {"E0/H0": ("Raw momentum", LINE["raw"]), "EF/HF": ("Fuzzy system", LINE["fuzzy"]),
             "EV/HB": ("Vol. scaling + buy/hold", LINE["buy_hold"])}     # raw first: managed policies drawn on top
    marks = [pd.Period(m, "M") for m in cfg.CALENDAR_MARKS]
    with plt.rc_context(style(scale)):
        fig, axes = plt.subplots(figsize=(WIDTH_IN, 150 / 25.4), nrows=len(cfg.CALENDAR_WINDOWS), ncols=2, sharey="col")
        for i, (_, label, first, last) in enumerate(cfg.CALENDAR_WINDOWS):
            first, last = pd.Period(first, "M"), pd.Period(last, "M")
            for ax in axes[i]:
                for m in marks:
                    if first <= m <= last:
                        reference(ax, x=m.to_timestamp())
            axes[i, 0].axhline(1.0, color="#9a9a9a", lw=0.6, ls="-", zorder=1)
            for code, (name, line) in lines.items():
                net = paths[code]["net"].loc[first:last]
                x = net.index.to_timestamp()
                wealth = (1.0 + net).cumprod()
                axes[i, 0].plot([x[0] - pd.offsets.MonthBegin(1)] + list(x), [1.0] + list(wealth), label=name, **line)
                axes[i, 1].step(x, paths[code]["exposure"].loc[first:last], where="post", **line)
            for ax in axes[i]:
                ax.xaxis.set_major_locator(mdates.YearLocator())
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
                ax.xaxis.set_minor_locator(mdates.MonthLocator(bymonth=7))
            span = f"{first.year}\u2013{str(last.year)[-2:]}" if first.year != last.year else str(first.year)
            axes[i, 0].set_title(f"{label.capitalize()}, {span}", loc="left")
            axes[i, 1].set_title("Held exposure", loc="left")
            axes[i, 0].set_ylabel("Wealth (start = 1)")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=round(7 * scale, 2), handlelength=2.2,
                   handletextpad=0.5, columnspacing=1.0, borderaxespad=0.2)
        fig.tight_layout(rect=(0, 0.045, 1, 1), h_pad=1.2, w_pad=1.2)
        save(fig, "figure_OA-C1", cfg.APPENDIX_FIGURE_DIR)


def figure_oa_c2(grid: pd.DataFrame, break_even: pd.DataFrame) -> None:
    """Net mean return and net Sharpe ratio of the four policies against the cost rate."""
    from src.figures import LINE
    lines = {"E0/H0": ("Raw momentum", LINE["raw"]), "EV/H0": ("Volatility scaling", LINE["vol_scaling"]),
             "EV/HB": ("Vol. scaling + buy/hold", LINE["buy_hold"]), "EF/HF": ("Fuzzy system", LINE["fuzzy"])}
    point = break_even.loc[("EF/HF", "E0/H0")]
    rates = list(cfg.COST_GRID_BPS)
    with plt.rc_context(style(1.0)):
        fig, (ax1, ax2) = plt.subplots(figsize=(WIDTH_IN, 4.6), nrows=2, ncols=1)
        for code, (name, line) in lines.items():
            ax1.plot(rates, 100 * grid.loc[code, "net_mean"].to_numpy(), label=name, **line)
            ax2.plot(rates, grid.loc[code, "net_sharpe"].to_numpy(), label=name, **line)
        for ax in (ax1, ax2):
            reference(ax, x=cfg.COST_BPS, dashes="--")
            ax.set_xlim(rates[0], rates[-1])
            ax.set_xticks(range(rates[0], rates[-1] + 1, 10))
        ax1.plot([point["rate"]], [100 * point["net_mean"]], marker="o", ms=4.5, mfc="#ffffff", mec="#000000", mew=1.0,
                 ls="none", zorder=5)
        ax1.annotate(f"break-even {point['rate']:.1f} bp", (point["rate"], 100 * point["net_mean"]), xytext=(-6, -12),
                     textcoords="offset points", ha="right", va="top", fontsize=NOTE, color="#000000")
        ax1.text(cfg.COST_BPS, ax1.get_ylim()[1], f" {cfg.COST_BPS} bp", ha="left", va="top", fontsize=NOTE, color=INK)
        ax1.set_ylabel("Net mean return (% a year)")
        ax1.set_title("A. Annualized net mean return", loc="left")
        ax2.set_ylabel("Net Sharpe ratio")
        ax2.set_xlabel("Transaction cost (basis points per dollar traded)")
        ax2.set_title("B. Net Sharpe ratio", loc="left")
        ax1.legend(loc="lower left", fontsize=NOTE, frameon=False)
        fig.tight_layout(h_pad=1.2)
        save(fig, "figure_OA-C2", cfg.APPENDIX_FIGURE_DIR)
