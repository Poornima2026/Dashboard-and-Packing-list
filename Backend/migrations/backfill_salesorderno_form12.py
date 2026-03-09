"""
Backfill salesorderno for form01_id = 12
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_packinglist_connection

conn = get_packinglist_connection()
cursor = conn.cursor()

print("=" * 60)
print("Backfilling salesorderno for form01_id = 12")
print("=" * 60)

# Update salesorderno for form01_id = 12
cursor.execute("""
    UPDATE packing_list_final_rows fr
    INNER JOIN packing_list_workorder_items wi
        ON fr.workorderno = wi.workorderno
        AND fr.form01_id = wi.form01_id
    SET fr.salesorderno = wi.salesorderno
    WHERE fr.form01_id = 12
        AND fr.salesorderno IS NULL
        AND wi.salesorderno IS NOT NULL
""")

updated = cursor.rowcount
conn.commit()

print(f"✅ Updated {updated} rows for form01_id = 12")

# Check remaining NULL
cursor.execute("""
    SELECT COUNT(*) as count
    FROM packing_list_final_rows
    WHERE form01_id = 12 AND salesorderno IS NULL
""")
result = cursor.fetchone()
remaining = result.get('count', 0) if result else 0

if remaining > 0:
    print(f"⚠️  {remaining} rows still NULL - checking packing_list_workorder_items...")
    cursor.execute("""
        SELECT DISTINCT workorderno, salesorderno
        FROM packing_list_workorder_items
        WHERE form01_id = 12
        LIMIT 5
    """)
    samples = cursor.fetchall()
    for s in samples:
        print(f"   {s.get('workorderno')}: {s.get('salesorderno')}")
else:
    print("✅ All rows updated!")

conn.close()

