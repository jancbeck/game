#!/usr/bin/env python3
"""Collect the pictures each track lists in evidence/<track>/show.json into page/gallery/ and write
page/gallery.html: one long page, a heading per track, every picture with its title and caption."""
import html, json, pathlib, shutil
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
EV, PAGE = HERE / "evidence", HERE / "page"
ORDER = [("block", "The district block as one finished scene"), ("look", "The district block with the inn's finish"), ("flat", "Painted shadows taken out of the inn plate"), ("district2", "A district from one box model"), ("hires", "The plate at twice the size"), ("wet", "Wet ground and lamp reflections"), ("water", "Harbour water as a painted loop"),
         ("tiles", "The district: one map, then tiles"), ("wide", "Two screens side by side"), ("light", "Lamp, fire, puddle"),
         ("figure3d", "The painted man as a rigged 3D figure"), ("char", "The figure: painted frames and 3D"), ("gpt", "GPT image on single steps"), ("mesh", "A painted prop as a 3D model")]


def main():
    out = PAGE / "gallery"; shutil.rmtree(out, ignore_errors=True); out.mkdir()
    parts, n = [], 0
    for track, title in ORDER:
        f = EV / track / "show.json"
        if not f.exists():
            continue
        parts.append(f"<h2>{html.escape(title)}</h2>")
        for it in json.loads(f.read_text()):
            src = EV / track / it["file"]
            if not src.exists():
                continue
            dst = out / f"{track}_{src.name}"
            if src.suffix.lower() in (".jpg", ".jpeg", ".png") and src.stat().st_size > 900_000:
                im = Image.open(src).convert("RGB"); im.thumbnail((3200, 3200)); dst = dst.with_suffix(".jpg"); im.save(dst, quality=84)
            else:
                shutil.copy(src, dst)
            parts.append(f'<figure><a href="gallery/{dst.name}"><img loading="lazy" src="gallery/{dst.name}" alt="{html.escape(it.get("title", ""))}"></a>'
                         f'<figcaption><b>{html.escape(it.get("title", ""))}</b><br>{html.escape(it.get("caption", ""))}</figcaption></figure>')
            n += 1
    (PAGE / "gallery.html").write_text("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Pictures from the tests</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0 auto;max-width:1500px;padding:24px;background:#14110e;color:#d8cfbf;font:15px/1.5 system-ui,sans-serif}
h1{font-size:22px}h2{margin-top:48px;color:#f0c36a;font-size:18px}a{color:#8fc7ff}
figure{margin:18px 0 34px}img{max-width:100%;height:auto;display:block;border-radius:4px;background:#000}figcaption{margin-top:8px;max-width:900px}</style></head><body>
<h1>Pictures from the tests</h1><p><a href="index.html">back to the scene</a>. Click a picture for its full size.</p>
""" + "\n".join(parts) + "</body></html>")
    print(n, "pictures,", round(sum(p.stat().st_size for p in out.iterdir()) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
