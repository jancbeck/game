#!/usr/bin/env python3
"""Small client for the OpenAI Images API with a ledger (gpt_ledger.csv).
call(name, prompt, images=(), size=..., quality=..., bg=None) -> path in out/gpt_<name>.<ext>
Cost is an estimate from the token usage the API reports, at the rates in RATE (USD per million
tokens; taken from the gpt-image-1 list, since no list for 2.6 was found: text in 5, image in 10,
image out 40)."""
import base64, csv, json, os, pathlib, time, uuid, urllib.request, urllib.error, threading
HERE = pathlib.Path(__file__).resolve().parent
OUT, LEDGER = HERE / "out", HERE / "gpt_ledger.csv"
MODEL = "gpt-image-2.6-sunburst"
RATE = {"text_in": 5.0, "image_in": 10.0, "out": 40.0}
CAP = 8.0
_lock = threading.Lock()


def spent():
    if not LEDGER.exists():
        return 0.0
    return sum(float(r["usd"]) for r in csv.DictReader(LEDGER.open()))


def _log(row):
    with _lock:
        new = not LEDGER.exists()
        with LEDGER.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["name", "model", "size", "quality", "seconds", "usd", "finish", "tokens_in_text", "tokens_in_image", "tokens_out"])
            w.writerow(row)


def call(name, prompt, images=(), size="2560x1440", quality="high", bg=None, fmt=None, model=MODEL):
    fmt = fmt or ("png" if bg == "transparent" else "jpeg")
    dst = OUT / f"gpt_{name}.{'jpg' if fmt == 'jpeg' else fmt}"
    if dst.exists():
        return dst
    if spent() > CAP:
        raise SystemExit("cap reached")
    fields = {"model": model, "prompt": prompt, "size": size, "quality": quality, "output_format": fmt, "n": "1"}
    if bg:
        fields["background"] = bg
    key = os.environ["OPENAI_API_KEY"]
    t0 = time.time()
    if images:
        b = "----b" + uuid.uuid4().hex
        body = b""
        for k, v in fields.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for p in images:
            p = pathlib.Path(p)
            mime = "image/png" if p.suffix == ".png" else "image/jpeg"
            body += f'--{b}\r\nContent-Disposition: form-data; name="image[]"; filename="{p.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode() + p.read_bytes() + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request("https://api.openai.com/v1/images/edits", body,
                                     {"Authorization": "Bearer " + key, "Content-Type": "multipart/form-data; boundary=" + b})
    else:
        req = urllib.request.Request("https://api.openai.com/v1/images/generations", json.dumps(fields | {"n": 1}).encode(),
                                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=900))
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:400]
        _log([name, model, size, quality, round(time.time() - t0, 1), 0, f"HTTP {e.code}", 0, 0, 0])
        raise RuntimeError(f"{name}: HTTP {e.code} {msg}")
    u = d.get("usage", {}); det = u.get("input_tokens_details", {})
    ti, ii, oo = det.get("text_tokens", 0), det.get("image_tokens", 0), u.get("output_tokens", 0)
    usd = (ti * RATE["text_in"] + ii * RATE["image_in"] + oo * RATE["out"]) / 1e6
    dst.write_bytes(base64.b64decode(d["data"][0]["b64_json"]))
    _log([name, model, size, quality, round(time.time() - t0, 1), round(usd, 4), "ok", ti, ii, oo])
    return dst
