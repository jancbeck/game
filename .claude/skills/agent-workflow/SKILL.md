---
name: agent-workflow
description: How to run a round on this project with several agents in parallel. Covers the current way (a cloud session on the painted-scene spike - tracks with named files, briefs that quote the user, budget caps, evidence folders, the gallery, self-review before the report, no commits unless asked) and the older Mac way for Blender and Godot work (private git worktrees, the single-GPU queue scripts/gpu.py, render tiers, hand-back diffs, signed commits). Use this whenever you start or coordinate a round, write a brief for a sub-agent, split work into tracks, report a round, render anything with Blender or windowed Godot, or merge an agent's work, even if the user only says "do the next round".
---

# Running a round

The main session coordinates. Agents do independent pieces in parallel. The coordinator
merges, looks at the result, and reports once.

## How the user wants a round

- One round at a time, with everything for that round in it. Claude drives and reports once
  at the end, with a proposal for the next round.
- Do not hold work for an answer it does not depend on.
- Look at the result before reporting. The user should not be the quality control. Their
  words: "I have to do quality control to achieve a level of quality that was already
  established." Compare a new scene with the inn corner, which they accepted, and list every
  kind of defect you see yourself.
- When the user reports one instance ("the cart"), explain how it happened and fix the rule,
  so it does not happen on the next screen.
- When a second fix of the same kind only moves the defect, stop and propose another
  foundation.
- When an account, a gated model or an approval blocks the best tool, ask the user to
  unblock it and name the exact click. Carry on with the rest. Label any fallback a stopgap.
- Every claim in the report comes with a picture in the gallery.
- The report is short and for the user: what to look at, what to decide, what is still wrong.
  The user on a long findings file: "this is a bit too much for me... half of the stuff is
  just for you. What do I have to decide now? And what do you show me?" Show more features to
  try, write fewer notes.
- Keep one scene that shows the latest state of everything. Several half-current scenes
  confused the user ("I don't really know what's showing the proper latest state").
- Say plainly when you took a shortcut. Calling frames made by two methods an "uneven method"
  read as dodging blame. The honest sentence was: two frames were repaired instead of
  repainted, and that was a shortcut.
- Do not announce git state, or remind the user that nothing is committed.
- Costs are logged in ledgers with a cap. State the totals in the report.
- Git is only a checkpoint. No commits, branches or git reports during a round. Commit once
  when the user asks, usually at the end of a session.

## The current way: a cloud session on the painted-scene spike

Work is in `spikes/nb3-byzantium/`. There is no Blender, no Godot window and no GPU here.
Image models are called over the network (`image-model-calls`). All agents share one working
copy, so file ownership is the only thing that keeps them apart.

### Split into tracks

A track is one question with its own scripts and its own evidence folder. Tracks of the
spike: `district2` (model and screens), `look` (finish), `flat` (painted shadows), `hires`
(2x plate), `wet`, `water`, `light`, `figure3d`.

- Each track owns named scripts and `evidence/<track>/`. It may write its own scene data
  under `page/`.
- `page/app.js`, `page/index.html` and `build_gallery.py` belong to the coordinator. A track
  that needs a page change says what the page should read; the coordinator builds it.
- Two tracks never write the same plate. If they must (shadow removal and 2x), run them one
  after the other.
- `ledger.csv` and `gpt_ledger.csv` are shared and append-only.

### The brief

A sub-agent has none of the session's context. A brief that worked has these parts:

1. **The goal in the user's own words, quoted.** The agent then aims at what the user said.
2. **What is true now:** the files to read first (the skills, `findings.md`, the notes of the
   track before it), and what was already tried and failed.
3. **Files it owns, and files it must not touch.**
4. **Budget caps in USD** per model, counted on its own ledger rows by name prefix.
5. **"No hand edits of pixels: fix the model, the prompt or the rule and run again."**
6. **What to hand back:** `evidence/<track>/notes.md`, `show.json`, the pictures, and
   `state.md` with the commands in order when the work may be picked up by another session.
7. **A required list of what the agent looked at itself,** at 1:1, and what it could not
   look at (a loop playing, a real browser).
8. **What to do when blocked:** stop that step and report the exact thing the user must
   unblock.
9. **Style of the notes:** simple English, short sentences, numbers, file names.

Name the model for the agent. Open work (look, layout, the page's code) needs the strongest
one.

### `notes.md` and `show.json`

`notes.md` holds: what is true now, how it works, the numbers in a table, cost and time, what
failed first, what is not fixed, the commands to repeat it. `show.json` is a list of
`{"file", "title", "caption"}`; the caption states the number the picture shows. Pictures
are named `NN_what_it_shows.jpg`.

`python3 build_gallery.py` collects every track's `show.json` into `page/gallery.html`. Add
a new track to `ORDER` in the script.

### Merge and report

1. Read each track's notes. Open its main pictures at full size. A sub-agent's numbers are
   claims until you have looked.
2. Wire the results into the page. Run the tour check on every scene and take page shots
   (`scene-page-engine`).
3. Go through "What to look at before reporting" in `scene-page-engine`.
4. Update `findings.md`: what changed this round as a table "you reported / what the page
   does now", what failed or is open, the money. Move old rounds to `findings_detail.md`.
5. Publish the changed files to the artifact (`scene-page-engine`).
6. Update `ENGINE.md`, `POSTMORTEM.md` and the skills when a rule, a key or a command
   changed. These files are what the next session knows. The main session writes them
   itself. A sub-agent may check facts against the code, but it has not heard the user, and
   what the user said in the conversation is the part that no file holds. When the session
   has been compacted, read the user's messages again from the transcript
   (`/root/.claude/projects/<project>/<session>.jsonl`, entries of type `user`) before
   writing.
7. Log slow steps in `timings.csv` (`step,name,estimate_s,actual_s,finished`).
8. Report once: what is true now, the pictures, what you saw that is still wrong, the cost,
   and a proposal for the next round.

### Things that are lost between sessions

- `out/` (kept canvases, tiles, working files, about 2 GB) and the evidence pictures are not
  in git. The scene folders under `page/` are.
- Files on the user's Mac (`spikes/nb3-mesh/`, old figure `.glb` files) do not reach a cloud
  session by git. The user has to drop them into the chat.
- A stop hook in a cloud session may ask for a commit. The user's word on git wins, and the
  user does not want to hear about it.
- A long session is compacted several times, and each time detail is dropped. Write a rule or
  a decision into the skills in the round in which it was made.

## The older way: Mac work with Blender and Godot

Still valid for anything in `scene/`, `game/` and `scripts/`.

### Worktrees

```bash
n=r23-scene; d=/tmp/claude-501/$n
git worktree add -q -b $n "$d" HEAD
for p in game/assets game/build scene/textures; do rm -rf "${d:?}/$p" && ln -s "$PWD/$p" "$d/$p"; done
```

The links are shared with the main tree: agents add new files there, never overwrite. Two
agents must not edit the same file; name the files each may touch. Conflicts happen in hub
files: `main.gd`, `project.godot`, `scene_data.gd`, `game.py`, the Ink entry file.

### Rules for agents

- Write only in your copy. Keep to the files your task names.
- Shared helpers go in `scene/planlib.py`, `scene/kit.py` or `scene/game_frame.py`; per-place
  tables go in `locations/<name>/`.
- Run `python3 scripts/game.py check` before starting and before handing back (~1 min, no GPU).
- Hand back:

```bash
python3 scripts/game.py check
git add -A -- . ':!game/assets' ':!game/build' ':!scene/textures'; git diff --cached HEAD > renders/<task>.diff
```

  Exclude every symlinked data folder from `git add`, and join with `;`: git exits 1 on the
  "ignored path" hint and `&&` would skip the diff. `git add` in a worktree needs the sandbox off.

### Render tiers

| Tier | Command | Time | Use |
|------|---------|------|-----|
| check | `scripts/game.py check` | ~1 min, no GPU | Any change: builds, data valid, game runs headless |
| preview | `scripts/game.py preview [--view eye] [--percent 25]` | 1–2 min | Look at a change in EEVEE |
| draft | `scripts/game.py draft <step>` | 1.5–5 min/step | One export step at low samples into `renders/draft/` |
| final | `scripts/game.py final [step]` | up to 2 h | The real export; only stale steps run |

`final` runs only when the user says so, usually overnight; agents never run it. After a
merge whose export matches the sources, `scripts/game.py adopt` marks all steps up to date.

### The GPU queue

```bash
python3 scripts/gpu.py run --name <location>/<what> -- <command ...>
python3 scripts/gpu.py status
python3 scripts/gpu.py break      # remove a stale lock by hand
```

- One GPU: jobs run one at a time in submission order. Queue Blender renders, windowed Godot
  runs, MLX models and anything you time. Headless Godot needs no queue.
- Blender with Metal and windowed Godot need the sandbox disabled. Never pass `--save-blend`.
- Do not measure frame or render times while another job runs.

### Merge and commit on the Mac

```bash
git apply --3way /tmp/claude-501/<task>/renders/<task>.diff
python3 scripts/game.py check
git add -A && git commit -m "<what changed, plainly>"
git worktree remove /tmp/claude-501/<task> && git branch -D <task>
```

Commits on the Mac are signed via Secretive; "agent refused operation" means the Mac is
locked: ask the user to unlock, never bypass signing. Commit when the user asks.
