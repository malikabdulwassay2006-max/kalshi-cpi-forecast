"""Three forecasters and an expanding-window walk-forward. Each forecast uses only earlier months."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

AR_COLS = ["cpi_lag1", "cpi_lag2", "cpi_lag3"]
RIDGE_COLS = AR_COLS + ["core_lag1", "gas_mom", "unrate_chg", "wage_mom"]
MODELS = ["naive", "ar3", "ridge"]


def forecast_one(train, row):
    """Fit on `train` (earlier months only) and forecast `row`."""
    ar = LinearRegression().fit(train[AR_COLS], train["y"])
    ridge = make_pipeline(
        StandardScaler(), RidgeCV(alphas=[0.1, 1, 10, 100, 1000], cv=TimeSeriesSplit(n_splits=5))
    ).fit(train[RIDGE_COLS], train["y"])
    x_ar, x_ridge = row[AR_COLS].to_frame().T.astype(float), row[RIDGE_COLS].to_frame().T.astype(float)
    return {
        "naive": float(row["cpi_lag1"]),  # same as last month
        "ar3": float(ar.predict(x_ar)[0]),
        "ridge": float(ridge.predict(x_ridge)[0]),
    }


def walk_forward(df, min_train=60):
    """For each month after the first `min_train`, train on all earlier months and forecast it."""
    df = df.dropna(subset=RIDGE_COLS + ["y"]).sort_index()
    rows = []
    for i in range(min_train, len(df)):
        train, row = df.iloc[:i], df.iloc[i]
        assert train.index.max() < df.index[i], "look-ahead: training data must be strictly earlier"
        rows.append({"month": df.index[i], "y": row["y"], **forecast_one(train, row)})
    return pd.DataFrame(rows).set_index("month")


def add_sigma(wf, window=36, min_n=24):
    """Forecast spread = RMSE of the model's previous walk-forward errors (never the current month's)."""
    out = wf.copy()
    for m in MODELS:
        err2 = (wf["y"] - wf[m]) ** 2
        out[f"sigma_{m}"] = err2.shift(1).rolling(window, min_periods=min_n).mean() ** 0.5
    return out
