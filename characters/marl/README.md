# Sergeant Marl

The garrison's oldest soldier, on watch by the fire basket at the gate. Thirty-one years at
the outpost; dry, tired humour. Voice: Leonard from Galley v2 (`tools/say`).

| File | What |
|------|------|
| `portrait-1..3.png` | gpt-image-2.5-sunburst portraits; `final/portrait.png` is portrait 2 |
| `lines.txt` | The lines, as a `tools/say` batch |
| `voice/`, `voice5/` | All takes with their check sidecars |
| `final/line_NN.wav` | The picked takes, dry |
| `final/clips/line_NN.mp4`, `idle.mp4`, `idle_loop.mp4` | InfiniteTalk on RunPod, 480p, $0.25 each |

The game copies live in `game/assets/npcs/marl/`: the voice through `scripts/voice_room.py`
(a short soft ambience 18 dB under the voice), and every clip as 320 px JPG frames at 25 fps,
cropped to the face (`crop=340:340:142:40` of the 624 px clip): at stamp size the shoulders and
background take room the expressions need.
The conversation is `game/data/npcs/marl.json`.

## Making another character

```bash
python3 ~/.claude/skills/gpt-image/scripts/gpt_image.py generations --model gpt-image-2.5-sunburst --size 1024x1024 --n 3 --prompt "..." --output characters/<id>/portrait-{index}.png
~/workspace/projects/galley-v2/tools/say --batch characters/<id>/lines.txt --takes 3 --out characters/<id>/voice
python3 scripts/infinitetalk.py <portrait.jpg> <line.wav> <clip.mp4> --prompt "..."
python3 scripts/infinitetalk.py <portrait.jpg> <8 s of silence.wav> <idle.mp4> --prompt "... listening, mouth closed ..."
<blender python> scripts/voice_room.py <line.wav> game/assets/npcs/<id>/<line>.wav
ffmpeg -i <clip.mp4> -vf "crop=<face square>,scale=320:320" -q:v 3 game/assets/npcs/<id>/<line>/%04d.jpg
```

Make the idle loop seamless by cross-fading its last second into its start (see `final/clips/idle_loop.mp4`).

For the next character, frame the portrait closer from the start: head and a little of the
shoulders, the face filling most of the square, so InfiniteTalk spends its 480p on the face.
