"""
Migration: Add outer box and CTN columns to packing_list_workorder_items

This migration adds:
- ctn_no: CTN (carton) number
- dimension_l: Outer box length
- dimension_w: Outer box width  
- dimension_h: Outer box height
- outer_box_type: Outer box type name
"""
import sys
sys.path.insert(0, '.')

from database import get_packinglist_connection

def run_migration():
    conn = get_packinglist_connection()
    try:
        cursor = conn.cursor()
        
        print("=" * 80)
        print("MIGRATION: Add outer box and CTN columns to packing_list_workorder_items")
        print("=" * 80)
        
        # Check if columns already exist
        cursor.execute("DESCRIBE packing_list_workorder_items")
        existing_columns = [col['Field'] for col in cursor.fetchall()]
        
        columns_to_add = {
            'ctn_no': 'INT(11) NULL DEFAULT NULL COMMENT "CTN (Carton) number"',
            'dimension_l': 'DECIMAL(10,2) NULL DEFAULT NULL COMMENT "Outer box length"',
            'dimension_w': 'DECIMAL(10,2) NULL DEFAULT NULL COMMENT "Outer box width"',
            'dimension_h': 'DECIMAL(10,2) NULL DEFAULT NULL COMMENT "Outer box height"',
            'outer_box_type': 'VARCHAR(50) NULL DEFAULT NULL COMMENT "Outer box type name"'
        }
        
        for col_name, col_definition in columns_to_add.items():
            if col_name in existing_columns:
                print(f"⚠️  Column '{col_name}' already exists - SKIPPING")
            else:
                sql = f"ALTER TABLE packing_list_workorder_items ADD COLUMN {col_name} {col_definition}"
                print(f"✅ Adding column '{col_name}'...")
                cursor.execute(sql)
                print(f"   SQL: {sql}")
        
        # Add index on ctn_no for faster queries
        if 'ctn_no' not in existing_columns:
            print(f"✅ Adding index on 'ctn_no'...")
            cursor.execute("ALTER TABLE packing_list_workorder_items ADD INDEX idx_ctn_no (ctn_no)")
        
        conn.commit()
        print("\n" + "=" * 80)
        print("✅ MIGRATION COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        
        # Show updated schema
        cursor.execute("DESCRIBE packing_list_workorder_items")
        cols = cursor.fetchall()
        print("\n📋 Updated table schema:")
        print("-" * 80)
        for col in cols:
            print(f"  {col['Field']:30} {col['Type']:20} NULL:{col['Null']:3}")
        
    except Exception as e:
        conn.rollback()
        print(f"\n❌ MIGRATION FAILED: {str(e)}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    run_migration()

