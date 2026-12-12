import pandas as pd

from climatemodelea import download, preprocess


def fake_fetch(url, params):
    if "power.larc" in url:
        months = {f"{y}{m:02d}": 20.0 + m / 10 for y in range(params["start"], params["end"] + 1) for m in range(1, 14)}
        rain = {k: 3.0 for k in months}
        rain[f"{params['start']}02"] = download.MISSING
        return {"properties": {"parameter": {"T2M": months, "PRECTOTCORR": rain}}}
    rows = [{"date": str(y), "country": {"value": c}, "value": 1.5 * (y - 1990)}
            for c in ["Rwanda", "Kenya"] for y in range(1991, 1996)]
    rows.append({"date": "1996", "country": {"value": "Kenya"}, "value": None})
    return [{"page": 1}, rows]


def fake_owid(url, usecols):
    return pd.DataFrame([{"country": c, "year": y, "iso_code": iso, "total_ghg_excluding_lucf": v}
                         for c, iso, v in [("Rwanda", "RWA", 5.0), ("Kenya", "KEN", None), ("France", "FRA", 400.0)]
                         for y in range(1989, 1997)])


def test_owid_filters_countries_years_and_missing():
    rows = download.owid(["RWA", "KEN"], 1991, 1995, read_csv=fake_owid)
    assert len(rows) == 5 and {r[1] for r in rows} == {"Rwanda"}


def test_download_writes_preprocessable_files(tmp_path):
    raw = download.run(tmp_path / "raw", start=1991, end=1995, emissions="worldbank", fetch=fake_fetch)
    temp = pd.read_csv(raw / "temperature_raw.csv")
    rain = pd.read_csv(raw / "rainfall_raw.csv")
    em = pd.read_csv(raw / "emissions_raw.csv")
    assert len(temp) == 5 * 12 * len(download.LOCATIONS)  # month 13 (annual) dropped
    assert len(rain) == len(temp) - len(download.LOCATIONS)  # one missing month per location
    jan = rain[(rain["station"] == "Kigali") & (rain["date"] == "1991-01")]["rainfall_mm"].item()
    assert jan == 93.0  # 3 mm/day x 31 days
    assert len(em) == 10 and em["emissions"].notna().all()
    written, meta = preprocess.run(raw, tmp_path / "data")
    assert len(written) == 3
    assert meta["sources"]["temperature"] == ["NASA POWER T2M"]
