# src

- `climatemodelea/`: the installable package.
  - `preprocess.py`: cleans raw data into `data/*.csv`.
  - `models.py`: ARIMA forecasts and the Random Forest emissions model.
  - `figures.py`: paper figures.
  - `style.py` and `climateea.mplstyle`: colours and the matplotlib style.
  - `sample_data.py`: synthetic raw data for testing.
- `data_ingest/preprocess.py`, `models/train_models.py`, `plotting/produce_figures.py`: thin wrappers so older commands keep working.
