"""Rich red-brown oak for the gate leaves."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _wood  # noqa: E402


def build(mat, nt, bsdf):
    _wood.build(nt, bsdf, dark=(0.075, 0.031, 0.015), light=(0.265, 0.112, 0.050), rough=(0.55, 0.82), bump=0.006,
                along=2.5, across=26.0, blotch=1.8)
