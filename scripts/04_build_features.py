"""Build point-in-time features for every CPI month. Run: python3 scripts/04_build_features.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cpi_kalshi.features import FEATURES, build_features, load_vintages  # noqa: E402

f = load_vintages("data/processed/fred_vintages.csv")
df = build_features(f)
df.to_csv("data/processed/features.csv")
print("months built:", len(df), "|", df.index.min().date(), "to", df.index.max().date())
print("months with all features:", int(df[FEATURES + ["y"]].notna().all(axis=1).sum()))
print("missing values per feature:\n", df[FEATURES + ["y"]].isna().sum().to_string())
print("\nsanity check, first and last rows (release day should be mid-month AFTER the CPI month):")
print(df[["release_day", "info_day", "y", "cpi_lag1"]].iloc[[0, 1, -2, -1]].to_string())
