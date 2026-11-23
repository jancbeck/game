# Courtyard audio A/B

Sound effects for the garrison courtyard (steady rain, blue hour), made with two local models
for comparison. Open [index.html](index.html) in a browser. Every item shows the models side by
side with prompt, settings and render time.

Machine: MacBook M1 Pro, 32 GB. Models ran strictly one at a time.

## Decision

Stable Audio 3 is the sound-effect model for the game for now. MOSS-SoundEffect v2 sounded
worse and stays on disk, but it is not the pick. No music model was usable, so music is out of
the workflow.

## Layout

| Path | Content |
|------|---------|
| `index.html` | Players, grouped by item. Built by `scripts/build_index.py`. |
| `prompts.json` | All prompts and settings (SFX list). |
| `sfx/stable-audio-3/`, `sfx/moss/` | Takes as rendered (`<item>_t<k>.wav`), loop versions (`_loop.wav`), JSON sidecar per take. |
| `*/norm/` | Same files normalized to -16 LUFS, plus `_levels.csv` (level before and after). The players use these. |
| `stats_sfx_originals.tsv` | Loudness, peak, spectral centroid, share above 4 kHz, transients, decay (from `galley-v2/tools/sfx-stats.py`). |
| `scripts/` | One generator per model, `postprocess.py`, `build_index.py`. |

Audio files, `.venvs/` and `.work/` are in `.gitignore` (so is `.weights/`, which is unused). Model weights are in
`~/models/game-audio/` (outside the repo and outside the workspace disk image).

## Normalization

`scripts/postprocess.py`: ffmpeg `loudnorm`, two pass, linear, target -16 LUFS, true peak -1 dB.
Files that loudnorm cannot bring to the target (sparse, peaky sounds) get a gain and a 4x
oversampled limiter instead. Sound effects first get a 30 Hz high-pass, because several MOSS
files carry sub-bass drift. Result: 57 files between -17.6 and -15.7 LUFS, true peak at -0.4 dB or lower.
Originals are not changed.

Loop versions (`_loop.wav`) exist for continuous items: the last 2 s (1.5 s for 12 s clips)
cross-fade into the start with equal power, so the file repeats without a seam. The raw
takes are not loops by themselves.

## Models and builds

| | Model | Build | Runtime | Output |
|-|-------|-------|---------|--------|
| A | Stable Audio 3 | `medium` DiT + `same-l` decoder, from `galley-v2/tools/stable-audio-3` | MLX, via `galley-v2/tools/sfx` | 44.1 kHz stereo |
| B | MOSS-SoundEffect v2.0 | [`mlx-community/MOSS-SoundEffect-v2.0-bf16`](https://huggingface.co/mlx-community/MOSS-SoundEffect-v2.0-bf16) (7.8 GB) | `moss-sfx-mlx` 0.1.0 from [xocialize/moss-soundeffect-mlx](https://github.com/xocialize/moss-soundeffect-mlx) at `4e8e3e3`, venv `.venvs/moss` | 48 kHz mono |

### Settings

| | Settings |
|-|----------|
| A | 8 steps, seed 1000 and 1001 (two takes), CFG 3.0 (CFG 2.0 for crows, forge, gate, torch, stable, wind), negative prompt per item. Spot effects end in "dry close-miked film sound effect, no reverb"; beds use "wide stereo field recording". |
| B | Same prompt text and negative prompt as A. 50 steps (model default is 100), CFG 4.0 (model default), seed 1000, one take. Clip length changes nothing in the cost: the model always denoises a 30 s latent and crops it. |

## Generation time and memory

| | Time | Memory |
|-|------|--------|
| A | 6.5 s (12 s clip) to 12 s (30 s clip) per take, 197 s for 24 takes (model is loaded per take) | MLX peak 4.2 GB for a 30 s clip, process footprint 4.9 GB |
| B | 200 to 220 s per take (mean 207 s), 41 min for 12 takes | MLX peak 13.9 GB, process footprint 26 GB, max RSS 7.5 GB |

## What was generated

- A: 12 items x 2 takes, plus loop versions of the continuous items.
- B: 12 items x 1 take, plus loop versions.

SFX list: rain_bed, rain_roof, spout, brazier, torch, crows, wind, forge, stable, gallows,
gate, footsteps. Prompts are in `prompts.json`.

## Failures and limits

- **`moss-sfx-mlx` is not on PyPI** (the index returns 404). It was installed from the GitHub
  repository named on the model card. The package also needs `mlx-lm`, which it does not
  declare; it was installed by hand.
- **MOSS forge and gallows are near silent.** The forge take is 90 % energy below 20 Hz with a
  flat noise floor at -72 dB after a 100 Hz high-pass: no hammer. The gallows take has a few
  faint bursts. Both have "loud" in the negative prompt, and the same negative prompt was used
  for A. MOSS is trained with an empty negative prompt (its default), so the negative prompt is
  the likely cause. They were not rendered again without it (time box).
- **MOSS output level is not normalized.** Originals range from -64 to -18 LUFS (A: -14 to
  -23). MOSS files were written as 16-bit, so the quietest ones (forge, gallows, stable) are
  amplified by 30 to 48 dB in the normalized copies, which lifts quantization noise to roughly
  50 dB below the signal.
- **MOSS ran at 50 steps and one take**, because one take costs 3.5 minutes. The model default
  is 100 steps.
- **Stable Audio 3 clips at CFG 3.** The model output peaks near 2.0 (float), and the 16-bit file
  clips. CFG 3 takes of torch, stable (take 2) and wind (take 2) had 0.09 to 0.18 % clipped
  samples, so those items use CFG 2. Other takes have a few dozen clipped samples.
- The 8 s to 30 s SFX length range is met by all A and B items (12 s to 30 s).

## Measurements and first impressions

The notes come from the measurements in `stats_sfx_originals.tsv`, not from listening.

- **Stable Audio 3**: fast and consistent. Levels are within -14 to -23 LUFS, and all 12
  items have the expected amount of events by transient count (rain beds 56 to 80,
  forge 17 to 23, gate 28 to 35). Spot sounds are bright, and the gallows creak sits at
  a 6 kHz centroid (hissy). Torch (300 Hz centroid) and horse (430 to 560 Hz) are dull and
  rumbly, with almost no energy above 4 kHz.
- **MOSS-SoundEffect v2**: slow and uneven. Gate is a believable low thud sequence, but the
  brazier is a 10 kHz centroid hiss with 95 % of the energy above 4 kHz, and forge and gallows
  are essentially empty. Rain, spout and torch have wide, noise-like spectra. The rerun without
  the negative prompt was not done.

## Game sounds

[game.html](game.html) is the contact sheet: every sound in `game/data/sounds.json`, a **walk**
button per surface (random steps every 0.5 s at the proposed footstep level over the rain bed
at its proposed level), the proposed levels and the rejected takes. Built by
`scripts/build_game_index.py`.

All game sounds come from Stable Audio 3 with the settings above (8 steps, `medium` DiT,
`same-l` decoder). Prompts are under `game_sfx` in `prompts.json`; an item with `takes_v1` keeps
the prompt of its first takes (t1, t2), which were replaced.

| Path | Content |
|------|---------|
| `sfx/game/<id>_t<k>.wav` | Raw takes with JSON sidecars, `_run_log.jsonl`, `_stats.tsv` (level, clipping, spectrum per take) |
| `sfx/game/steps/` | Cut single steps, `_steps.json` (every onset with the reason it was kept or rejected), `_surfaces.tsv` |
| `sfx/game/_picks.json` | Take and time range of every non-step sound |
| `sfx/game/final/` | The game files: `steps/` copied from `sfx/game/steps/`, the rest from `finish`; all copied to `game/assets/audio/`. `_levels.tsv` |
| `sfx/game/_notes.json` | Notes, level reasons and rejections shown on the contact sheet |
| `sfx/game/_listen.tsv` | Description of every final file by the local audio model (steps as 8-step walks) |

`scripts/game_sfx.py` (SA3 venv python):

- `stats`: loudness, true peak, clipped samples, spectral centroid, band shares, flatness and a
  sustained-tone check per take. A tone that stands 18 dB over its neighbourhood for 140 ms
  flags music, voices or whistles; impacts and noise do not trigger it.
- `steps`: onsets by spectral flux above 150 Hz. A step runs from its onset to the next one
  (at most 0.62 s), with a 4 ms fade-in and a 120 ms cosine fade-out over the tail. Steps are
  rejected when the previous step still sounds (less than 10 dB down in the 80 ms before the
  onset), when the step is still sounding at the cut, when clipped, when more than 8 dB under or
  6 dB over the surface's typical step, or when it starts with the take. Of the rest, the 8
  steps nearest a timbre profile per surface are kept (centroid and energy share below 500 Hz),
  so one surface sounds like one material. Every step is levelled to -24 dB K-weighted over its
  first 300 ms (all within 1.3 dB), peak at most -1 dBFS. The stone stair gets a 120 Hz high-pass
  and -6 dB below 350 Hz, wood a 70 Hz high-pass.
- `finish _picks.json`: cut, trim silence, 2 ms fade-in, 60 ms fade-out, then the
  `postprocess.py` normalization (-16 LUFS, true peak -1 dB). Files under 0.45 s (the clicks)
  get a K-weighted gain with a -1 dBFS peak ceiling instead.

Measured step timbre (8 steps each):

| Surface | Centroid | Below 500 Hz | Above 4 kHz | Decay to -30 dB |
|---------|---------:|-------------:|------------:|----------------:|
| cobble | 1.9 kHz | 2 % | 5 % | 37 ms |
| mud | 1.6 kHz | 40 % | 10 % | 55 ms |
| puddle | 1.9 kHz | 1 % | 9 % | 75 ms |
| stone_stair | 1.8 kHz | 37 % | 17 % | 80 ms |
| stone_walk | 1.5 kHz | 7 % | 5 % | 34 ms |
| wood | 0.3 kHz | 80 % | 0 % | 169 ms |
| straw | 3.7 kHz | 15 % | 39 % | 40 ms |

The local audio model `galley-v2/tools/listen` (Audio Flamingo Next) described every final file
and heard no speech, singing or music. Its naming of the sources is unreliable (it calls most
footsteps "a plastic bottle being crushed"), so it decides nothing beyond that.

Generation: 85 takes in 40 runs, 7.5 to 36 s per take (median 10.6 s), max RSS 3.0 GB. 9 runs
stopped with Metal errors ("GPU Hang", "Impacting Interactivity") while other GPU jobs ran on
the machine; the missing takes were rendered again with the same seeds. Seeds: 1000 and up for
first prompts, 2000 and up for the second step prompts, 3000 and up for the second stable and
well prompts. Later seeds were rendered with `--seed` and `--out` into a side folder, and the
takes renumbered after the existing ones; each sidecar JSON holds the seed of its take.

## Reproduce

```bash
# A (outside the sandbox: Metal)
python3 scripts/gen_sfx_sa3.py
# B
MOSS_SFX_MLX_WEIGHTS_DIR=~/models/game-audio/moss-soundeffect-v2-bf16 \
  .venvs/moss/bin/python scripts/gen_sfx_moss.py --steps 50
# normalize and build the page (SA3 venv python: numpy + soundfile)
<sa3-venv>/bin/python scripts/postprocess.py
python3 scripts/build_index.py
# game sounds
python3 scripts/gen_sfx_sa3.py --list game_sfx            # outside the sandbox
<sa3-venv>/bin/python scripts/game_sfx.py stats
<sa3-venv>/bin/python scripts/game_sfx.py steps
<sa3-venv>/bin/python scripts/game_sfx.py finish sfx/game/_picks.json
python3 scripts/build_game_index.py
```

Weights: `~/models/game-audio/moss-soundeffect-v2-bf16`.
The MOSS GitHub repository is cloned to `.work/moss-soundeffect-mlx`.
