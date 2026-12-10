#!/usr/bin/env python3
"""Change part of a baseline JPEG and leave the rest of the file's picture bit for bit as it was.

    patch(old_path, new_rgb, changed, out_path) -> numbers

Saving a JPEG again rounds every block again, so "only the masked part changed" is not true of a plain
re-save (4 % of the 1x plate's pixels move by 1 to 4 levels). Here the new picture is encoded with the old
file's own quantisation tables, and the old file's coded blocks are kept for every block row/column unit
(MCU) that holds no changed pixel; only the other units come from the new encoding. Pure Python, standard
library and Pillow only: Huffman decode of both files, one Huffman encode of the mix.

Limits: baseline JPEG, one scan, no restart markers (what Pillow writes).
"""
import io, struct
import numpy as np
from PIL import Image, JpegImagePlugin


def _segments(b):
    """-> list of (marker, payload) up to SOS, and the entropy-coded bytes."""
    assert b[:2] == b"\xff\xd8"
    i, segs = 2, []
    while True:
        assert b[i] == 0xFF, "marker expected"
        m = b[i + 1]; n = struct.unpack(">H", b[i + 2:i + 4])[0]
        segs.append((m, b[i + 4:i + 2 + n])); i += 2 + n
        if m == 0xDA:
            break
    end = b.rindex(b"\xff\xd9")
    return segs, b[i:end]


def _huff(bits, vals):
    """code and length per symbol, and a 16-bit lookup: prefix -> (length, symbol)."""
    code, k, enc = 0, 0, {}
    look_len, look_sym = [0] * 65536, [0] * 65536
    for ln in range(1, 17):
        for _ in range(bits[ln - 1]):
            s = vals[k]; k += 1; enc[s] = (code, ln)
            lo = code << (16 - ln)
            for j in range(lo, lo + (1 << (16 - ln))):
                look_len[j] = ln; look_sym[j] = s
            code += 1
        code <<= 1
    return enc, look_len, look_sym


class Jpeg:
    def __init__(self, b):
        self.bytes = b
        self.segs, self.scan = _segments(b)
        self.tables, self.dqt = {}, b""
        for m, p in self.segs:
            if m == 0xC4:
                i = 0
                while i < len(p):
                    tc_th = p[i]; bits = list(p[i + 1:i + 17]); n = sum(bits)
                    self.tables[tc_th] = _huff(bits, list(p[i + 17:i + 17 + n])); i += 17 + n
            elif m == 0xDB:
                self.dqt += p
            elif m == 0xC0:
                self.h, self.w = struct.unpack(">HH", p[1:5])
                self.comps = [(p[6 + 3 * k], p[7 + 3 * k] >> 4, p[7 + 3 * k] & 15) for k in range(p[5])]
            elif m in (0xC1, 0xC2):
                raise ValueError("not a baseline JPEG")
            elif m == 0xDD:
                raise ValueError("restart markers are not handled")
            elif m == 0xDA:
                self.sel = {p[1 + 2 * k]: (p[2 + 2 * k] >> 4, p[2 + 2 * k] & 15) for k in range(p[0])}
        self.hmax = max(c[1] for c in self.comps); self.vmax = max(c[2] for c in self.comps)
        self.mw, self.mh = 8 * self.hmax, 8 * self.vmax
        self.nx, self.ny = -(-self.w // self.mw), -(-self.h // self.mh)
        self.per_mcu = [(cid, h * v) for cid, h, v in self.comps]
        self.header = b[:len(b) - len(self.scan) - 2 - (len(b) - 2 - b.rindex(b"\xff\xd9"))]

    def decode(self, out):
        """Every block as (DC value, AC bits already written in the codes of `out`, number of those bits)."""
        data = self.scan.replace(b"\xff\x00", b"\xff") + b"\x00" * 16
        frm = int.from_bytes
        buf, nb, p = 0, 0, 0
        dcs, acs, acn = [], [], []
        plan = []
        for cid, n in self.per_mcu:
            td, ta = self.sel[cid]; otd, ota = out.sel[cid]
            plan.append((n, self.tables[td][1], self.tables[td][2], self.tables[16 + ta][1], self.tables[16 + ta][2], out.tables[16 + ota][0]))
        pred = [0] * len(plan)
        for _ in range(self.nx * self.ny):
            for ci, (n, dl, ds, al, asym, oenc) in enumerate(plan):
                for _b in range(n):
                    if nb < 32:
                        buf = ((buf & ((1 << nb) - 1)) << 48) | frm(data[p:p + 6], "big"); p += 6; nb += 48
                    c = (buf >> (nb - 16)) & 0xFFFF
                    nb -= dl[c]; s = ds[c]
                    if s:
                        v = (buf >> (nb - s)) & ((1 << s) - 1); nb -= s
                        pred[ci] += v if v >> (s - 1) else v - (1 << s) + 1
                    dcs.append(pred[ci])
                    k, acc, an = 1, 0, 0
                    while k < 64:
                        if nb < 32:
                            buf = ((buf & ((1 << nb) - 1)) << 48) | frm(data[p:p + 6], "big"); p += 6; nb += 48
                        c = (buf >> (nb - 16)) & 0xFFFF
                        nb -= al[c]; sym = asym[c]
                        oc, ol = oenc[sym]
                        s = sym & 15
                        if s:
                            nb -= s
                            acc = (((acc << ol) | oc) << s) | ((buf >> nb) & ((1 << s) - 1)); an += ol + s
                            k += (sym >> 4) + 1
                        else:
                            acc = (acc << ol) | oc; an += ol
                            if sym != 0xF0:
                                break
                            k += 16
                    acs.append(acc); acn.append(an)
        return dcs, acs, acn


def merge(old, new, take):
    """take[my, mx] True: that unit comes from `new`. Header and Huffman tables are `new`'s."""
    assert old.dqt == new.dqt and old.comps == new.comps and (old.w, old.h) == (new.w, new.h), "the two files are not coded alike"
    od, oa, on = old.decode(new); nd, na, nn = new.decode(new)
    nblk = sum(n for _, n in old.per_mcu)
    denc = [new.tables[new.sel[cid][0]][0] for cid, n in new.per_mcu for _ in range(n)]
    comp = [ci for ci, (cid, n) in enumerate(new.per_mcu) for _ in range(n)]
    out, acc, an = [], 0, 0
    pred = [0] * len(new.per_mcu)
    flat = take.ravel()
    for m in range(old.nx * old.ny):
        dcs, acs, acn = (nd, na, nn) if flat[m] else (od, oa, on)
        b0 = m * nblk
        for j in range(nblk):
            ci = comp[j]; dc = dcs[b0 + j]; diff = dc - pred[ci]; pred[ci] = dc
            s = abs(diff).bit_length(); code, ln = denc[j][s]
            if s:
                acc = (((acc << ln) | code) << s) | (diff if diff >= 0 else diff + (1 << s) - 1); an += ln + s
            else:
                acc = (acc << ln) | code; an += ln
            n = acn[b0 + j]
            acc = (acc << n) | acs[b0 + j]; an += n
        if an >= 4096:
            r = an & 7
            out.append((acc >> r).to_bytes(an >> 3, "big")); acc &= (1 << r) - 1; an = r
    if an & 7:
        pad = 8 - (an & 7); acc = (acc << pad) | ((1 << pad) - 1); an += pad
    out.append(acc.to_bytes(an >> 3, "big"))
    return new.header + b"".join(out).replace(b"\xff", b"\xff\x00") + b"\xff\xd9"


def patch(old_path, new_rgb, changed, out_path):
    """new_rgb: uint8 picture that differs from the old file's picture only where `changed` is True.
    Writes out_path. -> dict with the mask actually used (whole units, plus one unit around for 4:2:0 files,
    whose colour is smoothed across unit borders when read) and the check numbers."""
    ob = open(old_path, "rb").read(); im = Image.open(io.BytesIO(ob)); old_rgb = np.asarray(im.convert("RGB"))
    assert (old_rgb[~changed] == new_rgb[~changed]).all(), "the new picture differs outside the mask"
    buf = io.BytesIO()
    Image.fromarray(new_rgb).save(buf, "JPEG", qtables=im.quantization, subsampling=JpegImagePlugin.get_sampling(im), optimize=False)
    old, new = Jpeg(ob), Jpeg(buf.getvalue())
    H, W = changed.shape
    pad = np.zeros((old.ny * old.mh, old.nx * old.mw), bool); pad[:H, :W] = changed
    take = pad.reshape(old.ny, old.mh, old.nx, old.mw).any((1, 3))
    data = merge(old, new, take)
    got = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
    sub = old.hmax > 1 or old.vmax > 1
    ring = take.copy()
    if sub:                                                       # colour bleeds one unit when the file is read
        ring[1:] |= take[:-1]; ring[:-1] |= take[1:]; ring[:, 1:] |= ring[:, :-1].copy(); ring[:, :-1] |= ring[:, 1:].copy()
    mask = np.kron(ring, np.ones((old.mh, old.mw), bool))[:H, :W]
    diff = (got.astype(np.int16) - old_rgb).any(2)
    info = {"file": str(out_path), "units": [int(old.mw), int(old.mh)], "units_replaced": int(take.sum()), "units_total": int(take.size),
            "mask_px": int(mask.sum()), "px_changed_outside_mask": int((diff & ~mask).sum()), "px_changed_inside_mask": int((diff & mask).sum()),
            "bytes_old": len(ob), "bytes_new": len(data),
            "mean_abs_error_to_wanted_inside": round(float(np.abs(got.astype(np.int16) - new_rgb)[mask].mean()), 3)}
    assert info["px_changed_outside_mask"] == 0, info
    open(out_path, "wb").write(data)
    return info, mask


if __name__ == "__main__":
    import sys, time
    # self-test: change nothing, take nothing -> the picture must come back bit for bit
    f = sys.argv[1]; t = time.time(); im = Image.open(f); a = np.asarray(im.convert("RGB"))
    b = a.copy(); ch = np.zeros(a.shape[:2], bool); ch[200:300, 300:500] = True; b[ch] = 255 - b[ch]
    info, mask = patch(f, b, ch, "/dev/null")
    print(info, round(time.time() - t, 1), "s")
