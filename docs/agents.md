# How agents work on this project

Several agents work at the same time, coordinated by one main session. This page is the
working agreement. [codebase.md](codebase.md) is the map, [pipeline.md](pipeline.md) the export.

## Start here

1. Read [DIRECTION.md](../DIRECTION.md) (the goal), [codebase.md](codebase.md) and the last
   round's commit message (`git log -1`).
2. Work in your private copy (below), never in the main tree.
3. Run `scripts/game.py check` before you start and before you hand back. It takes about a
   minute and uses no GPU.

## Private copies

Each agent gets its own copy of the repository, for example `/tmp/claude-501/<round>-<task>/`,
made by the coordinator with `git worktree add` plus a copy of the ignored `game/assets`,
`game/build` and `scene/textures` (or symlinks to them). Write only there.

- Keep changes to the files your task names. Other agents change other files at the same time.
- Do not move or rename files outside your task: a move collides with every other copy.
- New scripts are fine. Shared helpers go in `scene/planlib.py`, `scene/kit.py` or
  `scene/game_frame.py`, not in a copy-pasted function.
- Location data goes in `locations/<name>/`, never in shared code. If a table is about one place,
  it belongs in `location.json`.

## Hand back

```bash
scripts/game.py check
git add -A && git diff --cached HEAD > renders/<task>.diff
```

Report the diff path, the files you moved or deleted, the commands you ran and what you
measured. The coordinator applies the diffs in the main tree with `git apply --3way` and runs
`scripts/game.py check` there.

## Render tiers

Pick the cheapest tier that answers your question.

| Tier | Command | Time | Use it for |
|------|---------|------|------------|
| check | `scripts/game.py check` | ~1 min, no GPU | Any change: does it build, is the game data valid, does the game run |
| preview | `scripts/game.py preview [--view eye] [--percent 25]` | 1–2 min | Look at a change in EEVEE |
| draft | `scripts/game.py draft <step>` | 1.5–5 min per step | A game step at low samples into `renders/draft/` |
| final | `scripts/game.py final [step]` | up to 2 h when all is stale | The game export; only stale steps run |

Every step builds the scene first (about one minute); that is the floor of every Blender run.
`scripts/game.py status` shows which final steps a change made stale. The coordinator runs
`final`, usually as the nightly job, not each agent.

## The GPU queue

There is one GPU. Every render goes through [scripts/gpu.py](../scripts/gpu.py): `game.py`,
`iterate.sh` and `orbit.sh` already do. For your own Blender or Godot runs with a window:

```bash
python3 scripts/gpu.py run --name <location>/<what> -- /Applications/Blender.app/Contents/MacOS/Blender --background ...
python3 scripts/gpu.py status
```

- Jobs run one at a time, in submission order. The queue logs start, end and duration to
  `/tmp/claude-<uid>/gpu-queue/timings.csv`; `game.py` prints estimates from it.
- The lock is the same directory as the older shell idiom (`/tmp/claude-<uid>/gpu.lock`), so a
  job that still uses `until mkdir ...` waits for queue jobs and the other way round.
- A crashed job does not block the queue: its lock is removed when its heartbeat stops for two
  minutes or its process is gone. A shell `mkdir` lock without an owner is removed after six hours.
  `gpu.py break` removes a stale lock by hand.
- Do not measure frame times or render times while another job runs. Run measurements as queue
  jobs.
- Blender with the Metal GPU does not run inside the Claude Code sandbox; run it with the
  sandbox disabled. Never pass `--save-blend` from an agent.
- Headless Godot (`--headless`) and scene builds without a render use no GPU and need no queue.

## Nightly

`scripts/game.py nightly` runs `final` through the queue and then `check`, with the log in
`renders/nightly/`. To run it every night at 02:00, add a launchd agent or a cron line on the
machine, for example:

```cron
0 2 * * * cd ~/workspace/projects/game && /opt/homebrew/bin/python3 scripts/game.py nightly
```

After a merge whose `game/` export is known to match the sources, `scripts/game.py adopt` marks
every final step as up to date, so the next `final` renders only what later changes touch.

## Timings

`timings.csv` in the repository logs every step `game.py` runs (`game,<location>/<tier>/<step>,
estimate,actual,finished`). Add your own slow steps in the same format.
