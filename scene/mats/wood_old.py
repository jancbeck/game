"""Sun-bleached grey planks: silvered when dry, dark rotting wet moss-streaked on up-facing planes (roofs, decks, lids), lichen spots."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.048, 0.042, 0.035), light=(0.185, 0.172, 0.152),
                edge=(0.30, 0.285, 0.26), edge_amount=0.8, rough=(0.62, 0.92), bump=0.006,
                along=3.0, across=32.0, blotch=2.0, tone_var=0.5,
                wet_tint=(0.30, 0.26, 0.22), wet_rough=0.36, ground=0.9, streaks=0.55,
                roof=1.0, roof_moss=0.7, lichen=(0.60, 0.66))
