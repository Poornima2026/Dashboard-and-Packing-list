from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse
import pandas as pd
import tempfile
import io
from database import get_visitorpass_connection

router = APIRouter()

@router.post("/csleadtime/upload")
async def upload_cs_lead_time_report(file: UploadFile = File(...)):
    # 1️⃣ Read Excel cleanly
    contents = await file.read()
    if not file.filename or not file.filename.endswith(".xlsx"):
        return {"error": "Only .xlsx files are supported."}
    try:
        df = pd.read_excel(io.BytesIO(contents), engine="openpyxl", header=3)
    except Exception as e:
        return {"error": f"Failed to read Excel file: {str(e)}"}

    # 2️⃣ Extract work order numbers
    if "Works Order No" not in df.columns:
        return {"error": "'Works Order No' column not found in the Excel file."}
    workorders = df["Works Order No"].dropna().astype(str).str.strip().unique().tolist()
    if not workorders:
        return {"error": "No valid Work Order numbers found."}

    placeholders = ','.join(['%s'] * len(workorders))

    # 3️⃣ Execute correct SQL
    query = f"""
        SELECT
            ot.workorderno,
            d.name AS department_name,
            ot.created_at
        FROM 
            ordertrackings ot
        JOIN 
            departments d ON ot.scan_departments_id = d.id
        WHERE 
            ot.workorderno IN ({placeholders})
        AND 
            ot.scan_departments_id IS NOT NULL
        AND 
            ot.created_at = (
                SELECT MIN(sub.created_at)
                FROM ordertrackings sub
                WHERE sub.workorderno = ot.workorderno
                AND sub.scan_departments_id IS NOT NULL
            );
    """
    conn = get_visitorpass_connection()
    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, workorders)
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

    if not rows:
        return {"error": "No matching records found in the database."}

    # 4️⃣ Generate downloadable XLSX report
    result_df = pd.DataFrame(rows, columns=columns)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        result_df.to_excel(tmp.name, index=False, sheet_name="CS Lead Time Report")
        return FileResponse(
            tmp.name,
            filename="CS_LeadTime_Report.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
