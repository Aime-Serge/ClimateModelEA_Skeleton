"""Clean raw station and emissions data into the analysis-ready CSVs.

Inputs in --raw (see data/README.md for full schemas):
    temperature_raw.csv  date (YYYY-MM[-DD]), station, country, temp_c   monthly mean
    rainfall_raw.csv     date (YYYY-MM[-DD]), station, country, rainfall_mm  monthly total
    emissions_raw.csv    year, country, emissions                        annual, e.g. Mt CO2e

Outputs in --out:
    temperature.csv  year, temp_c, anomaly, n_stations   anomaly = mean of station anomalies, C
    rainfall.csv     year, rainfall_mm, anomaly_pct, n_stations   anomaly_pct = mean of station % departures
    emissions.csv    year, country, emissions
    metadata.json    baseline period, cleaning counts, sources

    python -m climatemodelea.preprocess --raw data/raw --out data/
"""

import argparse
import json
from pathlib import Path

import pandas as pd

TEMP_RANGE = (-10.0, 45.0)  # plausible monthly mean, degrees C
RAIN_RANGE = (0.0, 2000.0)  # plausible monthly total, mm
MIN_MONTHS = 10  # a station-year with fewer valid months is dropped (rainfall totals need all 12)
MAX_GAP = 1  # interpolate at most this many consecutive missing months
BASELINE = (1991, 2020)  # WMO climate normal
MIN_BASELINE_YEARS = 20


def _monthly(df, value, valid_range, report, name):
    n0 = len(df)
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.to_period("M")
    df[value] = pd.to_numeric(df[value], errors="coerce")
    df = df.dropna(subset=["date", "station", value])
    lo, hi = valid_range
    out_of_range = ~df[value].between(lo, hi)
    df = df[~out_of_range]
    df = df.drop_duplicates(subset=["station", "date"], keep="first")
    report[name] = {"rows_in": n0, "out_of_range": int(out_of_range.sum()), "rows_kept": len(df)}

    filled = []
    for station, g in df.groupby("station"):
        g = g.set_index("date").sort_index()
        full = pd.period_range(g.index.min(), g.index.max(), freq="M")
        g = g.reindex(full)
        g["station"] = station
        g["country"] = g["country"].ffill().bfill()
        before = g[value].isna().sum()
        g[value] = g[value].interpolate(limit=MAX_GAP, limit_area="inside")
        report[name].setdefault("interpolated", 0)
        report[name]["interpolated"] += int(before - g[value].isna().sum())
        filled.append(g.rename_axis("date").reset_index())
    df = pd.concat(filled, ignore_index=True).dropna(subset=[value])
    df["year"] = df["date"].dt.year
    return df


def _station_years(df, value, how, min_months):
    grouped = df.groupby(["station", "year"])[value]
    table = grouped.agg(how).to_frame(value).assign(months=grouped.count()).reset_index()
    kept = table[table["months"] >= min_months].drop(columns="months")
    return kept, int((table["months"] < min_months).sum())


def _baseline(years):
    in_base = [y for y in years if BASELINE[0] <= y <= BASELINE[1]]
    if len(in_base) >= MIN_BASELINE_YEARS:
        return BASELINE, in_base
    return (min(years), max(years)), list(years)


def _regional(station_years, value, relative):
    """Average per-station anomalies, so a station joining or leaving does not shift the series."""
    (b0, b1), base_years = _baseline(sorted(station_years["year"].unique()))
    base = station_years[station_years["year"].isin(base_years)].groupby("station")[value].mean()
    sy = station_years[station_years["station"].isin(base.index)].copy()
    ref = sy["station"].map(base)
    sy["anomaly"] = 100 * (sy[value] / ref - 1) if relative else sy[value] - ref
    annual = sy.groupby("year").agg(**{value: (value, "mean"), "anomaly": ("anomaly", "mean"),
                                       "n_stations": ("station", "nunique")}).reset_index()
    return annual, {"start": int(b0), "end": int(b1), "stations": int(len(base))}


def run(raw_dir, out_dir):
    raw, out = Path(raw_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report, written = {}, []
    meta = {"cleaning": report}

    temp_path = raw / "temperature_raw.csv"
    if temp_path.exists():
        raw_t = pd.read_csv(temp_path)
        monthly = _monthly(raw_t, "temp_c", TEMP_RANGE, report, "temperature")
        station_years, dropped = _station_years(monthly, "temp_c", "mean", MIN_MONTHS)
        report["temperature"]["station_years_dropped"] = dropped
        annual, meta["temperature_baseline"] = _regional(station_years, "temp_c", relative=False)
        annual = annual[["year", "temp_c", "anomaly", "n_stations"]].round(3)
        annual.to_csv(out / "temperature.csv", index=False)
        meta.setdefault("sources", {})["temperature"] = sorted(raw_t.get("source", pd.Series(["unspecified"])).dropna().unique().tolist())
        written.append(out / "temperature.csv")
    else:
        print(f"  skipped temperature: {temp_path} not found")

    rain_path = raw / "rainfall_raw.csv"
    if rain_path.exists():
        raw_r = pd.read_csv(rain_path)
        monthly = _monthly(raw_r, "rainfall_mm", RAIN_RANGE, report, "rainfall")
        # annual total per station needs all 12 months to be comparable
        station_years, dropped = _station_years(monthly, "rainfall_mm", "sum", 12)
        report["rainfall"]["station_years_dropped"] = dropped
        annual, meta["rainfall_baseline"] = _regional(station_years, "rainfall_mm", relative=True)
        annual = annual.rename(columns={"anomaly": "anomaly_pct"})
        annual = annual[["year", "rainfall_mm", "anomaly_pct", "n_stations"]].round(2)
        annual.to_csv(out / "rainfall.csv", index=False)
        meta.setdefault("sources", {})["rainfall"] = sorted(raw_r.get("source", pd.Series(["unspecified"])).dropna().unique().tolist())
        written.append(out / "rainfall.csv")
    else:
        print(f"  skipped rainfall: {rain_path} not found")

    em_path = raw / "emissions_raw.csv"
    if em_path.exists():
        raw_e = pd.read_csv(em_path)
        n0 = len(raw_e)
        em = raw_e.assign(
            year=pd.to_numeric(raw_e["year"], errors="coerce"),
            emissions=pd.to_numeric(raw_e["emissions"], errors="coerce"),
        ).dropna(subset=["year", "country", "emissions"])
        em = em[em["emissions"] >= 0].drop_duplicates(subset=["year", "country"])
        em["year"] = em["year"].astype(int)
        em = em[["year", "country", "emissions"]].sort_values(["country", "year"])
        em.to_csv(out / "emissions.csv", index=False)
        report["emissions"] = {"rows_in": n0, "rows_kept": len(em)}
        meta.setdefault("sources", {})["emissions"] = sorted(raw_e.get("source", pd.Series(["unspecified"])).dropna().unique().tolist())
        written.append(out / "emissions.csv")
    else:
        print(f"  skipped emissions: {em_path} not found")

    (out / "metadata.json").write_text(json.dumps(meta, indent=2))
    return written, meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", default="data/raw")
    parser.add_argument("--out", default="data/")
    args = parser.parse_args(argv)
    print("Running data preprocessing...")
    written, meta = run(args.raw, args.out)
    for path in written:
        print(f"  wrote {path}")
    if not written:
        print("  no raw files found; see data/README.md, or run: python -m climatemodelea.sample_data")
    if any("synthetic" in sources for sources in meta.get("sources", {}).values()):
        print("  NOTE: inputs are SYNTHETIC sample data; outputs are not real results")


if __name__ == "__main__":
    main()
