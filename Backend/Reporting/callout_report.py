from fastapi import APIRouter, UploadFile, File
from fastapi.responses import JSONResponse
import pandas as pd
from fastapi import Query
import traceback
import io
from fastapi.responses import StreamingResponse
from database import get_visitorpass_connection, insert_callout_data

router = APIRouter()

# ✅ Upload Chart 01 (Insert)
router = APIRouter(prefix="/callout")  # ✅ set the prefix only once at top

# ✅ Upload Chart 01 (Insert/Update)
@router.post("/chart01")
async def upload_chart01(chart01: UploadFile = File(...)):
    try:
        df = pd.read_csv(chart01.file, low_memory=False) if chart01.filename.endswith(".csv") else pd.read_excel(chart01.file)
        df.columns = df.columns.str.strip().str.replace('\xa0', ' ').str.replace(' +', ' ', regex=True)
        df.rename(columns={"Requested Delivery Dateex": "Requested Delivery Date"}, inplace=True)

        required_cols = ["PO Number", "PO Date", "Line Item", "Works Order No", "Customer", "Requested Delivery Date", "Delivery Date", "Invoice No", "Invoice Date", "Qty Outstanding", "Status", "Delivery Address"]
        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            return JSONResponse(status_code=400, content={"error": f"Missing required columns: {missing}"})

        df_filtered = df[required_cols].copy()
        df_filtered = df_filtered[df_filtered["Works Order No"].notna() & (df_filtered["Works Order No"].astype(str).str.strip() != "")]
        if df_filtered.empty:
            return JSONResponse(status_code=400, content={"error": "No valid 'Works Order No' entries found in the file."})

        date_cols = ["Requested Delivery Date", "Delivery Date", "Invoice Date", "PO Date"]
        for col in date_cols:
            if col in df_filtered.columns:
                df_filtered[col] = pd.to_datetime(df_filtered[col], format='%m/%d/%Y', errors='coerce').dt.date

        # ✅ Replace NaN with None to avoid pymysql errors
        df_filtered = df_filtered.where(pd.notnull(df_filtered), None)

        conn = get_visitorpass_connection()
        cursor = conn.cursor()
        for _, row in df_filtered.iterrows():
            po_number = str(row["PO Number"]).strip()
            po_date = row.get("PO Date")
            line_item = str(row["Line Item"]).strip()
            wo_number = str(row["Works Order No"]).strip()
            customer = row.get("Customer")
            requested_delivery_date = row.get("Requested Delivery Date")
            delivery_date = row.get("Delivery Date")
            invoice_no = row.get("Invoice No")
            invoice_date = row.get("Invoice Date")
            qty_outstanding = row.get("Qty Outstanding")
            status = row.get("Status")
            delivery_address = row.get("Delivery Address")

            cursor.execute("""
                INSERT INTO callout_reports (
                    po_number, po_date, line_item, wo_number, customer,
                    requested_delivery_date, delivery_date, invoice_no, invoice_date,
                    qty_outstanding, status, delivery_address
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    po_date = VALUES(po_date),
                    customer = VALUES(customer),
                    requested_delivery_date = VALUES(requested_delivery_date),
                    delivery_date = VALUES(delivery_date),
                    invoice_no = VALUES(invoice_no),
                    invoice_date = VALUES(invoice_date),
                    qty_outstanding = VALUES(qty_outstanding),
                    status = VALUES(status),
                    delivery_address = VALUES(delivery_address)
            """, (
                po_number, po_date, line_item, wo_number, customer,
                requested_delivery_date, delivery_date, invoice_no, invoice_date,
                qty_outstanding, status, delivery_address
            ))

        conn.commit()
        cursor.close()
        conn.close()

        return {"message": "✅ Chart 01 data saved/updated", "rows": len(df_filtered)}

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})


# ✅ Upload Chart 02 (Update)
@router.post("/chart02")
async def upload_chart02(chart02: UploadFile = File(...)):
    try:
        df = pd.read_excel(chart02.file)
        df.columns = df.columns.str.strip()

        df.rename(columns={
            "Product": "product",
            "Works Order No": "wo_number",
            "PCU Date": "pcu_date",
            "production committed date": "production_committed_date",
            "Callout Recevi.date": "callout_received_date",
            "itl_comment": "itl_comment"
        }, inplace=True)

        df["wo_number"] = df["wo_number"].astype(str).str.strip()
        df = df[df["wo_number"].str.upper().str.startswith("SW") & (df["wo_number"] != "0")]

        date_columns = ["pcu_date", "production_committed_date", "callout_received_date", "itl_comment"]
        for col in date_columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.date

        df = df.where(pd.notnull(df), None)

        conn = get_visitorpass_connection()
        updated = 0
        with conn.cursor() as cursor:
            for _, row in df.iterrows():
                wo_number = row.get("wo_number", "").strip()
                if not wo_number or wo_number == "0":
                    print("⚠️ Skipping invalid WO:", wo_number)
                    continue

                if not any([
                    row.get("pcu_date"),
                    row.get("production_committed_date"),
                    row.get("callout_received_date"),
                    row.get("itl_comment"),
                    row.get("product")
                ]):
                    print("⚠️ Skipping WO with no update values:", wo_number)
                    continue

                print(f"🔄 Updating WO: {wo_number}")

                sql = """
                    UPDATE callout_reports
                    SET 
                        pcu_date = %s,
                        production_committed_date = %s,
                        callout_received_date = %s,
                        itl_comment = %s,
                        product = %s
                    WHERE TRIM(wo_number) = %s
                """
                cursor.execute(sql, (
                    row.get("pcu_date"),
                    row.get("production_committed_date"),
                    row.get("callout_received_date"),
                    row.get("itl_comment"),
                    row.get("product"),
                    wo_number
                ))
                if cursor.rowcount == 0:
                    print(f"❌ No matching row found for WO: {wo_number}")
                else:
                    print(f"✅ Updated WO: {wo_number}")
                updated += cursor.rowcount

        conn.commit()
        conn.close()

        return {"message": "✅ Chart 02 update complete", "rows_updated": updated}

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})


# ✅ Final Report Download
@router.get("/final/download")
def download_final_callout_report(
    start_date: str = Query(None, description="Start PCU Date (YYYY-MM-DD)"),
    end_date: str = Query(None, description="End PCU Date (YYYY-MM-DD)")
):
    try:
        conn = get_visitorpass_connection()
        with conn.cursor() as cursor:
            if start_date and end_date:
                query = """
                    SELECT * FROM callout_reports
                    WHERE pcu_date BETWEEN %s AND %s
                    ORDER BY created_at DESC
                """
                cursor.execute(query, (start_date, end_date))
            elif start_date:
                query = """
                    SELECT * FROM callout_reports
                    WHERE pcu_date >= %s
                    ORDER BY created_at DESC
                """
                cursor.execute(query, (start_date,))
            elif end_date:
                query = """
                    SELECT * FROM callout_reports
                    WHERE pcu_date <= %s
                    ORDER BY created_at DESC
                """
                cursor.execute(query, (end_date,))
            else:
                try:
                    cursor.execute("SELECT * FROM callout_reports ORDER BY created_at DESC")
                except Exception:
                    cursor.execute("SELECT * FROM callout_reports")
            rows = cursor.fetchall()
        conn.close()

        if not rows:
            return JSONResponse(status_code=404, content={"error": "No data found for the provided filter."})

        df = pd.DataFrame(rows)
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, index=False, sheet_name='Callout Report')

        output.seek(0)
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=callout_report.xlsx"}
        )

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})