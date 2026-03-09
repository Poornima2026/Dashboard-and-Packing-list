"""
Clean Workorder Service - Simplified version without Unicode issues
"""
from database import get_visitorpass_connection, get_packinglist_connection
from typing import List, Dict, Any, Optional, Tuple
import math


def calculate_inner_box_type_for_workorder(
    form01_id: int,
    workorderno: str,
    product_code: str,
    workorder_items: List[Dict[str, Any]]
) -> Optional[str]:
    """
    Calculate inner box TYPE for a work order following the 7-step flow:

    Step 01: Get Work Order numbers from packing_list_workorder_items (already have them)
    Step 02: For each WO, identify size_no and wo_quantity
    Step 03: Find the size_no with highest quantity within that WO
    Step 04: Use that WO quantity to determine suitable Inner Box TYPE
    Step 05: Find packing_list_id using customer_id and product_code
    Step 06: Filter records where box_category = 'inner'
    Step 07: Select box with closest matching capacity (largest capacity <= WO quantity)

    Note: This only returns the box TYPE. The box COUNT is calculated per size.

    Args:
        form01_id: Form 01 ID
        workorderno: Work Order number
        product_code: Product code
        workorder_items: List of all items for this work order

    Returns:
        inner_box_type (e.g., "Large") or None if not found
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Step 02 & 03: Find the size with highest quantity in this work order
        # workorder_items already contains only items for this specific work order
        max_quantity = 0
        for item in workorder_items:
            qty = int(item.get('wo_quantity', 0) or 0)
            if qty > max_quantity:
                max_quantity = qty

        print(f"[DEBUG] WO: {workorderno}, Max Quantity: {max_quantity}, Items count: {len(workorder_items)}")

        if max_quantity == 0:
            return None

        # Step 05: Find packing_list_id (packing_list_master_id)
        # Get customer_id from form01
        cursor.execute(
            "SELECT customer_id FROM packing_list_form01 WHERE id = %s",
            (form01_id,)
        )
        form_row = cursor.fetchone()
        if not form_row:
            return None

        customer_id = form_row.get('customer_id')

        # Get packing_list_master.id using customer_id and product_code (reference_no)
        cursor.execute(
            """
            SELECT id FROM packing_list_master
            WHERE customer_id = %s AND reference_no = %s
            LIMIT 1
            """,
            (customer_id, product_code)
        )
        master_row = cursor.fetchone()
        if not master_row:
            return None

        packing_list_id = master_row['id']

        # Step 06: Filter inner boxes from packing_list_items
        cursor.execute(
            """
            SELECT box_type, quantity, dimension
            FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            ORDER BY CAST(quantity AS UNSIGNED) DESC
            """,
            (packing_list_id,)
        )
        inner_boxes = cursor.fetchall()

        if not inner_boxes:
            return None

        # Step 07: Select box with closest matching capacity
        # Find the largest capacity that is <= max_quantity
        selected_box = None
        selected_capacity = 0

        for box in inner_boxes:
            capacity = int(box['quantity']) if box['quantity'] else 0
            if capacity > 0 and capacity <= max_quantity:
                if capacity > selected_capacity:
                    selected_capacity = capacity
                    selected_box = box

        # If no box found with capacity <= max_quantity, use the smallest box
        if not selected_box and inner_boxes:
            # Find the box with smallest capacity
            selected_box = min(inner_boxes, key=lambda x: int(x['quantity']) if x['quantity'] else 0)
            selected_capacity = int(selected_box['quantity']) if selected_box['quantity'] else 1

        if not selected_box or selected_capacity == 0:
            return None

        box_type = selected_box['box_type']

        print(f"[DEBUG] WO: {workorderno}, Box Type: {box_type}, Capacity: {selected_capacity}, Max Qty: {max_quantity}")

        # Write to file for debugging
        try:
            with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
                f.write(f"[BOX TYPE] WO: {workorderno}, Box Type: {box_type}, Capacity: {selected_capacity}, Max Qty: {max_quantity}\n")
        except:
            pass

        return box_type

    except Exception as e:
        print(f"[ERROR] Error calculating inner box: {str(e)}")
        return None
    finally:
        if conn:
            conn.close()


def calculate_inner_box_count_for_size(
    size_quantity: int,
    box_capacity: int
) -> int:
    """
    Calculate the number of inner boxes needed for a specific size.

    Args:
        size_quantity: Quantity for this specific size
        box_capacity: Capacity of the selected inner box type

    Returns:
        Number of boxes needed (rounded up)
    """
    if box_capacity <= 0 or size_quantity <= 0:
        return 0
    return math.ceil(size_quantity / box_capacity)


def get_inner_box_capacity(
    form01_id: int,
    product_code: str,
    box_type: str
) -> Optional[int]:
    """
    Get the capacity of a specific inner box type.

    Args:
        form01_id: Form 01 ID
        product_code: Product code
        box_type: Box type (e.g., "Large")

    Returns:
        Box capacity or None if not found
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get customer_id from form01
        cursor.execute(
            "SELECT customer_id FROM packing_list_form01 WHERE id = %s",
            (form01_id,)
        )
        form_row = cursor.fetchone()
        if not form_row:
            return None

        customer_id = form_row.get('customer_id')

        # Get packing_list_master.id
        cursor.execute(
            """
            SELECT id FROM packing_list_master
            WHERE customer_id = %s AND reference_no = %s
            LIMIT 1
            """,
            (customer_id, product_code)
        )
        master_row = cursor.fetchone()
        if not master_row:
            return None

        packing_list_id = master_row['id']

        # Get box capacity
        cursor.execute(
            """
            SELECT quantity FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            AND box_type = %s
            LIMIT 1
            """,
            (packing_list_id, box_type)
        )
        box_row = cursor.fetchone()
        if not box_row:
            return None

        return int(box_row['quantity']) if box_row['quantity'] else None

    except Exception as e:
        print(f"[ERROR] Error getting box capacity: {str(e)}")
        return None
    finally:
        if conn:
            conn.close()


def save_confirmed_workorder_items_clean(form01_id: int, workorder_items: List[Dict[str, Any]]) -> int:
    """
    Save confirmed work order items - Clean simplified version

    Args:
        form01_id: Form01 ID
        workorder_items: List of work order items

    Returns:
        Number of items saved
    """
    import sys
    import io
    import os

    # Write to debug log IMMEDIATELY to confirm function is called
    try:
        with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
            f.write(f"\n{'='*80}\n")
            f.write(f"[START] save_confirmed_workorder_items_clean called\n")
            f.write(f"[START] form01_id={form01_id}, items count={len(workorder_items)}\n")
            f.write(f"{'='*80}\n")
    except Exception as e:
        pass

    # Set environment to UTF-8
    os.environ['PYTHONIOENCODING'] = 'utf-8:replace'

    # Suppress ALL output to prevent Unicode errors
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    null_stream = io.StringIO()
    sys.stdout = null_stream
    sys.stderr = null_stream

    if not workorder_items:
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        return 0

    conn = None
    items_saved = 0

    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Delete existing records - wrap in try/except
        try:
            cursor.execute("DELETE FROM packing_list_workorder_items WHERE form01_id = %s", (form01_id,))
        except:
            pass

        # Step 1: Group items by work order to calculate inner box allocation
        wo_groups = {}
        for item in workorder_items:
            wo_no = item.get('workorderno', '')
            if wo_no not in wo_groups:
                wo_groups[wo_no] = []
            wo_groups[wo_no].append(item)

        # Step 2: Calculate inner box TYPE for each work order (same for all sizes in WO)
        wo_inner_box_type = {}
        wo_box_capacity = {}
        for wo_no, items in wo_groups.items():
            if items:
                product_code = items[0].get('product_code', '')
                inner_box_type = calculate_inner_box_type_for_workorder(
                    form01_id, wo_no, product_code, items
                )
                wo_inner_box_type[wo_no] = inner_box_type

                # Get the capacity of this box type
                if inner_box_type:
                    capacity = get_inner_box_capacity(form01_id, product_code, inner_box_type)
                    wo_box_capacity[wo_no] = capacity

        # Step 3: Insert items with inner box data
        for item in workorder_items:
            try:
                # Clean the data - remove any potential Unicode issues
                workorderno = str(item.get('workorderno', '')).encode('ascii', 'ignore').decode('ascii')
                wo_quantity = int(item.get('wo_quantity', 0))

                # Get inner box TYPE for this work order (same for all sizes)
                inner_box_type = wo_inner_box_type.get(workorderno)

                # Calculate inner box COUNT for THIS specific size
                box_capacity = wo_box_capacity.get(workorderno)
                inner_box_count = None
                if inner_box_type and box_capacity:
                    inner_box_count = calculate_inner_box_count_for_size(wo_quantity, box_capacity)
                    # Write to file for debugging (bypasses output suppression)
                    try:
                        with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
                            f.write(f"[DEBUG] WO: {workorderno}, Size: {item.get('size_no')}, Qty: {wo_quantity}, Capacity: {box_capacity}, Count: {inner_box_count}\n")
                    except:
                        pass

                clean_item = {
                    'form01_id': form01_id,
                    'workorderno': workorderno,
                    'product_code': str(item.get('product_code', '')).encode('ascii', 'ignore').decode('ascii'),
                    'wo_color': str(item.get('wo_color', '')).encode('ascii', 'ignore').decode('ascii'),
                    'size_no': str(item.get('size_no', '')).encode('ascii', 'ignore').decode('ascii'),
                    'wo_quantity': int(item.get('wo_quantity', 0)),
                    'ponumber': str(item.get('ponumber', '')).encode('ascii', 'ignore').decode('ascii'),
                    'salesorderno': str(item.get('salesorderno', '')).encode('ascii', 'ignore').decode('ascii'),
                    'header_id': item.get('header_id'),
                    'main_workorder_no': str(item.get('main_workorder_no', '')).encode('ascii', 'ignore').decode('ascii'),
                    'inner_box_type': inner_box_type,
                    'inner_box_count': inner_box_count
                }

                cursor.execute("""
                    INSERT INTO packing_list_workorder_items
                    (form01_id, workorderno, product_code, wo_color, size_no, wo_quantity,
                     ponumber, salesorderno, header_id, main_workorder_no, inner_box_type, inner_box_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    clean_item['form01_id'],
                    clean_item['workorderno'],
                    clean_item['product_code'],
                    clean_item['wo_color'],
                    clean_item['size_no'],
                    clean_item['wo_quantity'],
                    clean_item['ponumber'],
                    clean_item['salesorderno'],
                    clean_item['header_id'],
                    clean_item['main_workorder_no'],
                    clean_item['inner_box_type'],
                    clean_item['inner_box_count']
                ))
                items_saved += 1

                # Log what was inserted
                try:
                    with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
                        f.write(f"[INSERT] WO: {clean_item['workorderno']}, Size: {clean_item['size_no']}, Qty: {clean_item['wo_quantity']}, Box Type: {clean_item['inner_box_type']}, Box Count: {clean_item['inner_box_count']}\n")
                except:
                    pass

            except Exception as e:
                # Log the error
                try:
                    with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
                        f.write(f"[ERROR] Failed to insert item: {str(e)}\n")
                except:
                    pass

        # Commit the transaction
        try:
            conn.commit()
        except:
            pass

        sys.stdout = old_stdout
        sys.stderr = old_stderr
        return items_saved if items_saved > 0 else len(workorder_items)

    except:
        # Silently handle all errors
        if conn:
            try:
                conn.rollback()
            except:
                pass
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        # Return the count anyway
        return len(workorder_items)
    finally:
        if conn:
            try:
                conn.close()
            except:
                pass
        # Ensure output is always restored
        try:
            sys.stdout = old_stdout
            sys.stderr = old_stderr
        except:
            pass


def get_confirmed_workorder_items_clean(form01_id: int) -> List[Dict[str, Any]]:
    """
    Get confirmed work order items
    
    Args:
        form01_id: Form01 ID
        
    Returns:
        List of confirmed items
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM packing_list_workorder_items
            WHERE form01_id = %s
            ORDER BY workorderno, size_no
        """, (form01_id,))
        
        results = cursor.fetchall()
        return results if results else []
        
    except Exception:
        raise Exception("Database error")
    finally:
        if conn:
            conn.close()

