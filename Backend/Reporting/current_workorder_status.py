# current_workorder_status.py

from fastapi import APIRouter, Query, BackgroundTasks
from fastapi.responses import FileResponse
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile
import time
import os

router = APIRouter()

@router.get("/current-workorder-status/download")
def download_current_workorder_status_report(start_date: str, end_date: str):
    """
    Download Current Work Order Status Report
    Shows work orders with their current status and department information
    """
    conn = get_visitorpass_connection()
    result = {}

    query = """
        SELECT
            ordertrackings.workorderno AS "Work Order No", 
            ordertrackings.created_at AS "Created At", 
            departments.name AS "Department Name",
            ordertrackings.tracking_des AS "Tracking Description",
            workorderheaders.product_code AS "Product Code",
            workorderheaders.labellenght AS "Label Length",
            workorderheaders.sizechanges AS "Size Changes"
        FROM ordertrackings
        INNER JOIN departments ON departments.id = ordertrackings.departments_id
        LEFT JOIN workorderheaders ON workorderheaders.workorderno = ordertrackings.workorderno 
            AND workorderheaders.deleted_at IS NULL
        WHERE ordertrackings.created_at BETWEEN %s AND %s
        ORDER BY ordertrackings.created_at ASC
        LIMIT 50000
    """

    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (start_date, end_date))
            rows = cursor.fetchall()
            # Since DictCursor returns dictionaries, use them directly
            result["Current Work Order Status"] = rows

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(
            tmp.name, 
            filename="Current_Work_Order_Status_Report.xlsx", 
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
