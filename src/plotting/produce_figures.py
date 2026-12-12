"""Produce the paper's figures in the ClimateModelEA style.

Usage:
    python src/plotting/produce_figures.py --data-dir data/ --out-dir docs/

Expected inputs (any missing file is skipped with a message):
    temperature.csv  columns: year, anomaly            (degrees C vs 1991-2020)
    rainfall.csv     columns: year, rainfall_mm
    emissions.csv    columns: year, country, emissions (any unit; set --emissions-unit)
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style  # noqa: E402


def read(data_dir, name, columns):
    path = Path(data_dir) / name
    if not path.exists():
        print(f"  skipped: {path} not found")
        return None
    df = pd.read_csv(path)
    missing = [c for c in columns if c not in df.columns]
    if missing:
        print(f"  skipped: {path} lacks columns {missing}")
        return None
    return df.sort_values("year")


def save(fig, out_dir, name):
    path = Path(out_dir) / name
    fig.savefig(path)
    plt.close(fig)
    print(f"  wrote {path}")


def temperature_figures(df, out_dir):
    fig, ax = plt.subplots(figsize=(7, 3.2))
    style.plot_series(ax, df["year"], df["anomaly"])
    ax.axhline(0, color=style.INK_MUTED, linewidth=0.8)
    ax.set_title("Mean annual temperature anomaly")
    ax.set_ylabel("°C vs 1991–2020")
    first, last = df.iloc[0], df.iloc[-1]
    style.annotate(ax, f"{last['anomaly'] - first['anomaly']:+.2f} °C since {int(first['year'])}",
                   (last["year"], last["anomaly"]))
    save(fig, out_dir, "fig_temperature_anomaly.png")

    cmap, norm = style.temp_cmap()
    fig, ax = plt.subplots(figsize=(7, 1.2))
    ax.bar(df["year"], 1, width=1.0, color=cmap(norm(df["anomaly"])))
    ax.set_xlim(df["year"].min() - 0.5, df["year"].max() + 0.5)
    ax.set_yticks([])
    ax.set_title("Annual temperature stripes", pad=6)
    ax.grid(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    save(fig, out_dir, "fig_temperature_stripes.png")


def rainfall_figure(df, out_dir):
    fig, ax = plt.subplots(figsize=(7, 3.2))
    mean = df["rainfall_mm"].mean()
    ax.bar(df["year"], df["rainfall_mm"], color=style.RAIN_SEQ[3], width=0.75)
    ax.axhline(mean, color=style.INK, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(df["year"].min() - 0.4, mean, f" mean {mean:,.0f} mm".replace(",", " "),
            va="bottom", color=style.INK_MUTED, fontsize=9)
    ax.set_title("Annual rainfall")
    ax.set_ylabel("mm")
    save(fig, out_dir, "fig_rainfall.png")


def emissions_figure(df, out_dir, unit):
    countries = list(df["country"].unique())[: len(style.CATEGORICAL)]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    for colour, country in zip(style.CATEGORICAL, countries):
        sub = df[df["country"] == country]
        ax.plot(sub["year"], sub["emissions"], color=colour, label=country)
    ax.set_title("Emissions by country")
    ax.set_ylabel(unit)
    ax.legend(loc="upper left", ncol=min(len(countries), 6), bbox_to_anchor=(0, 1.13))
    save(fig, out_dir, "fig_emissions.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data/")
    parser.add_argument("--out-dir", default="docs/")
    parser.add_argument("--emissions-unit", default="Mt CO₂e")
    args = parser.parse_args()

    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    style.use_style()
    print("Generating figures...")

    if (df := read(args.data_dir, "temperature.csv", ["year", "anomaly"])) is not None:
        temperature_figures(df, args.out_dir)
    if (df := read(args.data_dir, "rainfall.csv", ["year", "rainfall_mm"])) is not None:
        rainfall_figure(df, args.out_dir)
    if (df := read(args.data_dir, "emissions.csv", ["year", "country", "emissions"])) is not None:
        emissions_figure(df, args.out_dir, args.emissions_unit)


if __name__ == "__main__":
    main()
