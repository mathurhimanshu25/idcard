from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter as L

wb = Workbook(); ws = wb.active; ws.title = "Employees"
HEAD = ["ID No.", "Employee ID", "Full Name", "Service / Cadre", "Post / Designation", "Posting Place",
        "DOB (DD-MM-YYYY)", "Blood Group", "Mobile No. (+91 XXXXXXXXXX)", "Official Email",
        "Emergency No. (+91 XXXXXXXXXX)", "Contact Person & Relation", "Home Address", "Photo File (<Mobile>.jpg)"]
WID = [12, 22, 28, 34, 30, 32, 16, 12, 24, 32, 24, 30, 60, 24]
hf = Font(name="Arial", bold=True, color="FFFFFF", size=10); fill = PatternFill("solid", fgColor="1F3A68")
thin = Side(style="thin", color="B0B7C3"); bd = Border(left=thin, right=thin, top=thin, bottom=thin)
for i, (h, w) in enumerate(zip(HEAD, WID), 1):
    c = ws.cell(1, i, h); c.font = hf; c.fill = fill; c.border = bd
    c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center"); ws.column_dimensions[L(i)].width = w
ws.row_dimensions[1].height = 42; ws.freeze_panes = "C2"
N = 500
for r in range(2, N + 1):
    for i in range(1, len(HEAD) + 1):
        c = ws.cell(r, i); c.font = Font(name="Arial", size=10); c.border = bd
        if i in (9, 11): c.number_format = "@"
    ws.cell(r, 7).number_format = "DD-MM-YYYY"
    ws.cell(r, 8).number_format = "@"

# ---- lists sheet (edit these to change the dropdowns)
ls = wb.create_sheet("Lists")
lists = {
 "Service / Cadre": ["Rajasthan Computer Service (RCS)", "Rajasthan Computer Subordinate Service (RCSS)"],
 "Post / Designation": ["Programmer", "Analyst-cum-Programmer", "Deputy Director", "System Analyst (Joint Director)", "Assistant Programmer", "Computer Operator"],
 "Blood Group": ["A +ve", "A -ve", "B +ve", "B -ve", "AB +ve", "AB -ve", "O +ve", "O -ve"],
}
for j, (k, vals) in enumerate(lists.items(), 1):
    c = ls.cell(1, j, k); c.font = hf; c.fill = fill; ls.column_dimensions[L(j)].width = 44
    for i, v in enumerate(vals, 2): ls.cell(i, j, v).font = Font(name="Arial", size=10, color="0000FF")
ls.cell(1, 5, "Edit the blue values to change the dropdowns. Add new values at the end of a column (up to row 40).").font = Font(name="Arial", italic=True, size=10)
ls.column_dimensions["E"].width = 90

def dv_list(col, lcol, strict=False):
    d = DataValidation(type="list", formula1=f"=Lists!${lcol}$2:${lcol}$40", allow_blank=True, showErrorMessage=True,
                       errorStyle="warning" if not strict else "stop", errorTitle="Not in list", error="Pick a value from the dropdown (or ask admin to add it to the Lists sheet).")
    ws.add_data_validation(d); d.add(f"{col}2:{col}{N}")
dv_list("D", "A"); dv_list("E", "B"); dv_list("H", "C", strict=True)
d = DataValidation(type="custom", formula1='=AND(LEN(I2)=14,LEFT(I2,4)="+91 ",ISNUMBER(--MID(I2,5,10)))', allow_blank=True, showErrorMessage=True,
                   errorTitle="Mobile format", error="Use exactly: +91 XXXXXXXXXX (10 digits after '+91 ')."); ws.add_data_validation(d); d.add(f"I2:I{N}")
d = DataValidation(type="custom", formula1='=AND(LEN(K2)=14,LEFT(K2,4)="+91 ",ISNUMBER(--MID(K2,5,10)))', allow_blank=True, showErrorMessage=True,
                   errorTitle="Emergency number format", error="Use exactly: +91 XXXXXXXXXX (10 digits after '+91 ')."); ws.add_data_validation(d); d.add(f"K2:K{N}")
d = DataValidation(type="date", operator="between", formula1="DATE(1940,1,1)", formula2="DATE(2010,12,31)", allow_blank=True, showErrorMessage=True,
                   errorTitle="DOB", error="Enter a valid date as DD-MM-YYYY."); ws.add_data_validation(d); d.add(f"G2:G{N}")
d = DataValidation(type="custom", formula1='=COUNTIF($B$2:$B$500,B2)=1', allow_blank=True, showErrorMessage=True,
                   errorTitle="Duplicate", error="This Employee ID already exists."); ws.add_data_validation(d); d.add(f"B2:B{N}")
ws["N1"].comment = Comment("File name of the photo inside the photos folder, normally <10-digit mobile>.jpg. If left blank, the generator looks for <mobile>.jpg automatically.", "Admin")

# ---- instructions + example
ins = wb.create_sheet("Instructions", 0)
ins.column_dimensions["A"].width = 30; 
for i in range(2, 16): ins.column_dimensions[L(i)].width = 26
ins["A1"] = "Employee ID Card data sheet - how to fill"; ins["A1"].font = Font(name="Arial", bold=True, size=14)
rules = [
 "1. Fill one employee per row on the 'Employees' sheet (starting row 2). Do not change the header row.",
 "2. Yellow-marked columns below are mandatory. Official Email and Photo File are optional.",
 "3. Mobile and Emergency numbers: exactly +91 followed by a space and 10 digits (example: +91 9876543210).",
 "4. DOB: real date shown as DD-MM-YYYY. Blood group: pick from dropdown (A +ve, O -ve ...).",
 "5. Photo: save as <10-digit mobile>.jpg in the photos folder (e.g. 9876543210.jpg). Plain light background, face centred, at least 400 x 450 px.",
 "6. Cadre / Designation dropdowns come from the 'Lists' sheet - edit that sheet to add values.",
 "7. 'ID No.' is the number printed in the gold badge after 'ID No.' (example BWR/01). Do not type 'ID No.' again.",
 "8. Use English text. Long text is shrunk automatically; very long text is flagged in the validation report.",
 "9. Issuing authority (System Analyst (Joint Director), DOIT&C, Beawar), signature and seal are fixed on the card - no column needed.",
]
for i, t in enumerate(rules, 3): ins.cell(i, 1, t).font = Font(name="Arial", size=10)
r0 = 14; ins.cell(r0 - 1, 1, "Example row (format reference only - not read by the generator):").font = Font(name="Arial", bold=True, size=10)
ex = ["BWR/01", "RJ-DOITC-BWR/0142", "Rajesh Kumar Sharma", "Rajasthan Computer Service (RCS)", "Programmer", "District Office, DoIT&C, Beawar",
      "15-08-1985", "O +ve", "+91 9999999999", "rajesh.sharma@rajasthan.gov.in", "+91 9876543210", "Sunita Sharma (Wife)",
      "H.No. 45, Shanti Nagar, Sendra Road, Beawar, Rajasthan - 305901", "9999999999.jpg"]
opt = {9, 14}
for i, (h, v) in enumerate(zip(HEAD, ex), 1):
    a = ins.cell(r0, i, h); a.font = hf; a.fill = fill; a.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    b = ins.cell(r0 + 1, i, v); b.font = Font(name="Arial", size=10); b.alignment = Alignment(wrap_text=True, vertical="top")
    if i - 1 not in (9, 13): b.fill = PatternFill("solid", fgColor="FFF2B3")
ins.row_dimensions[r0].height = 42; ins.row_dimensions[r0 + 1].height = 48
ins.cell(r0 + 2, 1, "Yellow = mandatory.").font = Font(name="Arial", italic=True, size=10)
wb.save("Employee_ID_Data_Template.xlsx"); print("saved")
