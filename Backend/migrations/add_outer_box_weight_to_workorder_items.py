"""
Migration: Add outer_box_weight column to packing_list_workorder_items table

This column will store the weight of the outer box for each work order item.
It will be populated during CTN allocation when the outer box is selected.
"""

import sys
import os

# Add parent directory to path to import database module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

def add_outer_box_weight_column():
    """Add outer_box_weight column to packing_list_workorder_items table"""
    
    conn = get_packinglist_connection()
    
    try:
        cursor = conn.cursor()
        
        print("=" * 80)
        print("MIGRATION: Add outer_box_weight to packing_list_workorder_items")
        print("=" * 80)
        
        # Add outer_box_weight column
        print("\n📝 Adding outer_box_weight column to packing_list_workorder_items...")
        cursor.execute("""
            ALTER TABLE packing_list_workorder_items
            ADD COLUMN outer_box_weight DECIMAL(10,2) NULL
            AFTER outer_box_type,
            ADD INDEX idx_outer_box_weight (outer_box_weight)
        """)
        
        conn.commit()
        print("✅ Successfully added outer_box_weight column with index")
        
        print("\n" + "=" * 80)
        print("Migration completed successfully!")
        print("=" * 80)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    add_outer_box_weight_column()

