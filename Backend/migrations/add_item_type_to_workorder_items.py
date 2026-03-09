"""
Migration: Add item_type column to packing_list_workorder_items table
This column stores the selected item type for each work order item
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import get_packinglist_connection

def add_item_type_column():
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Check if column already exists
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = 'packing_list_workorder_items'
                AND COLUMN_NAME = 'item_type'
            """)
            result = cursor.fetchone()
            
            if result['count'] > 0:
                print("✅ item_type column already exists")
                return
            
            # Add item_type column
            print("Adding item_type column to packing_list_workorder_items...")
            cursor.execute("""
                ALTER TABLE packing_list_workorder_items
                ADD COLUMN item_type VARCHAR(255) NULL
                AFTER wo_color
            """)
            conn.commit()
            print("✅ Successfully added item_type column")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Add item_type column to packing_list_workorder_items")
    print("=" * 60)
    add_item_type_column()
    print("\n✅ Migration completed successfully!")

