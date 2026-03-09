from sqlalchemy.ext.declarative import declarative_base
import pymysql.cursors
import pandas as pd
import os

# Try to load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("[OK] Environment variables loaded from .env file")
except ImportError:
    print("[WARN] python-dotenv not installed. Using default configuration.")
    print("   Install with: pip install python-dotenv")

Base = declarative_base()

# Database configuration from environment variables with fallbacks
DB_HOST = os.getenv('DB_HOST', '192.168.2.18')
DB_USER = os.getenv('DB_USER', 'report_user')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'Report@123')
DB_NAME = os.getenv('DB_NAME', 'visitorpass')
DB_AUTH_NAME = os.getenv('DB_AUTH_NAME', 'dashboard_auth')
DB_PACKINGLIST_NAME = os.getenv('DB_PACKINGLIST_NAME', 'packinglist')

print(f"Database Configuration:")
print(f"   Host: {DB_HOST}")
print(f"   Database: {DB_NAME}")
print(f"   User: {DB_USER}")

# ✅ DB connections
def get_visitorpass_connection():
    """Get connection to visitorpass database"""
    try:
        return pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            charset="utf8mb4",
            use_unicode=True,
            collation="utf8mb4_unicode_ci",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=10
        )
    except Exception as e:
        print(f"[ERROR] Error connecting to visitorpass database: {e}")
        print(f"   Host: {DB_HOST}, User: {DB_USER}, Database: {DB_NAME}")
        raise

def get_auth_connection():
    """Get connection to auth database"""
    try:
        return pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_AUTH_NAME,
            charset="utf8mb4",
            use_unicode=True,
            collation="utf8mb4_unicode_ci",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=10
        )
    except Exception as e:
        print(f"[ERROR] Error connecting to auth database: {e}")
        print(f"   Host: {DB_HOST}, User: {DB_USER}, Database: {DB_AUTH_NAME}")
        raise

def get_packinglist_connection():
    """Get connection to PackingList database"""
    try:
        return pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_PACKINGLIST_NAME,  # Use the dedicated packinglist database
            charset="utf8mb4",
            use_unicode=True,
            collation="utf8mb4_unicode_ci",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=10
        )
    except Exception as e:
        print(f"[ERROR] Error connecting to PackingList database: {e}")
        print(f"   Host: {DB_HOST}, User: {DB_USER}, Database: {DB_PACKINGLIST_NAME}")
        raise

# ✅ Insert callout data
def insert_callout_data(df: pd.DataFrame):
    if df.empty:
        print("[WARN] DataFrame is empty. No data to insert.")
        return

    # ✅ Rename columns to match database fields
    df.rename(columns={
        "Works Order No": "wo_number",
        "PO Date": "po_date",
        "Delivery Date": "delivery_date",
        "Status": "status",
        "PO Number": "po_number",
        "Line Item": "line_item",
        "Customer": "customer",
        "Invoice No": "invoice_no",
        "Qty Outstanding": "qty_outstanding",
        "Delivery Address": "delivery_address",
        "Requested Delivery Date": "requested_delivery_date",
        "Invoice Date": "invoice_date"
    }, inplace=True)

    # ✅ Replace NaN/nan with None
    df = df.map(lambda x: None if pd.isna(x) or x == 'nan' else x)

    connection = get_visitorpass_connection()
    try:
        with connection.cursor() as cursor:
            insert_sql = """
                INSERT INTO callout_reports (
                    wo_number, po_date, delivery_date, status, po_number,
                    line_item, customer, qty_outstanding, delivery_address,
                    invoice_no, requested_delivery_date, invoice_date
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """
            for _, row in df.iterrows():
                print("[INFO] Inserting row:", row.to_dict())
                cursor.execute(insert_sql, (
                    row.get("wo_number"),
                    row.get("po_date"),
                    row.get("delivery_date"),
                    row.get("status"),
                    row.get("po_number"),
                    row.get("line_item"),
                    row.get("customer"),
                    row.get("qty_outstanding"),
                    row.get("delivery_address"),
                    row.get("invoice_no"),
                    row.get("requested_delivery_date"),
                    row.get("invoice_date")
                ))
        connection.commit()
        print(f"[OK] Finished inserting {len(df)} records into callout_reports")
    except Exception as e:
        print(f"[ERROR] Error inserting data: {e}")
    finally:
        connection.close()
