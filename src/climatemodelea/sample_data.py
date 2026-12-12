"""Generate SYNTHETIC raw data in the formats preprocess.py reads.

The values are invented: a warming trend, seasonal cycles and noise for a few
East African stations. Use them to test the pipeline or try the notebooks,
never as results. Every file written carries "synthetic" in its source column.

    python -m climatemodelea.sample_data --out data/raw
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

STATIONS = [
    # station, country, mean temp (C), annual rainfall (mm)
    ("Kigali", "Rwanda", 20.8, 1000),
    ("Nairobi", "Kenya", 19.0, 900),
    ("Kampala", "Uganda", 22.0, 1300),
    ("Dar es Salaam", "Tanzania", 26.5, 1100),
    ("Bujumbura", "Burundi", 24.5, 850),
]
EMISSIONS_2000 = {"Rwanda": 4.0, "Kenya": 45.0, "Uganda": 30.0, "Tanzania": 70.0, "Burundi": 3.0}
# Bimodal East African rainfall: long rains (Mar-May) and short rains (Oct-Dec)
RAIN_SHAPE = np.array([0.05, 0.07, 0.12, 0.16, 0.10, 0.03, 0.02, 0.03, 0.05, 0.10, 0.14, 0.13])


def generate(start=1991, end=2024, seed=42):
    rng = np.random.default_rng(seed)
    dates = pd.period_range(f"{start}-01", f"{end}-12", freq="M")
    temp_rows, rain_rows = [], []
    for station, country, t_mean, r_total in STATIONS:
        for d in dates:
            years = d.year - start + (d.month - 1) / 12
            seasonal = 1.2 * np.cos(2 * np.pi * (d.month - 2) / 12)
            temp = t_mean + 0.03 * years + seasonal + rng.normal(0, 0.45)
            rain = r_total * RAIN_SHAPE[d.month - 1] * rng.gamma(4.0, 0.25)
            temp_rows.append((d.strftime("%Y-%m"), station, country, round(temp, 2), "synthetic"))
            rain_rows.append((d.strftime("%Y-%m"), station, country, round(rain, 1), "synthetic"))
    temperature = pd.DataFrame(temp_rows, columns=["date", "station", "country", "temp_c", "source"])
    rainfall = pd.DataFrame(rain_rows, columns=["date", "station", "country", "rainfall_mm", "source"])
    em_rows = []
    for country, base in EMISSIONS_2000.items():
        for year in range(2000, end + 1):
            value = base * (1.035 ** (year - 2000)) * rng.normal(1, 0.03)
            em_rows.append((year, country, round(value, 2), "synthetic"))
    emissions = pd.DataFrame(em_rows, columns=["year", "country", "emissions", "source"])
    return temperature, rainfall, emissions


def write(out_dir, start=1991, end=2024, seed=42):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    temperature, rainfall, emissions = generate(start, end, seed)
    temperature.to_csv(out / "temperature_raw.csv", index=False)
    rainfall.to_csv(out / "rainfall_raw.csv", index=False)
    emissions.to_csv(out / "emissions_raw.csv", index=False)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="data/raw")
    parser.add_argument("--start", type=int, default=1991)
    parser.add_argument("--end", type=int, default=2024)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    out = write(args.out, args.start, args.end, args.seed)
    print(f"Wrote SYNTHETIC raw data to {out}/ (not real observations)")


if __name__ == "__main__":
    main()
