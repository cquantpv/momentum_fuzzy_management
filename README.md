# What Does Fuzzy Management Add to Industry Momentum?

This repository regenerates the tables and figures of the paper and of its online appendix from the
provider's raw files. It builds 12-1 momentum portfolios on the 49 Fama-French industries, applies
the paper's exposure and retention rules, charges trading costs through a net-capital ledger, and
compares the resulting policies over the 582 holding months from January 1978 to June 2026. The
paper and its online appendix are in `manuscript.pdf` and `online_appendix.pdf`.

## Requirements

Tested with Python 3.13.7 on Windows 11. The pinned packages are in `requirements.txt`
(numpy 2.4.2, pandas 3.0.0, matplotlib 3.10.8).

## Setup

Windows PowerShell, from the repository folder (quote the path if it contains spaces):

```powershell
Set-Location "path\to\this repository"
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell refuses to run the activation script, allow scripts for the current session first:
`Set-ExecutionPolicy -Scope Process RemoteSigned`.

macOS or Linux:

```bash
cd "path/to/this repository"
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Data

The inputs are three files of the Kenneth R. French Data Library
(<https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html>). All three are included in
`data/raw/`.

| File | Library item | SHA-256 |
|---|---|---|
| `49_Industry_Portfolios_Daily.csv` | 49 Industry Portfolios [Daily], CSV | `7c006964f8d3db98d593ca8b7bea91945be372df1ad2a0dab54c17d0a036c81b` |
| `F-F_Research_Data_5_Factors_2x3.csv` | Fama/French 5 Factors (2x3), CSV | `6973d875fd92308133f1569a3318e1e95e22b2b506ed8f5815245b8b4ad9eecb` |
| `Siccodes49.txt` | 49 Industry Portfolios, industry definitions | `5d0c29b0325078ac3a51829840569af2d12eaed537328f979b6c56447c24827f` |

The paper uses the vintage whose files state "This file was created using the 202606 CRSP database",
with daily returns through 30 June 2026. The library rebuilds the full history every month and
historical returns can change, so a later download will generally not match. The pipeline checks the
SHA-256 of every file and stops if one differs; it never substitutes other data. The files are the
provider's and are included unchanged so that the results can be reproduced.

To check a file in PowerShell:

```powershell
Get-FileHash "data\raw\49_Industry_Portfolios_Daily.csv" -Algorithm SHA256
```

## Run

```powershell
python pipeline_run.py
```

The run takes about one minute and writes 27 files under `outputs/`: eight for the article and nineteen
for the online appendix.

| Output | Paper |
|---|---|
| `outputs/tables/table_1.tex` | Table 1: policies and the fuzzy exposure rules |
| `outputs/tables/table_2.tex` | Table 2: net performance, paired inference, return decomposition |
| `outputs/tables/table_3.tex` | Table 3: downside outcomes at actual and matched mean exposure |
| `outputs/tables/table_4.tex` | Table 4: exposure and retention component comparisons |
| `outputs/tables/table_5.tex` | Table 5: stability over time and design sensitivity |
| `outputs/tables/table_A1.tex` | Table A.1: illustrative net-capital ledger |
| `outputs/figures/figure_1.pdf` | Figure 1: membership functions, crisp assignments and retention schedules |
| `outputs/figures/figure_2.pdf` | Figure 2: net wealth and drawdowns of the four policies |
| `outputs/appendix/tables/table_OA-A1.tex` | Table OA-A.1: industry definitions, coverage and returns |
| `outputs/appendix/tables/table_OA-B1.tex` to `table_OA-B4.tex` | Tables OA-B.1 to OA-B.4: settings, ledger example, capital conventions, comparison definitions |
| `outputs/appendix/tables/table_OA-C1.tex` to `table_OA-C11.tex` | Tables OA-C.1 to OA-C.11: adverse periods, transaction costs, design sensitivity, benchmarks with the same information, exposure changes, period stability, component contrasts, executed trades, matching diagnostics |
| `outputs/appendix/figures/figure_OA-A1.pdf` | Figure OA-A.1: the industry universe |
| `outputs/appendix/figures/figure_OA-C1.pdf` | Figure OA-C.1: wealth and exposure in three calendar windows |
| `outputs/appendix/figures/figure_OA-C2.pdf` | Figure OA-C.2: net mean return and net Sharpe ratio against the cost rate |

Each table of the article is a LaTeX `table` environment that needs only the `booktabs` and `array`
packages. The appendix tables are `longtable` environments, one per panel, and also need `longtable`
and `amsmath`.
The tables carry the paper's labels and refer to its equations and online-appendix tables with
`\ref`, so they are meant to be `\input` into the paper, or compiled with its `.aux` files through
the `xr` and `hyperref` packages. Compiled on their own, those references print "??".

## Code

| File | Content |
|---|---|
| `pipeline_run.py` | The workflow: inputs, portfolio paths, statistics, outputs |
| `src/settings.py` | Sample, portfolio rules, costs, bootstrap settings and input checksums |
| `src/data.py` | Input validation, daily returns, month-end index levels, signal, market return |
| `src/portfolio.py` | Holding books, exposure rules, trading ledger, policy paths |
| `src/inference.py` | Performance statistics, paired circular block bootstrap, Holm adjustment |
| `src/tables.py`, `src/figures.py` | Formatting of the article's tables and figures |
| `src/appendix.py` | Calculations of the online appendix: coverage, capital conventions, adverse periods, cost grid, design rows, benchmarks with the same information, periods, trades by rank category |
| `src/appendix_tables.py`, `src/appendix_figures.py` | Formatting of the appendix tables and figures |
