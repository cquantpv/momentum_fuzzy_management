"""Study settings: inputs, sample, portfolio rules, costs and inference."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
TABLE_DIR = ROOT / "outputs" / "tables"
FIGURE_DIR = ROOT / "outputs" / "figures"

# Kenneth R. French Data Library files. The provider rebuilds the full history
# every month, so the archived vintage is identified by content hash.
DATA_LIBRARY_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"
VINTAGE = "202606 CRSP database"
INDUSTRY_FILE = "49_Industry_Portfolios_Daily.csv"
FACTOR_FILE = "F-F_Research_Data_5_Factors_2x3.csv"
SHA256 = {
    INDUSTRY_FILE: "7c006964f8d3db98d593ca8b7bea91945be372df1ad2a0dab54c17d0a036c81b",
    FACTOR_FILE: "6973d875fd92308133f1569a3318e1e95e22b2b506ed8f5815245b8b4ad9eecb",
}
INDUSTRY_TABLE = "Average Value Weighted Returns -- Daily"
MISSING_BELOW = -99.98          # the provider codes missing values as -99.99 or -999
N_INDUSTRIES = 49
PANEL_START = "1963-07-01"      # daily history used; earlier rows of the file are ignored

# Timing. A formation date is the last trading day of month t; its positions
# earn the return of holding month t + 1.
FIRST_FORMATION = "1976-03-31"
SAMPLE_START, SAMPLE_END = "1978-01", "2026-06"   # holding months
PERIODS = {                                        # three equal slices of the sample
    "Early": ("1978-01", "1994-02"),
    "Middle": ("1994-03", "2010-04"),
    "Late": ("2010-05", "2026-06"),
}

# Momentum signal P(t-1) / P(t-12) - 1 on month-end index levels.
SIGNAL_LAG, SIGNAL_LOOKBACK = 1, 12

# Holding books.
ENTRY_RANK = 5                  # equal-weighted entry set on each side
HOLD_RANK = 13                  # buy/hold range keeps incumbents through this rank
ZERO_RANK = 21                  # graded retention reaches zero at this rank

# Exposure states and rules.
VOL_WINDOW_DAYS = 126
TRADING_DAYS = 252
MARKET_WINDOW_MONTHS = 24
KNOTS = (0.20, 0.50, 0.80)      # expanding percentiles of each state's own history
STATE_BURN_IN = 12              # valid observations required before a state is graded
OUTPUT_LOW, OUTPUT_MEDIUM, OUTPUT_HIGH, OUTPUT_WEAK_HIGH = 1.5, 1.0, 0.5, 0.0
EXPOSURE_CAP = 1.5              # cap of volatility scaling; also the fuzzy maximum
LARGE_CHANGE = 0.5              # monthly exposure change counted as large

# Trading costs and annualisation.
COST_BPS = 25                   # per dollar traded
MONTHS_PER_YEAR = 12
DEEP_DRAWDOWN = 0.30            # threshold of the "months below peak" share

# Paired circular block bootstrap.
BLOCK_MONTHS = 6
DRAWS = 5000
SEED = 20260920
PERIOD_SEEDS = {"Early": 20260921, "Middle": 20260922, "Late": 20260923}
CONFIDENCE = 95

# Design alternatives of Table 5, Panel B: each changes one feature of the baseline.
DESIGN_ALTERNATIVES = [
    ("Volatility knots 10/50/90; 30/50/70",
     [{"vol_knots": (0.10, 0.50, 0.90)}, {"vol_knots": (0.30, 0.50, 0.70)}]),
    ("Market knots 10/50/90; 30/50/70",
     [{"market_knots": (0.10, 0.50, 0.90)}, {"market_knots": (0.30, 0.50, 0.70)}]),
    ("High-volatility output 0.4; 0.6", [{"output_high": 0.4}, {"output_high": 0.6}]),
    ("Weak-market rule removed", [{"weak_market_rule": False}]),
    ("Retention endpoint 17; 25", [{"zero_rank": 17}, {"zero_rank": 25}]),
    ("Smooth retention grade", [{"smooth": True}]),
]

# Illustrative ledger of Table A.1: one industry long, one short, unchanged prices.
EXAMPLE_DATES = 2
