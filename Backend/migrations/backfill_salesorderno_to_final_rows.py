"""
Migration: Backfill salesorderno in packing_list_final_rows from packing_list_workorder_items
This updates existing rows that have NULL salesorderno
"""
import sys
import os

# Add parent directory to path to import database module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

def backfill_salesorderno():
    """Update salesorderno in packing_list_final_rows from packing_list_workorder_items"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()
        
        # Check how many rows need updating
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM packing_list_final_rows
            WHERE salesorderno IS NULL
        """)
        result = cursor.fetchone()
        rows_to_update = result.get('count', 0) if result else 0
        
        if rows_to_update == 0:
            print("✅ All rows already have salesorderno")
            return True
        
        print(f"🔄 Found {rows_to_update} rows with NULL salesorderno")
        print("   Updating from packing_list_workorder_items...")
        
        # Update salesorderno by matching workorderno
        cursor.execute("""
            UPDATE packing_list_final_rows fr
            INNER JOIN packing_list_workorder_items wi
                ON fr.workorderno = wi.workorderno
                AND fr.form01_id = wi.form01_id
            SET fr.salesorderno = wi.salesorderno
            WHERE fr.salesorderno IS NULL
                AND wi.salesorderno IS NOT NULL
        """)
        
        updated_count = cursor.rowcount
        conn.commit()
        
        print(f"✅ Successfully updated {updated_count} rows with salesorderno")
        
        # Check remaining NULL values
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM packing_list_final_rows
            WHERE salesorderno IS NULL
        """)
        result = cursor.fetchone()
        remaining_null = result.get('count', 0) if result else 0
        
        if remaining_null > 0:
            print(f"⚠️  {remaining_null} rows still have NULL salesorderno")
            print("   This may be because:")
            print("   - No matching workorder in packing_list_workorder_items")
            print("   - The workorder has NULL salesorderno in packing_list_workorder_items")
        else:
            print("✅ All rows now have salesorderno populated!")
        
        return True
        
    except Exception as e:
        print(f"❌ Error backfilling salesorderno: {e}")
        import traceback
        print(traceback.format_exc())
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("=" * 60)
    print("Migration: Backfill salesorderno in packing_list_final_rows")
    print("=" * 60)
    success = backfill_salesorderno()
    if success:
        print("\n✅ Backfill completed!")
    else:
        print("\n❌ Backfill failed!")
        sys.exit(1)

