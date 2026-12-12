"""Download real raw data into data/raw/ in the format preprocess.py reads.

Temperature and rainfall: NASA POWER monthly point data (MERRA-2 / GPM-based
gridded reanalysis at ~0.5°, sampled at each city's coordinates). These are
gridded estimates, not station gauge records; replace them with national
meteorological station data where you have it.
    T2M          monthly mean 2 m air temperature, °C
    PRECTOTCORR  bias-corrected precipitation, mm/day -> monthly total in mm

Emissions, total greenhouse gases excluding land use (LULUCF), Mt CO2e, from:
    owid        (default) Our World in Data CO2 dataset, column total_ghg_excluding_lucf
                (compiled from Jones et al. / Global Carbon Project data)
    worldbank   World Bank WDI indicator EN.GHG.ALL.MT.CE.AR5 (same definition)

    python -m climatemodelea.download --out data/raw --start 1991 --end 2024

Hosts used: power.larc.nasa.gov, raw.githubusercontent.com (owid) or api.worldbank.org
"""

import argparse
import calendar
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

LOCATIONS = [
    # name, country, ISO3, latitude, longitude
    ("Kigali", "Rwanda", "RWA", -1.9441, 30.0619),
    ("Nairobi", "Kenya", "KEN", -1.2921, 36.8219),
    ("Kampala", "Uganda", "UGA", 0.3476, 32.5825),
    ("Dar es Salaam", "Tanzania", "TZA", -6.7924, 39.2083),
    ("Bujumbura", "Burundi", "BDI", -3.3614, 29.3599),
]
POWER_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"
WB_URL = "https://api.worldbank.org/v2/country/{countries}/indicator/{indicator}"
EMISSIONS_INDICATOR = "EN.GHG.ALL.MT.CE.AR5"
OWID_URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"
OWID_COLUMN = "total_ghg_excluding_lucf"
MISSING = -999.0


def fetch_json(url, params, retries=3, timeout=60):
    full = f"{url}?{urllib.parse.urlencode(params)}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(full, headers={"User-Agent": "climatemodelea-research-client"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


def power_monthly(name, country, lat, lon, start, end, fetch=fetch_json):
    params = {"parameters": "T2M,PRECTOTCORR", "community": "AG", "latitude": lat, "longitude": lon,
              "start": start, "end": end, "format": "JSON"}
    data = fetch(POWER_URL, params)["properties"]["parameter"]
    temp_rows, rain_rows = [], []
    for key, t2m in data["T2M"].items():
        year, month = int(key[:4]), int(key[4:])
        if month == 13:  # POWER appends the annual value as month 13
            continue
        date = f"{year}-{month:02d}"
        if t2m != MISSING:
            temp_rows.append((date, name, country, round(float(t2m), 2), "NASA POWER T2M"))
        rate = data["PRECTOTCORR"].get(key, MISSING)
        if rate != MISSING:
            total = float(rate) * calendar.monthrange(year, month)[1]
            rain_rows.append((date, name, country, round(total, 1), "NASA POWER PRECTOTCORR"))
    return temp_rows, rain_rows


def world_bank(indicator, isos, start, end, fetch=fetch_json):
    params = {"format": "json", "per_page": 2000, "date": f"{start}:{end}"}
    payload = fetch(WB_URL.format(countries=";".join(isos), indicator=indicator), params)
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        message = payload[0].get("message") if isinstance(payload, list) and payload else payload
        raise RuntimeError(f"World Bank API returned no data for {indicator}: {message}")
    rows = [(int(r["date"]), r["country"]["value"], float(r["value"]), f"World Bank {indicator}")
            for r in payload[1] if r.get("value") is not None]
    return rows


def owid(isos, start, end, read_csv=pd.read_csv):
    df = read_csv(OWID_URL, usecols=["country", "year", "iso_code", OWID_COLUMN])
    df = df[df["iso_code"].isin(isos) & df["year"].between(start, end)].dropna(subset=[OWID_COLUMN])
    return [(int(r.year), r.country, float(getattr(r, OWID_COLUMN)), f"Our World in Data {OWID_COLUMN}")
            for r in df.itertuples()]


def run(out_dir, start=1991, end=2024, emissions="owid", indicator=EMISSIONS_INDICATOR,
        fetch=fetch_json, read_csv=pd.read_csv):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    temp, rain = [], []
    for name, country, _, lat, lon in LOCATIONS:
        t, r = power_monthly(name, country, lat, lon, start, end, fetch)
        temp += t
        rain += r
        print(f"  {name}: {len(t)} temperature months, {len(r)} rainfall months")
    cols = ["date", "station", "country"]
    pd.DataFrame(temp, columns=cols + ["temp_c", "source"]).to_csv(out / "temperature_raw.csv", index=False)
    pd.DataFrame(rain, columns=cols + ["rainfall_mm", "source"]).to_csv(out / "rainfall_raw.csv", index=False)
    isos = [loc[2] for loc in LOCATIONS]
    if emissions == "worldbank":
        em = world_bank(indicator, isos, start, end, fetch)
    else:
        em = owid(isos, start, end, read_csv)
    pd.DataFrame(em, columns=["year", "country", "emissions", "source"]).sort_values(
        ["country", "year"]).to_csv(out / "emissions_raw.csv", index=False)
    print(f"  emissions: {len(em)} country-years ({em[0][3] if em else emissions})")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="data/raw")
    parser.add_argument("--start", type=int, default=1991)
    parser.add_argument("--end", type=int, default=2024)
    parser.add_argument("--emissions", choices=["owid", "worldbank"], default="owid")
    parser.add_argument("--indicator", default=EMISSIONS_INDICATOR, help="World Bank WDI indicator code")
    args = parser.parse_args(argv)
    print("Downloading raw data...")
    out = run(args.out, args.start, args.end, args.emissions, args.indicator)
    print(f"Wrote {out}/temperature_raw.csv, rainfall_raw.csv, emissions_raw.csv")


if __name__ == "__main__":
    main()
