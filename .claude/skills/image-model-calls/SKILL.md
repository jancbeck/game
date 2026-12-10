---
name: image-model-calls
description: Calling the image models of this project - Nano Banana 3 through nb3.py and GPT image through gpt_img.py - what each model is good and bad at, which reference pictures to send and which never to send, sizes and API limits, the ledgers and spend caps, retry rules, what to do when an account or a gated model blocks a call, and privacy. Use it before any call that generates or edits a picture, when choosing between the two models, when writing or changing a prompt, when a model returns its input, copies a reference or invents objects, and when a budget or an API key comes up.
---

# Image model calls

Both clients are in `spikes/nb3-byzantium/`. Every call goes through one of them, so that
every call lands in a ledger. Do not call the APIs any other way.

| | Nano Banana 3 | GPT image |
|--|---------------|-----------|
| Client | `nb3.py` | `gpt_img.py` |
| Model | `gemini-nano-banana-3`, public Gemini API | `gpt-image-2.6-sunburst`, OpenAI Images API |
| Key | `GEMINI_API_KEY` | `OPENAI_API_KEY` |
| Ledger | `ledger.csv` | `gpt_ledger.csv` |
| Cap | 50 USD (`NB3_CAP_USD`) | 8 USD (`CAP` in the file) |
| Spent by 2026-12-10 | 35.92 USD, 316 calls | 2.45 USD, 41 calls (an estimate, see below) |
| Output | `out/NAME_<i>.<ext>` and `out/NAME.json` (prompt, usage) | `out/gpt_NAME.<ext>` |

```bash
python3 nb3.py NAME --prompt-file prompts/p.txt --image a.png --image b.jpg --size 2688x1536 --thinking high
```

```python
import nb3, gpt_img
paths, turns = nb3.call("name", prompt, [img1, img2], size="2560x1440", thinking="high")
path = gpt_img.call("name", prompt, [img], size="2560x1440", quality="high")
```

`gpt_img.call` returns the existing file when `out/gpt_NAME.*` exists. The pipeline scripts do
the same for Nano Banana: a call whose output exists is not made again. Use a new name to
repaint.

## Which model for which job

The user's ruling: Nano Banana is the art director, GPT image is the upscaler.

| Job | Use | Why |
|-----|-----|-----|
| Paint a screen on a box render | Nano Banana | Keeps positions to 0 to 2 px. GPT image slides content 1 to 10 px and changes windows. |
| 2x upscale of a finished painting | GPT image, in tiles | Adds real detail (fine detail 6.35 against 2.78 for Nano Banana tiles). The user: it "easily wins on the upscaling job". |
| Detail pass on a coarse painting | Neither | GPT image turns coarse stripes into giant tiles. Repaint from the box render. |
| Layer split with alpha | Nano Banana | One call returns named layers at 0 px offset with clean alpha. |
| Edit that must keep every pixel in place (wet, lamp on, shadow off) | Nano Banana | Registered to 0.00 to 0.08 px. GPT image repaints the whole picture (74 % of pixels changed). |
| Remove every cast shadow, when a new painting is acceptable | GPT image | It removes all of them (0.95 of sunlit brightness against 0.70). The stones are other stones afterwards. |
| The same brightness in every run | GPT image | Three dusk runs within 1.3 grey levels. Nano Banana gave 85 and 67. |
| Loop frames | Nano Banana, all frames in one sheet | See `painted-loops-and-weather`. |
| Camera from words | Neither | Both pick their own view. Send a box render or a mannequin. |

## Reference pictures: the model copies what it sees

This is the main lesson of the spike. A picture in the input sets finish, camera and layout
more strongly than any sentence.

- **Send a finished plate as "the standard for the finish"** with every screen
  (`page/img/plate_flat.jpg`). Say: take only the finish, not the content.
- **Never send a blurred overview or an older draft as a picture to match.** The first gave
  coarse comic paint. The second made the model return the old painting.
- **A box render sets geometry.** Say what each shape is, in words, from the plan.
- **A look sample must be a different picture of the same look.** For water the sample was a
  mirrored patch; the same patch was pasted into every cell.
- **A neighbour as a reference picture gets copied** (a fountain painted twice). Paste the
  neighbour's finished pixels into the input and say "keep this part".
- **A character reference in the same view as the one asked for is copied** and the mannequin
  ignored. Give the reference in another view.
- **Name sides as picture sides** ("on the left of the picture"), or a cloak flips.
- **A layer list or object list must match the picture.** A name for a thing the picture
  lacks gets invented.

## Facts about Nano Banana 3

- A custom size such as `2688x1536` is returned exactly, up to about 4.1 megapixels.
  `5120x1440`, `4096x1152` and `2880x1620` are refused. `2K` at 16:9 returns 2720 x 1530.
- No seed. Two runs differ in soft things and in brightness.
- Thinking `medium` is enough for edits. Screens and sheets use `high`. `high` on a hard
  request can end with `MAX_TOKENS` and no picture (0.49 USD lost once).
- Masked edit: pass roles `base_image` and `mask` (`--role`, or `roles=[...]`). Without the
  roles the mask is ignored. A rim of 16 to 25 px outside the mask is repainted.
- Small things must be large in the picture. A shadow streak at plate size was half removed;
  the crop enlarged 3 times worked. A crop sent at 2x works for a lamp.
- An edit that asks for a small change on a featureless area returns the input (calm water,
  a mask on the whole plate). Give the model something to follow: a guide, a larger crop.
- Sheets: a grid of cells in one call keeps cells registered when the input is the tiled
  crop (0 px). Put loop frames in one row; a second row gets other brushwork.
- A chain of edits hardens from turn 4 (grain, dark outlines). Edit in one hop.
- The upscale task adds no content. `SVG_LAYERING` returns rasters.
- Prices (Google's list of 2026-12-09): 1K 0.034, 2K 0.05, 4K 0.113, 8K 0.34 USD an image;
  each layer of a split is billed as an image. A 2560 x 1440 frame at thinking high costs
  0.12 to 0.35 USD with its input pictures.
- Outer 16 px of a returned frame can hold a light line. Do not trust them.

## Facts about GPT image

- Returns 2560 x 1440 directly. Quality `high`, 33 to 48 s a call.
- The cost in `gpt_ledger.csv` is an estimate from the reported tokens at the gpt-image-1
  rates, since no price list for 2.6 was found. The real bill may differ.
- Raw upscale tiles come back up to 5 px high and bent by up to 4.8 px.
  `scripts/upscale_painting.py` measures that and moves them back. Do not use raw tiles.
- It redraws small things (13.5 % of pixels differ by more than 24 of 255 on the inn's 2x
  plate). Nothing moved.

## Budget rules

1. Read the ledger total before a round and state it in the report: `python3 -c "import nb3;
   print(nb3.spent())"`.
2. Give every sub-agent its own cap in its brief, and have its script count only its own
   rows (as `own_spend` in `district_look.py` does with the name prefix `d3`).
3. A script that passes `cap=1e9` to `nb3.call` must enforce its own cap first.
4. Name every call with the track's prefix (`d3_`, `wet_`, `flatfix_`), so the ledger can be
   read by track.
5. One retry by rule, with the faults named in the prompt. After that, stop and look. A
   third identical call rarely differs in the way you hope.
6. Say what a step will cost before a large run (a whole district: 45 to 60 USD) and wait
   for the user's go.

## When a call is blocked

- HTTP 402 or "no credits remaining": the account is empty. Tell the user which account
  (Gemini or OpenAI) needs credit and what is waiting for it. Carry on with work that does
  not need it.
- A gated model, a refused account, an approval on the user's Mac: ask the user to unblock
  it and name the exact page or button. Do not switch to a weaker tool without saying so.
  The user's words when that happened: "why not just ask me so I can help?"
- 429, 500, 503: `nb3.py` retries three times with a pause. `gpt_img.py` does not retry.

## Privacy

Prompts and pictures go to outside services. Never put the user's name, email address,
account names or the project's or repository's name into a prompt, a file name that is
uploaded, or a request header. Describe the scene, not the project. The prompts in
`prompts/` follow this; keep new ones the same.

## Prompts that work

All prompts are files in `prompts/`. The ones in use:

| Prompt | Job |
|--------|-----|
| `d3_screen.txt` | A district frame on its box render, inn plate as the finish standard |
| `d2_split.txt` | Layer split with a colour key |
| `d3_gpt_up.txt` | GPT image 2x tile |
| `flatfix.txt` | Remove painted cast shadows from a crop |
| `wet_plate2.txt` | The wet plate |
| `lite_*_on.txt`, `lite_brazier_sheet.txt` | Light a lamp or a fire; flame sheet |
| `water_g5.txt` | Water loop over a guide, 8 x 1 sheet |
| `fig3d_front.txt`, `fig3d_back.txt`, `fig3d_side.txt` | A-pose views of the figure |
| `master.txt`, `flat_edit.txt`, `decompose_all.txt` | The inn corner's plate, shadow removal and split |

A prompt for a painting has these parts, in this order: what image 1 is and the camera; what
image 2 is and what to take from it; what each shape is; "geometry is fixed" with what may
and may not be added; style; light ("no sun and no direction of light at all"); "no people,
no animals, no smoke, no text, no signature, no border". State faults to avoid as plain
facts about the picture. For the craft of prompting in general, the `image-generation`
skill applies.
