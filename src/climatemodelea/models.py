"""Train the forecasting and emissions models on the processed CSVs.

ARIMA (statsmodels) on annual temperature anomaly and rainfall:
  * order chosen by AIC over a small grid unless --order is given (e.g. "1,1,1")
  * skill checked on the last --holdout years against a persistence forecast
  * refit on the full record, forecast --horizon years with a 95% interval
Random Forest (scikit-learn) on country emissions:
  * target: year-on-year log growth (a forest cannot extrapolate levels past its training range)
  * features: year, log previous-year emissions, previous year's growth, country (one-hot)
  * one-step-ahead test on the last --holdout years against "same as last year"

Outputs in --out:
  forecast_temperature.csv, forecast_rainfall.csv   year, observed, fitted, forecast, lower, upper
  emissions_predictions.csv                         year, country, observed, predicted, split
  metrics.json                                      orders, holdout errors, R2, feature importances
  arima_temperature.pkl, arima_rainfall.pkl, rf_emissions.pkl

    python -m climatemodelea.models --data data/ --out models/
"""

import argparse
import itertools
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from statsmodels.tsa.arima.model import ARIMA

SEED = 42


def _fit_arima(y, order):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ARIMA(y, order=order, trend="t" if order[1] == 1 else "ct" if order[1] == 0 else "n").fit()


def select_order(y, max_p=2, max_d=1, max_q=2):
    """Lowest-AIC ARIMA order over a small grid; annual climate series rarely need more."""
    best = None
    for order in itertools.product(range(max_p + 1), range(max_d + 1), range(max_q + 1)):
        try:
            aic = _fit_arima(y, order).aic
        except (ValueError, np.linalg.LinAlgError):
            continue
        if np.isfinite(aic) and (best is None or aic < best[0]):
            best = (aic, order)
    return best[1] if best else (1, 1, 1)


def arima_series(df, column, order=None, holdout=5, horizon=5):
    df = df.sort_values("year")
    years = df["year"].to_numpy()
    y = pd.Series(df[column].to_numpy(dtype=float), index=pd.RangeIndex(len(df)))
    if len(y) < holdout + 10:
        raise ValueError(f"{column}: {len(y)} years is too short for a {holdout}-year holdout")

    order = tuple(order) if order else select_order(y[:-holdout])
    train, test = y[:-holdout], y[-holdout:]
    test_fc = _fit_arima(train, order).forecast(holdout)
    persistence = np.repeat(train.iloc[-1], holdout)
    skill = {
        "order": list(order),
        "holdout_years": [int(v) for v in years[-holdout:]],
        "rmse": float(np.sqrt(np.mean((test.to_numpy() - test_fc.to_numpy()) ** 2))),
        "mae": float(mean_absolute_error(test, test_fc)),
        "persistence_rmse": float(np.sqrt(np.mean((test.to_numpy() - persistence) ** 2))),
    }
    skill["beats_persistence"] = skill["rmse"] < skill["persistence_rmse"]

    model = _fit_arima(y, order)
    fitted = model.fittedvalues.to_numpy().copy()
    if order[1] > 0:
        fitted[: order[1]] = np.nan  # the first differenced values have no real fit
    pred = model.get_forecast(horizon)
    ci = pred.conf_int(alpha=0.05).to_numpy()
    future = np.arange(years[-1] + 1, years[-1] + 1 + horizon)
    hist = pd.DataFrame({"year": years, "observed": y.to_numpy(), "fitted": fitted})
    fut = pd.DataFrame({"year": future, "forecast": pred.predicted_mean.to_numpy(),
                        "lower": ci[:, 0], "upper": ci[:, 1]})
    # repeat the last observation as the forecast's first point so the dashed line joins the record
    joint = pd.DataFrame({"year": [years[-1]], "forecast": [y.iloc[-1]], "lower": [y.iloc[-1]], "upper": [y.iloc[-1]]})
    table = hist.merge(pd.concat([joint, fut]), on="year", how="outer").sort_values("year")
    return model, table.round(4), skill


def _emission_features(df):
    df = df.sort_values(["country", "year"]).copy()
    g = df.groupby("country")["emissions"]
    df["lag1"] = g.shift(1)
    df["lag_growth"] = np.log(df["lag1"] / g.shift(2))
    df["growth"] = np.log(df["emissions"] / df["lag1"])
    df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=["lag1", "lag_growth", "growth"])
    X = pd.concat([df[["year", "lag_growth"]], np.log(df[["lag1"]]),
                   pd.get_dummies(df["country"], prefix="country", dtype=float)], axis=1)
    return df, X


def emissions_model(df, holdout=5):
    """Random Forest on year-on-year log growth, so predictions can extend past the training range.

    A forest predicting the level directly cannot exceed the highest value it was trained on,
    which fails for any series that keeps growing.
    """
    df = df[df["emissions"] > 0]
    df, X = _emission_features(df)
    cutoff = df["year"].max() - holdout
    train, test = df["year"] <= cutoff, df["year"] > cutoff
    rf = RandomForestRegressor(n_estimators=500, min_samples_leaf=3, random_state=SEED)
    rf.fit(X[train], df.loc[train, "growth"])
    pred_test = df.loc[test, "lag1"] * np.exp(rf.predict(X[test]))  # one-step-ahead
    observed = df.loc[test, "emissions"]
    metrics = {
        "target": "log(emissions / previous year)",
        "train_years": [int(df.loc[train, "year"].min()), int(cutoff)],
        "test_years": [int(cutoff + 1), int(df["year"].max())],
        "r2": float(r2_score(observed, pred_test)),
        "mae": float(mean_absolute_error(observed, pred_test)),
        "naive_mae": float(mean_absolute_error(observed, df.loc[test, "lag1"])),
    }
    metrics["beats_naive"] = metrics["mae"] < metrics["naive_mae"]
    imp = sorted(zip(X.columns, rf.feature_importances_), key=lambda t: -t[1])
    metrics["feature_importance"] = {k: round(float(v), 4) for k, v in imp}
    rf.fit(X, df["growth"])  # final model on all years
    out = df[["year", "country"]].assign(observed=df["emissions"], predicted=np.nan, split="train")
    out.loc[test, "predicted"] = pred_test
    out.loc[test, "split"] = "test"
    return rf, list(X.columns), out.round(4), metrics


def run(data_dir, out_dir, order=None, holdout=5, horizon=5):
    data, out = Path(data_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    metrics, written = {}, []
    for name, column in [("temperature", "anomaly"), ("rainfall", "rainfall_mm")]:
        path = data / f"{name}.csv"
        if not path.exists():
            print(f"  skipped {name}: {path} not found")
            continue
        model, table, skill = arima_series(pd.read_csv(path), column, order, holdout, horizon)
        table.to_csv(out / f"forecast_{name}.csv", index=False)
        joblib.dump(model, out / f"arima_{name}.pkl")
        metrics[f"arima_{name}"] = {"target": column, **skill}
        written.append(out / f"forecast_{name}.csv")
    path = data / "emissions.csv"
    if path.exists():
        rf, features, preds, m = emissions_model(pd.read_csv(path), holdout)
        preds.to_csv(out / "emissions_predictions.csv", index=False)
        joblib.dump({"model": rf, "features": features}, out / "rf_emissions.pkl")
        metrics["rf_emissions"] = m
        written.append(out / "emissions_predictions.csv")
    else:
        print(f"  skipped emissions: {path} not found")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    return written, metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", default="data/")
    parser.add_argument("--out", default="models/")
    parser.add_argument("--order", help='ARIMA order "p,d,q"; default: chosen by AIC')
    parser.add_argument("--holdout", type=int, default=5)
    parser.add_argument("--horizon", type=int, default=5)
    args = parser.parse_args(argv)
    order = tuple(int(v) for v in args.order.split(",")) if args.order else None
    print("Training models...")
    written, metrics = run(args.data, args.out, order, args.holdout, args.horizon)
    for path in written:
        print(f"  wrote {path}")
    for name, m in metrics.items():
        if name.startswith("arima"):
            print(f"  {name}: order {tuple(m['order'])}, holdout RMSE {m['rmse']:.3f} "
                  f"(persistence {m['persistence_rmse']:.3f})")
        else:
            print(f"  {name}: test R2 {m['r2']:.3f}, MAE {m['mae']:.3f} (naive {m['naive_mae']:.3f})")


if __name__ == "__main__":
    main()
