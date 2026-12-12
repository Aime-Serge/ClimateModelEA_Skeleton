"""ClimateModelEA figure style: colours and helpers from the project's design system.

Call ``use_style()`` before drawing any figure. The hex values mirror the
light theme of the design system's tokens.json, so notebook output, paper
figures and any web dashboard share one palette.
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap

STYLE_FILE = Path(__file__).with_name("climateea.mplstyle")

# Interface colours
INK = "#1b2024"
INK_MUTED = "#545b61"
LINE = "#d9d4c7"
ACCENT_TEXT = "#9a4518"

# Time-series roles: observed, fitted, forecast are told apart by colour AND line style
OBSERVED = INK
MODEL = "#1d5b8f"
FORECAST = "#a8501f"
FORECAST_DASH = (0, (4, 3))
BAND_ALPHA = 0.18

# Categorical series (countries, stations), used in this order; past six, facet instead
CATEGORICAL = ["#1d5b8f", "#c4612b", "#2c8a6b", "#a63d73", "#6e6119", "#4f4c80"]
# Fixed country order so a country keeps its colour across figures
COUNTRY_ORDER = ["Rwanda", "Kenya", "Uganda", "Tanzania", "Burundi", "Ethiopia"]


def order_countries(names):
    """Known East African countries in COUNTRY_ORDER, then any others alphabetically."""
    names = set(names)
    known = [c for c in COUNTRY_ORDER if c in names]
    return known + sorted(names - set(known))

# Temperature anomaly: 7 fixed classes against the 1991-2020 baseline (degrees C)
TEMP_DIVERGING = ["#2a4f7a", "#5b86b3", "#a9c4dc", "#f2efe6", "#f0b98d", "#d9733f", "#9c3317"]
TEMP_BOUNDS = [-9, -1.5, -0.75, -0.25, 0.25, 0.75, 1.5, 9]

# Sequential ramps, light to deep
RAIN_SEQ = ["#e6f0ef", "#a9d1cc", "#5fa8a4", "#2c7a7e", "#154e5a"]
EMIT_SEQ = ["#f3ead9", "#ddc08f", "#b98a4a", "#7f5a2c", "#4a3418"]


def use_style():
    """Apply the ClimateModelEA matplotlib style globally."""
    plt.style.use(STYLE_FILE)


def temp_cmap():
    """Colormap and norm for temperature anomalies, with the design system's fixed class breaks."""
    return ListedColormap(TEMP_DIVERGING, name="climateea_temp"), BoundaryNorm(TEMP_BOUNDS, len(TEMP_DIVERGING))


def plot_series(ax, x, observed, fitted=None, forecast_x=None, forecast=None, lower=None, upper=None):
    """Draw observed (solid ink), fitted (solid blue) and forecast (dashed ochre, shaded interval) lines."""
    ax.plot(x, observed, color=OBSERVED, label="Observed")
    if fitted is not None:
        ax.plot(x, fitted, color=MODEL, label="Model fit")
    if lower is not None and upper is not None and forecast_x is not None:
        ax.fill_between(forecast_x, lower, upper, color=FORECAST, alpha=BAND_ALPHA, linewidth=0, label="95% interval")
    if forecast is not None and forecast_x is not None:
        ax.plot(forecast_x, forecast, color=FORECAST, linestyle=FORECAST_DASH, label="Forecast")
        ax.axvline(forecast_x[0], color=INK_MUTED, linewidth=0.8, linestyle=(0, (2, 3)))
    if fitted is not None or forecast is not None:
        legend(ax)
    return ax


LEGEND_ORDER = ["Observed", "Model fit", "Forecast", "95% interval"]


def legend(ax, ncol=4):
    """One-row legend above the plot, series in the design system's order."""
    handles, labels = ax.get_legend_handles_labels()
    rank = {name: i for i, name in enumerate(LEGEND_ORDER)}
    pairs = sorted(zip(handles, labels), key=lambda hl: rank.get(hl[1], len(rank)))
    ax.legend([h for h, _ in pairs], [lab for _, lab in pairs], loc="upper left", ncol=ncol,
              bbox_to_anchor=(0, 1.13))


def annotate(ax, text, xy):
    """The single on-plot annotation a figure may carry, in accent text."""
    ax.annotate(text, xy=xy, xytext=(-8, 8), textcoords="offset points", ha="right",
                color=ACCENT_TEXT, fontweight="bold", fontsize=9)
