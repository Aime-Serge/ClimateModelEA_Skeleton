"""Produce the paper's figures in the ClimateModelEA style.

Reads the processed CSVs from --data-dir and, when present, the model outputs
from --models-dir (forecast_*.csv, emissions_predictions.csv). Any missing
input is skipped with a message.

    python -m climatemodelea.figures --data-dir data/ --models-dir models/ --out-dir docs/
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from climatemodelea import style  # noqa: E402

THIN_SPACE = " "


def _read(path, columns):
    path = Path(path)
    if not path.exists():
        print(f"  skipped: {path} not found")
        return None
    df = pd.read_csv(path)
    missing = [c for c in columns if c not in df.columns]
    if missing:
        print(f"  skipped: {path} lacks columns {missing}")
        return None
    return df.sort_values("year")


def _save(fig, out_dir, name, written):
    path = Path(out_dir) / name
    fig.savefig(path)
    plt.close(fig)
    written.append(path)


def _series_figure(ax, data, value, forecast):
    """Observed record, plus model fit and forecast when a forecast table is given."""
    if forecast is None:
        style.plot_series(ax, data["year"], data[value])
        return
    hist = forecast.dropna(subset=["observed"])
    fut = forecast.dropna(subset=["forecast"])
    if fut.empty:
        style.plot_series(ax, hist["year"], hist["observed"], fitted=hist["fitted"])
        return
    style.plot_series(ax, hist["year"], hist["observed"], fitted=hist["fitted"],
                      forecast_x=fut["year"].to_numpy(), forecast=fut["forecast"],
                      lower=fut["lower"], upper=fut["upper"])


def temperature_figures(df, forecast, out_dir, written):
    fig, ax = plt.subplots(figsize=(7, 3.4))
    _series_figure(ax, df, "anomaly", forecast)
    ax.axhline(0, color=style.INK_MUTED, linewidth=0.8)
    ax.set_title("Mean annual temperature anomaly")
    ax.set_ylabel("°C vs baseline")
    slope = np.polyfit(df["year"], df["anomaly"], 1)[0]
    ax.text(0.01, 0.97, f"Trend {slope * 10:+.2f} °C per decade, {int(df['year'].min())}–{int(df['year'].max())}",
            transform=ax.transAxes, va="top", color=style.ACCENT_TEXT, fontweight="bold", fontsize=9)
    _save(fig, out_dir, "fig_temperature_anomaly.png", written)

    cmap, norm = style.temp_cmap()
    fig, ax = plt.subplots(figsize=(7, 1.3))
    ax.bar(df["year"], 1, width=1.0, color=cmap(norm(df["anomaly"])))
    ax.set_xlim(df["year"].min() - 0.5, df["year"].max() + 0.5)
    ax.set_yticks([])
    ax.grid(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.set_title("Annual temperature stripes", pad=6)
    _save(fig, out_dir, "fig_temperature_stripes.png", written)


def rainfall_figure(df, forecast, out_dir, written):
    fig, ax = plt.subplots(figsize=(7, 3.4))
    mean = df["rainfall_mm"].mean()
    ax.bar(df["year"], df["rainfall_mm"], color=style.RAIN_SEQ[2], width=0.75, label="Observed")
    if forecast is not None:
        hist = forecast.dropna(subset=["observed"])
        fut = forecast.dropna(subset=["forecast"])
        ax.plot(hist["year"], hist["fitted"], color=style.MODEL, label="Model fit")
        if not fut.empty:
            ax.fill_between(fut["year"], fut["lower"], fut["upper"], color=style.FORECAST,
                            alpha=style.BAND_ALPHA, linewidth=0, label="95% interval")
            ax.plot(fut["year"], fut["forecast"], color=style.FORECAST, linestyle=style.FORECAST_DASH,
                    label="Forecast")
        else:
            ax.text(1, -0.16, "No forecast drawn: the model did not beat persistence on the holdout years",
                    transform=ax.transAxes, ha="right", fontsize=8, color=style.INK_MUTED)
        style.legend(ax)
    ax.axhline(mean, color=style.INK, linewidth=0.8, linestyle=(0, (1, 2)))
    ax.text(df["year"].min() - 0.4, mean, f" mean {mean:,.0f} mm".replace(",", THIN_SPACE),
            va="bottom", color=style.INK_MUTED, fontsize=9)
    ax.set_title("Annual rainfall")
    ax.set_ylabel("mm")
    _save(fig, out_dir, "fig_rainfall.png", written)


def emissions_figures(df, predictions, out_dir, unit, written):
    countries = style.order_countries(df["country"].unique())[: len(style.CATEGORICAL)]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    for colour, country in zip(style.CATEGORICAL, countries):
        sub = df[df["country"] == country]
        ax.plot(sub["year"], sub["emissions"], color=colour, label=country)
        if predictions is not None:
            test = predictions[(predictions["country"] == country) & (predictions["split"] == "test")]
            ax.scatter(test["year"], test["predicted"], color=colour, s=14, marker="o",
                       facecolors="white", linewidths=1.2, zorder=3)
    ax.set_title("Emissions by country")
    ax.set_ylabel(unit)
    style.legend(ax, ncol=min(len(countries), 6))
    if predictions is not None:
        ax.text(1, -0.16, "Open circles: Random Forest one-step-ahead predictions (test years)",
                transform=ax.transAxes, ha="right", fontsize=8, color=style.INK_MUTED)
    _save(fig, out_dir, "fig_emissions.png", written)


def run(data_dir, models_dir, out_dir, unit="Mt CO₂e"):
    data, models = Path(data_dir), Path(models_dir) if models_dir else None
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    style.use_style()
    written = []

    def model_table(name, columns):
        path = models / name if models else None
        return _read(path, columns) if path and path.exists() else None

    fc_cols = ["year", "observed", "fitted", "forecast", "lower", "upper"]
    metrics_path = models / "metrics.json" if models else None
    metrics = json.loads(metrics_path.read_text()) if metrics_path and metrics_path.exists() else {}

    def skilful(name, table):
        """Drop the forecast of a model that did not beat persistence on the holdout years."""
        if table is not None and metrics.get(f"arima_{name}", {}).get("beats_persistence") is False:
            print(f"  {name}: forecast not drawn (model did not beat persistence)")
            return table.assign(forecast=float("nan"), lower=float("nan"), upper=float("nan"))
        return table
    if (df := _read(data / "temperature.csv", ["year", "anomaly"])) is not None:
        temperature_figures(df, skilful("temperature", model_table("forecast_temperature.csv", fc_cols)),
                            out_dir, written)
    if (df := _read(data / "rainfall.csv", ["year", "rainfall_mm"])) is not None:
        rainfall_figure(df, skilful("rainfall", model_table("forecast_rainfall.csv", fc_cols)), out_dir, written)
    if (df := _read(data / "emissions.csv", ["year", "country", "emissions"])) is not None:
        preds = model_table("emissions_predictions.csv", ["year", "country", "predicted", "split"])
        emissions_figures(df, preds, out_dir, unit, written)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data/")
    parser.add_argument("--models-dir", default="models/", help="model outputs; pass '' to plot data only")
    parser.add_argument("--out-dir", default="docs/")
    parser.add_argument("--emissions-unit", default="Mt CO₂e")
    args = parser.parse_args(argv)
    print("Generating figures...")
    for path in run(args.data_dir, args.models_dir, args.out_dir, args.emissions_unit):
        print(f"  wrote {path}")


if __name__ == "__main__":
    main()
