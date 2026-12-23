"""ID card PDF generator core (front + back, CR80 85.6 x 54 mm, 3 mm bleed).

Layers per side: cleaned template image -> employee photo (front) -> label overlay (front)
-> vector text.  Everything is drawn in the template's pixel space (2496 x 1664) and the
whole page is scaled to CR80, so text is stretched exactly like the background art.
"""
import io, re, os, datetime
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

ASSETS = Path(__file__).parent / "assets"
PXW, PXH = 2496, 1664                      # template pixel space
MM = 72 / 25.4
TRIM_W, TRIM_H, BLEED = 85.6, 54.0, 3.0    # mm  (CR80 / Aadhaar PVC card)
PAGE_W, PAGE_H = (TRIM_W + 2 * BLEED) * MM, (TRIM_H + 2 * BLEED) * MM
SX, SY = TRIM_W * MM / PXW, TRIM_H * MM / PXH      # pt per template pixel
CAP = 0.714                                         # Open Sans cap-height / em
INK = (0.012, 0.016, 0.012)

_FONT_FILES = {"R": "OpenSans-Regular.ttf", "S": "OpenSans-SemiBold.ttf", "B": "OpenSans-Bold.ttf"}
_FONTS = {}
for k, fn in _FONT_FILES.items():
    f = TTFont("OS-" + k, str(ASSETS / "fonts" / fn))
    pdfmetrics.registerFont(f)
    _FONTS[k] = f

def tw(text, font, em):
    return _FONTS[font].stringWidth(text, em)

# ---- fixed text -------------------------------------------------------------
AUTHORITY_LINES = ["System Analyst (Joint Director)", "DOIT&C, Beawar"]

# ---- geometry (template pixels) ----------------------------------------------
FRONT_ROWS = {"name": (653, 752), "emp_id": (757, 855), "cadre": (860, 958),
              "post": (963, 1061), "place": (1066, 1164)}
FRONT_X, FRONT_MAXW = 1378, 940
PHOTO = dict(x=179, y0=638, x1=676, y1=1199, r=21)   # inner window of the frame
LABEL_BOX = (214, 1175, 642, 1244)
BADGE_CX, BADGE_BASE, BADGE_MAXW, BADGE_SAMPLE_W = 2122, 223, 395, 389
BACK_CELLS = {"dob": (742, 620, 1244, 691), "blood": (1693, 620, 2335, 691),
              "mobile": (742, 695, 1244, 766), "email": (1693, 695, 2335, 766),
              "emergency": (742, 770, 1244, 883), "contact": (1693, 770, 2335, 883),
              "address": (742, 887, 2335, 959)}
BACK_EM = 37.5
AUTH_CX, AUTH_BASE, AUTH_EM = 1865, (1509, 1559), 40

SIG_BOX = (1600, 1225, 2130, 1402)            # front
SIG_BOX_BACK = (1600, 1262, 2130, 1408)       # back: starts below the Important Instructions box line     # x0, y0, x1, y1 (template px) - sits on the dotted line
SIG_FILE = ASSETS / "signature.png"
def has_signature(): return SIG_FILE.exists()
_sig_cache = {}
def draw_signature(pg, box=None):
    if not SIG_FILE.exists(): return
    if "r" not in _sig_cache:
        im = Image.open(SIG_FILE); _sig_cache["r"] = (ImageReader(str(SIG_FILE)), im.width / im.height)
    rd, a = _sig_cache["r"]
    x0, y0, x1, y1 = box or SIG_BOX
    ph = min((y1 - y0) * SY, (x1 - x0) * SX / a)         # real (physical) height in pt
    pw = ph * a
    w_px, h_px = pw / SX, ph / SY                          # compensate the 5.7% horizontal stretch
    pg.image(rd, (x0 + x1) / 2 - w_px / 2, y1 - h_px, w_px, h_px, mask="auto")

# ---- helpers -------------------------------------------------------------------
_bg_cache = {}
def _bg_reader(side):
    if side in _bg_cache: return _bg_cache[side]
    im = cv2.cvtColor(cv2.imread(str(ASSETS / f"{side}_bg.png")), cv2.COLOR_BGR2RGB)
    bx, by = round(BLEED / TRIM_W * PXW), round(BLEED / TRIM_H * PXH)
    im = cv2.copyMakeBorder(im, by, by, bx, bx, cv2.BORDER_REFLECT_101)
    im = cv2.resize(im, None, fx=0.85, fy=0.85, interpolation=cv2.INTER_AREA)   # ~640 dpi
    buf = io.BytesIO(); Image.fromarray(im).save(buf, "JPEG", quality=93, subsampling=0); buf.seek(0)
    _bg_cache[side] = (ImageReader(buf), bx, by)
    return _bg_cache[side]

def _label_reader():
    return ImageReader(str(ASSETS / "front_label.png"))

def prepare_photo(src, size_px=(520, 556)):
    """Open a photo (path / bytes), fix EXIF rotation, crop to the frame's real aspect, return (JPEG bytes, warnings)."""
    warn = []
    im = Image.open(src); im = ImageOps.exif_transpose(im).convert("RGB")
    if min(im.size) < 240: warn.append(f"low-resolution photo ({im.size[0]}x{im.size[1]})")
    box_w, box_h = PHOTO["x1"] - PHOTO["x"], PHOTO["y1"] - PHOTO["y0"]
    target = (box_w * SX) / (box_h * SY)                # real (physical) aspect of the window
    w, h = im.size
    if w / h > target:                                  # too wide -> centre crop sideways
        nw = int(h * target); x0 = (w - nw) // 2; im = im.crop((x0, 0, x0 + nw, h))
    else:                                               # too tall -> keep the upper part (face)
        nh = int(w / target); y0 = int((h - nh) * 0.18); im = im.crop((0, y0, w, y0 + nh))
    size = (size_px[0], int(size_px[0] / target))
    im = im.resize(size, Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=92); return buf.getvalue(), warn

class Page:
    """Drawing context in template-pixel space, y measured from the TOP like an image."""
    def __init__(self, c): self.c = c
    def begin(self):
        c = self.c
        c.setPageSize((PAGE_W, PAGE_H))
        c.setBleedBox((0, 0, PAGE_W, PAGE_H))
        c.setTrimBox((BLEED * MM, BLEED * MM, PAGE_W - BLEED * MM, PAGE_H - BLEED * MM))
        c.saveState(); c.translate(BLEED * MM, BLEED * MM); c.scale(SX, SY)
    def end(self): self.c.restoreState(); self.c.showPage()
    def image(self, reader, x, y, w, h, mask=None):
        self.c.drawImage(reader, x, PXH - y - h, w, h, mask=mask)
    def text(self, s, x, base, font, em, align="l", color=INK):
        c = self.c; c.setFillColorRGB(*color); c.setFont("OS-" + font, em)
        y = PXH - base
        if align == "c": c.drawCentredString(x, y, s)
        else: c.drawString(x, y, s)

def _wrap(text, font, em, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if tw(t, font, em) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def fit_text(pg, text, x, cell_y0, cell_y1, font, em, maxw, max_lines=1, min_ratio=0.72, warn=None, label=""):
    """Single line that shrinks to fit; if still too long, wrap (up to max_lines) and shrink to fit the cell."""
    cy = (cell_y0 + cell_y1) / 2
    e = em
    while tw(text, font, e) > maxw and e > em * min_ratio: e -= 0.5
    if tw(text, font, e) <= maxw:
        pg.text(text, x, cy + CAP * e / 2, font, e); return
    if max_lines > 1:
        e = em
        while e >= em * min_ratio:
            lines = _wrap(text, font, e, maxw)
            lh = e * 1.16
            if len(lines) <= max_lines and all(tw(l, font, e) <= maxw for l in lines) and lh * len(lines) <= (cell_y1 - cell_y0) - 4:
                top = cy - lh * (len(lines) - 1) / 2
                for i, l in enumerate(lines): pg.text(l, x, top + i * lh + CAP * e / 2, font, e)
                return
            e -= 0.5
    if warn is not None: warn.append(f"{label}: text too long, truncated")
    e = em * min_ratio
    t = text
    while tw(t + "…", font, e) > maxw and len(t) > 1: t = t[:-1]
    pg.text(t.rstrip() + "…", x, cy + CAP * e / 2, font, e)

def draw_authority(pg):
    """Issuing-authority block: small regular heading, designation with '(Joint Director)' in bold."""
    pg.text("ISSUING AUTHORITY", AUTH_CX, 1452, "R", 32, align="c")
    parts = [("System Analyst ", "R"), ("(Joint Director)", "B")]
    em = 38; total = sum(tw(t, f, em) for t, f in parts); x = AUTH_CX - total / 2
    for t, f in parts:
        pg.text(t, x, 1503, f, em); x += tw(t, f, em)
    pg.text("DOIT&C, Beawar", AUTH_CX, 1551, "R", em, align="c")

def draw_badge(pg, id_no):
    em0 = BADGE_SAMPLE_W / tw("ID No. BWR/01", "B", 1)
    s = f"ID No. {id_no}"; e = em0
    while tw(s, "B", e) > BADGE_MAXW and e > 30: e -= 0.5
    pg.text(s, BADGE_CX, BADGE_BASE, "B", e, align="c")

def render_card(rec, photo_bytes, out):
    """rec: dict of cleaned strings. out: path or file-like. Returns list of warnings."""
    warn = []
    c = canvas.Canvas(out, pagesize=(PAGE_W, PAGE_H)); pg = Page(c)
    c.setTitle(f"ID Card - {rec['emp_id']}"); c.setAuthor("DoIT&C Beawar"); c.setSubject("Employee Government ID (front/back)")
    # ---------------- front
    pg.begin()
    r, bx, by = _bg_reader("front"); pg.image(r, -bx, -by, PXW + 2 * bx, PXH + 2 * by)
    if photo_bytes:
        c.saveState(); p = c.beginPath()
        P = PHOTO; p.roundRect(P["x"], PXH - P["y1"], P["x1"] - P["x"], P["y1"] - P["y0"], P["r"]); c.clipPath(p, stroke=0, fill=0)
        pg.image(ImageReader(io.BytesIO(photo_bytes)), P["x"], P["y0"], P["x1"] - P["x"], P["y1"] - P["y0"])
        c.restoreState()
    lb = LABEL_BOX; pg.image(_label_reader(), lb[0], lb[1], lb[2] - lb[0], lb[3] - lb[1], mask="auto")
    draw_badge(pg, rec["id_no"]); draw_signature(pg)
    for key, (y0, y1) in FRONT_ROWS.items():
        val = rec[key].upper() if key == "name" else rec[key]
        fit_text(pg, val, FRONT_X, y0, y1, "B", 52, FRONT_MAXW, max_lines=2, warn=warn, label=key)
    draw_authority(pg)
    pg.end()
    # ---------------- back
    pg.begin()
    r, bx, by = _bg_reader("back"); pg.image(r, -bx, -by, PXW + 2 * bx, PXH + 2 * by)
    draw_badge(pg, rec["id_no"]); draw_signature(pg, SIG_BOX_BACK)
    for key, (x0, y0, x1, y1) in BACK_CELLS.items():
        maxw = x1 - x0 - 14
        ml = 2 if key in ("contact", "address") else 1
        fit_text(pg, rec[key], x0, y0, y1, "S", BACK_EM, maxw, max_lines=ml, warn=warn, label=key)
    draw_authority(pg)
    pg.end()
    c.save()
    return warn
