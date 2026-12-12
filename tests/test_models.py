import numpy as np
import pandas as pd
import pytest

from climatemodelea import models


def test_forecast_table(trained):
    out, metrics = trained
    fc = pd.read_csv(out / "forecast_temperature.csv")
    future = fc[fc["observed"].isna()]
    assert len(future) == 3
    assert (future["lower"] <= future["forecast"]).all() and (future["forecast"] <= future["upper"]).all()
    assert metrics["arima_temperature"]["order"] == [1, 1, 1]
    for name in ["arima_temperature.pkl", "arima_rainfall.pkl", "rf_emissions.pkl", "metrics.json"]:
        assert (out / name).exists()


def test_rf_beats_naive_on_trending_data(trained):
    _, metrics = trained
    rf = metrics["rf_emissions"]
    assert rf["beats_naive"], rf
    assert rf["r2"] > 0.9


def test_rf_extrapolates_above_training_range():
    years = range(2000, 2025)
    df = pd.DataFrame([{"year": y, "country": c, "emissions": b * 1.05 ** (y - 2000)}
                       for c, b in [("A", 10), ("B", 50)] for y in years])
    _, _, preds, _ = models.emissions_model(df, holdout=5)
    test = preds[preds["split"] == "test"]
    train_max = df[(df["country"] == "B") & (df["year"] <= 2019)]["emissions"].max()
    assert test[test["country"] == "B"]["predicted"].max() > train_max


def test_auto_order_on_trend():
    y = pd.Series(0.03 * np.arange(30) + np.random.default_rng(0).normal(0, 0.1, 30))
    p, d, q = models.select_order(y)
    assert 0 <= p <= 2 and 0 <= d <= 1 and 0 <= q <= 2


def test_short_series_rejected():
    df = pd.DataFrame({"year": range(2010, 2020), "anomaly": np.linspace(0, 1, 10)})
    with pytest.raises(ValueError):
        models.arima_series(df, "anomaly", holdout=5)
