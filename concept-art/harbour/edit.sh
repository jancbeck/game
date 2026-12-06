#!/bin/zsh
# One gpt-image edit: concept-art/harbour/edit.sh <prompt.txt> <out.png> <image> [image ...]   (SIZE=2560x1440 by default)
p=$1; o=$2; shift 2
imgs=(); for i in "$@"; do imgs+=(--image $i); done
python3 ~/.claude/skills/gpt-image/scripts/gpt_image.py edits --model gpt-image-2.6-sunburst --quality high --format png \
  --size ${SIZE:-2560x1440} --prompt "$(cat $p)" $imgs --output $o > ${o:r}.log 2>&1
