"""
Generate FSC Report Green Belt assignment Word document.
Run: python Backend/Reporting/generate_fsc_greenbelt_report.py
"""
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


OUTPUT_PATH = Path(__file__).resolve().parents[2] / "Documents" / "FSC_Report_Green_Belt_Assignment_Report.docx"


def set_cell_shading(cell, fill_hex: str):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill_hex)
    cell._tc.get_or_add_tcPr().append(shading)


def add_heading(doc, text, level=1):
    return doc.add_heading(text, level=level)


def add_mail_block(doc, fields: dict, body_paragraphs: list):
  """Add a formatted email section."""
  table = doc.add_table(rows=len(fields), cols=2)
  table.style = "Table Grid"
  for i, (label, value) in enumerate(fields.items()):
    table.rows[i].cells[0].text = label
    table.rows[i].cells[1].text = value
    set_cell_shading(table.rows[i].cells[0], "D9E2F3")
  doc.add_paragraph()
  for para in body_paragraphs:
    if isinstance(para, tuple):
      style, text = para
      p = doc.add_paragraph(text, style=style)
    else:
      p = doc.add_paragraph(para)
  doc.add_paragraph()


def add_data_table(doc, headers: list, rows: list):
  table = doc.add_table(rows=1 + len(rows), cols=len(headers))
  table.style = "Table Grid"
  hdr_cells = table.rows[0].cells
  for i, h in enumerate(headers):
    hdr_cells[i].text = h
    set_cell_shading(hdr_cells[i], "4472C4")
    for p in hdr_cells[i].paragraphs:
      for run in p.runs:
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
  for r_idx, row in enumerate(rows):
    for c_idx, val in enumerate(row):
      table.rows[r_idx + 1].cells[c_idx].text = str(val)
  doc.add_paragraph()


def build_document() -> Document:
  doc = Document()

  # Title page
  title = doc.add_paragraph()
  title.alignment = WD_ALIGN_PARAGRAPH.CENTER
  run = title.add_run("FSC Report Digital Solution\nGreen Belt Assignment Report")
  run.bold = True
  run.font.size = Pt(22)
  run.font.color.rgb = RGBColor(31, 78, 121)

  sub = doc.add_paragraph()
  sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
  sub_run = sub.add_run(f"Prepared: {date.today().strftime('%d %B %Y')}\nProduct Development — Process Improvement")
  sub_run.font.size = Pt(12)
  sub_run.font.color.rgb = RGBColor(89, 89, 89)

  doc.add_page_break()

  # Table of contents placeholder
  add_heading(doc, "Table of Contents", 1)
  toc_items = [
    "1. Executive Summary",
    "2. Mail 01 — Problem Statement (Head of PD)",
    "3. Mail 02 — Green Belt Assignment Reply",
    "4. Digital Process Flow Chart",
    "5. Action Plan (2-Week Timeline)",
    "6. Mail 03 — Success Announcement (HOD & RMD)",
    "7. Before & After Comparison",
    "8. 4 Principles Framework Summary",
  ]
  for item in toc_items:
    doc.add_paragraph(item, style="List Number")
  doc.add_page_break()

  # 1. Executive Summary
  add_heading(doc, "1. Executive Summary", 1)
  doc.add_paragraph(
    "The Product Development (PD) unit faced a significant bottleneck preparing FSC sales reports. "
    "Staff spent approximately two working days manually searching Label Viewer (LV) and technical "
    "specifications to confirm GRS and FSC status for each Product Reference row in the sales report."
  )
  doc.add_paragraph(
    "A digital FSC Report module was developed and deployed in the Reporting Portal. Users upload "
    "the sales report Excel file; the system automatically fills RM Quality (Column J), GRS (Column K), "
    "and FSC (Column L) from Product Ref (Column I) by querying the master Label Reference and Item database."
  )
  doc.add_paragraph(
    "Result: Report preparation time reduced from ~2 days to under 1 minute for large files (30,000+ rows). "
    "This document packages all stakeholder communications, process flow, and action plan for the "
    "Green Belt assignment with HOD verification."
  )

  doc.add_page_break()

  # 2. Mail 01
  add_heading(doc, "2. Mail 01 — Problem Statement (Head of PD)", 1)
  add_mail_block(
    doc,
    {
      "To": "RMD / IT / Continuous Improvement Team",
      "From": "[Name], Head of Product Development",
      "Subject": "Request for Digital Solution — FSC Report Preparation Bottleneck",
    },
    [
      "Dear Sir/Madam,",
      "",
      "I am writing to highlight a critical bottleneck in our Product Development unit related to FSC Report preparation.",
      "",
      ("Heading 3", "Current Situation (Before)"),
      "Our team receives periodic sales reports that must be enriched with sustainability data before submission. For each line item, staff must:",
      "1. Take the Product Ref (Column I) from the sales report",
      "2. Manually search Label Viewer (LV) and Technical Specifications",
      "3. Identify raw materials and confirm GRS (Global Recycled Standard) and FSC (Forest Stewardship Council) status",
      "4. Fill RM Quality (J), GRS (K), and FSC (L) one row at a time",
      "",
      "For a typical sales report (thousands of rows), this process takes approximately 2 working days and is highly error-prone due to repetitive manual lookup.",
      "",
      ("Heading 3", "Impact"),
      "• Significant delay in report turnaround",
      "• PD resources diverted from core product development work",
      "• Risk of inconsistent GRS/FSC classification across reports",
      "• Repeated effort every reporting cycle",
      "",
      ("Heading 3", "Request"),
      "We request a digital/automated solution that can cross-reference Product Ref against our master material data and auto-populate RM Quality, GRS, and FSC columns — reducing manual effort and improving accuracy.",
      "",
      "We are available to support requirements gathering and UAT from the PD side.",
      "",
      "Thank you for your attention to this matter.",
      "",
      "Regards,",
      "[Name]",
      "Head of Department — Product Development",
      "[Contact / Extension]",
    ],
  )

  doc.add_page_break()

  # 3. Mail 02
  add_heading(doc, "3. Mail 02 — Green Belt Assignment Reply", 1)
  add_mail_block(
    doc,
    {
      "To": "Head of Product Development",
      "Cc": "RMD, Department Heads",
      "From": "[Name], Green Belt / CI Team",
      "Subject": "RE: FSC Report Bottleneck — Accepted into Green Belt Improvement Process",
    },
    [
      "Dear [PD HOD Name],",
      "",
      "Thank you for raising the FSC Report preparation bottleneck. We have reviewed and accepted this issue into our Green Belt assignment process under the 4 Principles framework (see Section 8).",
      "",
      ("Heading 3", "Digital Solution (Developed)"),
      "A web-based FSC Report tool is now available in the Reporting Portal:",
      "• Path: Reporting → FSC Report",
      "• Input: Upload sales report Excel (.xlsx / .xlsm)",
      "• Output: Same file with columns auto-filled:",
      "    – J — RM Quality (material names from master)",
      "    – K — GRS (auto-derived from material naming rules)",
      "    – L — FSC (auto-derived from material naming rules)",
      "• Source: Product Ref (Column I) matched against Label Reference / Item master database",
      "• Performance: Large reports (30,000+ rows) process in under 1 minute",
      "",
      ("Heading 3", "Next Steps"),
      "1. PD HOD verification and sign-off (target: within 2 weeks)",
      "2. Brief PD team on usage",
      "3. Monitor first 2 reporting cycles and capture feedback",
      "4. Close Green Belt assignment upon HOD confirmation",
      "",
      "We will coordinate a short demo session at your convenience.",
      "",
      "Best regards,",
      "[Name]",
      "Green Belt Candidate / CI Team",
      "[Contact]",
    ],
  )

  add_data_table(
    doc,
    ["", "Before", "After"],
    [
      ["Method", "Manual LV + tech spec lookup", "Upload → Generate → Download"],
      ["Time", "~2 days", "~1–2 minutes"],
      ["Accuracy", "Variable (human error)", "Consistent rule-based classification"],
      ["PD Effort", "Full team involvement", "Self-service by report owner"],
    ],
  )

  doc.add_page_break()

  # 4. Flow chart
  add_heading(doc, "4. Digital Process Flow Chart", 1)
  doc.add_paragraph("The following describes the end-to-end digital workflow for FSC Report generation.")

  flow_steps = [
    ("Step 1", "PD Team receives Sales Report Excel from background/reporting source."),
    ("Step 2", "User opens Reporting Portal and navigates to FSC Report."),
    ("Step 3", "User uploads .xlsx or .xlsm file (drag-and-drop or click to browse)."),
    ("Step 4", "System validates sales report layout: Column I = Product Ref, Column J = RM Quality header."),
    ("Step 5", "If invalid → error message returned. If valid → continue."),
    ("Step 6", "System reads all Product Ref values from qualifying data sheets."),
    ("Step 7", "Batch query to Master DB: Label References joined with Items."),
    ("Step 8", "Build RM Quality string per Product Ref (comma-separated material names)."),
    ("Step 9", "Apply GRS rules: detect Recycle, RS.RS, or RS patterns in material names → Yes/blank."),
    ("Step 10", "Apply FSC rules: detect FSC in material names → Yes/blank."),
    ("Step 11", "Write results to Columns J (RM Quality), K (GRS), L (FSC)."),
    ("Step 12", "Generate and auto-download FSC_Report.xlsx."),
    ("Step 13", "PD team reviews output and submits completed report."),
  ]
  for step, desc in flow_steps:
    p = doc.add_paragraph()
    run = p.add_run(f"{step}: ")
    run.bold = True
    p.add_run(desc)

  doc.add_paragraph()
  p = doc.add_paragraph()
  run = p.add_run("Simplified User Journey: ")
  run.bold = True
  p.add_run(
    "Sales Report → Upload → Master DB Lookup → Auto-fill J, K, L → Download → Submit"
  )

  doc.add_paragraph()
  add_data_table(
    doc,
    ["Stage", "Manual (Before)", "Digital (After)"],
    [
      ["Lookup", "LV + Tech Spec (row by row)", "Automated DB query"],
      ["GRS/FSC decision", "Manual judgment", "Rule-based from material names"],
      ["Output", "Manually typed columns", "Auto-filled Excel download"],
      ["Duration", "~2 working days", "Under 1 minute"],
    ],
  )

  doc.add_page_break()

  # 5. Action Plan
  add_heading(doc, "5. Action Plan (2-Week Green Belt Timeline)", 1)
  add_data_table(
    doc,
    ["#", "Activity", "Owner", "Timeline", "Deliverable"],
    [
      ["1", "Document current state (manual process, time, pain points)", "PD HOD", "Day 1–2", "Problem statement (Mail 01)"],
      ["2", "Register issue in Green Belt tracker", "CI / Green Belt", "Day 2", "Assignment ID / log entry"],
      ["3", "Map data sources (LV, tech specs → master DB fields)", "IT + PD", "Day 3–4", "Data mapping document"],
      ["4", "Develop FSC Report module (backend + frontend)", "IT", "Day 4–8", "Working tool in Reporting Portal"],
      ["5", "Unit test with sample sales report (small + 30k rows)", "IT + PD", "Day 8–9", "Test results log"],
      ["6", "UAT by PD team (compare manual vs. digital output)", "PD HOD", "Day 10–11", "UAT sign-off checklist"],
      ["7", "HOD verification & Green Belt closure", "PD HOD", "Day 12–13", "Signed verification"],
      ["8", "Rollout communication to PD & stakeholders", "CI + RMD", "Day 14", "Announcement mail (Mail 03)"],
      ["9", "Sustain: monitor 2 reporting cycles, capture exceptions", "PD + IT", "Ongoing", "Exception log for unmatched Product Refs"],
    ],
  )

  doc.add_paragraph()
  add_heading(doc, "Success Criteria", 2)
  criteria = [
    "Processing time: less than 5 minutes (achieved: ~1 minute for 30,000+ rows)",
    "PD manual effort: reduced from 2 days to under 15 minutes (upload + review)",
    "HOD verification obtained",
    "Tool accessible via Reporting Portal for authorized users",
  ]
  for c in criteria:
    doc.add_paragraph(c, style="List Bullet")

  doc.add_page_break()

  # 6. Mail 03 Success
  add_heading(doc, "6. Mail 03 — Success Announcement (HOD & RMD)", 1)
  add_mail_block(
    doc,
    {
      "To": "All Department Heads",
      "Cc": "RMD, Product Development Team, IT Team",
      "From": "[Name], Head of Product Development / CI Team",
      "Subject": "Process Improvement Success — FSC Report Digital Automation (Green Belt Assignment Closed)",
    },
    [
      "Dear All,",
      "",
      "We are pleased to announce the successful completion of a Green Belt process improvement initiative addressing the FSC Report preparation bottleneck in Product Development.",
      "",
      ("Heading 3", "Problem (Before)"),
      "Preparing the FSC sales report required ~2 working days of manual effort. Staff had to search Label Viewer and technical specifications row by row to confirm GRS and FSC status for each Product Ref — a major bottleneck affecting PD productivity and report turnaround.",
      "",
      ("Heading 3", "Solution (After)"),
      "A digital FSC Report module is now live in our Reporting Portal.",
      "",
      ("Heading 3", "How to Use"),
      "1. Log in to the Reporting Portal",
      "2. Select FSC Report from the sidebar",
      "3. Upload your sales report Excel file",
      "4. Click Generate Report and download FSC_Report.xlsx",
      "5. Review output and submit as required",
      "",
      "For training or access issues, please contact the IT / Reporting team.",
      "",
      "Thank you to everyone who contributed to this improvement.",
      "",
      "Regards,",
      "[Name] — Head of Department, Product Development",
      "[Name] — RMD / Continuous Improvement",
    ],
  )

  add_data_table(
    doc,
    ["Feature", "Detail"],
    [
      ["Access", "Reporting Portal → FSC Report"],
      ["Action", "Upload sales report Excel → Click Generate Report"],
      ["Auto-fills", "Column J (RM Quality), K (GRS), L (FSC) from Column I (Product Ref)"],
      ["Data Source", "Integrated master database (Label References + Items)"],
      ["Processing Time", "Under 1 minute (even for 30,000+ row reports)"],
    ],
  )

  add_data_table(
    doc,
    ["Metric", "Before", "After", "Improvement"],
    [
      ["Report preparation time", "~2 days", "~1–2 minutes", "~99% reduction"],
      ["Manual lookups", "Thousands (row-by-row)", "Zero (automated)", "Eliminated"],
      ["Error risk", "High (manual)", "Low (rule-based)", "Significantly reduced"],
      ["PD resource release", "—", "~2 days/cycle freed", "Redirected to PD core work"],
    ],
  )

  doc.add_page_break()

  # 7. Before & After
  add_heading(doc, "7. Before & After Comparison", 1)
  add_data_table(
    doc,
    ["Aspect", "Before (Manual Process)", "After (Digital Solution)"],
    [
      ["Trigger", "Sales report received; PD assigned to enrich", "Same — user uploads file to portal"],
      ["Data lookup", "Open LV and tech specs per Product Ref", "Automated batch query to master DB"],
      ["RM Quality (Col J)", "Typed manually from spec review", "Auto-populated from Item master"],
      ["GRS (Col K)", "Manual yes/no based on material review", "Auto-derived (Recycle / RS rules)"],
      ["FSC (Col L)", "Manual yes/no based on material review", "Auto-derived (FSC keyword rule)"],
      ["Time per cycle", "~2 working days", "Under 1 minute processing + brief review"],
      ["Scalability", "Poor — grows linearly with row count", "Excellent — batch processing"],
      ["Consistency", "Depends on individual reviewer", "Standardized rules across all rows"],
      ["PD capacity", "Blocked during report cycles", "Freed for product development work"],
    ],
  )

  doc.add_page_break()

  # 8. 4 Principles
  add_heading(doc, "8. 4 Principles Framework Summary", 1)
  add_data_table(
    doc,
    ["Principle", "Application to FSC Report"],
    [
      ["1. Define the Problem", "Manual 2-day FSC enrichment; PD staff lookup LV & tech specs row-by-row"],
      ["2. Measure the Gap", "~2 days manual effort vs. target < 5 minutes; high rework risk"],
      ["3. Analyze Root Cause", "No automated link between Product Ref and master material (GRS/FSC) data"],
      ["4. Implement & Sustain", "Digital FSC Report module in Reporting Portal with master DB lookup + HOD verification"],
    ],
  )

  doc.add_paragraph()
  add_heading(doc, "HOD Verification", 2)
  doc.add_paragraph(
    "I confirm that the digital FSC Report solution addresses the bottleneck described in this "
    "assignment and is acceptable for use by the Product Development team."
  )
  doc.add_paragraph()
  doc.add_paragraph("Name: _________________________________")
  doc.add_paragraph("Designation: Head of Department — Product Development")
  doc.add_paragraph("Signature: _________________________________")
  doc.add_paragraph("Date: _________________________________")

  return doc


def main():
  OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
  doc = build_document()
  doc.save(str(OUTPUT_PATH))
  print(f"Report saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
  main()
