"""Image-to-video with Seedance 2.5 through the arkcli raw data-plane action (the profile has no endpoint id).

    seedance.py <name> <prompt.txt> <first.png> [--last <last.png>] [--dur 6] [--res 720p] [--draft]

Writes raw/<name>.json (task), raw/<name>.mp4. Images go in as base64 JPEG data URLs.
"""
import argparse, base64, io, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MODEL = "dreamina-seedance-2-5-260628"
ENV = dict(os.environ, ARKCLI_NO_UPDATE_NOTIFIER="1", ARKCLI_CALLER_TYPE="ai_agent",
           ARKCLI_CALLER_NAME="claude-code", ARKCLI_SKILL_NAME="arkcli-api-explorer")


def data_url(path, limit=300_000):
    """Base64 JPEG data URL; arkcli takes the payload as one argument, and macOS allows 1 MB of arguments in all."""
    img = Image.open(path).convert("RGB")
    for q in (95, 90, 85, 80, 75, 70):
        b = io.BytesIO()
        img.save(b, "JPEG", quality=q)
        if b.tell() <= limit:
            break
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def arkcli(action, params):
    r = subprocess.run(["arkcli", "api", action, "--params", json.dumps(params), "--format", "json"],
                       capture_output=True, text=True, env=ENV)
    try:
        return json.loads(r.stdout)
    except Exception:
        raise SystemExit(f"arkcli failed: {r.stdout[:800]} {r.stderr[:800]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("prompt"); ap.add_argument("first")
    ap.add_argument("--last"); ap.add_argument("--dur", type=int, default=6)
    ap.add_argument("--res", default="720p"); ap.add_argument("--draft", action="store_true")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--model", default=MODEL, help="dreamina-seedance-2-5-260628 (default) or dreamina-seedance-2-5-flash-261115")
    a = ap.parse_args()
    content = [{"type": "text", "text": Path(a.prompt).read_text().strip()},
               {"type": "image_url", "image_url": {"url": data_url(a.first)}, "role": "first_frame"}]
    if a.last:
        content.append({"type": "image_url", "image_url": {"url": data_url(a.last)}, "role": "last_frame"})
    params = {"model": a.model, "content": content, "ratio": "adaptive", "resolution": a.res, "duration": a.dur,
              "generate_audio": False, "watermark": False}
    if a.draft:
        params["draft"] = True
    if a.seed is not None:
        params["seed"] = a.seed
    (ROOT / "raw").mkdir(exist_ok=True)
    res = arkcli("arkruntime.create_content_generation_task", params)
    print(json.dumps(res)[:600], flush=True)
    task = res.get("id") or res.get("data", {}).get("id") or res.get("result", {}).get("id")
    if not task:
        raise SystemExit("no task id")
    while True:
        time.sleep(15)
        st = arkcli("arkruntime.get_content_generation_task", {"id": task})
        s = st.get("status") or st.get("data", {}).get("status")
        print(time.strftime("%H:%M:%S"), s, flush=True)
        if s in ("succeeded", "failed", "cancelled", "expired"):
            break
    url = (st.get("content") or {}).get("video_url") or st.get("output_url") or st.get("video_url")
    for k in ("video_url", "file_url", "last_frame_url"):
        if (st.get("content") or {}).get(k):
            st["content"][k] = "(signed url removed)"
    (ROOT / "raw" / f"{a.name}.json").write_text(json.dumps(st, indent=1))
    if s == "succeeded":
        urllib.request.urlretrieve(url, ROOT / "raw" / f"{a.name}.mp4")
        print("saved", ROOT / "raw" / f"{a.name}.mp4", "usage", st.get("usage"))


if __name__ == "__main__":
    main()
