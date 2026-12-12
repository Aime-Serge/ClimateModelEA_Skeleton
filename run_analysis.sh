#!/usr/bin/env bash
# Run the full pipeline: preprocessing -> models -> figures (-> notebooks).
#
#   bash run_analysis.sh              use raw data in data/raw/
#   bash run_analysis.sh --download   first download real data (NASA POWER, Our World in Data)
#   bash run_analysis.sh --sample     demo on SYNTHETIC data, written under sample_output/ only
#   bash run_analysis.sh --no-notebooks
set -euo pipefail
cd "$(dirname "$0")"

SAMPLE=0
DOWNLOAD=0
NOTEBOOKS=1
for arg in "$@"; do
  case "$arg" in
    --sample) SAMPLE=1 ;;
    --download) DOWNLOAD=1 ;;
    --no-notebooks) NOTEBOOKS=0 ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

if [ -f venv/bin/activate ]; then
  echo "Activating virtual environment..."
  # shellcheck disable=SC1091
  source venv/bin/activate
fi
PYTHON=${PYTHON:-python}
command -v "$PYTHON" >/dev/null || PYTHON=python3
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

# Synthetic runs never touch data/, models/ or docs/
BASE=.
[ "$SAMPLE" = 1 ] && BASE=sample_output
RAW=$BASE/data/raw DATA=$BASE/data MODELS=$BASE/models DOCS=$BASE/docs
export CLIMATEMODELEA_DATA=$DATA CLIMATEMODELEA_MODELS=$MODELS CLIMATEMODELEA_DOCS=$DOCS

if [ "$DOWNLOAD" = 1 ] && [ "$SAMPLE" = 1 ]; then
  echo "Choose --download or --sample, not both." >&2
  exit 2
elif [ "$DOWNLOAD" = 1 ]; then
  "$PYTHON" -m climatemodelea.download --out "$RAW"
elif [ "$SAMPLE" = 1 ]; then
  "$PYTHON" -m climatemodelea.sample_data --out "$RAW"
elif ! ls "$RAW"/*_raw.csv >/dev/null 2>&1; then
  echo "No raw data in data/raw/. Rerun with --download, add your own (see data/README.md), or use --sample for a demo." >&2
  exit 1
fi

"$PYTHON" -m climatemodelea.preprocess --raw "$RAW" --out "$DATA"
"$PYTHON" -m climatemodelea.models --data "$DATA" --out "$MODELS"
"$PYTHON" -m climatemodelea.figures --data-dir "$DATA" --models-dir "$MODELS" --out-dir "$DOCS"

if [ "$NOTEBOOKS" = 1 ]; then
  if "$PYTHON" -c "import nbconvert, ipykernel" 2>/dev/null; then
    echo "Executing notebooks..."
    for nb in EDA Modeling Results; do
      "$PYTHON" -m jupyter nbconvert --to notebook --execute "notebooks/$nb.ipynb" \
        --output "${nb}_executed.ipynb" --ExecutePreprocessor.timeout=600
    done
  else
    echo "Skipping notebooks (pip install -e '.[notebooks]' to run them)."
  fi
fi
echo "Done. Figures in $DOCS/, model outputs in $MODELS/."
