# ClimateModelEA_Skeleton

**Computational Modeling and Environmental Data Analysis for Climate Change Assessment in East Africa**

**Author:** Aime Serge UKOBIZABA

**Affiliation:** Student Researcher,Independent Scholar, Rwanda  
**Repository:** https://github.com/Aime-Serge/ClimateModelEA_Skeleton

---

## Overview

ClimateModelEA contains code, data processing scripts, notebooks, and trained models used to analyze historical environmental datasets (2000–2024) and build computational models for climate trend assessment in East Africa. The repository is structured to support reproducible research and easy replication of figures and results presented in the accompanying research paper.

## Features

- Data cleaning pipeline for station temperature and rainfall records and country emissions (`climatemodelea.preprocess`)
- Time-series forecasting (ARIMA, order chosen by AIC) for temperature and rainfall, checked against a persistence baseline
- Random Forest model for emissions, checked against a naive baseline
- Figures for the paper in a consistent house style (`climatemodelea.figures`, `climateea.mplstyle`)
- Jupyter notebooks for EDA, modeling and results
- Installable Python package with tests and CI; a synthetic-data mode to try everything without real data

---

## Repository structure

```
ClimateModelEA_Skeleton/
├─ data/                  # cleaned CSVs (+ data/raw/ for raw inputs, git-ignored); see data/README.md
├─ docs/                  # generated figures for the report
├─ models/                # model outputs: forecasts, metrics.json (pickles git-ignored)
├─ notebooks/             # EDA.ipynb, Modeling.ipynb, Results.ipynb
├─ src/
│  ├─ climatemodelea/     # the package: preprocess, models, figures, style, sample_data
│  ├─ data_ingest/        # preprocess.py  (wrapper kept for older commands)
│  ├─ models/             # train_models.py (wrapper)
│  └─ plotting/           # produce_figures.py (wrapper)
├─ tests/                 # pytest suite
├─ pyproject.toml         # package metadata and dependencies
├─ requirements.txt
├─ run_analysis.sh        # runs the whole pipeline
├─ CITATION.cff
└─ LICENSE
```

---

## Quickstart (local)

1. **Clone the repository**
```bash
git clone https://github.com/Aime-Serge/ClimateModelEA_Skeleton.git
cd ClimateModelEA_Skeleton
```

2. **Create a virtual environment** (recommended)
```bash
python -m venv venv
source venv/bin/activate      # macOS / Linux
# venv\Scripts\activate     # Windows (PowerShell or cmd)
```

3. **Install**
```bash
pip install -e ".[notebooks]"     # or: pip install -r requirements.txt
```

4. **Run the pipeline**
```bash
bash run_analysis.sh --download   # fetch real data (NASA POWER, Our World in Data), then run everything
bash run_analysis.sh              # with your own raw data in data/raw/
bash run_analysis.sh --sample     # demo on SYNTHETIC data, written to sample_output/ only
```

This runs preprocessing → models → figures → notebooks. Figures land in `docs/`, forecasts and metrics in `models/`.

Each step can also be run on its own:

```bash
python -m climatemodelea.preprocess --raw data/raw --out data/
python -m climatemodelea.models --data data/ --out models/
python -m climatemodelea.figures --data-dir data/ --models-dir models/ --out-dir docs/
```

---

## Data

`bash run_analysis.sh --download` fetches monthly temperature and rainfall for five East African capitals from NASA POWER (gridded estimates, not station records) and national greenhouse-gas emissions from Our World in Data. Your own station data can replace them. Raw files go in `data/raw/` (not committed). `data/README.md` gives the expected columns for `temperature_raw.csv`, `rainfall_raw.csv` and `emissions_raw.csv`, the cleaning rules, and the outputs. Station anomalies are computed against the 1991–2020 normal and then averaged across stations.

`--sample` writes **synthetic** data marked `synthetic` in its `source` column, and `data/metadata.json` records it. Use it only to test the code.

---

## Models

| Target | Model | Validation |
| --- | --- | --- |
| Temperature anomaly | ARIMA, order by AIC (or `--order p,d,q`) | RMSE on the last 5 years vs persistence |
| Annual rainfall | ARIMA, order by AIC | RMSE on the last 5 years vs persistence |
| Emissions by country | Random Forest on year-on-year log growth | One-step-ahead MAE and R² on the last 5 years vs "same as last year" |

All scores go to `models/metrics.json`. A model that does not beat its baseline (`beats_persistence` / `beats_naive` is `false`) should not be used for forecasting.

---

## Current results (data downloaded 2026-12-12)

From `run_analysis.sh --download`, covering 1991–2024 for Rwanda, Kenya, Uganda, Tanzania and Burundi. Full numbers are in `models/metrics.json` and the figures in `docs/`.

| Finding | Value | Caveat |
| --- | --- | --- |
| Temperature trend (mean of 5 city anomalies) | +0.07 °C per decade | NASA POWER gridded data; published station-based estimates for East Africa are often higher, so check against station records before citing |
| Warmest year in record | 2024 (+0.54 °C vs 1991–2020) | |
| Rainfall trend | +6.2% per decade | Large year-to-year swings |
| Total GHG emissions, 5 countries | 33 → 114 Mt CO₂e (1991 → 2024) | Excludes land use (LULUCF) |
| Temperature ARIMA(0, 0, 0) + linear trend, holdout RMSE | 0.38 °C vs 0.44 persistence | Beats persistence |
| Rainfall ARIMA(0, 1, 2) holdout RMSE | 283 mm vs 263 persistence | **Does not beat persistence: do not use its forecast** |
| Emissions Random Forest, test years | R² 0.997, MAE 0.56 vs 0.68 naive | One-step-ahead only |

---

## Reproducing figures and results

1. Run `bash run_analysis.sh --download`, or put your own raw files in `data/raw/` (see `data/README.md`) and run `bash run_analysis.sh`.
2. Figures are saved to `docs/` (`fig_temperature_anomaly.png`, `fig_temperature_stripes.png`, `fig_rainfall.png`, `fig_emissions.png`).

Figures use `src/climatemodelea/climateea.mplstyle`. To use the same style in your own code:

```python
from climatemodelea import style
style.use_style()
```

---

## Tests

```bash
pip install -e ".[dev]"
pytest
```

CI runs the tests, the full pipeline on sample data, and a package build on every pull request.

---

## How to cite

If you use this repository or the associated dataset/models, please cite:

Aime Serge (2025). *Computational Modeling and Environmental Data Analysis for Climate Change Assessment in East Africa*. GitHub repository: https://github.com/Aime-Serge/ClimateModelEA_Skeleton

A CITATION.cff file is included for machine-readable citation metadata.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## Contact

Author: **Aime Serge UKOBIZABA**  
Email: *aimeserge512@gmail.com*

---

## Contributing

Contributions are welcome. See `CONTRIBUTING.md` for guidelines on issues, pull requests, and code standards.
