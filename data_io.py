"""Excel reading, normalisation, validation and photo matching."""
import re, datetime, zipfile, io
from pathlib import Path
import pandas as pd

FIELDS = ["id_no", "emp_id", "name", "cadre", "post", "place", "dob", "blood", "mobile",
          "email", "emergency", "contact", "address", "photo"]
MANDATORY = ["id_no", "emp_id", "name", "cadre", "post", "place", "dob", "blood", "mobile",
             "emergency", "contact", "address"]
LABELS = {"id_no": "ID No.", "emp_id": "Employee ID", "name": "Full Name", "cadre": "Service / Cadre",
          "post": "Post / Designation", "place": "Posting Place", "dob": "DOB", "blood": "Blood Group",
          "mobile": "Mobile No.", "email": "Official Email", "emergency": "Emergency No.",
          "contact": "Contact Person & Relation", "address": "Home Address", "photo": "Photo File"}

def _map_header(h):
    h = re.sub(r"\s+", " ", str(h)).strip().lower()
    if h.startswith("employee"): return "emp_id"
    if h.startswith("id no"): return "id_no"
    if "full name" in h or h == "name": return "name"
    if "cadre" in h or "service" in h: return "cadre"
    if "posting" in h: return "place"
    if "post" in h or "designation" in h: return "post"
    if h.startswith("dob") or "birth" in h: return "dob"
    if "blood" in h: return "blood"
    if h.startswith("mobile"): return "mobile"
    if "email" in h: return "email"
    if h.startswith("emergency"): return "emergency"
    if "contact" in h: return "contact"
    if "address" in h: return "address"
    if "photo" in h: return "photo"
    return None

def digits10(s):
    d = re.sub(r"\D", "", str(s or ""))
    return d[-10:] if len(d) >= 10 else d

def fmt_phone(s):
    d = digits10(s)
    return f"+91 {d}" if len(d) == 10 else str(s or "").strip()

def fmt_dob(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "": return ""
    if isinstance(v, (datetime.datetime, datetime.date, pd.Timestamp)): return v.strftime("%d-%m-%Y")
    s = str(v).strip()
    for f in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try: return datetime.datetime.strptime(s, f).strftime("%d-%m-%Y")
        except ValueError: pass
    return s   # left as typed; validation will flag it

def clean(v):
    if v is None or (isinstance(v, float) and pd.isna(v)): return ""
    return re.sub(r"\s+", " ", str(v)).strip()

def read_excel(path_or_buf, sheet="Employees"):
    df = pd.read_excel(path_or_buf, sheet_name=sheet, dtype=object)
    cols = {c: _map_header(c) for c in df.columns}
    df = df.rename(columns={c: m for c, m in cols.items() if m})
    missing = [LABELS[f] for f in MANDATORY if f not in df.columns]
    if missing: raise ValueError("Excel is missing columns: " + ", ".join(missing))
    recs = []
    for i, row in df.iterrows():
        raw = {f: row.get(f) for f in FIELDS}
        if all(clean(v) == "" for v in raw.values()): continue
        r = {f: clean(raw[f]) for f in FIELDS}
        r["id_no"] = re.sub(r"^id\s*no\.?\s*", "", r["id_no"], flags=re.I).strip()
        r["dob"] = fmt_dob(raw["dob"])
        r["mobile"], r["emergency"] = fmt_phone(raw["mobile"]), fmt_phone(raw["emergency"])
        r["_row"] = i + 2
        recs.append(r)
    return recs

def index_photos(folder_or_zip):
    """Return {lowercase filename: bytes-getter}.  Accepts a folder path or a zip (path / file-like)."""
    idx = {}
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    if isinstance(folder_or_zip, (str, Path)) and Path(folder_or_zip).is_dir():
        for p in Path(folder_or_zip).rglob("*"):
            if p.suffix.lower() in exts: idx[p.name.lower()] = (lambda p=p: open(p, "rb").read())
    else:
        z = zipfile.ZipFile(folder_or_zip)
        for n in z.namelist():
            if Path(n).suffix.lower() in exts and not Path(n).name.startswith("._"):
                idx[Path(n).name.lower()] = (lambda n=n: z.read(n))
    return idx

def find_photo(rec, idx):
    cands = []
    if rec["photo"]: cands.append(rec["photo"].lower())
    d = digits10(rec["mobile"])
    for ext in (".jpg", ".jpeg", ".png", ".webp"): cands.append(d + ext)
    for c in cands:
        if c in idx: return idx[c]
    wanted = digits10(rec["photo"]) or d          # tolerate "+91 98765 43210.jpg" style names
    if len(wanted) == 10:
        for name, g in idx.items():
            if digits10(Path(name).stem) == wanted: return g
    return None

BLOOD = {"A +ve", "A -ve", "B +ve", "B -ve", "AB +ve", "AB -ve", "O +ve", "O -ve"}
def validate(recs, photo_idx):
    """Return list of (row, employee, level, message). level: 'ERROR' blocks that card, 'WARN' just flags."""
    out, seen = [], {}
    for r in recs:
        who = r["emp_id"] or r["name"] or "?"
        def add(lv, m): out.append((r["_row"], who, lv, m))
        for f in MANDATORY:
            if not r[f]: add("ERROR", f"{LABELS[f]} is blank")
        if r["emp_id"]:
            if r["emp_id"].lower() in seen: add("ERROR", f"duplicate Employee ID (also row {seen[r['emp_id'].lower()]})")
            seen[r["emp_id"].lower()] = r["_row"]
        if r["dob"] and not re.fullmatch(r"\d{2}-\d{2}-\d{4}", r["dob"]): add("ERROR", f"DOB '{r['dob']}' is not DD-MM-YYYY")
        elif r["dob"]:
            try: datetime.datetime.strptime(r["dob"], "%d-%m-%Y")
            except ValueError: add("ERROR", f"DOB '{r['dob']}' is not a real date")
        for f in ("mobile", "emergency"):
            if r[f] and not re.fullmatch(r"\+91 [6-9]\d{9}", r[f]): add("ERROR", f"{LABELS[f]} '{r[f]}' is not a valid 10-digit Indian mobile number")
        if r["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", r["email"]): add("WARN", f"email '{r['email']}' looks invalid")
        if r["blood"] and r["blood"] not in BLOOD: add("WARN", f"blood group '{r['blood']}' not in the standard list (e.g. O +ve)")
        if find_photo(r, photo_idx) is None: add("ERROR", "photo not found (expected <mobile>.jpg)")
    return out
