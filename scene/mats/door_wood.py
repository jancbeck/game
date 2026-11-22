"""Gate oak: warmer brown than the props, greyed by weather, rain-soaked at the foot."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.068, 0.040, 0.025), light=(0.250, 0.165, 0.100),
                edge=(0.24, 0.20, 0.16), edge_amount=0.4, rough=(0.55, 0.85), bump=0.006,
                along=2.5, across=26.0, blotch=1.8, tone_var=0.5,
                wet_tint=(0.42, 0.33, 0.26), wet_rough=0.34, ground=0.8, grime=0.4, streaks=0.55, film=0.4)
