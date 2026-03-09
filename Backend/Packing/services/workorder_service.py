from database import get_visitorpass_connection, get_packinglist_connection
from typing import List, Dict, Any, Tuple, Optional
import math
from collections import defaultdict


def _safe_print(*args, **kwargs) -> None:
    # Temporarily disable all print statements to avoid Unicode encoding errors
    pass


# Override module-level print to avoid Windows console encoding errors.
print = _safe_print

def get_workorder_details(workorder_numbers: List[str]) -> List[Dict[str, Any]]:
    """
    Fetch work order details from visitorpass database
    
    Args:
        workorder_numbers: List of work order numbers to fetch
        
    Returns:
        List of dictionaries containing work order details
    """
    if not workorder_numbers:
        return []
    
    conn = None
    try:
        conn = get_visitorpass_connection()
        cursor = conn.cursor()
        
        # Create placeholders for the IN clause
        placeholders = ', '.join(['%s'] * len(workorder_numbers))
        
        # main_workorder_no: Work orders with SAME main_workorder_no = "same-as" set (packed together)
        query = f"""
            SELECT 
                h.workorderno,
                h.id AS header_id,
                h.main_workorder_no,
                h.ponumber,
                h.salesorderno,
                h.product_code,
                h.wo_color,
                l.size_no,
                l.wo_quantity
            FROM workorderheaders h
            JOIN workorderlines l 
                ON h.id = l.workorderheaders_id
            WHERE h.deleted_at IS NULL
            AND h.workorderno IN ({placeholders})
            ORDER BY h.workorderno, l.size_no
        """
        
        cursor.execute(query, workorder_numbers)
        results = cursor.fetchall()
        
        return results if results else []
        
    except Exception as e:
        # Safely encode error message to avoid Unicode encoding issues
        error_msg = str(e).encode('ascii', 'replace').decode('ascii')
        raise Exception(f"Error fetching work order details: {error_msg}")
    finally:
        if conn:
            conn.close()


def get_workorder_summary(workorder_numbers: List[str]) -> Dict[str, Any]:
    """
    Get summary of work orders grouped by work order number
    
    Args:
        workorder_numbers: List of work order numbers
        
    Returns:
        Dictionary with work order summaries
    """
    details = get_workorder_details(workorder_numbers)
    
    # Group by work order number
    summary = {}
    for item in details:
        wo_no = item['workorderno']
        if wo_no not in summary:
            summary[wo_no] = {
                'workorderno': wo_no,
                'header_id': item['header_id'],
                'ponumber': item['ponumber'],
                'salesorderno': item['salesorderno'],
                'product_code': item['product_code'],
                'wo_color': item['wo_color'],
                'sizes': [],
                'total_quantity': 0
            }
        
        summary[wo_no]['sizes'].append({
            'size_no': item['size_no'],
            'wo_quantity': item['wo_quantity']
        })
        summary[wo_no]['total_quantity'] += item['wo_quantity'] or 0
    
    return {
        'work_orders': list(summary.values()),
        'total_work_orders': len(summary),
        'total_items': len(details)
    }


def _normalize_reference(ref: str) -> str:
    """Normalize reference string for comparison"""
    return (ref or '').strip().upper()


def calculate_inner_box_count_for_type(
    form01_id: int,
    product_code: str,
    wo_quantity: int,
    box_type: str
) -> Optional[int]:
    """
    Calculate inner box count for a specific box type

    Args:
        form01_id: Form 01 ID
        product_code: Product code (reference)
        wo_quantity: Work order quantity
        box_type: The box type to use (e.g., "Kandy", "Large")

    Returns:
        Number of boxes needed, or None if box type not found
    """
    # Ensure wo_quantity is an integer
    try:
        wo_quantity = int(wo_quantity) if wo_quantity else 0
    except (ValueError, TypeError):
        wo_quantity = 0

    if not product_code or not wo_quantity or wo_quantity <= 0 or not box_type:
        return None

    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get customer_id from form01
        cursor.execute("""
            SELECT customer_id
            FROM packing_list_form01
            WHERE id = %s
        """, (form01_id,))

        form01_result = cursor.fetchone()
        if not form01_result or not form01_result.get('customer_id'):
            return None

        customer_id = form01_result['customer_id']
        normalized_ref = _normalize_reference(product_code)

        # Find packing_list_master record
        cursor.execute("""
            SELECT id
            FROM packing_list_master
            WHERE customer_id = %s
            AND UPPER(TRIM(reference_no)) = %s
            LIMIT 1
        """, (customer_id, normalized_ref))

        master_result = cursor.fetchone()
        if not master_result:
            return None

        packing_list_id = master_result['id']

        # Get the capacity for the specified box type
        cursor.execute("""
            SELECT quantity
            FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            AND box_type = %s
            LIMIT 1
        """, (packing_list_id, box_type))

        box_result = cursor.fetchone()
        if not box_result:
            return None

        box_capacity = int(box_result['quantity']) if box_result['quantity'] else 0

        if box_capacity <= 0:
            return None

        # Calculate boxes needed
        boxes_needed = math.ceil(wo_quantity / box_capacity)
        return boxes_needed

    except Exception as e:
        print(f"[ERROR] Error calculating box count: {str(e)}")
        return None
    finally:
        if conn:
            conn.close()


def calculate_inner_box_type_and_count(
    form01_id: int,
    product_code: str,
    wo_quantity: int
) -> Tuple[Optional[str], Optional[int]]:
    """
    Calculate inner box type and count for a work order item

    Logic:
    1. Get customer_id from packing_list_form01 using form01_id
    2. Find packing_list_master record using customer_id and product_code (reference_no)
    3. Get available inner boxes from packing_list_items (box_category='inner')
    4. Select appropriate box type based on quantity
    5. Calculate box count with proper rounding

    Args:
        form01_id: Form 01 ID
        product_code: Product code (reference)
        wo_quantity: Work order quantity

    Returns:
        Tuple of (inner_box_type, inner_box_count)
        Returns (None, None) if no matching data found
    """
    # Ensure wo_quantity is an integer
    try:
        wo_quantity = int(wo_quantity) if wo_quantity else 0
    except (ValueError, TypeError):
        wo_quantity = 0

    if not product_code or not wo_quantity or wo_quantity <= 0:
        return None, None

    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Step 1: Get customer_id from form01
        cursor.execute("""
            SELECT customer_id
            FROM packing_list_form01
            WHERE id = %s
        """, (form01_id,))

        form01_result = cursor.fetchone()
        if not form01_result or not form01_result.get('customer_id'):
            print(f"[WARN] No customer_id found for form01_id={form01_id}")
            return None, None

        customer_id = form01_result['customer_id']

        # Step 2: Find packing_list_master record
        normalized_ref = _normalize_reference(product_code)

        cursor.execute("""
            SELECT id, reference_no
            FROM packing_list_master
            WHERE customer_id = %s
            AND UPPER(TRIM(reference_no)) = %s
            LIMIT 1
        """, (customer_id, normalized_ref))

        master_result = cursor.fetchone()
        if not master_result:
            print(f"[WARN] No packing_list_master found for customer_id={customer_id}, reference={product_code}")
            return None, None

        packing_list_id = master_result['id']

        # Step 3: Get available inner boxes
        cursor.execute("""
            SELECT box_type, quantity, dimension
            FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            AND quantity > 0
            ORDER BY quantity ASC
        """, (packing_list_id,))

        inner_boxes = cursor.fetchall()
        if not inner_boxes:
            print(f"[WARN] No inner boxes found for packing_list_id={packing_list_id}")
            return None, None

        # Step 4: Select appropriate box type based on quantity
        # Logic based on user requirements:
        # - Kandy: for quantities ≤ 500
        # - Bodyline: for quantities 501-510
        # - Large: for quantities 511-1000

        # First, try to select based on quantity ranges
        selected_box = None
        selected_count = None

        # Organize boxes by type (if duplicate types exist, keep the one with larger capacity)
        boxes_by_type = {}
        for box in inner_boxes:
            box_type = box['box_type']
            box_capacity = box['quantity']

            # Convert to int if it's a string
            try:
                box_capacity = int(box_capacity) if box_capacity else 0
            except (ValueError, TypeError):
                box_capacity = 0

            if box_capacity <= 0:
                continue

            # If this box type already exists, keep the one with larger capacity
            if box_type in boxes_by_type:
                boxes_by_type[box_type] = max(boxes_by_type[box_type], box_capacity)
            else:
                boxes_by_type[box_type] = box_capacity

        # Determine box type based on quantity
        if wo_quantity <= 500:
            # Use Kandy for quantities ≤ 500
            if 'Kandy' in boxes_by_type:
                selected_box = 'Kandy'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Kandy'])
            elif 'Bodyline' in boxes_by_type:
                selected_box = 'Bodyline'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Bodyline'])
        elif 501 <= wo_quantity <= 510:
            # Use Bodyline for quantities 501-510
            if 'Bodyline' in boxes_by_type:
                selected_box = 'Bodyline'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Bodyline'])
            elif 'Kandy' in boxes_by_type:
                selected_box = 'Kandy'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Kandy'])
        elif wo_quantity >= 511:
            # Use Large for quantities 511-1000
            if 'Large' in boxes_by_type:
                selected_box = 'Large'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Large'])
            elif 'Bodyline' in boxes_by_type:
                selected_box = 'Bodyline'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Bodyline'])
            elif 'Kandy' in boxes_by_type:
                selected_box = 'Kandy'
                selected_count = math.ceil(wo_quantity / boxes_by_type['Kandy'])

        # If no box selected, fall back to first available
        if not selected_box and inner_boxes:
            first_box = inner_boxes[0]
            selected_box = first_box['box_type']
            box_capacity = int(first_box['quantity']) if first_box['quantity'] else 1
            selected_count = math.ceil(wo_quantity / box_capacity)

        return selected_box, selected_count

    except Exception as e:
        print(f"[ERROR] Error calculating inner box: {str(e)}")
        return None, None
    finally:
        if conn:
            conn.close()


def save_confirmed_workorder_items(form01_id: int, workorder_items: List[Dict[str, Any]]) -> int:
    """
    Save confirmed work order items to packing_list_workorder_items table

    This function will DELETE all existing records for the form01_id first,
    then INSERT the new records. This prevents duplicate records when editing.

    Args:
        form01_id: The Form 01 ID to associate with these items
        workorder_items: List of work order item dictionaries

    Returns:
        Number of items saved
    """
    # Force UTF-8 encoding for stdout/stderr to prevent Unicode errors
    import sys
    import io
    import os

    # Set environment variables for UTF-8
    os.environ['PYTHONIOENCODING'] = 'utf-8'

    old_stdout = sys.stdout
    old_stderr = sys.stderr
    try:
        # Wrap stdout and stderr with UTF-8 encoding
        if hasattr(sys.stdout, 'buffer'):
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
        if hasattr(sys.stderr, 'buffer'):
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)
    except:
        pass

    if not workorder_items:
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        return 0

    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Step 1: Delete all existing records for this form01_id
        delete_query = """
            DELETE FROM packing_list_workorder_items
            WHERE form01_id = %s
        """
        cursor.execute(delete_query, (form01_id,))
        deleted_count = cursor.rowcount

        print(f"Deleted {deleted_count} existing records for form01_id={form01_id}")

        # Step 2: Group items by workorderno and determine inner box type per work order
        # Logic: Find the size with LARGEST quantity in each workorderno
        # Use that largest quantity to determine inner box type for ALL sizes in that work order

        from collections import defaultdict

        # Group items by workorderno
        wo_groups = defaultdict(list)
        for item in workorder_items:
            workorderno = item.get('workorderno')
            wo_groups[workorderno].append(item)

        # Determine inner box type for each work order based on largest quantity
        group_box_types = {}

        for workorderno, items in wo_groups.items():
            # Find the item with largest quantity in this work order
            max_qty_item = max(items, key=lambda x: int(x.get('wo_quantity', 0) or 0))
            max_qty = int(max_qty_item.get('wo_quantity', 0) or 0)
            product_code = max_qty_item.get('product_code')

            # Calculate inner box type based on the largest quantity
            inner_box_type, _ = calculate_inner_box_type_and_count(
                form01_id, product_code, max_qty
            )

            group_box_types[workorderno] = inner_box_type

            print(f"Work Order {workorderno}: Max qty = {max_qty} -> Inner box type = {inner_box_type}")

        # Step 2.5: Enrich items with missing product_code and wo_color from visitorpass database
        # Collect work order numbers that need enrichment
        workorder_numbers_to_fetch = []
        for item in workorder_items:
            if not item.get('product_code') or not item.get('wo_color'):
                wo_no = item.get('workorderno')
                if wo_no and wo_no not in workorder_numbers_to_fetch:
                    workorder_numbers_to_fetch.append(wo_no)
        
        # Fetch missing data from visitorpass database
        wo_details_map = {}
        if workorder_numbers_to_fetch:
            try:
                workorder_details = get_workorder_details(workorder_numbers_to_fetch)
                for detail in workorder_details:
                    wo_no = detail.get('workorderno')
                    if wo_no:
                        if wo_no not in wo_details_map:
                            wo_details_map[wo_no] = {
                                'product_code': detail.get('product_code'),
                                'wo_color': detail.get('wo_color'),
                                'ponumber': detail.get('ponumber'),
                                'salesorderno': detail.get('salesorderno'),
                                'header_id': detail.get('header_id'),
                                'main_workorder_no': detail.get('main_workorder_no'),
                            }
                print(f"Enriched {len(wo_details_map)} work orders with missing data")
            except Exception as e:
                print(f"Warning: Error fetching work order details for enrichment: {e}")
        
        # Enrich items with missing data
        enriched_items = []
        for item in workorder_items:
            enriched_item = item.copy()
            wo_no = item.get('workorderno')
            
            # Fill in missing fields from fetched data
            if wo_no in wo_details_map:
                if not enriched_item.get('product_code'):
                    enriched_item['product_code'] = wo_details_map[wo_no].get('product_code')
                    print(f"  Enriched {wo_no}: product_code = {enriched_item['product_code']}")
                if not enriched_item.get('wo_color'):
                    enriched_item['wo_color'] = wo_details_map[wo_no].get('wo_color')
                    print(f"  Enriched {wo_no}: wo_color = {enriched_item['wo_color']}")
                if not enriched_item.get('ponumber'):
                    enriched_item['ponumber'] = wo_details_map[wo_no].get('ponumber')
                if not enriched_item.get('salesorderno'):
                    enriched_item['salesorderno'] = wo_details_map[wo_no].get('salesorderno')
                if not enriched_item.get('header_id'):
                    enriched_item['header_id'] = wo_details_map[wo_no].get('header_id')
                if not enriched_item.get('main_workorder_no'):
                    enriched_item['main_workorder_no'] = wo_details_map[wo_no].get('main_workorder_no')
            
            enriched_items.append(enriched_item)

        # Step 3: Insert items with calculated inner box data
        # Note: packing_list_master_id will be populated later during CTN allocation
        insert_query = """
            INSERT INTO packing_list_workorder_items
            (form01_id, workorderno, main_workorder_no, header_id, ponumber, salesorderno,
             product_code, wo_color, size_no, wo_quantity, inner_box_type, inner_box_count)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        items_saved = 0
        for item in enriched_items:
            product_code = item.get('product_code')
            wo_color = item.get('wo_color')
            wo_quantity = int(item.get('wo_quantity', 0) or 0)
            workorderno = item.get('workorderno')
            main_wo = item.get('main_workorder_no', workorderno)

            # Get the inner box type determined for this work order
            inner_box_type = group_box_types.get(workorderno)

            # Calculate inner box count for this specific item using the group's box type
            if inner_box_type:
                inner_box_count = calculate_inner_box_count_for_type(
                    form01_id, product_code, wo_quantity, inner_box_type
                )
            else:
                inner_box_count = None

            cursor.execute(insert_query, (
                form01_id,
                workorderno,
                main_wo,
                item.get('header_id'),
                item.get('ponumber'),
                item.get('salesorderno'),
                product_code,
                wo_color,
                item.get('size_no'),
                wo_quantity,
                inner_box_type,
                inner_box_count
            ))
            items_saved += 1

            # Log the calculation for debugging
            if inner_box_type and inner_box_count:
                print(f"  Item: {item.get('workorderno')} / {item.get('size_no')} - "
                      f"Qty: {wo_quantity} -> {inner_box_count}x {inner_box_type}")

        conn.commit()
        print(f"Inserted {items_saved} new records for form01_id={form01_id}")

        # Step 4: Calculate and assign CTN dimensions
        print(f"\nCalculating CTN allocations for form01_id={form01_id}...")
        try:
            from .ctn_allocation_service import calculate_and_assign_ctn_dimensions
            ctn_result = calculate_and_assign_ctn_dimensions(form01_id)

            print("CTN Allocation Result:")
            print(f"   Total CTNs: {ctn_result.get('total_ctns', 0)}")
            print(f"   Items Updated: {ctn_result.get('total_items_updated', 0)}")
            print(f"   Message: {ctn_result.get('message', '')}")

            # Log CTN details
            for ctn_info in ctn_result.get('ctn_allocations', []):
                print(f"   CTN {ctn_info['ctn_no']}: {ctn_info['outer_box_type']} "
                      f"({ctn_info['dimensions']}) - {ctn_info['item_count']} items, "
                      f"{ctn_info['total_inner_boxes']} inner boxes")

        except Exception as ctn_error:
            print(f"Warning: CTN allocation failed: {str(ctn_error)}")
            # Don't fail the entire operation if CTN allocation fails
            # The items are already saved, CTN can be calculated later

        # Restore original stdout/stderr
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        return items_saved

    except Exception as e:
        # Restore original stdout/stderr
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        if conn:
            conn.rollback()
        # Don't try to format the error message at all - just raise a generic error
        raise Exception("Error saving confirmed work order items")
    finally:
        if conn:
            conn.close()


def get_confirmed_workorder_items(form01_id: int) -> List[Dict[str, Any]]:
    """
    Get confirmed work order items for a specific Form 01

    Args:
        form01_id: The Form 01 ID

    Returns:
        List of confirmed work order items
    """
    conn = None
    try:
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        query = """
            SELECT * FROM packing_list_workorder_items
            WHERE form01_id = %s
            ORDER BY workorderno, size_no
        """

        cursor.execute(query, (form01_id,))
        results = cursor.fetchall()

        return results if results else []

    except Exception as e:
        # Safely encode error message to avoid Unicode encoding issues
        error_msg = str(e).encode('ascii', 'replace').decode('ascii')
        raise Exception(f"Error fetching confirmed work order items: {error_msg}")
    finally:
        if conn:
            conn.close()

