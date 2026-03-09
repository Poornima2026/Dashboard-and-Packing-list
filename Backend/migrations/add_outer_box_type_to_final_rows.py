"""
Migration: Add outer_box_type column to packing_list_final_rows table
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

def add_outer_box_type_column():
    """Add outer_box_type column to packing_list_final_rows table"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Check if column already exists
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = 'packing_list_final_rows'
                AND COLUMN_NAME = 'outer_box_type'
            """)
            result = cursor.fetchone()
            
            if result['count'] > 0:
                print("✅ Column 'outer_box_type' already exists in packing_list_final_rows")
                return
            
            # Add the column
            print("📝 Adding outer_box_type column to packing_list_final_rows...")
            cursor.execute("""
                ALTER TABLE packing_list_final_rows
                ADD COLUMN outer_box_type VARCHAR(50) NULL
                AFTER dimension_h
            """)
            conn.commit()
            print("✅ Successfully added outer_box_type column")
            
    except Exception as e:
        conn.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("="*80)
    print("MIGRATION: Add outer_box_type to packing_list_final_rows")
    print("="*80)
    add_outer_box_type_column()
    print("="*80)

