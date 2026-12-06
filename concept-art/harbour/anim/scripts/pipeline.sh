#!/bin/zsh
# One object, start to finish: crop -> Seedance clip -> flow -> mask -> packed wind data -> test renders over two times of day.
#   scripts/pipeline.sh <object> <clip-name> [--id <hotspot id>] [--thr 0.025] [--gain 1.0]
# <object> is a key of OBJECTS in scripts/common.py; the prompt is prompts/<object>_v1.txt (written by hand).
# Costs one video generation (6 s, 720p, 131k tokens, about 1.40 USD) and about 6 minutes of one CPU core.
cd "${0:A:h}/.."
py=../../../.venv/bin/python
obj=$1; clip=$2; shift 2
ident=; thr=0.025; gain=1.0
while (( $# )); do case $1 in --id) ident="--id $2"; shift 2;; --thr) thr=$2; shift 2;; --gain) gain=$2; shift 2;; *) shift;; esac; done
$py scripts/make_inputs.py $obj noon,night
$py scripts/seedance.py $clip prompts/${obj}_v1.txt in/${obj}_noon.png --last in/${obj}_noon.png --dur 6 --res 720p
$py scripts/analyse.py $clip $obj --ds 2 --step 2 --margin 40 --no-stab
$py scripts/mask.py $clip $obj $=ident --thr $thr --close 4 --grow 3 --blur 3
$py scripts/metrics.py $clip
$py scripts/pack.py $clip $obj --k 4 --res 4
for t in noon night; do
  $py scripts/render.py ${clip}_packed $obj --time $t --mode flow --order 3 --close 2 --gain $gain --out out/${obj}_${t}_B_flow.mp4
done
