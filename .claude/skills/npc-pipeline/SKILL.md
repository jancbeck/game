---
name: npc-pipeline
description: Create or extend a speaking character for the garrison game - gpt-image portrait framed on the face, a voice (designed from a text description with Qwen3-TTS VoiceDesign, or cloned) voiced line by line with galley-v2 tools/say, InfiniteTalk talking-head clips on RunPod's public endpoint, the listening idle loop, the voice room treatment, JPG frame sequences, the 3D figure recipe, and the Ink dialogue and data/npcs JSON. Use it whenever the user wants a new NPC, new or changed dialogue lines, a voice, a portrait, or talking clips, even if they only say "add the cook" or "Marl needs a new line".
---

# Characters

A character is a folder `characters/<id>/` (sources: portraits, `lines.txt`, voice takes,
clips, `recipe.json`) plus the game copies in `game/assets/npcs/<id>/` and the person in
`game/data/npcs/<id>.json`. Wavs and mp4s under `characters/` are not in git.

Examples: `characters/marl/` (cloned voice: Leonard from Galley v2), `characters/hedda/`
(designed voice).

## Taste

- Portraits close on the face: head and a little shoulder, the face filling most of the square.
  The portrait is stamp-sized in the dialogue column and InfiniteTalk spends its 480p on what
  is in frame.
- Voices dry. The only treatment is `scripts/voice_room.py`: a 0.3 s soft ambience 18 dB under
  the voice. No reverb.
- Give each person a voice with character: rhythm, accent, texture. Memorable beats neutral.

## One command

`characters/<id>/character.json` is the recipe (voice, line files, portrait, InfiniteTalk
prompts, face crop). After the portrait and voice exist:

```bash
python3 scripts/gpu.py run --name voice/<id> -- python3 scripts/character.py <id> voice
python3 scripts/character.py <id> pick clips game
```

`voice` renders 3 takes per line (two lines per model load, one when a pair overflows Drama 3's
context); `pick` copies the best passing take per line to `final/line_NN.wav` (or shortens long
pauses of a take that failed only on silence) and never overwrites a pick made by hand; `clips`
runs InfiniteTalk for new lines plus the idle loop; `game` writes `game/assets/npcs/<id>/`.
The steps below are what it does, for when a step needs doing by hand.

## Steps

1. **Portrait** (3 candidates, pick one):

```bash
python3 ~/.claude/skills/gpt-image/scripts/gpt_image.py generations --model gpt-image-2.5-sunburst \
  --size 1024x1024 --n 3 --prompt "<photoreal close portrait, face filling the frame, ...>" \
  --output characters/<id>/portrait-{index}.png
```

2. **Voice.** Either clone an existing voice (`say-voices.json` in galley-v2 tools), or design
   one from a description:

```bash
~/workspace/resources/voicedesign/.venv/bin/python characters/<id>/design_voice.py characters/<id>/design --takes 2
```

   `design_voice.py` (copy `characters/hedda/design_voice.py`) runs Qwen3-TTS-12Hz-1.7B
   VoiceDesign (mlx-audio, Apache 2.0) on a description per candidate and a reference
   transcript. Pick a take by ear with the user, clean it with Sidon, and register it as a
   `say` voice (reference wav + exact transcript). Run through `scripts/gpu.py run`.

3. **Lines.** `characters/<id>/lines.txt` is a `say` batch, one line per row, Drama 3 tags in
   brackets (`[dry, amused]`, `[break]`). Render 3 takes per line; `say` checks length,
   silences, words (whisper) and speaker similarity:

```bash
~/workspace/projects/galley-v2/tools/say --batch characters/<id>/lines.txt --takes 3 --out characters/<id>/voice
```

   About one take in six breaks; a line opening with a two-word sentence often stops early —
   reword it. Pick passing takes by ear into `characters/<id>/final/line_NN.wav`.

4. **Talking clips** on RunPod's public InfiniteTalk endpoint (480p, ~2 min, $0.25 per clip,
   inline data URLs; needs `RUNPOD_API_KEY`, never print it; never rent pods):

```bash
python3 scripts/infinitetalk.py <portrait.jpg> <line.wav> <clip.mp4> --prompt "<who, mood>"
python3 scripts/infinitetalk.py <portrait.jpg> <8 s silence.wav> <idle.mp4> --prompt "... listening, mouth closed, small nods ..."
```

   Make the idle loop seamless by cross-fading its last second into its start.

5. **Game copies:**

```bash
<blender python> scripts/voice_room.py characters/<id>/final/line_NN.wav game/assets/npcs/<id>/line_NN.wav
ffmpeg -i <clip.mp4> -vf "crop=<face square>,scale=320:320" -q:v 3 game/assets/npcs/<id>/line_NN/%04d.jpg
```

   Godot plays only Theora video and this ffmpeg has no Theora encoder, so clips ship as 320 px
   JPG frames at 25 fps (`idle/` for the loop) plus `portrait.jpg`. Marl's crop of the 624 px
   clip is `crop=340:340:142:40`.

6. **The person** in `game/data/npcs/<id>.json`: name, location, position/face/stand (Godot
   metres), model or palette for the 3D figure, `assets`, `portrait`, `fps`, and the dialogue
   (Ink knot or the node tree). A line binds to its clip by id (`line_NN`).

## Dialogue

The story is Ink in `game/data/story/` (`main.ink` holds variables and externals and includes
one file per person plus `quest.ink`). Entry knots: `talk_<npc id>` and `look_<hotspot id>` (runs
instead of a hotspot's static text). Tags: `# line:line_NN` plays the clip, `# speaker:<id>` or
`# speaker:narrator`. Externals: `give_item`, `take_item`, `has_item`, `set_flag`, `get_flag`,
`play_line`. Items are in `game/data/items.json`. Compile after every edit:
`python3 scripts/ink.py` (inklecate from the official ink release, at
`~/.cache/inklecate/inklecate`); `game.py check` fails on a stale `main.json`.

Never reuse words of the voice reference in a line: Drama 3 copies them. A line that opens with a
two-word sentence ("Linen. Greasy linen.") often breaks: reword it.

## 3D figure

The walking figure is an MPFB human with CMU mocap (walk, idle, talk), built from
`characters/<id>/recipe.json` (body sliders, height, skin, procedural garments and colours):

```bash
python3 scripts/fetch_character_assets.py      # once: MPFB + CC0 assets + CMU BVH into characters/vendor/
python3 scripts/make_character.py <id> [--preview]   # Blender, sandbox off -> game/assets/characters/<id>.glb
```

npc.gd picks it by `"model"`; without a GLB the procedural figure coloured by `palette` is
used. Licences: MPFB code GPL (local tool only, not shipped); base mesh, targets, rigs, skins CC0;
CMU mocap free for commercial use — credit "The data used in this project was obtained from
mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217." Blender 5.2's glTF
exporter writes vertex colours only for the first material that uses them: keep the cloth in
material slot 0 and paint beards into the skin texture.
