# Data

`run_analysis.sh` reads raw files from `data/raw/` (git-ignored, so large or licensed sources stay out of the repository) and writes the cleaned CSVs here.

## Raw inputs (`data/raw/`)

| File | Columns | Notes |
| --- | --- | --- |
| `temperature_raw.csv` | `date`, `station`, `country`, `temp_c`, optional `source` | Monthly mean temperature, °C. `date` as `YYYY-MM` or `YYYY-MM-DD`. |
| `rainfall_raw.csv` | `date`, `station`, `country`, `rainfall_mm`, optional `source` | Monthly total rainfall, mm. |
| `emissions_raw.csv` | `year`, `country`, `emissions`, optional `source` | Annual emissions, e.g. Mt CO₂e (set `--emissions-unit` for figures). |

Typical sources: station records from national meteorological agencies (e.g. Meteo Rwanda), gridded products such as CHIRPS (rainfall) or ERA5 (temperature) sampled at station points, and emissions from the World Bank / UNFCCC. Fill the `source` column so it is carried into `metadata.json`.

To try the pipeline without real data, `bash run_analysis.sh --sample` writes **synthetic** files here, marked `synthetic` in their `source` column. Never report results from them.

## Cleaning rules (`python -m climatemodelea.preprocess`)

- Unparseable dates and non-numeric values are dropped; duplicate station-months keep the first row.
- Values outside plausible ranges are removed: temperature −10 to 45 °C, monthly rainfall 0 to 2000 mm.
- Single missing months inside a station's record are linearly interpolated; longer gaps stay missing.
- A station-year counts only with at least 10 valid months (temperature) or all 12 (rainfall totals).
- Anomalies are computed per station against the 1991–2020 normal (or the whole record if fewer than 20 baseline years exist) and then averaged, so a station starting or stopping does not shift the regional series.

## Outputs (here)

| File | Columns |
| --- | --- |
| `temperature.csv` | `year`, `temp_c`, `anomaly` (°C), `n_stations` |
| `rainfall.csv` | `year`, `rainfall_mm`, `anomaly_pct`, `n_stations` |
| `emissions.csv` | `year`, `country`, `emissions` |
| `metadata.json` | baseline periods, cleaning counts, sources |
