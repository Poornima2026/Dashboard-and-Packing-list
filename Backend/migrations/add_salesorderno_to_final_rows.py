"""
Migration: Add salesorderno column to packing_list_final_rows table
This column stores the sales order number from packing_list_workorder_items
"""
import sys
import os

# Add parent directory to path to import database module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

def migrate():
    """Add salesorderno column to packing_list_final_rows if it doesn't exist"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()
        
        # Check if column already exists
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = 'packing_list_final_rows'
            AND COLUMN_NAME = 'salesorderno'
        """)
        result = cursor.fetchone()
        column_exists = result.get('count', 0) > 0 if result else False
        
        if column_exists:
            print("✅ Column 'salesorderno' already exists in packing_list_final_rows")
            return True
        
        # Add the column
        print("🔄 Adding 'salesorderno' column to packing_list_final_rows...")
        cursor.execute("""
            ALTER TABLE packing_list_final_rows
            ADD COLUMN salesorderno VARCHAR(100) NULL
            AFTER po_number
        """)
        conn.commit()
        print("✅ Successfully added 'salesorderno' column to packing_list_final_rows")
        return True
        
    except Exception as e:
        print(f"❌ Error adding salesorderno column: {e}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Add salesorderno to packing_list_final_rows")
    print("=" * 60)
    success = migrate()
    if success:
        print("\n✅ Migration completed successfully!")
    else:
        print("\n❌ Migration failed!")
        sys.exit(1)

