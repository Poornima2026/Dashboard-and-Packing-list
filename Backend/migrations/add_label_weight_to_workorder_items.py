"""
Migration: Add label_weight column to packing_list_workorder_items table

This column stores the label weight (per weight) for each work order item,
typically looked up from label_weight_master based on the selected item_type.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_packinglist_connection


def add_label_weight_column():
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Check if column already exists
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = 'packing_list_workorder_items'
                AND COLUMN_NAME = 'label_weight'
            """)
            result = cursor.fetchone()

            if result['count'] > 0:
                print("[OK] label_weight column already exists")
                return

            # Add label_weight column
            print("Adding label_weight column to packing_list_workorder_items...")
            cursor.execute("""
                ALTER TABLE packing_list_workorder_items
                ADD COLUMN label_weight DECIMAL(10,4) NULL
            """)
            conn.commit()
            print("[OK] Successfully added label_weight column")

    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Add label_weight column to packing_list_workorder_items")
    print("=" * 60)
    add_label_weight_column()
    print("\n[OK] Migration completed successfully!")
