"""
Heatseal (HT) department — inner roll calculation.

Roll master (one row per reference):
  - inner_packing_method / sub_box = 'Rolls'
  - unit = 'Rolls'
  - box_type = 'Roll'
  - quantity = labels per roll (e.g. 500)

Work order (only when master has Rolls inner):
  - roll_count = CEIL(size_qty / roll_capacity)

Box method uses PFL logic via heatseal_inner_box_service.py.
"""
import math
from typing import Optional, Tuple, List, Dict, Any

from database import get_packinglist_connection
from Packing.department_config import (
    DEPARTMENT_HT,
    PACKING_METHOD_ROLLS,
    UNIT_ROLLS,
    HEATSEAL_ROLL_TYPE,
    HEATSEAL_ROLL_TYPES_LEGACY,
    HEATSEAL_ROLLS_PER_5000_PACK,
)
from Packing.services.master_lookup_service import resolve_packing_list_master


def load_heatseal_roll_items(master_id: int) -> List[Dict[str, Any]]:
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
                  AND (unit = %s OR sub_box = %s)
                ORDER BY id ASC
                LIMIT 1
                """,
                (master_id, UNIT_ROLLS, PACKING_METHOD_ROLLS),
            )
            row = cursor.fetchone()
            return [row] if row else []
    finally:
        conn.close()


def master_has_heatseal_rolls(master_id: int) -> bool:
    return len(load_heatseal_roll_items(master_id)) > 0


def is_heatseal_roll_type(box_type: Optional[str]) -> bool:
    if not box_type:
        return False
    if box_type == HEATSEAL_ROLL_TYPE:
        return True
    return box_type in HEATSEAL_ROLL_TYPES_LEGACY


def calculate_heatseal_roll_count(size_quantity: int, roll_capacity: int) -> int:
    if roll_capacity <= 0 or size_quantity <= 0:
        return 0
    return math.ceil(size_quantity / roll_capacity)


def calculate_pack_5000_units(roll_count: int) -> int:
    """10 rolls = 1 pack of 5000 labels. Used for outer box / CTN sizing."""
    if roll_count <= 0:
        return 0
    return math.ceil(roll_count / HEATSEAL_ROLLS_PER_5000_PACK)


def pack_units_to_roll_capacity(pack_units: int) -> int:
    return pack_units * HEATSEAL_ROLLS_PER_5000_PACK


def build_size_roll_breakdown(
    wo_items: List[Dict[str, Any]],
    labels_per_roll: int,
) -> List[Dict[str, Any]]:
    """
    Per size: rolls = CEIL(qty/labels_per_roll), pack_5000 = CEIL(rolls/10).
    Sorted largest wo_quantity first.
    """
    from collections import defaultdict

    by_size: Dict[str, Dict[str, Any]] = {}
    for item in wo_items:
        size_no = str(item.get('size_no', 'UNKNOWN'))
        qty = int(item.get('wo_quantity', 0) or 0)
        if size_no not in by_size:
            by_size[size_no] = {
                'size_no': size_no,
                'wo_quantity': 0,
                'items': [],
            }
        by_size[size_no]['wo_quantity'] += qty
        by_size[size_no]['items'].append(item)

    breakdown = []
    for entry in by_size.values():
        roll_count = calculate_heatseal_roll_count(entry['wo_quantity'], labels_per_roll)
        pack_units = calculate_pack_5000_units(roll_count)
        breakdown.append({
            **entry,
            'roll_count': roll_count,
            'pack_5000_units': pack_units,
            'labels_per_roll': labels_per_roll,
        })

    breakdown.sort(key=lambda x: x['wo_quantity'], reverse=True)
    return breakdown


def calculate_heatseal_roll_type_and_capacity(
    form01_id: int,
    product_code: str,
    workorder_items: List[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[int]]:
    """
    Read single roll config from HT master.

    Returns:
        ('Roll', labels_per_roll) e.g. ('Roll', 500)
    """
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_HT:
        return None, None

    if not workorder_items:
        return None, None

    roll_items = load_heatseal_roll_items(master['id'])
    if not roll_items:
        return None, None

    row = roll_items[0]
    try:
        capacity = int(row['quantity']) if row.get('quantity') else 0
    except (TypeError, ValueError):
        capacity = 0

    if capacity <= 0:
        return None, None

    return HEATSEAL_ROLL_TYPE, capacity
