"""
Clean Workorder Service - Simplified version without Unicode issues
"""
from database import get_visitorpass_connection, get_packinglist_connection
from typing import List, Dict, Any, Optional, Tuple
import math

from Packing.department_config import DEPARTMENT_HT, DEPARTMENT_THERMAL
from Packing.services.master_lookup_service import resolve_packing_list_master
from Packing.services.heatseal_roll_service import (
    calculate_heatseal_roll_type_and_capacity,
    master_has_heatseal_rolls,
    load_heatseal_roll_items,
    is_heatseal_roll_type,
    calculate_heatseal_roll_count,
    calculate_pack_5000_units,
)
from Packing.services.heatseal_inner_box_service import calculate_heatseal_box_type_and_capacity
from Packing.services.thermal_roll_service import (
    calculate_thermal_roll_type_and_capacity,
    calculate_thermal_roll_for_size_qty,
    calculate_thermal_roll_count,
    calculate_thermal_pack_units,
    master_has_thermal_rolls,
    load_thermal_roll_items,
    is_thermal_roll_type,
)
from Packing.services.workorder_service import get_workorder_details
from Packing.services.inner_box_calc_utils import select_best_capacity_fit
from Packing.services.flds_service import expand_items_with_flds
from Packing.department_config import QTY_WISE_DEPARTMENTS


def _select_pfl_inner_box_type(inner_boxes: List[Dict[str, Any]], max_quantity: int) -> Optional[str]:
    selected = select_best_capacity_fit(inner_boxes, max_quantity)
    return selected.get('box_type') if selected else None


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
    Step 07: Select box with nearest capacity to the highest size quantity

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
        max_quantity = 0
        for item in workorder_items:
            qty = int(item.get('wo_quantity', 0) or 0)
            if qty > max_quantity:
                max_quantity = qty

        if max_quantity == 0:
            return None

        master = resolve_packing_list_master(form01_id, product_code)
        if not master:
            return None

        department_code = master.get('department_code') or 'PFL'

        if department_code == DEPARTMENT_HT:
            master_id = master['id']
            if master_has_heatseal_rolls(master_id):
                roll_type, _ = calculate_heatseal_roll_type_and_capacity(
                    form01_id, product_code, workorder_items
                )
                return roll_type
            box_type, _ = calculate_heatseal_box_type_and_capacity(
                form01_id, product_code, workorder_items
            )
            return box_type

        if department_code == DEPARTMENT_THERMAL:
            roll_type, _ = calculate_thermal_roll_type_and_capacity(
                form01_id, product_code, workorder_items
            )
            return roll_type

        conn = get_packinglist_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT box_type, quantity, dimension
            FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            ORDER BY CAST(quantity AS UNSIGNED) DESC
            """,
            (master['id'],)
        )
        inner_boxes = cursor.fetchall()
        if not inner_boxes:
            return None

        box_type = _select_pfl_inner_box_type(inner_boxes, max_quantity)

        try:
            with open('debug_inner_box.log', 'a', encoding='utf-8') as f:
                f.write(f"[BOX TYPE] WO: {workorderno}, Dept: {department_code}, Box Type: {box_type}, Max Qty: {max_quantity}\n")
        except Exception:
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
        master = resolve_packing_list_master(form01_id, product_code)
        if not master:
            return None

        if (
            master.get('department_code') == DEPARTMENT_HT
            and master_has_heatseal_rolls(master['id'])
            and (box_type == 'Roll' or is_heatseal_roll_type(box_type))
        ):
            roll_items = load_heatseal_roll_items(master['id'])
            if roll_items and roll_items[0].get('quantity'):
                return int(roll_items[0]['quantity'])

        if (
            master.get('department_code') == DEPARTMENT_THERMAL
            and is_thermal_roll_type(box_type)
        ):
            roll_items = load_thermal_roll_items(master['id'])
            for row in roll_items:
                if row.get('box_type') == box_type and row.get('quantity'):
                    return int(row['quantity'])

        conn = get_packinglist_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT quantity FROM packing_list_items
            WHERE packing_list_id = %s
            AND box_category = 'inner'
            AND box_type = %s
            LIMIT 1
            """,
            (master['id'], box_type)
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


def _ascii_clean(value: Any) -> str:
    return str(value or '').encode('ascii', 'ignore').decode('ascii')


def save_confirmed_workorder_items_clean(form01_id: int, workorder_items: List[Dict[str, Any]]) -> int:
    """
    Save confirmed work order items to packing_list_workorder_items.

    Fast path: store WO line data only. Inner box / master fields are filled later
    during CTN allocation (recalculate_inner_boxes_for_form01).

    RFID/OFFSET: expand rows from visitorpass.flds (colour/size breakdown).
    """
    if not workorder_items:
        return 0

    expanded, flds_error = expand_items_with_flds(workorder_items, form01_id)
    if flds_error:
        raise ValueError(flds_error)
    workorder_items = expanded

    batch_params: List[Tuple[Any, ...]] = []
    for item in workorder_items:
        workorderno = _ascii_clean(item.get('workorderno', ''))
        if not workorderno:
            continue
        main_workorder_no = _ascii_clean(item.get('main_workorder_no', '') or workorderno)
        batch_params.append((
            form01_id,
            workorderno,
            _ascii_clean(item.get('product_code', '')),
            _ascii_clean(item.get('wo_color', '')),
            _ascii_clean(item.get('size_no', '')),
            int(item.get('wo_quantity', 0) or 0),
            _ascii_clean(item.get('ponumber', '')),
            _ascii_clean(item.get('salesorderno', '')),
            item.get('header_id'),
            main_workorder_no,
            None,
            None,
            None,
            None,
        ))

    if not batch_params:
        return 0

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM packing_list_workorder_items WHERE form01_id = %s",
                (form01_id,),
            )
            cursor.executemany(
                """
                INSERT INTO packing_list_workorder_items
                (form01_id, workorderno, product_code, wo_color, size_no, wo_quantity,
                 ponumber, salesorderno, header_id, main_workorder_no,
                 inner_box_type, inner_box_count, pack_5000_count, packing_list_master_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                batch_params,
            )
            conn.commit()
            return len(batch_params)
    finally:
        conn.close()


def count_workorder_items(form01_id: int) -> int:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS count FROM packing_list_workorder_items WHERE form01_id = %s",
                (form01_id,),
            )
            row = cursor.fetchone()
            return int(row['count'] or 0) if row else 0
    finally:
        conn.close()


def has_duplicate_workorder_size_rows(form01_id: int) -> bool:
    """True when CTN splits left multiple rows for the same WO + size."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT 1
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                GROUP BY workorderno, size_no
                HAVING COUNT(*) > 1
                LIMIT 1
                """,
                (form01_id,),
            )
            return cursor.fetchone() is not None
    finally:
        conn.close()


def rebuild_workorder_items_from_form01(form01_id: int) -> int:
    """
    Delete all packing_list_workorder_items for this form and reload from visitorpass.
    Used before CTN re-allocation so split rows do not duplicate full WO quantities.
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT workorder_no
                FROM work_order_numbers
                WHERE form01_id = %s
                ORDER BY id
                """,
                (form01_id,),
            )
            wo_rows = cursor.fetchall()
    finally:
        conn.close()

    wo_numbers = [r['workorder_no'] for r in wo_rows if r.get('workorder_no')]
    if not wo_numbers:
        return 0

    details = get_workorder_details(wo_numbers)
    if not details:
        return 0

    count = save_confirmed_workorder_items_clean(form01_id, details)
    print(f"Rebuilt {count} workorder item row(s) from source for form01_id={form01_id}")
    return count


def ensure_workorder_items_from_form01(form01_id: int) -> int:
    """
    Ensure packing_list_workorder_items has rows for this form.
    If missing, rebuild from Form 01 work order numbers + visitorpass details.
    """
    existing = count_workorder_items(form01_id)
    if existing > 0:
        return existing

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT workorder_no
                FROM work_order_numbers
                WHERE form01_id = %s
                ORDER BY id
                """,
                (form01_id,),
            )
            wo_rows = cursor.fetchall()
    finally:
        conn.close()

    wo_numbers = [r['workorder_no'] for r in wo_rows if r.get('workorder_no')]
    if not wo_numbers:
        return 0

    details = get_workorder_details(wo_numbers)
    if not details:
        return 0

    return save_confirmed_workorder_items_clean(form01_id, details)


def recalculate_inner_boxes_for_form01(form01_id: int) -> int:
    """Recalculate inner_box_type, inner_box_count, pack_5000_count for existing WO rows."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, workorderno, product_code, wo_quantity
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                ORDER BY workorderno, size_no
                """,
                (form01_id,),
            )
            rows = cursor.fetchall()
            if not rows:
                return 0

            wo_groups: Dict[str, List[Dict[str, Any]]] = {}
            for row in rows:
                wo_groups.setdefault(row['workorderno'], []).append(row)

            wo_inner_type: Dict[str, Optional[str]] = {}
            wo_capacity: Dict[str, Optional[int]] = {}
            capacity_cache: Dict[Tuple[str, str], Optional[int]] = {}
            master_by_product: Dict[str, Optional[Dict[str, Any]]] = {}

            for wo_no, items in wo_groups.items():
                product_code = items[0].get('product_code', '')
                if product_code not in master_by_product:
                    master_by_product[product_code] = resolve_packing_list_master(
                        form01_id, product_code
                    )
                master = master_by_product[product_code]
                if master and (master.get('department_code') or '') in QTY_WISE_DEPARTMENTS:
                    wo_inner_type[wo_no] = None
                    wo_capacity[wo_no] = None
                    continue

                wo_inner_type[wo_no] = calculate_inner_box_type_for_workorder(
                    form01_id, wo_no, product_code, items
                )
                inner_type = wo_inner_type[wo_no]
                if inner_type:
                    cap_key = (product_code, inner_type)
                    if cap_key not in capacity_cache:
                        capacity_cache[cap_key] = get_inner_box_capacity(
                            form01_id, product_code, inner_type
                        )
                    wo_capacity[wo_no] = capacity_cache[cap_key]

            batch_params: List[Tuple[Any, ...]] = []
            for row in rows:
                wo_no = row['workorderno']
                product_code = row.get('product_code', '') or ''
                inner_type = wo_inner_type.get(wo_no)
                capacity = wo_capacity.get(wo_no)
                qty = int(row.get('wo_quantity', 0) or 0)
                inner_count = None
                pack_5000 = None

                if product_code not in master_by_product:
                    master_by_product[product_code] = resolve_packing_list_master(
                        form01_id, product_code
                    )
                master = master_by_product[product_code]

                if inner_type and capacity and master:
                    dept = master.get('department_code') or ''
                    if dept in QTY_WISE_DEPARTMENTS:
                        inner_count = None
                        pack_5000 = None
                    elif (
                        dept == DEPARTMENT_HT
                        and master_has_heatseal_rolls(master['id'])
                    ):
                        inner_count = calculate_heatseal_roll_count(qty, capacity)
                        pack_5000 = calculate_pack_5000_units(inner_count)
                    elif (
                        dept == DEPARTMENT_THERMAL
                        and master_has_thermal_rolls(master['id'])
                    ):
                        size_roll_type, size_capacity = calculate_thermal_roll_for_size_qty(
                            form01_id, product_code, qty
                        )
                        if size_roll_type:
                            inner_type = size_roll_type
                        if size_capacity:
                            capacity = size_capacity
                        inner_count = calculate_thermal_roll_count(qty, capacity)
                        pack_5000 = calculate_thermal_pack_units(inner_count)
                    else:
                        inner_count = calculate_inner_box_count_for_size(qty, capacity)

                master_id = master['id'] if master else None
                batch_params.append(
                    (inner_type, inner_count, pack_5000, master_id, row['id'])
                )

            cursor.executemany(
                """
                UPDATE packing_list_workorder_items
                SET inner_box_type = %s,
                    inner_box_count = %s,
                    pack_5000_count = %s,
                    packing_list_master_id = %s
                WHERE id = %s
                """,
                batch_params,
            )
            conn.commit()
            return len(batch_params)
    finally:
        conn.close()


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

