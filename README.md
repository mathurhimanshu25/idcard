# Employee ID Card Generator (DoIT&C Beawar)

Produces a print-ready PDF per employee: page 1 = front, page 2 = back.
Size 85.6 x 54 mm (CR80 / Aadhaar PVC card) + 3 mm bleed each side (page 91.6 x 60 mm, TrimBox/BleedBox set).

## Run
    pip install -r requirements.txt
    streamlit run app.py          # upload Excel + photos zip, validate, preview, download ZIP
    # or without the UI:
    python generate.py Employee_ID_Data_Template.xlsx photos_folder_or_zip out_folder

## Real signature (do this once)
1. Sign with a dark pen on plain white paper; photograph it straight-on in good light (or scan), crop roughly around it.
2. Run:  `python set_signature.py my_signature.jpg`   (options: `--color blue|black|original`)
   This removes the paper, makes it transparent and saves `assets/signature.png`.
3. Generate cards - the signature appears on front and back above the dotted line. To change it, run step 2 again.
Without `assets/signature.png` cards print with NO signature (the app and CLI warn you).

## Daily use
1. Give employees the Excel template (`Employee_ID_Data_Template.xlsx`) - dropdowns and format checks are built in.
2. Collect photos named `<10-digit mobile>.jpg` (e.g. `9876543210.jpg`).
3. Run the app. Fix everything listed in the validation report (rows with ERROR are skipped).
4. Check the preview, generate, send the ZIP (or ALL_CARDS_combined.pdf) to the printing agency.

## Notes for the printer
- Rounded corners: PDF is rectangular with bleed; the die-cut makes the corners (about 3 mm radius).
- Background art is embedded at ~640 dpi, photos ~500 px across the 17 mm window, all text is vector (fonts embedded).
- Colours are RGB. If the agency demands CMYK, convert with their RIP or Ghostscript.

## Files
- `idcard_core.py` layout + PDF drawing (all coordinates in the 2496x1664 template pixel space)
- `data_io.py` Excel reading, formatting, validation, photo matching
- `build_assets.py` one-time: erases the sample data from your two images -> `assets/*_bg.png`
- `make_template.py` rebuilds the Excel template; dropdown lists live on its `Lists` sheet
- Fixed on every card: header, emblem, DoIT&C seal, (your) signature, instructions, and
  "System Analyst (Joint Director) / DOIT&C, Beawar" (edit `AUTHORITY_LINES` in `idcard_core.py` to change).

## Limits
- Variable fields should be English (Latin) text. Devanagari in variable fields needs a shaping engine - not included.
- Photo crop is centred with a slight upward bias (no face detection). Use plain-background passport-style photos.
