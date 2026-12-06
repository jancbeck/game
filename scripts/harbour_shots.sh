#!/bin/zsh
# Screenshots of the harbour in the game at the hours given (default: 7 12.5 16 18.5 20 23), into renders/harbour/game/.
#   scripts/harbour_shots.sh [hour ...]
cd "${0:A:h}/.."
mkdir -p renders/harbour/game
for h in ${@:-7 12.5 16 18.5 20 23}; do
  /Applications/Godot.app/Contents/MacOS/Godot --path game --audio-driver Dummy -- --start=harbour --no-intro --raw --snap --hour=$h 2>&1 | grep -v "^$" | grep -iv "vulkan\|metal\|godot engine\|^ *$" | head -30
  mv game/shots/snap.png renders/harbour/game/h_$h.png
done
