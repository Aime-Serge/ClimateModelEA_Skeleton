"""Kept for older commands; the code lives in climatemodelea.models.

Same as: python -m climatemodelea.models [options]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # works without pip install

from climatemodelea.models import main  # noqa: E402

if __name__ == "__main__":
    main()
