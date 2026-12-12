#!/usr/bin/env bash
# Run the full pipeline: preprocessing -> models -> figures (-> notebooks).
#
#   bash run_analysis.sh            use raw data in data/raw/
#   bash run_analysis.sh --sample   first write SYNTHETIC sample data to data/raw/ (demo only)
#   bash run_analysis.sh --no-notebooks
set -euo pipefail
cd "$(dirname "$0")"

SAMPLE=0
NOTEBOOKS=1
for arg in "$@"; do
  case "$arg" in
    --sample) SAMPLE=1 ;;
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

if [ "$SAMPLE" = 1 ]; then
  "$PYTHON" -m climatemodelea.sample_data --out data/raw
elif ! ls data/raw/*_raw.csv >/dev/null 2>&1; then
  echo "No raw data in data/raw/. Add it (see data/README.md) or rerun with --sample for a demo." >&2
  exit 1
fi

"$PYTHON" -m climatemodelea.preprocess --raw data/raw --out data/
"$PYTHON" -m climatemodelea.models --data data/ --out models/
"$PYTHON" -m climatemodelea.figures --data-dir data/ --models-dir models/ --out-dir docs/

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
echo "Done. Figures in docs/, model outputs in models/."
