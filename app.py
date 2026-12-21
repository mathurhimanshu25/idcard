import io, zipfile, tempfile
from pathlib import Path
import streamlit as st, pandas as pd
import data_io as D, idcard_core as C, generate as G

st.set_page_config(page_title="ID Card Generator - DoIT&C Beawar", layout="wide")
st.title("Employee ID Card Generator")
st.caption("CR80 (Aadhaar-size) 85.6 x 54 mm  |  3 mm bleed  |  front + back in one PDF per employee")

tpl = Path(__file__).parent / "Employee_ID_Data_Template.xlsx"
if tpl.exists():
    st.sidebar.download_button("Download Excel template", tpl.read_bytes(), "Employee_ID_Data_Template.xlsx")
if not C.has_signature(): st.sidebar.warning("No signature.png found - cards will print WITHOUT a signature. Run: python set_signature.py your_signature.jpg")
st.sidebar.markdown("**Photos:** zip of `<10-digit mobile>.jpg` files.")

c1, c2 = st.columns(2)
xl = c1.file_uploader("1. Employee Excel (.xlsx)", type=["xlsx"])
zp = c2.file_uploader("2. Photos (.zip)", type=["zip"])
if not (xl and zp): st.info("Upload both files to continue."); st.stop()

try:
    recs = D.read_excel(xl); idx = D.index_photos(io.BytesIO(zp.getvalue()))
except Exception as e:
    st.error(str(e)); st.stop()

issues = D.validate(recs, idx)
errs = [i for i in issues if i[2] == "ERROR"]; bad_rows = {i[0] for i in errs}
ok = [r for r in recs if r["_row"] not in bad_rows]
m1, m2, m3 = st.columns(3); m1.metric("Employees in sheet", len(recs)); m2.metric("Ready", len(ok)); m3.metric("With errors (skipped)", len(recs) - len(ok))
if issues:
    st.subheader("Validation report")
    st.dataframe(pd.DataFrame(issues, columns=["Excel row", "Employee", "Level", "Problem"]), use_container_width=True, hide_index=True)
else:
    st.success("No problems found.")

if ok:
    st.subheader("Preview")
    pick = st.selectbox("Employee", [f"{r['emp_id']} - {r['name']}" for r in ok])
    rec = ok[[f"{r['emp_id']} - {r['name']}" for r in ok].index(pick)]
    pdf, warns = G.make_one(rec, D.find_photo(rec, idx))
    try:
        import pymupdf as fitz
        doc = fitz.open(stream=pdf, filetype="pdf"); cols = st.columns(2)
        for i, col in enumerate(cols): col.image(doc[i].get_pixmap(dpi=160).tobytes("png"), caption=["Front", "Back"][i])
    except ImportError:
        st.warning("Install pymupdf for on-screen preview (pip install pymupdf).")
    for w in warns: st.warning(w)

    if st.button("Generate all PDFs", type="primary"):
        bar = st.progress(0.0); zbuf = io.BytesIO(); merged = []
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            for n, r in enumerate(ok):
                pdf, w = G.make_one(r, D.find_photo(r, idx)); z.writestr(f"{G.safe_name(r['emp_id'])}.pdf", pdf); merged.append(pdf)
                bar.progress((n + 1) / len(ok))
            try:
                from pypdf import PdfWriter
                wr = PdfWriter()
                for b in merged: wr.append(io.BytesIO(b))
                out = io.BytesIO(); wr.write(out); z.writestr("ALL_CARDS_combined.pdf", out.getvalue())
            except ImportError: pass
        st.success(f"Done - {len(ok)} cards.")
        st.download_button("Download ZIP of PDFs", zbuf.getvalue(), "id_cards.zip", "application/zip")
