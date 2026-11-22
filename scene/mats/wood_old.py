"""Weathered grey-brown planks: dry, pale, silvered at the edges."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.070, 0.043, 0.025), light=(0.300, 0.200, 0.115),
                edge=(0.36, 0.33, 0.29), edge_amount=0.9, rough=(0.65, 0.92), bump=0.006,
                along=3.0, across=32.0, blotch=2.0)
