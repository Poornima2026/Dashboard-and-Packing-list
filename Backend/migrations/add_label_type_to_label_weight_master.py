"""
Migration: Add label_type column to label_weight_master
Run this if table exists but doesn't have label_type column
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

            cursor.execute("SHOW COLUMNS FROM label_weight_master LIKE 'label_type'")
            if cursor.fetchone():
                print("Column label_type already exists. No migration needed.")
                return

            print("Adding label_type column...")
            cursor.execute("""
                ALTER TABLE label_weight_master
                ADD COLUMN label_type VARCHAR(255) NOT NULL DEFAULT 'General' AFTER label_name
            """)
            conn.commit()
            print("Migration completed successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
