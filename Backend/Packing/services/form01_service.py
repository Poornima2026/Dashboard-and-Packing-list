from database import get_packinglist_connection
from typing import List, Dict, Optional, Any

def check_workorder_completion_status(form01_id: int) -> Dict[str, Any]:
    """
    Check if work orders for a Form 01 are completed.
    Returns completion status and details.
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get all work order numbers for this form01_id
        cursor.execute("""
            SELECT workorder_no
            FROM work_order_numbers
            WHERE form01_id = %s
        """, (form01_id,))

        workorder_rows = cursor.fetchall()

        if not workorder_rows:
            return {
                "completed": False,
                "workorder_numbers": [],
                "message": "No work order numbers found for this Form 01"
            }

        workorder_numbers = [row['workorder_no'] for row in workorder_rows]

        # Check if there are any final rows (completed work orders) for this form01_id
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM packing_list_final_rows
            WHERE form01_id = %s
        """, (form01_id,))

        final_rows_result = cursor.fetchone()
        final_rows_count = final_rows_result['count'] if final_rows_result else 0

        # If there are final rows, work orders are completed
        completed = final_rows_count > 0

        return {
            "completed": completed,
            "workorder_numbers": workorder_numbers,
            "final_rows_count": final_rows_count,
            "message": "Work orders completed" if completed else "Work orders not completed"
        }

    except Exception as e:
        raise Exception(f"Error checking work order completion status: {str(e)}")
    finally:
        if conn:
            conn.close()

def create_form01(form_data: Dict) -> int:
    """Create a new Form 01 packing list entry"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Extract form data
        customer_id = form_data.get('customer_id')
        customer_name = form_data.get('customer_name', '')
        # customer_address is not saved to DB anymore (only customer_id is saved)
        # but it's still passed from frontend for display purposes
        e_number = form_data.get('e_number')
        workorder_numbers = form_data.get('workorder_numbers', [])  # Array of work order numbers
        date_value = form_data.get('date')
        shipping_mode = form_data.get('shipping_mode')
        vessel_date = form_data.get('vessel_date')
        vessel_name = form_data.get('vessel_name')
        delivery_terms = form_data.get('delivery_terms')
        payment_terms = form_data.get('payment_terms')
        created_by = form_data.get('created_by', 'system')

        # Insert into packing_list_form01 (customer_address removed - using customer_id instead)
        cursor.execute("""
            INSERT INTO packing_list_form01
            (customer_id, customer_name,
             e_number, date, shipping_mode, vessel_date, vessel_name,
             delivery_terms, payment_terms, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (customer_id, customer_name,
              e_number, date_value, shipping_mode, vessel_date, vessel_name,
              delivery_terms, payment_terms, created_by))

        form01_id = cursor.lastrowid

        # Insert work order numbers into work_order_numbers table
        for wo_number in workorder_numbers:
            if wo_number:  # Only insert non-empty work order numbers
                cursor.execute("""
                    INSERT INTO work_order_numbers
                    (form01_id, workorder_no)
                    VALUES (%s, %s)
                """, (form01_id, wo_number))

        # Insert items if any (optional - Form 01 typically doesn't have items)
        # Items come from work orders, not from Form 01 itself
        items = form_data.get('items', [])
        if items:
            try:
                for item in items:
                    cursor.execute("""
                        INSERT INTO packing_list_form01_items
                        (form01_id, item_name, quantity, unit, description)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (form01_id, item.get('item_name', ''), item.get('quantity', 0),
                          item.get('unit', 'Pcs'), item.get('description')))
            except Exception as e:
                # Table may not exist or have different schema - that's OK
                print(f"Warning: Could not insert items: {e}")

        conn.commit()
        return form01_id

    except Exception as e:
        if conn:
            conn.rollback()
        raise Exception(f"Error creating Form 01: {str(e)}")
    finally:
        if conn:
            conn.close()

def get_all_form01() -> List[Dict[str, Any]]:
    """
    Get all Form 01 entries with status information.
    Status rules (can show both when both apply):
    - CS Pending: E number or date missing
    - Production Pending: no work order items OR CTN not fully allocated
    - Both: E number/date missing AND CTN not fully allocated
    - Complete: E number + date filled AND all work orders have CTN numbers
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                f.*,
                COALESCE(fr.final_rows_count, 0) AS final_rows_count,
                COALESCE(ctn.ctn_allocated_count, 0) AS ctn_allocated_count,
                COALESCE(ctn.wo_items_count, 0) AS wo_items_count,
                (f.e_number IS NULL OR f.e_number = '' OR f.date IS NULL) AS cs_pending,
                (COALESCE(ctn.wo_items_count, 0) = 0
                 OR COALESCE(ctn.ctn_allocated_count, 0) < COALESCE(ctn.wo_items_count, 0)) AS production_pending
            FROM packing_list_form01 f
            LEFT JOIN (
                SELECT form01_id, COUNT(*) AS final_rows_count
                FROM packing_list_final_rows
                GROUP BY form01_id
            ) fr ON fr.form01_id = f.id
            LEFT JOIN (
                SELECT form01_id,
                    COUNT(*) AS wo_items_count,
                    SUM(CASE WHEN ctn_no IS NOT NULL THEN 1 ELSE 0 END) AS ctn_allocated_count
                FROM packing_list_workorder_items
                GROUP BY form01_id
            ) ctn ON ctn.form01_id = f.id
            ORDER BY f.created_at DESC
        """)

        results = cursor.fetchall()
        if not results:
            return []

        # Build combined status from flags
        for row in results:
            cs_pending = bool(row.get('cs_pending'))
            production_pending = bool(row.get('production_pending'))
            if cs_pending and production_pending:
                row['status'] = 'CS Pending, Production Pending'
            elif cs_pending:
                row['status'] = 'CS Pending'
            elif production_pending:
                row['status'] = 'Production Pending'
            else:
                row['status'] = 'Complete'
            # Remove raw flags from response
            row.pop('cs_pending', None)
            row.pop('production_pending', None)

        return results

    except Exception as e:
        raise Exception(f"Error fetching Form 01 entries: {str(e)}")
    finally:
        if conn:
            conn.close()

def update_form01(form01_id: int, update_data: Dict) -> bool:
    """Update Form 01 entry (e_number, date, etc.)"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Build dynamic update query
        allowed_fields = [
            'customer_id', 'customer_name', 'e_number', 'date', 'shipping_mode',
            'vessel_date', 'vessel_name', 'delivery_terms', 'payment_terms'
        ]
        updates = []
        values = []
        for field in allowed_fields:
            if field in update_data and update_data[field] is not None:
                updates.append(f"{field} = %s")
                values.append(update_data[field])

        if not updates:
            return True  # Nothing to update

        values.append(form01_id)
        cursor.execute(
            f"UPDATE packing_list_form01 SET {', '.join(updates)} WHERE id = %s",
            values
        )
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        if conn:
            conn.rollback()
        raise Exception(f"Error updating Form 01: {str(e)}")
    finally:
        if conn:
            conn.close()

def delete_form01_completely(form01_id: int) -> Dict[str, int]:
    """Delete a Form 01 entry and all related data across every dependent table.

    Order matters because child tables reference form01_id; the parent row in
    packing_list_form01 is removed last. The whole sequence runs inside one
    transaction so any failure rolls back every prior delete.
    """
    deletions = {
        'packing_list_final_rows': 0,
        'packing_list_workorder_items': 0,
        'packing_list_form01_items': 0,
        'work_order_numbers': 0,
        'packing_list_form01': 0,
    }
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM packing_list_final_rows WHERE form01_id = %s", (form01_id,))
        deletions['packing_list_final_rows'] = cursor.rowcount

        cursor.execute("DELETE FROM packing_list_workorder_items WHERE form01_id = %s", (form01_id,))
        deletions['packing_list_workorder_items'] = cursor.rowcount

        # packing_list_form01_items is optional - swallow missing-table errors only
        try:
            cursor.execute("DELETE FROM packing_list_form01_items WHERE form01_id = %s", (form01_id,))
            deletions['packing_list_form01_items'] = cursor.rowcount
        except Exception as items_err:
            print(f"[WARN] Skipping packing_list_form01_items delete: {items_err}")

        cursor.execute("DELETE FROM work_order_numbers WHERE form01_id = %s", (form01_id,))
        deletions['work_order_numbers'] = cursor.rowcount

        cursor.execute("DELETE FROM packing_list_form01 WHERE id = %s", (form01_id,))
        deletions['packing_list_form01'] = cursor.rowcount

        conn.commit()
        return deletions
    except Exception as e:
        if conn:
            conn.rollback()
        raise Exception(f"Error deleting Form 01 #{form01_id}: {str(e)}")
    finally:
        if conn:
            conn.close()


def get_form01_by_id(form01_id: int) -> Optional[Dict[str, Any]]:
    """Get a specific Form 01 entry by ID with its items and work order numbers"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get form data
        cursor.execute("""
            SELECT * FROM packing_list_form01
            WHERE id = %s
        """, (form01_id,))

        form_data = cursor.fetchone()
        if not form_data:
            return None

        # Get work order numbers
        cursor.execute("""
            SELECT workorder_no FROM work_order_numbers
            WHERE form01_id = %s
            ORDER BY id
        """, (form01_id,))

        workorder_results = cursor.fetchall()
        form_data['workorder_numbers'] = [row['workorder_no'] for row in workorder_results] if workorder_results else []

        # Get items (optional - may not be used in Form 01)
        # Form 01 typically doesn't have items - items come from work orders
        form_data['items'] = []
        try:
            cursor.execute("""
                SELECT * FROM packing_list_form01_items
                WHERE form01_id = %s
            """, (form01_id,))
            items = cursor.fetchall()
            form_data['items'] = items if items else []
        except Exception:
            # Table may not exist or have different schema - that's OK
            form_data['items'] = []

        return form_data

    except Exception as e:
        raise Exception(f"Error fetching Form 01 by ID: {str(e)}")
    finally:
        if conn:
            conn.close()

# Customer Address functions
def create_customer_address(address_data: Dict) -> int:
    """Create a new customer address"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO customer_addresses
            (customer_id, address, city, country, postal_code, is_default)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (address_data.get('customer_id'), address_data.get('address', ''),
              address_data.get('city'), address_data.get('country'),
              address_data.get('postal_code'), address_data.get('is_default', False)))

        address_id = cursor.lastrowid
        conn.commit()
        return address_id

    except Exception as e:
        if conn:
            conn.rollback()
        raise Exception(f"Error creating customer address: {str(e)}")
    finally:
        if conn:
            conn.close()

def get_customer_addresses(customer_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Get customer addresses, optionally filtered by customer_id"""
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        if customer_id:
            cursor.execute("""
                SELECT * FROM customer_addresses
                WHERE customer_id = %s
                ORDER BY is_default DESC, created_at DESC
            """, (customer_id,))
        else:
            cursor.execute("""
                SELECT * FROM customer_addresses
                ORDER BY created_at DESC
            """)

        results = cursor.fetchall()
        return results if results else []

    except Exception as e:
        raise Exception(f"Error fetching customer addresses: {str(e)}")
    finally:
        if conn:
            conn.close()

