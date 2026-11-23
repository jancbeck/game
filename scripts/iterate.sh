#!/bin/zsh
# One loop iteration: build the Blender scene, render, compare to the reference.
# Usage: scripts/iterate.sh            -> next numbered iteration
#        scripts/iterate.sh 3          -> force iteration number
#
# Writes renders/iter_NNN.png (Cycles, scored against the reference) plus three EEVEE checks
# from scene/layout_preview.json:
#   iter_NNN_scale.png  reference camera with 1.8 m figures
#   iter_NNN_plan.png   top-down floor plan
#   iter_NNN_eye.png    eye level from the courtyard
set -e
cd "$(dirname "$0")/.."

if [[ -n "$1" ]]; then
  n=$1
else
  last=$(ls renders/iter_[0-9][0-9][0-9].png 2>/dev/null | sed 's/.*iter_0*\([0-9]*\)\.png/\1/' | sort -n | tail -1)
  n=$(( ${last:-0} + 1 ))
fi
iter=$(printf "iter_%03d" "$n")
blender=/Applications/Blender.app/Contents/MacOS/Blender

render() {
  $blender --background --python scene/build_scene.py -- "$@" 2>&1 | grep -E "^rendered|Error|Traceback"
}

render --out "renders/${iter}.png" --save-blend scene/courtyard.blend
render --out "renders/${iter}_scale.png" --check-scale --layout scene/layout_preview.json
render --out "renders/${iter}_plan.png" --view plan --check-scale --layout scene/layout_preview.json
render --out "renders/${iter}_eye.png" --view eye --check-scale --layout scene/layout_preview.json
echo "render,${iter} (4 views),,${SECONDS},$(date +%Y-%m-%dT%H:%M:%S)" >> timings.csv

.venv/bin/python scripts/compare.py "renders/${iter}.png" | tee "renders/${iter}.scores.txt"
