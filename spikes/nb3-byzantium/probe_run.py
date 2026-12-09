#!/usr/bin/env python3
"""probe track: run several nb3 calls in parallel.
    probe_run.py jobs.json     jobs: [{name, prompt_file, images, size, aspect, bg, task, thinking, text}]"""
import json, sys, pathlib, concurrent.futures as cf
import nb3
HERE = pathlib.Path(__file__).resolve().parent

def one(j):
    prompt = (HERE / "prompts" / f"{j.get('prompt_file', j['name'])}.txt").read_text().strip()
    try:
        paths, _ = nb3.call(j["name"], prompt, j.get("images", []), size=j.get("size"), aspect=j.get("aspect"),
                            bg=j.get("bg"), task=j.get("task"), thinking=j.get("thinking", "medium"),
                            text=j.get("text", False))
        return j["name"], [str(p) for p in paths]
    except Exception as e:
        return j["name"], f"ERROR {e!r}"

jobs = json.loads(pathlib.Path(sys.argv[1]).read_text())
with cf.ThreadPoolExecutor(8) as ex:
    for name, res in ex.map(one, jobs):
        print(name, res, flush=True)
