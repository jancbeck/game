#!/usr/bin/env python3
"""District tiling test: bring a block of screen-sized tiles of the district map to play
resolution, and compare ways to make neighbouring tiles agree.

    tiles.py crops            soft inputs for the block
    tiles.py run A|B|C|D      paint the tiles of one method (resumes: finished calls are kept)
    tiles.py up               the plain upscale task on tile 0,0
    tiles.py measure          numbers for every method -> out/tile_measure.json
    tiles.py evidence         pictures and show.json in evidence/tiles/

Methods:
  A  every tile alone
  B  in reading order; the finished west and north neighbours go in as reference images
  C  in reading order; the tile's window reaches 12.5 % into its finished neighbours, their
     finished pixels are pasted into the input and must be kept; then trimmed or cross-faded
  D  C, and the neighbours also go in as reference images

Everything is laid out in "mosaic space": the block at play resolution. Another district needs
only another SRC and BLOCK.
"""
import csv, json, pathlib, sys, threading
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import nb3
import district_measure as dm

HERE = pathlib.Path(__file__).resolve().parent
OUT, PR, EV = HERE / "out", HERE / "prompts", HERE / "evidence" / "tiles"
SRC = OUT / "district_t1_a_0.jpg"          # the district map, 2720 x 1530
BLOCK = (1000, 630, 2044, 1218)            # 2 x 2 screens in the map: inn and fountain, harbour office, piers, water
TW, TH, NX, NY = 2560, 1440, 2, 2
OVX, OVY = 320, 180                        # overlap of methods C and D, 12.5 %
CAP = 7.0
MAXPX = 4.1e6                              # 2880x1440 and 2560x1620 pass, 2880x1620 is refused
TILES = [(i, j) for j in range(NY) for i in range(NX)]


def spent():
    with open(nb3.LEDGER) as f:
        return sum(float(r["usd"]) for r in csv.DictReader(f) if r["name"].startswith("tile_"))


def soft():
    """The block of the map enlarged to play resolution."""
    p = OUT / "tile_soft.png"
    if not p.exists():
        Image.open(SRC).convert("RGB").resize((TW * NX, TH * NY), Image.LANCZOS, box=BLOCK).save(p)
    return Image.open(p)


def core(i, j):
    return (i * TW, j * TH, (i + 1) * TW, (j + 1) * TH)


def window(i, j, ov):
    x0, y0, x1, y1 = core(i, j)
    return (x0 - (OVX if ov and i else 0), y0 - (OVY if ov and j else 0), x1, y1)


def name(m, i, j):
    return f"tile_{m}_{i}{j}"


def result(m, i, j, size):
    p = OUT / f"{name(m, i, j)}_0.jpg"
    if not p.exists():
        return None
    im = Image.open(p).convert("RGB")
    return im if im.size == size else im.resize(size, Image.LANCZOS)


def paint(m, i, j, canvas, lock):
    """One tile. `canvas` holds the finished cores of this method so far."""
    ov = m in "CD"
    win = window(i, j, ov)
    size = (win[2] - win[0], win[3] - win[1])
    got = result(m, i, j, size)
    if got is None:
        if spent() > CAP - 0.2:
            raise SystemExit("tile cap reached")
        inp = soft().crop(win)
        strip = []
        if ov and i:
            inp.paste(canvas.crop((win[0], win[1], win[0] + OVX, win[3])), (0, 0)); strip.append(f"the left {OVX} pixels")
        if ov and j:
            inp.paste(canvas.crop((win[0], win[1], win[2], win[1] + OVY)), (0, 0)); strip.append(f"the top {OVY} pixels")
        ip = OUT / f"{name(m, i, j)}_in.png"
        inp.save(ip)
        images = [ip]
        if ov and strip:
            prompt = (PR / "tile_prefill.txt").read_text().replace("STRIP", "A strip (" + " and ".join(strip) + ")")
        else:
            prompt = (PR / "tile_zoom.txt").read_text()
        if m in "BD" and (i or j):
            prompt += (PR / "tile_ref.txt").read_text()
            for cond, f, (a, b) in ((i, "tile_ref_west.txt", (i - 1, j)), (j, "tile_ref_north.txt", (i, j - 1))):
                if cond:
                    rp = OUT / f"{name(m, i, j)}_ref{len(images)}.jpg"
                    canvas.crop(core(a, b)).save(rp, quality=92)
                    images.append(rp)
                    prompt += (PR / f).read_text().replace("Image N", f"Image {len(images)}")
            prompt += (PR / "tile_ref_end.txt").read_text()
        k = min(1.0, (MAXPX / (size[0] * size[1])) ** 0.5)      # the API refuses custom sizes above about 4.15 MP
        ask = (int(size[0] * k) // 2 * 2, int(size[1] * k) // 2 * 2)
        nb3.call(name(m, i, j), prompt, images, size=f"{ask[0]}x{ask[1]}", thinking="high", cap=50)
        got = result(m, i, j, size)
    with lock:
        canvas.paste(got.crop((core(i, j)[0] - win[0], core(i, j)[1] - win[1], size[0], size[1])), core(i, j)[:2])
    return got


def run(m):
    canvas, lock = Image.new("RGB", (TW * NX, TH * NY)), threading.Lock()
    if m == "A":
        th = [threading.Thread(target=paint, args=(m, i, j, canvas, lock)) for i, j in TILES]
        [t.start() for t in th]; [t.join() for t in th]
    else:
        # tile 0,0 has no finished neighbour: it is method A's tile for every method
        a = result("A", 0, 0, (TW, TH)); canvas.paste(a, (0, 0))
        for i, j in TILES[1:]:
            paint(m, i, j, canvas, lock)
    canvas.save(OUT / f"tile_{m}_mosaic.jpg", quality=92)
    if m in "CD":                           # second way to join: cross-fade over the overlap
        fade = canvas.copy()
        for i, j in TILES[1:]:
            win = window(i, j, True); size = (win[2] - win[0], win[3] - win[1])
            t = np.asarray(result(m, i, j, size), np.float32)
            w = np.ones(size[::-1], np.float32)
            if i: w[:, :OVX] *= np.linspace(0, 1, OVX)[None, :]
            if j: w[:OVY, :] *= np.linspace(0, 1, OVY)[:, None]
            base = np.asarray(fade.crop(win), np.float32)
            fade.paste(Image.fromarray((base * (1 - w[..., None]) + t * w[..., None]).astype(np.uint8)), win[:2])
        fade.save(OUT / f"tile_{m}_mosaic_fade.jpg", quality=92)
    print(m, "done, tile spend", round(spent(), 2))


def up():
    """The plain upscale task on tile 0,0, from the native crop of the map."""
    x0, y0 = BLOCK[:2]
    c = Image.open(SRC).convert("RGB").crop((x0, y0, x0 + 522, y0 + 294))
    p = OUT / "tile_up_in.png"; c.save(p)
    if not (OUT / "tile_up_00_0.jpg").exists():
        try:
            nb3.call("tile_up_00", "", [p], size=f"{TW}x{TH}", task="upscale", cap=50)
        except RuntimeError as e:
            print("custom size refused:", str(e)[:200]); nb3.call("tile_up_00", "", [p], size="4K", task="upscale", cap=50)
    print(Image.open(OUT / "tile_up_00_0.jpg").size)


# ---------------------------------------------------------------- measures
def grey(im):
    return np.asarray(im.convert("L"), np.float32)


def seam_stats(g, rgb, pos, axis, lo, hi):
    """At a join (a column if axis is 1, a row if 0) between lo and hi along it:
    jump    mean absolute difference between the two pixel lines that touch
    step    mean absolute difference of the mean colour of 24 px bands on both sides, per 96 px piece
    follow  correlation of the fine structure 3 px before and 3 px after the line (do lines run through?)"""
    if axis == 0:
        g, rgb = g.T, rgb.transpose(1, 0, 2)
    a, b = g[lo:hi, pos - 1], g[lo:hi, pos]
    jump = float(np.abs(a - b).mean())
    L, R = rgb[lo:hi, pos - 24:pos].mean(1), rgb[lo:hi, pos:pos + 24].mean(1)
    n = (hi - lo) // 96
    step = float(np.abs(L[:n * 96].reshape(n, 96, 3).mean(1) - R[:n * 96].reshape(n, 96, 3).mean(1)).mean())
    def hp(v):
        k = np.ones(31) / 31
        return v - np.convolve(v, k, "same")
    p, q = hp(g[lo:hi, pos - 4:pos - 2].mean(1)), hp(g[lo:hi, pos + 2:pos + 4].mean(1))
    follow = float(np.corrcoef(p, q)[0, 1])
    return jump, step, follow


def join_numbers(mosaic):
    g, rgb = grey(mosaic), np.asarray(mosaic, np.float32)
    out = {}
    for label, axis, pos, span, inner in (("vertical", 1, TW, TH * NY, TW), ("horizontal", 0, TH, TW * NX, TH)):
        at = seam_stats(g, rgb, pos, axis, 0, span)
        ref = [seam_stats(g, rgb, pos + d, axis, 0, span) for d in (-900, -700, -500, -300, 300, 500, 700, 900) if 0 < pos + d]
        ref = np.median(np.array(ref), 0)
        out[label] = {"jump": round(at[0], 2), "jump_inside": round(float(ref[0]), 2), "step": round(at[1], 2),
                      "step_inside": round(float(ref[1]), 2), "follow": round(at[2], 2), "follow_inside": round(float(ref[2]), 2)}
    return out


def measure():
    s = soft(); res = {}
    for m in "ABCD":
        p = OUT / f"tile_{m}_mosaic.jpg"
        if not p.exists():
            continue
        mo = Image.open(p).convert("RGB")
        r = {"joins_hard": join_numbers(mo)}
        if m in "CD":
            r["joins_fade"] = join_numbers(Image.open(OUT / f"tile_{m}_mosaic_fade.jpg").convert("RGB"))
        tiles = {}
        for i, j in TILES:
            t, src = mo.crop(core(i, j)), s.crop(core(i, j))
            offs = [o for row in dm.offsets_grid(src, t) for o in row]
            small = lambda im: im.resize((522, 294), Image.LANCZOS)
            # detail in the half of the tile that is far from the finished neighbours
            far = t.crop((TW // 2, TH // 2, TW, TH))
            d = {"drift_px_max": max(max(abs(o[0]), abs(o[1])) for o in offs), "diff_to_map": round(dm.mad(small(t), small(src)), 1),
                 "detail_far_half": round(dm.highpass_energy(far), 2), "mean_rgb": dm.mean_rgb(t)}
            if m in "CD" and (i or j):                 # the strip that had to be kept: painted against given
                win = window(i, j, True); size = (win[2] - win[0], win[3] - win[1])
                got, given = result(m, i, j, size), Image.open(OUT / f"{name(m, i, j)}_in.png").convert("RGB")
                boxes = ([(0, 0, OVX, size[1])] if i else []) + ([(0, 0, size[0], OVY)] if j else [])
                d["overlap_diff"] = [round(dm.mad(got.crop(b), given.crop(b)), 1) for b in boxes]
                d["overlap_offset"] = [dm.offset(given.crop(b), got.crop(b))[:2] for b in boxes]
            tiles[f"{i}{j}"] = d
        r["tiles"] = tiles
        with open(nb3.LEDGER) as f:
            rows = [x for x in csv.DictReader(f) if x["name"].startswith(f"tile_{m}_")]
        r["calls"], r["usd"], r["seconds"] = len(rows), round(sum(float(x["usd"]) for x in rows), 2), round(sum(float(x["seconds"]) for x in rows))
        res[m] = r
    (OUT / "tile_measure.json").write_text(json.dumps(res, indent=1))
    for m, r in res.items():
        print(m, r["calls"], "calls", r["usd"], "USD", r["seconds"], "s")
        for k in ("joins_hard", "joins_fade"):
            if k in r: print("  ", k, r[k])
        for t, d in r["tiles"].items(): print("  ", t, d)


# ---------------------------------------------------------------- pictures
def font(n=30):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
        if pathlib.Path(p).exists():
            return ImageFont.truetype(p, n)
    return ImageFont.load_default()


def label(im, text, n=30):
    im = im.convert("RGB"); out = Image.new("RGB", (im.width, im.height + n + 14), (24, 20, 16))
    out.paste(im, (0, n + 14)); ImageDraw.Draw(out).text((8, 5), text, fill=(240, 225, 190), font=font(n))
    return out


def row(ims, gap=10):
    h = max(i.height for i in ims); out = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), (24, 20, 16))
    x = 0
    for i in ims: out.paste(i, (x, 0)); x += i.width + gap
    return out


def col(ims, gap=10):
    w = max(i.width for i in ims); out = Image.new("RGB", (w, sum(i.height for i in ims) + gap * (len(ims) - 1)), (24, 20, 16))
    y = 0
    for i in ims: out.paste(i, (0, y)); y += i.height + gap
    return out


def save(im, f, maxw=None):
    if maxw and im.width > maxw:
        im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
    q = 88
    while True:
        im.save(EV / f, quality=q, optimize=True)
        if (EV / f).stat().st_size < 1.5e6 or q <= 60: break
        q -= 6
    return f


JOINS = [("vertical join, upper half (inn | harbour office)", (TW - 700, 500, TW + 700, 1300)),
         ("vertical join, lower half (piers | water)", (TW - 700, TH + 300, TW + 700, TH + 1100)),
         ("horizontal join, left half (square over quay)", (900, TH - 400, 2300, TH + 400)),
         ("horizontal join, right half (office over water)", (TW + 300, TH - 400, TW + 1700, TH + 400))]


def evidence(best="A", best_file=None):
    EV.mkdir(parents=True, exist_ok=True); show = []
    def add(f, title, cap): show.append({"file": f, "title": title, "caption": cap})
    plan = Image.open(OUT / "district_plan.png"); dist = Image.open(SRC)
    add(save(plan.convert("RGB"), "01_plan.jpg", 2400), "The labelled plan", "Drawn by script from the layout document. This is the only input for the district map.")
    d = dist.copy(); ImageDraw.Draw(d).rectangle(BLOCK, outline=(255, 60, 60), width=4)
    for k in (1,):
        ImageDraw.Draw(d).line((BLOCK[0] + 522, BLOCK[1], BLOCK[0] + 522, BLOCK[3]), fill=(255, 60, 60), width=2)
        ImageDraw.Draw(d).line((BLOCK[0], BLOCK[1] + 294, BLOCK[2], BLOCK[1] + 294), fill=(255, 60, 60), width=2)
    add(save(d, "02_district_map.jpg", 2720), "The whole district in one call", "Painted from the plan, 2720 x 1530. The red frame is the 2 x 2 block of game screens used in the tiling test.")
    # upscale against repaint, 1:1
    box = (1100, 560, 1900, 1260)
    lan = soft().crop(core(0, 0)).crop(box)
    upi = Image.open(OUT / "tile_up_00_0.jpg").convert("RGB").resize((TW, TH), Image.LANCZOS).crop(box)
    rep = result("A", 0, 0, (TW, TH)).crop(box)
    add(save(row([label(lan, "map, enlarged (Lanczos)"), label(upi, "upscale task"), label(rep, "repaint of the crop")]), "03_upscale_vs_repaint_1to1.jpg"),
        "Upscale against repaint, at 1:1", "The same piece of the inn screen at play size. The upscale task sharpens the lines of the map and adds nothing. The repaint adds tiles, plaster, planks and paving.")
    bm = Image.open(OUT / (best_file or f"tile_{best}_mosaic.jpg"))
    add(save(bm, "04_best_mosaic.jpg", 2560), f"Best method ({best}): four screens joined", "5120 x 2880 at play size, shown at half size.")
    am = Image.open(OUT / "tile_A_mosaic.jpg")
    add(save(am, "05_baseline_mosaic.jpg", 2560), "Baseline (A): four screens painted alone", "The same block, every screen painted without knowing its neighbours.")
    for k, (t, b) in enumerate(JOINS):
        pics = [label(am.crop(b), "A: alone"), label(bm.crop(b), f"{best}: best")]
        add(save(row(pics), f"{6 + k:02d}_join_{k + 1}_1to1.jpg"), "Join at 1:1: " + t, "The join runs through the middle of each picture. Left: baseline. Right: best method.")
    # all methods at one join, for the notes
    for k, (t, b) in enumerate(JOINS[:2]):
        pics = []
        for m in "ABCD":
            p = OUT / f"tile_{m}_mosaic.jpg"
            if p.exists(): pics.append(label(Image.open(p).crop(b), m))
        save(row(pics), f"all_methods_join_{k + 1}.jpg", 4000)
    (EV / "show.json").write_text(json.dumps(show, indent=1))
    print(len(show), "pictures")


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "crops": soft(); print("ok")
    elif c == "run": run(sys.argv[2])
    elif c == "up": up()
    elif c == "measure": measure()
    elif c == "evidence": evidence(*sys.argv[2:])
