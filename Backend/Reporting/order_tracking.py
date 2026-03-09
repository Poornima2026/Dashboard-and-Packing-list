# order_tracking.py
from fastapi import APIRouter
from fastapi.responses import FileResponse
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile

router = APIRouter()

@router.get("/order-tracking/download")
def download_order_tracking_report(start_date: str, end_date: str):
    conn = get_visitorpass_connection()
    result = {}

    query = """
        SELECT
            scan_date AS "WO Scan Date",
            SUM(CASE WHEN iptables_id IN (28, 44, 29, 34, 40, 64, 26) THEN 1 ELSE 0 END) AS "CS Out",
            SUM(CASE WHEN iptables_id = 26 THEN 1 ELSE 0 END) AS "Prepress In",
            SUM(CASE WHEN iptables_id = 27 THEN 1 ELSE 0 END) AS "Plate Room In",
            SUM(CASE WHEN iptables_id IN (28, 29, 34, 40, 44, 64) THEN 1 ELSE 0 END) AS "Production In",
            SUM(CASE WHEN iptables_id = 28 THEN 1 ELSE 0 END) AS "Focus In",
            SUM(CASE WHEN iptables_id = 40 THEN 1 ELSE 0 END) AS "HT In",
            SUM(CASE WHEN iptables_id = 29 THEN 1 ELSE 0 END) AS "Offset In",
            SUM(CASE WHEN iptables_id IN (34,64) THEN 1 ELSE 0 END) AS "Thermal In",
            SUM(CASE WHEN iptables_id = 44 THEN 1 ELSE 0 END) AS "RFID In",
            SUM(CASE WHEN iptables_id = 32 THEN 1 ELSE 0 END) AS "Dispatch In",
            SUM(CASE WHEN iptables_id = 100 THEN 1 ELSE 0 END) AS "Hand over to head office"
        FROM ordertrackings
        WHERE scan_date BETWEEN %s AND %s
        AND iptables_id IN (26, 27, 28, 29, 32, 34, 40, 44, 64, 100)
        GROUP BY scan_date
        ORDER BY scan_date
    """

    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (start_date, end_date))
            result["Order Tracking"] = cursor.fetchall()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(tmp.name, filename="Order_Tracking_Report.xlsx", media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
