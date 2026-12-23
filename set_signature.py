"""Turn a photo/scan of a real signature into assets/signature.png (transparent background).

Usage:   python set_signature.py my_signature.jpg [--color blue|black|original]
Tips:    sign with a dark pen on plain WHITE paper, photograph straight-on in good light
         (or scan at 300 dpi), crop roughly around the signature.
"""
import sys, argparse
from pathlib import Path
import numpy as np, cv2
from PIL import Image

def make_signature(src, out, color="blue"):
    im = cv2.imdecode(np.fromfile(str(src), dtype=np.uint8), cv2.IMREAD_COLOR)
    if im is None: raise SystemExit("Could not open image: " + str(src))
    h, w = im.shape[:2]
    if max(h, w) > 2400:
        k = 2400 / max(h, w); im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); h, w = im.shape[:2]
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # flatten uneven paper lighting: divide by a heavily blurred / closed version (paper background)
    k = max(31, (min(h, w) // 8) | 1)
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bg = cv2.GaussianBlur(bg, (k | 1, k | 1), 0)
    norm = np.clip(gray / np.maximum(bg, 1), 0, 1)
    ink = 1 - norm                                    # 0 = paper, 1 = very dark ink
    lo, hi = 0.12, 0.45
    alpha = np.clip((ink - lo) / (hi - lo), 0, 1)
    alpha[alpha < 0.08] = 0
    n, lab, stats, cent = cv2.connectedComponentsWithStats((alpha > 0.3).astype(np.uint8), connectivity=8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= max(12, 0.0002 * h * w)]
    if not big: raise SystemExit("No ink found - use a darker pen / clearer photo.")
    bx0 = min(stats[i, cv2.CC_STAT_LEFT] for i in big); bx1 = max(stats[i, cv2.CC_STAT_LEFT] + stats[i, cv2.CC_STAT_WIDTH] for i in big)
    by0 = min(stats[i, cv2.CC_STAT_TOP] for i in big); by1 = max(stats[i, cv2.CC_STAT_TOP] + stats[i, cv2.CC_STAT_HEIGHT] for i in big)
    mx, my = 0.12 * (bx1 - bx0), 0.08 * (by1 - by0)    # small marks (full stop / dots) close to the signature are kept
    keep = np.zeros(n, bool)
    for i in range(1, n):
        a = stats[i, cv2.CC_STAT_AREA]; cx, cy = cent[i]
        if i in big or (a >= 6 and bx0 - mx <= cx <= bx1 + mx and by0 - my <= cy <= by1 + my): keep[i] = True
    alpha = alpha * keep[lab]
    ys, xs = np.where(alpha > 0.2)
    if len(xs) == 0: raise SystemExit("No ink found - use a darker pen / clearer photo.")
    pad = int(0.03 * max(xs.max() - xs.min(), ys.max() - ys.min())) + 4
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, w - 1); y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, h - 1)
    alpha = alpha[y0:y1 + 1, x0:x1 + 1]; rgb = im[y0:y1 + 1, x0:x1 + 1][..., ::-1].astype(np.float32)
    if color == "blue": col = np.array([22, 36, 122], np.float32)
    elif color == "black": col = np.array([12, 12, 16], np.float32)
    else:
        sel = alpha > 0.8; col = np.median(rgb[sel], axis=0) if sel.any() else np.array([22, 36, 122], np.float32)
        col = np.minimum(col, 140)                    # keep it dark enough to print crisply
    rgba = np.zeros(alpha.shape + (4,), np.uint8); rgba[..., :3] = col.astype(np.uint8); rgba[..., 3] = (alpha * 255).astype(np.uint8)
    img = Image.fromarray(rgba, "RGBA")
    if img.width > 1800: img = img.resize((1800, int(img.height * 1800 / img.width)), Image.LANCZOS)
    Path(out).parent.mkdir(parents=True, exist_ok=True); img.save(out)
    return img.size

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--color", default="blue", choices=["blue", "black", "original"])
    a = ap.parse_args()
    dst = Path(__file__).parent / "assets" / "signature.png"
    print("Saved", dst, make_signature(a.image, dst, a.color))
