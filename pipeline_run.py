"""Regenerate the tables and figures of "What Does Fuzzy Management Add to Industry Momentum?".

    python pipeline_run.py

Reads the archived input files from data/raw/. The article's tables and figures are written to
outputs/tables/ and outputs/figures/, those of the online appendix to outputs/appendix/.
"""

import pandas as pd

from src import appendix, appendix_figures, appendix_tables, data, figures, inference, portfolio, tables
from src import settings as cfg


def main() -> None:
    # 1. Inputs: daily industry returns, the momentum signal and the market return.
    inputs = data.load()

    # 2. Portfolio paths: three holding books, each book's exposure rules, then the trading ledger.
    books = {rule: portfolio.build_book(inputs, rule) for rule in ("H0", "HB", "HF")}
    exposure = {rule: portfolio.exposures(book, inputs) for rule, book in books.items()}
    paths = portfolio.policy_paths(inputs, books, exposure)

    # 3. Statistics: performance, exposure changes, the two paired tests, periods and design alternatives.
    stats = pd.DataFrame({code: inference.summary(path) for code, path in paths.items()})
    changes = pd.DataFrame({code: inference.exposure_changes(paths[code]["exposure"])
                            for code in ("EF/HF", "EC/HF", "EV/HF")})
    tests = inference.headline_tests(paths)
    periods = inference.period_stability(paths)
    baseline = inference.design_row({"EF": paths["EF/HF"], "EC": paths["EC/HF"]}, paths)
    designs = [(label, [inference.design_row(portfolio.design_paths(inputs, books, change), paths)
                        for change in alternatives]) for label, alternatives in cfg.DESIGN_ALTERNATIVES]

    # 4. Outputs: one file per numbered table and figure of the paper.
    cfg.TABLE_DIR.mkdir(parents=True, exist_ok=True)
    cfg.FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    tables.table_1()
    tables.table_2(stats, tests)
    tables.table_3(stats)
    tables.table_4(stats, changes)
    tables.table_5(periods, designs, baseline)
    tables.table_a1(portfolio.ledger_example())
    figures.figure_1()
    figures.figure_2(paths)

    # 5. Online appendix.
    online_appendix(inputs, books, exposure, paths, tests, periods)


def online_appendix(inputs, books, exposure, paths, tests, periods) -> None:
    """The tables and figures of the online appendix, in its order."""
    cfg.APPENDIX_TABLE_DIR.mkdir(parents=True, exist_ok=True)
    cfg.APPENDIX_FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    rules = portfolio.policy_rules(inputs, exposure)

    # Part OA-A: the industries.
    coverage, facts = appendix.industry_coverage(inputs)
    appendix_tables.table_oa_a1(coverage, facts)
    appendix_figures.figure_oa_a1(coverage, facts)

    # Part OA-B: settings, the ledger example, the two capital conventions and the comparisons.
    by_rate = appendix.cost_rate_paths(inputs, books, rules)
    appendix_tables.table_oa_b1(appendix.first_dates(inputs, books, exposure))
    appendix_tables.table_oa_b2(appendix.ledger_example())
    appendix_tables.table_oa_b3(appendix.capital_conventions(inputs, books, rules, appendix.MAIN))
    appendix_tables.table_oa_b4()

    # Part OA-C: adverse periods, costs, design, benchmarks with the same information, periods and trades.
    scaled, scaling = appendix.scaled_paths(inputs, books, rules, paths)
    contrasts = appendix.contrasts(paths, scaled)
    appendix_tables.table_oa_c1(appendix.adverse_episodes(paths), appendix.own_drawdowns(paths))
    appendix_tables.table_oa_c2({name: appendix.window_outcomes(paths, first, last)
                                 for name, _, first, last in cfg.EPISODE_WINDOWS + cfg.CALENDAR_WINDOWS})
    appendix_figures.figure_oa_c1(paths)
    appendix_tables.table_oa_c3(statistics({key: path for key, path in by_rate.items()}, by_rate=True),
                                {key: appendix.drawdown_dates(path["net"])["recovery"] for key, path in by_rate.items()})
    grid, break_even = appendix.cost_grid(inputs, books, rules)
    appendix_tables.table_oa_c4(grid, break_even)
    appendix_figures.figure_oa_c2(grid, break_even)
    designs = appendix.design_rows(inputs, books, exposure, paths)
    appendix_tables.table_oa_c5(designs, paths)
    same, differences, same_facts = appendix.same_information(inputs, books, exposure, paths)
    appendix_tables.table_oa_c6(statistics(same), differences, appendix.SAME_INFORMATION, same_facts)
    controllers = {"Graded exposure (EF/HF)": paths["EF/HF"], "Crisp exposure (EC/HF)": paths["EC/HF"],
                   "Volatility scaling (EV/HF)": paths["EV/HF"], "Market-aware vol.\\ scaling (HF book)": same["EM/HF"]}
    distribution = pd.DataFrame({name: {**appendix.change_distribution(path["exposure"]), "transitions": len(path) - 1}
                                 for name, path in controllers.items()}).T
    crisp_sizes = paths["EC/HF"]["exposure"].diff().dropna().abs().round(9).value_counts().sort_index()
    appendix_tables.table_oa_c7(distribution, designs, crisp_sizes)
    details, without = appendix.period_details(paths)
    appendix_tables.table_oa_c8(periods, details, without, tests)
    appendix_tables.table_oa_c9(contrasts)
    appendix_tables.table_oa_c10(appendix.retention_trades(inputs, books, rules, paths), appendix.CATEGORIES)
    appendix_tables.table_oa_c11(statistics({**{code: paths[code] for code in ("EF/HF", "EV/HF")}, **scaled}), scaling, contrasts)


def statistics(paths: dict, by_rate: bool = False) -> pd.DataFrame:
    """Summary statistics of several paths, with the largest held exposure and the count of large changes."""
    table = pd.DataFrame({key: inference.summary(path, key[0] if by_rate else cfg.COST_BPS) for key, path in paths.items()}).T
    table["max_exposure"] = [path["exposure"].max() for path in paths.values()]
    table["large_changes"] = [inference.exposure_changes(path["exposure"])["large_changes"] for path in paths.values()]
    return table


if __name__ == "__main__":
    main()
