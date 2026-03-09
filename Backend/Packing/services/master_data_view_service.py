"""
Service for viewing saved master data from packing_list_master and packing_list_items tables
"""
from database import get_packinglist_connection
from typing import List, Dict, Any, Optional


def get_all_master_data_with_items(
    customer_id: Optional[int] = None,
    reference_no: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Get all master data with their associated items (inner and outer boxes)
    Returns a list of master data records with nested items
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Build query with optional filters
            query = """
                SELECT 
                    plm.id as master_id,
                    plm.customer_id,
                    plm.reference_no,
                    plm.created_at as master_created_at,
                    c.customer_name,
                    pli.id as item_id,
                    pli.box_category,
                    pli.box_type,
                    pli.dimension,
                    pli.sub_box,
                    pli.quantity,
                    pli.weight,
                    pli.created_at as item_created_at
                FROM packing_list_master plm
                LEFT JOIN customers c ON plm.customer_id = c.id
                LEFT JOIN packing_list_items pli ON plm.id = pli.packing_list_id
                WHERE 1=1
            """
            params = []
            
            if customer_id:
                query += " AND plm.customer_id = %s"
                params.append(customer_id)
            
            if reference_no:
                query += " AND plm.reference_no LIKE %s"
                params.append(f"%{reference_no}%")
            
            query += " ORDER BY plm.created_at DESC, plm.id, pli.box_category, pli.box_type"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            # Group items by master_id
            master_data_map = {}
            
            for row in rows:
                master_id = row['master_id']
                
                if master_id not in master_data_map:
                    master_data_map[master_id] = {
                        'master_id': master_id,
                        'customer_id': row['customer_id'],
                        'customer_name': row['customer_name'] or 'Unknown',
                        'reference_no': row['reference_no'],
                        'created_at': row['master_created_at'].isoformat() if row['master_created_at'] else None,
                        'inner_boxes': [],
                        'outer_boxes': []
                    }
                
                # Add item if it exists
                if row['item_id']:
                    item = {
                        'item_id': row['item_id'],
                        'box_type': row['box_type'],
                        'dimension': row['dimension'],
                        'sub_box': row['sub_box'],
                        'quantity': row['quantity'],
                        'weight': float(row['weight']) if row['weight'] else 0.0,
                        'created_at': row['item_created_at'].isoformat() if row['item_created_at'] else None
                    }
                    
                    if row['box_category'] == 'inner':
                        master_data_map[master_id]['inner_boxes'].append(item)
                    elif row['box_category'] == 'outer':
                        master_data_map[master_id]['outer_boxes'].append(item)
            
            return list(master_data_map.values())
    
    finally:
        conn.close()


def get_master_data_summary() -> Dict[str, Any]:
    """
    Get summary statistics of master data
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Count total master records
            cursor.execute("SELECT COUNT(*) as count FROM packing_list_master")
            total_masters = cursor.fetchone()['count']
            
            # Count total items
            cursor.execute("SELECT COUNT(*) as count FROM packing_list_items")
            total_items = cursor.fetchone()['count']
            
            # Count by box category
            cursor.execute("""
                SELECT box_category, COUNT(*) as count 
                FROM packing_list_items 
                GROUP BY box_category
            """)
            category_counts = {row['box_category']: row['count'] for row in cursor.fetchall()}
            
            # Count unique customers
            cursor.execute("""
                SELECT COUNT(DISTINCT customer_id) as count 
                FROM packing_list_master
            """)
            unique_customers = cursor.fetchone()['count']
            
            return {
                'total_masters': total_masters,
                'total_items': total_items,
                'inner_boxes': category_counts.get('inner', 0),
                'outer_boxes': category_counts.get('outer', 0),
                'unique_customers': unique_customers
            }
    
    finally:
        conn.close()


def delete_master_data(master_id: int) -> bool:
    """
    Delete a master data record and all its associated items
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Delete items first (foreign key constraint)
            cursor.execute("DELETE FROM packing_list_items WHERE packing_list_id = %s", (master_id,))
            items_deleted = cursor.rowcount
            
            # Delete master record
            cursor.execute("DELETE FROM packing_list_master WHERE id = %s", (master_id,))
            master_deleted = cursor.rowcount
            
            conn.commit()
            
            print(f"✅ Deleted master_id={master_id}: {items_deleted} items, {master_deleted} master record")
            return master_deleted > 0
    
    except Exception as e:
        conn.rollback()
        print(f"❌ Error deleting master_id={master_id}: {e}")
        raise
    
    finally:
        conn.close()

