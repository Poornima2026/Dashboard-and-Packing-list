
from fastapi import APIRouter
from fastapi.responses import FileResponse
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile

router = APIRouter()

@router.get("")
def get_reports(start_date: str, end_date: str):
    conn = get_visitorpass_connection()
    result = {}
    
    # Use parameterized queries to prevent SQL injection
    queries = {
        "Focus": "SELECT * FROM mrnheaders WHERE created_at BETWEEN %s AND %s",
        "offset": "SELECT * FROM mrnhoffsets WHERE created_at BETWEEN %s AND %s",
        "thermal": "SELECT * FROM mrnthewos WHERE created_at BETWEEN %s AND %s",
        "ht": """
            SELECT
                mrnlhts.*,
                workorderheaders.workorderno
            FROM mrnlhts
            JOIN workorderheaders ON workorderheaders.id = mrnlhts.main_wo_id
            WHERE mrnlhts.created_at BETWEEN %s AND %s
        """,
        "rfid": "SELECT * FROM mrnrfidwos WHERE created_at BETWEEN %s AND %s",
    }

    with conn:
        with conn.cursor() as cursor:
            for key, sql in queries.items():
                try:
                    cursor.execute(sql, (start_date, end_date))
                    result[key] = cursor.fetchall()
                except Exception as e:
                    print(f"Error executing query for {key}: {e}")
                    result[key] = []  # Empty result if table doesn't exist

    return result

@router.get("/download")
def download_report(start_date: str, end_date: str):
    conn = get_visitorpass_connection()
    result = {}
    
    # Use parameterized queries to prevent SQL injection
    queries = {
        "Focus": "SELECT * FROM mrnheaders WHERE created_at BETWEEN %s AND %s",
        "offset": "SELECT * FROM mrnhoffsets WHERE created_at BETWEEN %s AND %s",
        "thermal": "SELECT * FROM mrnthewos WHERE created_at BETWEEN %s AND %s",
        "ht": """
            SELECT
                mrnlhts.*,
                workorderheaders.workorderno
            FROM mrnlhts
            JOIN workorderheaders ON workorderheaders.id = mrnlhts.main_wo_id
            WHERE mrnlhts.created_at BETWEEN %s AND %s
        """,
        "rfid": "SELECT * FROM mrnrfidwos WHERE created_at BETWEEN %s AND %s",
    }

    with conn:
        with conn.cursor() as cursor:
            for key, sql in queries.items():
                try:
                    cursor.execute(sql, (start_date, end_date))
                    result[key] = cursor.fetchall()
                except Exception as e:
                    print(f"Error executing query for {key}: {e}")
                    result[key] = []  # Empty result if table doesn't exist

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(tmp.name, filename="Wastage_Report.xlsx", media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
