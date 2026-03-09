# daily_summary.py

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from typing import List
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile

router = APIRouter()

@router.get("/departments")
def get_departments():
    # Only show these department IDs in the dropdown
    allowed_ids = [25, 18, 17, 33, 44]
    try:
        conn = get_visitorpass_connection()
        with conn:
            with conn.cursor() as cursor:
                format_strings = ','.join(['%s'] * len(allowed_ids))
                cursor.execute(f"SELECT id, name FROM departments WHERE id IN ({format_strings})", allowed_ids)
                departments = cursor.fetchall()
        result = [{"id": d["id"], "name": d["name"]} for d in departments]
        print(f"[DEBUG] Departments endpoint called. Returning {len(result)} departments: {result}")
        return result
    except Exception as e:
        print(f"[ERROR] Error in get_departments: {e}")
        import traceback
        traceback.print_exc()
        return []

@router.get("/machines")
def get_machines(department_id: int):
    conn = get_visitorpass_connection()
    with conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, machin_number FROM machines WHERE department_id = %s", (department_id,))
            machines = cursor.fetchall()
    return [{"id": m["id"], "machin_number": m["machin_number"]} for m in machines]

@router.get("/daily-summary/download")
def download_daily_summary_report(plan_date: str, department_id: int, machine_ids: List[int] = Query(...)):
    conn = get_visitorpass_connection()
    result = {}

    placeholders = ",".join(["%s"] * len(machine_ids))

    query = f"""
        SELECT
            pb.plan_date,
            pb.plan_shift,
            m.machin_number,
            SUM(pb.plan_qty) AS total_plan_qty
        FROM
            planningboards pb
        JOIN (
            SELECT
                plan_date,
                plan_shift,
                workorderheaders_id,
                MIN(created_at) AS min_created_at
            FROM planningboards
            WHERE
                plan_date = %s
                AND departments_id = %s
                AND machine_id IN ({placeholders})
            GROUP BY plan_date, plan_shift, workorderheaders_id
        ) AS sub
            ON pb.plan_date = sub.plan_date
            AND pb.plan_shift = sub.plan_shift
            AND pb.workorderheaders_id = sub.workorderheaders_id
            AND pb.created_at = sub.min_created_at
        JOIN machines m ON pb.machine_id = m.id
        WHERE
            pb.plan_date = %s
            AND pb.departments_id = %s
            AND pb.machine_id IN ({placeholders})
        GROUP BY pb.plan_date, pb.plan_shift, m.machin_number
        ORDER BY pb.plan_date, pb.plan_shift;
    """

    params = [plan_date, department_id, *machine_ids, plan_date, department_id, *machine_ids]

    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            result["Daily Plan QTY Summary"] = cursor.fetchall()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        generate_excel(result, tmp.name)
        return FileResponse(tmp.name, filename="Daily_Plan_QTY_Summary_Report.xlsx", media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
