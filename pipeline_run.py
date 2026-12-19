"""Regenerate the tables and figures of "What Does Fuzzy Management Add to Industry Momentum?".

    python pipeline_run.py

Reads the two archived input files from data/raw/ and writes outputs/tables/ and outputs/figures/.
"""

import pandas as pd

from src import data, figures, inference, portfolio, tables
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


if __name__ == "__main__":
    main()
