"""
Complete backfill: Update salesorderno in packing_list_final_rows
First from packing_list_workorder_items, then from visitorpass database
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection, get_visitorpass_connection

def backfill_from_workorder_items():
    """Update from packing_list_workorder_items"""
    conn = get_packinglist_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE packing_list_final_rows fr
        INNER JOIN packing_list_workorder_items wi
            ON fr.workorderno = wi.workorderno
            AND fr.form01_id = wi.form01_id
        SET fr.salesorderno = wi.salesorderno
        WHERE fr.salesorderno IS NULL
            AND wi.salesorderno IS NOT NULL
    """)
    
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    return updated

def backfill_from_visitorpass():
    """Update from visitorpass database for remaining NULL values"""
    packing_conn = get_packinglist_connection()
    packing_cursor = packing_conn.cursor()
    
    # Get all rows with NULL salesorderno
    packing_cursor.execute("""
        SELECT DISTINCT fr.id, fr.workorderno
        FROM packing_list_final_rows fr
        WHERE fr.salesorderno IS NULL
        LIMIT 100
    """)
    null_rows = packing_cursor.fetchall()
    
    if not null_rows:
        packing_conn.close()
        return 0
    
    # Get workorder numbers
    workorders = [row.get('workorderno') for row in null_rows if row.get('workorderno')]
    if not workorders:
        packing_conn.close()
        return 0
    
    # Fetch from visitorpass
    visitor_conn = get_visitorpass_connection()
    visitor_cursor = visitor_conn.cursor()
    
    placeholders = ', '.join(['%s'] * len(workorders))
    visitor_cursor.execute(f"""
        SELECT DISTINCT h.workorderno, h.salesorderno
        FROM workorderheaders h
        WHERE h.deleted_at IS NULL
        AND h.workorderno IN ({placeholders})
        AND h.salesorderno IS NOT NULL
    """, tuple(workorders))
    
    visitor_results = visitor_cursor.fetchall()
    visitor_conn.close()
    
    # Create mapping
    salesorderno_map = {}
    for result in visitor_results:
        wo = result.get('workorderno')
        so = result.get('salesorderno')
        if wo and so:
            salesorderno_map[wo] = so
    
    # Update packing_list_final_rows
    updated = 0
    for wo, so in salesorderno_map.items():
        packing_cursor.execute("""
            UPDATE packing_list_final_rows
            SET salesorderno = %s
            WHERE workorderno = %s
            AND salesorderno IS NULL
        """, (so, wo))
        updated += packing_cursor.rowcount
    
    packing_conn.commit()
    packing_conn.close()
    return updated

def main():
    print("=" * 60)
    print("Complete Backfill: salesorderno")
    print("=" * 60)
    
    # Step 1: From packing_list_workorder_items
    print("\n[1/2] Updating from packing_list_workorder_items...")
    updated1 = backfill_from_workorder_items()
    print(f"✅ Updated {updated1} rows from packing_list_workorder_items")
    
    # Step 2: From visitorpass database
    print("\n[2/2] Updating from visitorpass database...")
    updated2 = backfill_from_visitorpass()
    print(f"✅ Updated {updated2} rows from visitorpass database")
    
    # Check remaining
    conn = get_packinglist_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) as count
        FROM packing_list_final_rows
        WHERE salesorderno IS NULL
    """)
    result = cursor.fetchone()
    remaining = result.get('count', 0) if result else 0
    conn.close()
    
    print(f"\n{'='*60}")
    print(f"Total updated: {updated1 + updated2} rows")
    if remaining > 0:
        print(f"⚠️  {remaining} rows still have NULL salesorderno")
        print("   These workorders may not have salesorderno in either database")
    else:
        print("✅ All rows now have salesorderno!")
    print("=" * 60)

if __name__ == "__main__":
    main()

