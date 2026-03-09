"""
Migration: Add packing_list_master_id column to packing_list_workorder_items table

This creates a direct link between work order items and their packing list master record,
making it easier to fetch outer box weights and other packing list details.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

def add_packing_list_master_id_column():
    """Add packing_list_master_id column to packing_list_workorder_items table"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Check if column already exists
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = 'packing_list_workorder_items'
                AND COLUMN_NAME = 'packing_list_master_id'
            """)
            result = cursor.fetchone()
            
            if result['count'] > 0:
                print("✅ Column 'packing_list_master_id' already exists in packing_list_workorder_items")
                return
            
            # Add the column
            print("📝 Adding packing_list_master_id column to packing_list_workorder_items...")
            cursor.execute("""
                ALTER TABLE packing_list_workorder_items
                ADD COLUMN packing_list_master_id INT(11) NULL
                AFTER form01_id,
                ADD INDEX idx_packing_list_master_id (packing_list_master_id)
            """)
            conn.commit()
            print("✅ Successfully added packing_list_master_id column with index")
            
            # Now populate the column with data from form01 -> packing_list_id
            print("\n📝 Populating packing_list_master_id from existing form01 records...")
            cursor.execute("""
                UPDATE packing_list_workorder_items pwi
                JOIN packing_list_form01 pf ON pwi.form01_id = pf.id
                SET pwi.packing_list_master_id = pf.packing_list_id
                WHERE pf.packing_list_id IS NOT NULL
            """)
            rows_updated = cursor.rowcount
            conn.commit()
            print(f"✅ Updated {rows_updated} rows with packing_list_master_id")
            
    except Exception as e:
        conn.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("="*80)
    print("MIGRATION: Add packing_list_master_id to packing_list_workorder_items")
    print("="*80)
    add_packing_list_master_id_column()
    print("="*80)
    print("\n✅ Migration completed successfully!")
    print("\nNext steps:")
    print("1. Update workorder_service.py to populate this field when inserting items")
    print("2. Update queries to use packing_list_master_id for faster lookups")
    print("="*80)

