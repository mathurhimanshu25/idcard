"""Batch generator.  Usage:
   python generate.py employees.xlsx photos_folder_or_zip out_dir [--only RJ-001,RJ-002]
"""
import sys, io, re, zipfile, argparse
from pathlib import Path
import data_io as D, idcard_core as C

def safe_name(s): return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")

def make_one(rec, photo_getter):
    pb, pw = (None, [])
    if photo_getter:
        pb, pw = C.prepare_photo(io.BytesIO(photo_getter()))
    buf = io.BytesIO(); w = C.render_card(rec, pb, buf)
    return buf.getvalue(), pw + w

def run(excel, photos, out_dir, only=None, progress=None):
    recs = D.read_excel(excel); idx = D.index_photos(photos)
    issues = D.validate(recs, idx)
    bad = {(r, ) for r, _, lv, _ in issues if lv == "ERROR"}
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    done, skipped = [], []
    for n, r in enumerate(recs):
        if only and r["emp_id"] not in only: continue
        if (r["_row"],) in bad: skipped.append(r["emp_id"] or f"row {r['_row']}"); continue
        pdf, w = make_one(r, D.find_photo(r, idx))
        fn = out / f"{safe_name(r['emp_id'])}.pdf"; fn.write_bytes(pdf)
        done.append((r["emp_id"], str(fn), w))
        if progress: progress((n + 1) / len(recs))
    return issues, done, skipped

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("excel"); ap.add_argument("photos"); ap.add_argument("out")
    ap.add_argument("--only", default=""); a = ap.parse_args()
    if not C.has_signature(): print("[WARN] assets/signature.png missing - cards will have NO signature. Run set_signature.py first.")
    issues, done, skipped = run(a.excel, a.photos, a.out, only=set(filter(None, a.only.split(","))))
    for row, who, lv, msg in issues: print(f"[{lv}] row {row} ({who}): {msg}")
    for emp, fn, w in done:
        for m in w: print(f"[WARN] {emp}: {m}")
    print(f"\nGenerated {len(done)} PDF(s) in {a.out}; skipped {len(skipped)} with errors: {skipped}")
