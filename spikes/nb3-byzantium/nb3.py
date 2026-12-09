#!/usr/bin/env python3
"""Thin client for gemini-nano-banana-3 that keeps a ledger of every call.

    nb3.py NAME --prompt-file p.txt [--image a.png ...] [--size 2K] [--aspect 16:9]
                [--bg transparent] [--task upscale|svg] [--thinking high] [--text]

Outputs go to out/NAME_<i>.<ext>, the request and usage to out/NAME.json, one line per call
to ledger.csv. Prices: Google's list of 2026-12-09 (see findings.md).
"""
import argparse, base64, csv, json, os, pathlib, sys, time, urllib.request, urllib.error

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
LEDGER = HERE / "ledger.csv"
MODEL = "gemini-nano-banana-3"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
USD_IN, USD_TEXT, USD_IMAGE = 1.5e-6, 7.5e-6, 30e-6
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/svg+xml": ".svg", "image/webp": ".webp"}


def image_part(path, role=None):
    path = pathlib.Path(path)
    part = {"inlineData": {"mimeType": MIME[path.suffix.lower()],
                           "data": base64.b64encode(path.read_bytes()).decode()}}
    if role:  # "base_image" or "mask" for a bounded edit
        part["imageMetadata"] = {"referenceType": role.upper()}
    return part


def spent():
    if not LEDGER.exists():
        return 0.0
    with open(LEDGER) as f:
        return sum(float(r["usd"]) for r in csv.DictReader(f))


def call(name, prompt, images=(), *, size=None, aspect=None, bg=None, task=None,
         thinking="medium", text=False, history=None, roles=None,
         cap=float(os.environ.get("NB3_CAP_USD", "50"))):
    """One generateContent call. `history` is a list of earlier turns (for edit sessions).
    Returns (paths, turns): saved files and the conversation including this turn."""
    if spent() >= cap:
        raise SystemExit(f"spend cap of {cap} USD reached ({spent():.2f})")
    roles = roles or [None] * len(images)
    parts = [image_part(p, r) for p, r in zip(images, roles)] + [{"text": prompt}]
    turns = list(history or []) + [{"role": "user", "parts": parts}]
    image_config = {}
    if size:
        image_config["imageSize"] = size
    if aspect:
        image_config["aspectRatio"] = aspect
    if bg:
        image_config["background"] = bg.upper()
    if task:
        image_config["task"] = {"upscale": "UPSCALE", "svg": "SVG_LAYERING"}[task]
    cfg = {"responseModalities": ["TEXT", "IMAGE"] if text or task == "svg" else ["IMAGE"],
           "imageConfig": image_config}
    if task != "upscale":
        cfg["thinkingConfig"] = {"thinkingLevel": thinking.upper()}
    body = json.dumps({"contents": turns, "generationConfig": cfg}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json",
                                             "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    t0 = time.time()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                resp = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:1500]
            if e.code in (429, 500, 503) and attempt < 3:
                time.sleep(8 * (attempt + 1)); continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(8 * (attempt + 1)); continue
            raise
    secs = time.time() - t0
    OUT.mkdir(exist_ok=True)
    cand = (resp.get("candidates") or [{}])[0]
    model_parts = (cand.get("content") or {}).get("parts") or []
    paths, texts, keep = [], [], []
    for p in model_parts:
        if p.get("thought"):
            continue
        keep.append(p)
        if "inlineData" in p:
            ext = EXT.get(p["inlineData"]["mimeType"], ".bin")
            path = OUT / f"{name}_{len(paths)}{ext}"
            path.write_bytes(base64.b64decode(p["inlineData"]["data"]))
            paths.append(path)
        elif "text" in p:
            texts.append(p["text"])
    u = resp.get("usageMetadata", {})
    out_img = sum(d.get("tokenCount", 0) for d in u.get("candidatesTokensDetails", [])
                  if d.get("modality") == "IMAGE")
    out_txt = u.get("candidatesTokenCount", 0) - out_img + u.get("thoughtsTokenCount", 0)
    usd = u.get("promptTokenCount", 0) * USD_IN + out_txt * USD_TEXT + out_img * USD_IMAGE
    meta = {"name": name, "prompt": prompt, "images": [str(i) for i in images], "roles": roles,
            "config": cfg, "seconds": round(secs, 1), "usage": u, "usd": round(usd, 4),
            "finish": cand.get("finishReason"), "text": texts,
            "outputs": [p.name for p in paths], "feedback": resp.get("promptFeedback")}
    (OUT / f"{name}.json").write_text(json.dumps(meta, indent=1))
    new = not LEDGER.exists()
    with open(LEDGER, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["name", "size", "task", "thinking", "images_in", "images_out",
                        "seconds", "usd", "finish"])
        w.writerow([name, size or "", task or "", thinking, len(images), len(paths),
                    round(secs, 1), round(usd, 4), cand.get("finishReason")])
    turns.append({"role": "model", "parts": keep})
    print(f"{name}: {len(paths)} image(s), {secs:.0f}s, ${usd:.3f} (total ${spent():.2f}), "
          f"finish={cand.get('finishReason')}" + (f", text: {' '.join(texts)[:300]}" if texts else ""))
    return paths, turns


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--prompt-file"); ap.add_argument("--prompt")
    ap.add_argument("--image", action="append", default=[])
    ap.add_argument("--role", action="append", default=None)
    ap.add_argument("--size"); ap.add_argument("--aspect"); ap.add_argument("--bg")
    ap.add_argument("--task", choices=["upscale", "svg"])
    ap.add_argument("--thinking", default="medium")
    ap.add_argument("--text", action="store_true")
    a = ap.parse_args()
    prompt = a.prompt or (pathlib.Path(a.prompt_file).read_text() if a.prompt_file else "")
    call(a.name, prompt, a.image, size=a.size, aspect=a.aspect, bg=a.bg, task=a.task,
         thinking=a.thinking, text=a.text, roles=a.role)
