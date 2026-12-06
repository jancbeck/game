"""Cut the video model's input crops from the paintings: in/<obj>_<time>.png (what the model sees,
resized to 720p-class pixels) and in/<obj>_<time>_1x.png (the painting at 1:1, for compositing)."""
import sys
from PIL import Image
from common import OBJECTS, ROOT, crop

(ROOT / "in").mkdir(exist_ok=True)
objs = sys.argv[1].split(",") if len(sys.argv) > 1 else list(OBJECTS)
times = sys.argv[2].split(",") if len(sys.argv) > 2 else ["noon", "night"]
for o in objs:
    for t in times:
        c1 = crop(t, o)
        c1.save(ROOT / "in" / f"{o}_{t}_1x.png")
        # model input: longest side 960, from the 2x painting where it exists
        c2 = crop(t, o, up2=True)
        s = 960 / max(c2.size)
        c2 = c2.resize((round(c2.width * s), round(c2.height * s)), Image.LANCZOS)
        c2.save(ROOT / "in" / f"{o}_{t}.png")
        print(o, t, c1.size, "->", c2.size)
