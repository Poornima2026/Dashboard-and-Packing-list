"""
Test database connections - run from Backend directory:
    python check_db_connection.py
"""
import os
import sys

# Load .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DB_HOST = os.getenv('DB_HOST', '192.168.2.18')
DB_USER = os.getenv('DB_USER', 'report_user')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'Report@123')
DB_PACKINGLIST_NAME = os.getenv('DB_PACKINGLIST_NAME', 'packinglist')

def test_packing_connection():
    """Test connection to packinglist database"""
    try:
        import pymysql.cursors
        conn = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_PACKINGLIST_NAME,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=5
        )
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) as count FROM customers")
            result = cursor.fetchone()
            print(f"  Customers table: {result['count']} rows")
            cursor.execute("SELECT COUNT(*) as count FROM label_weight_master")
            result = cursor.fetchone()
            print(f"  label_weight_master table: {result['count']} rows")
        conn.close()
        return True
    except Exception as e:
        print(f"  ERROR: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("Database Connection Test")
    print("=" * 50)
    print(f"Host: {DB_HOST}")
    print(f"User: {DB_USER}")
    print(f"Database: {DB_PACKINGLIST_NAME}")
    print()

    print("Testing packinglist connection...")
    if test_packing_connection():
        print("  SUCCESS: Connected to packinglist database")
    else:
        print("  FAILED: Could not connect")
        print()
        print("For local MySQL (phpMyAdmin on localhost), try:")
        print("  DB_HOST=127.0.0.1  (or localhost)")
        print()
        print("Add to Backend/.env:")
        print("  DB_HOST=127.0.0.1")
        sys.exit(1)

    print()
    print("All connections OK.")
