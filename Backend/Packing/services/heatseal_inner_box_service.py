"""
Heatseal (HT) department — inner box (Box method) calculation.

For rolls, use heatseal_roll_service.py.
"""
from typing import Optional, Tuple, List, Dict, Any

from database import get_packinglist_connection
from Packing.department_config import (
    DEPARTMENT_HT,
    PACKING_METHOD_BOX,
    PACKING_METHOD_ROLLS,
    UNIT_BOXES,
    PFL_INNER_BOX_TYPES,
)
from Packing.services.master_lookup_service import resolve_packing_list_master
from Packing.services.inner_box_calc_utils import max_wo_quantity, select_best_capacity_fit
from Packing.services.heatseal_roll_service import (
    calculate_heatseal_roll_count,
    calculate_pack_5000_units,
    calculate_heatseal_roll_type_and_capacity,
)


def load_heatseal_box_items(master_id: int) -> List[Dict[str, Any]]:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT box_type, quantity, unit, sub_box
                FROM packing_list_items
                WHERE packing_list_id = %s
                  AND box_category = 'inner'
                  AND quantity > 0
                  AND (unit = %s OR sub_box = %s OR sub_box IS NULL OR sub_box = '')
                  AND unit != 'Rolls'
                ORDER BY CAST(quantity AS UNSIGNED) DESC
                """,
                (master_id, UNIT_BOXES, PACKING_METHOD_BOX),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def master_has_heatseal_boxes(master_id: int) -> bool:
    return len(load_heatseal_box_items(master_id)) > 0


def is_heatseal_box_type(box_type: Optional[str]) -> bool:
    return box_type in PFL_INNER_BOX_TYPES if box_type else False


def calculate_heatseal_box_type_and_capacity(
    form01_id: int,
    product_code: str,
    workorder_items: List[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[int]]:
    """Returns (box_type, labels_per_box) for Heatseal Box method."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_HT:
        return None, None

    max_qty = max_wo_quantity(workorder_items)
    if max_qty <= 0:
        return None, None

    box_items = load_heatseal_box_items(master['id'])
    if not box_items:
        return None, None

    selected = select_best_capacity_fit(box_items, max_qty)
    if not selected:
        return None, None

    box_type = selected.get('box_type')
    try:
        capacity = int(selected['quantity']) if selected.get('quantity') else 0
    except (TypeError, ValueError):
        capacity = 0

    if not box_type or capacity <= 0:
        return None, None

    return box_type, capacity


def calculate_heatseal_inner_box_count(size_quantity: int, capacity: int) -> int:
    return calculate_heatseal_roll_count(size_quantity, capacity)


def select_heatseal_box_for_size_qty(
    master_id: int,
    size_quantity: int,
) -> Tuple[Optional[str], int]:
    """Pick inner box type + label capacity for one size (e.g. Large = 1000)."""
    box_items = load_heatseal_box_items(master_id)
    if size_quantity <= 0 or not box_items:
        return None, 0
    selected = select_best_capacity_fit(box_items, size_quantity)
    if not selected:
        return None, 0
    try:
        capacity = int(selected['quantity']) if selected.get('quantity') else 0
    except (TypeError, ValueError):
        capacity = 0
    box_type = selected.get('box_type')
    if not box_type or capacity <= 0:
        return None, 0
    return box_type, capacity


def build_heatseal_box_size_breakdown(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
) -> List[Dict[str, Any]]:
    """Per size: inner box type, unit count, pack units (LB 2691 Cold Peel pattern)."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master:
        return []

    master_id = master['id']
    by_size: Dict[str, Dict[str, Any]] = {}
    for item in wo_items:
        size_no = str(item.get('size_no', 'UNKNOWN'))
        qty = int(item.get('wo_quantity', 0) or 0)
        if qty <= 0:
            continue
        if size_no not in by_size:
            by_size[size_no] = {'size_no': size_no, 'wo_quantity': 0, 'items': []}
        by_size[size_no]['wo_quantity'] = max(by_size[size_no]['wo_quantity'], qty)
        if item not in by_size[size_no]['items']:
            by_size[size_no]['items'].append(item)

    breakdown: List[Dict[str, Any]] = []
    for entry in by_size.values():
        qty = int(entry['wo_quantity'] or 0)
        box_type, labels_per_unit = select_heatseal_box_for_size_qty(master_id, qty)
        if not box_type or labels_per_unit <= 0:
            continue
        inner_count = calculate_heatseal_inner_box_count(qty, labels_per_unit)
        pack_units = calculate_pack_5000_units(inner_count)
        breakdown.append({
            **entry,
            'inner_box_type': box_type,
            'labels_per_unit': labels_per_unit,
            'inner_unit_count': inner_count,
            'pack_5000_units': pack_units,
        })

    breakdown.sort(key=lambda row: row['wo_quantity'], reverse=True)
    return breakdown


def is_heatseal_inner_box_pack_allocation(form01_id: int, product_code: str) -> bool:
    """HT inner Box master (not Rolls) — e.g. LB 2691 C/94 Cold Peel."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_HT:
        return False
    master_id = master['id']
    from Packing.services.heatseal_roll_service import master_has_heatseal_rolls
    if master_has_heatseal_rolls(master_id):
        return False
    return master_has_heatseal_boxes(master_id)


def calculate_heatseal_inner_box_type_and_capacity(
    form01_id: int,
    product_code: str,
    workorder_items: List[Dict[str, Any]],
    force_packing_method: Optional[str] = None,
) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    """
    Heatseal entry point — routes to roll or box service.

    Returns:
        (inner_type, capacity, packing_method) where packing_method is 'Box' or 'Rolls'
    """
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_HT:
        return None, None, None

    max_qty = max_wo_quantity(workorder_items)
    if max_qty <= 0:
        return None, None, None

    if force_packing_method == PACKING_METHOD_ROLLS:
        roll_type, capacity = calculate_heatseal_roll_type_and_capacity(
            form01_id, product_code, workorder_items
        )
        return roll_type, capacity, PACKING_METHOD_ROLLS

    if force_packing_method == PACKING_METHOD_BOX:
        box_type, capacity = calculate_heatseal_box_type_and_capacity(
            form01_id, product_code, workorder_items
        )
        return box_type, capacity, PACKING_METHOD_BOX

    roll_type, roll_capacity = calculate_heatseal_roll_type_and_capacity(
        form01_id, product_code, workorder_items
    )
    box_type, box_capacity = calculate_heatseal_box_type_and_capacity(
        form01_id, product_code, workorder_items
    )

    candidates = []
    if roll_type and roll_capacity:
        candidates.append({
            'box_type': roll_type,
            'quantity': roll_capacity,
            'method': PACKING_METHOD_ROLLS,
        })
    if box_type and box_capacity:
        candidates.append({
            'box_type': box_type,
            'quantity': box_capacity,
            'method': PACKING_METHOD_BOX,
        })

    if not candidates:
        return None, None, None

    selected = select_best_capacity_fit(candidates, max_qty)
    if not selected:
        return None, None, None

    return selected['box_type'], int(selected['quantity']), selected['method']
