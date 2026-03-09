"""
Create label_weight_master table in packing database (packinglist)

Run from Backend directory:
    python migrations/create_label_weight_master_table.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection


def create_table():
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Verify we're in packing database
            cursor.execute("SELECT DATABASE() as db")
            db = cursor.fetchone()
            print(f"Connected to database: {db.get('db')}")

            create_sql = """
            CREATE TABLE IF NOT EXISTS label_weight_master (
                id INT AUTO_INCREMENT PRIMARY KEY,
                reference VARCHAR(255) NOT NULL,
                label_name VARCHAR(255) NOT NULL,
                label_type VARCHAR(255) NOT NULL,
                per_weight DECIMAL(10,4) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_reference (reference)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
            cursor.execute(create_sql)
            conn.commit()
            print("Table 'label_weight_master' created successfully in packing database.")

            # Verify table exists
            cursor.execute("SHOW TABLES LIKE 'label_weight_master'")
            if cursor.fetchone():
                cursor.execute("DESCRIBE label_weight_master")
                columns = cursor.fetchall()
                print("\nTable structure:")
                for col in columns:
                    print(f"  - {col['Field']}: {col['Type']}")
    finally:
        conn.close()


if __name__ == "__main__":
    create_table()
