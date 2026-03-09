from fastapi import APIRouter, File, UploadFile, Query
from fastapi.responses import FileResponse
import pandas as pd
import tempfile
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel

router = APIRouter()

@router.get("/outstanding/download")
def download_outstanding_report(start_date: str, end_date: str):
    """
    Download Outstanding Report
    Shows work orders that are currently outstanding
    """
    conn = get_visitorpass_connection()
    result = {}

    query = """
        SELECT
            ot.workorderno AS "Work Order No",
            d.name AS "Department Name",
            ot.created_at AS "Last Updated",
            ot.scan_date AS "Scan Date"
        FROM ordertrackings ot
        JOIN departments d ON ot.scan_departments_id = d.id
        WHERE ot.scan_date BETWEEN %s AND %s
        AND ot.scan_departments_id != 12
        ORDER BY ot.created_at DESC
    """

    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (start_date, end_date))
            result["Outstanding Report"] = cursor.fetchall()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(tmp.name, filename="Outstanding_Report.xlsx", media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@router.post("/outstanding/upload")
async def upload_outstanding_report(file: UploadFile = File(...)):
    # 1. Read Excel
    df = pd.read_excel(file.file)

    # 2. Filter status
    valid_statuses = ["UNDELIVERED", "PENDING ITL CONFIRMATION", "PART DELIVERED"]
    filtered_df = df[df["Status"].isin(valid_statuses)]

    # 3. Extract Work Order Nos
    workorders = filtered_df["Works Order No"].dropna().unique().tolist()
    placeholders = ','.join(['%s'] * len(workorders))

    # 4. SQL Query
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
            ot.scan_departments_id != 12
        AND 
            ot.created_at = (
                SELECT MAX(sub.created_at)
                FROM ordertrackings sub
                WHERE sub.workorderno = ot.workorderno
                AND sub.scan_departments_id != 12
            );
    """

    conn = get_visitorpass_connection()
    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, workorders)
            rows = cursor.fetchall()

    # 5. Generate Excel
    result = {"Outstanding Summary": rows}
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(tmp.name, filename="Outstanding_Report.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
