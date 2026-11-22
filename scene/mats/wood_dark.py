"""Heavy timber gone dark grey-brown with age, soaked low down and streaked by runoff."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.026, 0.022, 0.019), light=(0.120, 0.108, 0.094),
                rough=(0.6, 0.9), bump=0.007, along=2.5, across=28.0, blotch=1.6, tone_var=0.4,
                wet_tint=(0.40, 0.33, 0.27), wet_rough=0.34, ground=0.9, streaks=0.6, film=0.7,
                lichen=(0.64, 0.69), lichen_color=(0.13, 0.15, 0.10))
