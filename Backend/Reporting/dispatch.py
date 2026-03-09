# dispatch.py
from fastapi import APIRouter
from fastapi.responses import FileResponse
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile
from typing import Optional

router = APIRouter()


@router.get("/dispatch-report/test")
def test_dispatch_endpoint():
    """Test endpoint to verify router is working"""
    return {"message": "Dispatch router is working", "status": "ok"}


@router.get("/dispatch-report/download")
def download_dispatch_report(
    start_date: str,
    end_date: str,
    department_id: Optional[int] = None,
):
    """
    Download Daily Dispatch Report
    Shows work orders in dispatch with related order details
    """
    try:
        conn = get_visitorpass_connection()
        result = {}

        query = """
            SELECT
                ot.workorderno AS "Work Order No",
                d.name AS "Department Name",
                ot.created_at AS "Dispatch Date",
                TRIM(SUBSTRING_INDEX(ot.tracking_des, ':', -1)) AS "Produce Qty",
                woh.wo_quantity AS "WO Quantity",
                c.name AS "Chain Name",
                cb.name AS "Customer Branch",
                woh.product_code AS "Product Code",
                woh.deliverydate AS "Delivery Date",
                woh.deliveryaddress AS "Delivery Address"
            FROM ordertrackings ot
            JOIN workorderheaders woh
                ON woh.workorderno = ot.workorderno
                AND woh.deleted_at IS NULL
            JOIN departments d
                ON d.id = ot.departments_id
            JOIN chains c
                ON c.id = woh.chain_id
            JOIN customerbranches cb
                ON cb.id = woh.customerbranches_id
            WHERE ot.scan_departments_id = 34
            AND ot.created_at BETWEEN %s AND %s
            AND (%s IS NULL OR ot.departments_id = %s)
            ORDER BY ot.created_at ASC
            LIMIT 50000
        """

        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    query,
                    (
                        start_date,
                        end_date,
                        department_id,
                        department_id,
                    ),
                )
                result["Daily Dispatch Report"] = cursor.fetchall()

        # Return empty Excel file if no data found (instead of error)
        if not result["Daily Dispatch Report"]:
            result["Daily Dispatch Report"] = [{
                "Work Order No": "No Data",
                "Department Name": "No records found",
                "Dispatch Date": "",
                "Produce Qty": "",
                "WO Quantity": "",
                "Chain Name": "",
                "Customer Branch": "",
                "Product Code": "",
                "Delivery Date": "",
                "Delivery Address": ""
            }]

        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name,
                filename="Daily_Dispatch_Report.xlsx",
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
    except Exception as e:
        from fastapi import HTTPException
        import traceback
        print(f"Error in download_dispatch_report: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}")


@router.get("/dispatch-report/departments")
def get_dispatch_departments():
    """
    Get list of departments for dispatch report filter
    """
    try:
        # Match Daily Plan QTY Summary Report department filter
        allowed_ids = [25, 18, 17, 33, 44]
        conn = get_visitorpass_connection()
        with conn:
            with conn.cursor() as cursor:
                format_strings = ",".join(["%s"] * len(allowed_ids))
                cursor.execute(
                    f"SELECT id, name FROM departments WHERE id IN ({format_strings}) ORDER BY name",
                    allowed_ids,
                )
                departments = cursor.fetchall()
        
        result = [{"id": d["id"], "name": d["name"]} for d in departments]
        return result
    except Exception as e:
        from fastapi import HTTPException
        import traceback
        print(f"Error in get_dispatch_departments: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to load departments: {str(e)}")


