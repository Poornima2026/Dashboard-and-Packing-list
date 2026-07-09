"""
Service for viewing saved master data from packing_list_master and packing_list_items tables
"""
from database import get_packinglist_connection
from typing import List, Dict, Any, Optional


DEPARTMENT_DISPLAY_NAMES = {
    'PFL': 'PFL',
    'HT': 'Heatseal',
    'THERMAL': 'Thermal',
    'RFID': 'RFID',
    'OFFSET': 'Offset',
}


def get_all_master_data_with_items(
    customer_id: Optional[int] = None,
    reference_no: Optional[str] = None,
    department_code: Optional[str] = None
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
                    plm.department_id,
                    plm.department_code,
                    plm.created_at as master_created_at,
                    c.customer_name,
                    d.name as department_name,
                    pli.id as item_id,
                    pli.box_category,
                    pli.box_type,
                    pli.dimension,
                    pli.sub_box,
                    pli.quantity,
                    pli.weight,
                    pli.unit,
                    pli.created_at as item_created_at
                FROM packing_list_master plm
                LEFT JOIN customers c ON plm.customer_id = c.id
                LEFT JOIN departments d ON plm.department_id = d.id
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

            if department_code:
                query += " AND plm.department_code = %s"
                params.append(department_code)
            
            query += " ORDER BY plm.created_at DESC, plm.id, pli.box_category, pli.box_type"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            # Group items by master_id
            master_data_map = {}
            
            for row in rows:
                master_id = row['master_id']
                
                if master_id not in master_data_map:
                    dept_code = row.get('department_code') or ''
                    master_data_map[master_id] = {
                        'master_id': master_id,
                        'customer_id': row['customer_id'],
                        'customer_name': row['customer_name'] or 'Unknown',
                        'reference_no': row['reference_no'],
                        'department_id': row.get('department_id'),
                        'department_code': dept_code,
                        'department_name': row.get('department_name') or DEPARTMENT_DISPLAY_NAMES.get(dept_code, dept_code),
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
                        'unit': row.get('unit'),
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


def _resolve_department_id(cursor, department_code: str) -> Optional[int]:
    cursor.execute("SELECT id FROM departments WHERE code = %s", (department_code,))
    dept_result = cursor.fetchone()
    return dept_result['id'] if dept_result else None


def _insert_master_items(cursor, packing_list_id: int, items: List[Dict[str, Any]]) -> None:
    for item in items:
        item_name_full = item.get('item_name', '')
        quantity = item.get('quantity', 0)
        weight = item.get('weight', 0.00)
        unit = item.get('unit', 'Boxes')

        box_category = None
        box_type = None
        dimension = None
        sub_box = None

        if 'Inner Box' in item_name_full:
            box_category = 'inner'
            box_type = item.get('inner_box_size', '')
            dimension = item.get('inner_box_dimension', '')
            sub_box = item.get('inner_packing_method') or ''
        elif 'Outer Box' in item_name_full:
            box_category = 'outer'
            box_type = item.get('outer_box_type', '')
            dimension = item.get('outer_box_dimension', '')
            sub_box = item.get('outer_box_sub_type', '')

        cursor.execute("""
            INSERT INTO packing_list_items
            (packing_list_id, box_category, box_type, dimension, sub_box,
             quantity, weight, unit)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (packing_list_id, box_category, box_type, dimension, sub_box,
              quantity, weight, unit))


def update_master_data(master_id: int, packing_list_data: Dict[str, Any]) -> bool:
    """Update master record and replace all associated box items."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM packing_list_master WHERE id = %s", (master_id,))
            if not cursor.fetchone():
                return False

            customer_id = packing_list_data.get('customer_id')
            customer_name = packing_list_data.get('customer_name', '')
            reference_no = packing_list_data.get('reference_no', '')
            department = packing_list_data.get('department', 'PFL')
            department_id = _resolve_department_id(cursor, department)

            cursor.execute("""
                UPDATE packing_list_master
                SET customer_id = %s,
                    customer_name = %s,
                    reference_no = %s,
                    department_id = %s,
                    department_code = %s
                WHERE id = %s
            """, (customer_id, customer_name, reference_no, department_id, department, master_id))

            cursor.execute("DELETE FROM packing_list_items WHERE packing_list_id = %s", (master_id,))
            _insert_master_items(cursor, master_id, packing_list_data.get('items', []))

            conn.commit()
            return True
    except Exception:
        conn.rollback()
        raise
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

