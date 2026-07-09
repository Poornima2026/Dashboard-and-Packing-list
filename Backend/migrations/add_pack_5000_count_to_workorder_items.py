"""
Migration: Add pack_5000_count column to packing_list_workorder_items

Optional column — filled only for Heatseal roll records:
  pack_5000_count = CEIL(inner_roll_count / 10)
  (5000-label pack units for CTN sizing)

Placed after inner_box_count. NULL for all other departments/processes.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_packinglist_connection


def add_pack_5000_count_column():
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'packing_list_workorder_items'
                  AND COLUMN_NAME = 'pack_5000_count'
            """)
            result = cursor.fetchone()

            if result['count'] > 0:
                print("[OK] pack_5000_count column already exists")
                return

            print("Adding pack_5000_count column after inner_box_count...")
            cursor.execute("""
                ALTER TABLE packing_list_workorder_items
                ADD COLUMN pack_5000_count INT NULL DEFAULT NULL
                COMMENT 'Heatseal roll: 5000-pack unit count (CEIL(rolls/10))'
                AFTER inner_box_count
            """)
            conn.commit()
            print("[OK] Successfully added pack_5000_count column")

    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Add pack_5000_count to packing_list_workorder_items")
    print("=" * 60)
    add_pack_5000_count_column()
    print("\n[OK] Migration completed successfully!")
