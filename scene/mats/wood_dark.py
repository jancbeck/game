"""Heavy dark timber with a warm cast, for posts and beams."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.026, 0.017, 0.011), light=(0.115, 0.073, 0.044), rough=(0.62, 0.9), bump=0.007,
                along=2.5, across=28.0, blotch=1.6)
