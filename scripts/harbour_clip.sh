#!/bin/zsh
# A clip of the harbour in the game, through Godot's movie writer, into renders/harbour/game/<name>.mp4.
#   scripts/harbour_clip.sh <name> <seconds> [game flags, e.g. --hour=22 or --day-s=24 --hour=6]
cd "${0:A:h}/.."
name=$1; secs=$2; shift 2
tmp=$(mktemp -d)
/Applications/Godot.app/Contents/MacOS/Godot --path game --audio-driver Dummy --resolution 1920x1080 \
  --write-movie $tmp/f.avi --fixed-fps 30 --quit-after $((secs * 30 + 60)) -- --start=harbour --no-intro --raw "$@" 2>&1 | grep -i "daylight\|error" | grep -v "RenderingServer\|RID"
mkdir -p renders/harbour/game
/opt/homebrew/bin/ffmpeg -y -loglevel error -ss 2 -i $tmp/f.avi -c:v libx264 -crf 18 -pix_fmt yuv420p renders/harbour/game/$name.mp4
rm -rf $tmp
