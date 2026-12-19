"""Figures 1 and 2 as vector PDF, drawn at the journal text width in greyscale."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import inference, portfolio
from src import settings as cfg

WIDTH_IN = 108 / 25.4
LINE = {  # one ink, dash pattern and weight per policy or rule, the same in both figures
    "fuzzy": {"color": "#000000", "linestyle": "-", "linewidth": 1.6},
    "buy_hold": {"color": "#2b2b2b", "linestyle": (0, (4.5, 1.8)), "linewidth": 1.2},
    "vol_scaling": {"color": "#5a5a5a", "linestyle": (0, (6, 1.6, 1.2, 1.6)), "linewidth": 1.1},
    "crisp": {"color": "#2b2b2b", "linestyle": (0, (1.0, 1.5)), "linewidth": 1.2},
    "raw": {"color": "#7f7f7f", "linestyle": "-", "linewidth": 0.9},
}
SHADE = "#d6d6d6"
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 7.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": "#707070", "axes.linewidth": 0.6, "axes.labelcolor": "#404040", "axes.titlecolor": "#000000",
    "axes.titlepad": 4, "axes.labelpad": 2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#d2d2d2", "grid.linewidth": 0.45,
    "xtick.color": "#707070", "ytick.color": "#707070", "xtick.labelcolor": "#404040", "ytick.labelcolor": "#404040",
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.pad": 2, "ytick.major.pad": 2,
    "legend.frameon": False, "legend.labelcolor": "#000000", "legend.handlelength": 2.6, "legend.borderaxespad": 0.3,
    "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff", "savefig.facecolor": "#ffffff",
    "lines.solid_capstyle": "round", "lines.dash_capstyle": "round", "pdf.fonttype": 42,
}


def mark(ax, x) -> None:
    """Dotted vertical reference line, stopping below labels placed at the top of the axes."""
    ax.axvline(x, ymax=0.93, color="#3a3a3a", lw=0.8, ls=(0, (1.2, 1.6)), zorder=1)


def save(fig, name: str, folder=cfg.FIGURE_DIR) -> None:
    # Fixed metadata, so that identical inputs give an identical file.
    fig.savefig(folder / f"{name}.pdf", metadata={"Creator": None, "Producer": None, "CreationDate": None})
    plt.close(fig)


def figure_1() -> None:
    """Membership functions with their crisp assignments, and the retention schedules.

    Panels A and B use normalised coordinates with the three knots at zero, one and two.
    """
    x = np.linspace(-0.6, 2.6, 641)
    graded = pd.DataFrame(dict(zip(("low", "medium", "high"), portfolio.membership(x, 0.0, 1.0, 2.0))))
    crisp = portfolio.crisp(graded)
    percentiles = [f"{round(100 * q)}th" for q in cfg.KNOTS]
    entry, hold, zero = cfg.ENTRY_RANK, cfg.HOLD_RANK, cfg.ZERO_RANK

    with plt.rc_context(STYLE):
        fig, ((ax_vol, ax_market), (ax_rank, ax_legend)) = plt.subplots(2, 2, figsize=(WIDTH_IN, 3.9))
        for ax, label, title in ((ax_vol, "Volatility (normalized)", "A. Volatility"),
                                 (ax_market, f"{cfg.MARKET_WINDOW_MONTHS}-month market (normalized)", "B. Weak market")):
            for knot, name in enumerate(percentiles):
                mark(ax, knot)
                ax.text(knot, 1.07, name, ha="center", va="bottom", fontsize=7, color="#404040")
            ax.set_xticks([0, 1, 2])
            ax.set_xlabel(label)
            ax.set_title(title, pad=11, loc="left")
        for term, symbol, at in (("low", "$L$", -0.4), ("medium", "$M$", 1.0), ("high", "$H$", 2.4)):
            ax_vol.plot(x, crisp[term], **LINE["crisp"], label="Crisp assignment" if term == "low" else None)
            ax_vol.plot(x, graded[term], **LINE["fuzzy"], label="Graded (fuzzy) rule" if term == "low" else None)
            centred = term != "medium"      # the medium label sits beside the knot line, not on it
            ax_vol.text(at if centred else 1.07, 0.9 if centred else 0.66, symbol,
                        ha="center" if centred else "left", va="top", fontsize=8, color="#000000")
        ax_market.plot(x, crisp["low"], **LINE["crisp"], label="Crisp assignment")
        ax_market.plot(x, graded["low"], **LINE["fuzzy"], label="Graded (fuzzy) rule")
        ax_market.text(-0.4, 0.9, "$B$", ha="center", va="top", fontsize=8, color="#000000")

        ranks = np.arange(1, cfg.N_INDUSTRIES + 1, dtype=float)
        buy_hold = rf"Buy/hold $\mathbf{{1}}\{{q\leq{hold}\}}$"
        ax_rank.axvspan(0.5, entry + 0.5, color=SHADE, zorder=0, lw=0, label=f"Entry ranks 1 to {entry}")
        for rank in (entry, hold, zero):
            mark(ax_rank, rank)
        ax_rank.step(ranks, portfolio.buy_hold_grade(ranks), where="mid", **LINE["buy_hold"], label=buy_hold)
        ax_rank.plot(ranks, portfolio.retention_grade(ranks), **LINE["fuzzy"], label="Graded (fuzzy) rule")
        ax_rank.text(zero + 0.8, 0.45, r"$\mu(q)$", ha="left", va="center", fontsize=8, color="#000000")
        ax_rank.set_xticks([1, entry, hold, zero, cfg.N_INDUSTRIES])
        ax_rank.set_xlabel("Side-specific rank $q$")
        ax_rank.set_title("C. Incumbent retention", pad=4, loc="left")
        for ax in (ax_vol, ax_market, ax_rank):
            ax.set_ylim(-0.05, 1.12)
            ax.set_yticks([0, 0.5, 1])
        ax_vol.set_ylabel("Membership grade")
        ax_rank.set_ylabel("Retention grade")

        handles = {}
        for ax in (ax_vol, ax_market, ax_rank):
            for handle, label in zip(*ax.get_legend_handles_labels()):
                handles.setdefault(label, handle)
        order = ["Graded (fuzzy) rule", "Crisp assignment", buy_hold, f"Entry ranks 1 to {entry}"]
        ax_legend.axis("off")
        ax_legend.legend([handles[label] for label in order], order, loc="center left", handlelength=3.0)
        fig.tight_layout(h_pad=1.0, w_pad=1.2)
        save(fig, "figure_1")


def figure_2(paths: dict[str, pd.DataFrame]) -> None:
    """Net wealth (log scale) and drawdowns of the four policies.

    The shaded interval is raw momentum's maximum drawdown, from the month after its peak to the
    trough; the dotted line marks raw momentum's worst month.
    """
    policies = {"E0/H0": ("Raw momentum", "raw"), "EV/H0": ("Volatility scaling", "vol_scaling"),
                "EV/HB": ("Vol. scaling + buy/hold", "buy_hold"), "EF/HF": ("Fuzzy system", "fuzzy")}
    raw = paths["E0/H0"]["net"]
    raw_drawdown = inference.drawdown(raw)
    trough = raw_drawdown.idxmin()
    at_peak = raw_drawdown.loc[:trough] == 0
    first = at_peak[at_peak].index[-1] + 1 if at_peak.any() else raw.index[0]

    with plt.rc_context(STYLE):
        fig, (ax_wealth, ax_drawdown) = plt.subplots(2, 1, figsize=(WIDTH_IN, 4.4), sharex=True,
                                                     gridspec_kw={"height_ratios": [2, 1]})
        for ax in (ax_wealth, ax_drawdown):
            ax.axvspan(first.to_timestamp(), trough.to_timestamp(), color=SHADE, zorder=0, lw=0)
            mark(ax, raw.idxmin().to_timestamp())
        for code, (label, style) in policies.items():      # raw momentum first, managed policies on top
            net = paths[code]["net"]
            months = net.index.to_timestamp()
            ax_wealth.plot(months, (1.0 + net).cumprod().to_numpy(), label=label, **LINE[style])
            ax_drawdown.plot(months, 100 * inference.drawdown(net).to_numpy(), **LINE[style])
        ax_wealth.set_yscale("log")
        ax_wealth.set_ylabel("Net wealth (log scale)")
        ax_wealth.legend(handlelength=3.0, loc="upper left")
        ax_drawdown.set_ylabel("Drawdown (%)")
        fig.tight_layout(h_pad=0.6)
        save(fig, "figure_2")
