"""
Migration: Update label_weight_master table to new schema
Columns: reference, label_name, per_weight, created_at

Run this if you have the old schema (label_type, weight_per_unit, unit, description)
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection


def migrate():
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SHOW TABLES LIKE 'label_weight_master'")
            if not cursor.fetchone():
                print("Table label_weight_master does not exist. No migration needed.")
                return

            cursor.execute("SHOW COLUMNS FROM label_weight_master LIKE 'reference'")
            if cursor.fetchone():
                print("Table already has new schema. No migration needed.")
                return

            print("Migrating label_weight_master to new schema...")
            cursor.execute("DROP TABLE IF EXISTS label_weight_master")
            conn.commit()

            create_sql = """
            CREATE TABLE label_weight_master (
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
            print("Migration completed successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
