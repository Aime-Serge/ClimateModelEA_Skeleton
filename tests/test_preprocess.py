import json

import numpy as np
import pandas as pd

from climatemodelea import preprocess


def test_outputs_and_columns(processed):
    temp = pd.read_csv(processed / "temperature.csv")
    rain = pd.read_csv(processed / "rainfall.csv")
    em = pd.read_csv(processed / "emissions.csv")
    assert list(temp.columns) == ["year", "temp_c", "anomaly", "n_stations"]
    assert list(rain.columns) == ["year", "rainfall_mm", "anomaly_pct", "n_stations"]
    assert list(em.columns) == ["year", "country", "emissions"]
    assert temp["year"].tolist() == list(range(1991, 2025))


def test_anomaly_is_zero_mean_over_baseline(processed):
    temp = pd.read_csv(processed / "temperature.csv")
    base = temp[temp["year"].between(1991, 2020)]
    assert abs(base["anomaly"].mean()) < 1e-2
    meta = json.loads((processed / "metadata.json").read_text())
    assert meta["temperature_baseline"]["start"] == 1991
    assert meta["sources"]["temperature"] == ["synthetic"]


def test_cleaning_rules(tmp_path):
    months = pd.period_range("2000-01", "2001-12", freq="M").strftime("%Y-%m")
    rows = [{"date": d, "station": "A", "country": "X", "temp_c": 20.0} for d in months]
    rows[3]["temp_c"] = 99  # out of range -> removed, then one-month gap interpolated
    rows.append(dict(rows[0]))  # duplicate -> dropped
    for d in pd.period_range("2000-01", "2000-06", freq="M").strftime("%Y-%m"):
        rows.append({"date": d, "station": "B", "country": "X", "temp_c": 25.0})  # 6 months only
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.DataFrame(rows).to_csv(raw / "temperature_raw.csv", index=False)
    _, meta = preprocess.run(raw, tmp_path / "out")
    report = meta["cleaning"]["temperature"]
    assert report["out_of_range"] == 1
    assert report["interpolated"] == 1
    assert report["station_years_dropped"] == 1  # station B's short year
    temp = pd.read_csv(tmp_path / "out" / "temperature.csv")
    assert temp["n_stations"].tolist() == [1, 1]
    assert np.allclose(temp["temp_c"], 20.0)


def test_station_dropout_does_not_shift_anomaly(tmp_path):
    rows = []
    for year in range(1991, 2021):
        for m in range(1, 13):
            rows.append({"date": f"{year}-{m:02d}", "station": "cool", "country": "X", "temp_c": 15.0})
            if year < 2010:  # the warm station stops reporting
                rows.append({"date": f"{year}-{m:02d}", "station": "warm", "country": "X", "temp_c": 28.0})
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.DataFrame(rows).to_csv(raw / "temperature_raw.csv", index=False)
    preprocess.run(raw, tmp_path / "out")
    temp = pd.read_csv(tmp_path / "out" / "temperature.csv")
    assert np.allclose(temp["anomaly"], 0.0)


def test_missing_inputs_are_skipped(tmp_path):
    written, _ = preprocess.run(tmp_path / "nothing", tmp_path / "out")
    assert written == []
