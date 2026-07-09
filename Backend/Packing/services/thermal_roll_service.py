"""Thermal department — inner roll calculation (DB access + formula module)."""
from typing import Optional, Tuple, List, Dict, Any

from database import get_packinglist_connection
from Packing.department_config import (
    DEPARTMENT_THERMAL,
    PACKING_METHOD_ROLLS,
    UNIT_ROLLS,
    THERMAL_ROLL_TYPES,
)
from Packing.services.master_lookup_service import resolve_packing_list_master
from Packing.services.inner_box_calc_utils import max_wo_quantity, select_best_capacity_fit
from Packing.services import thermal_roll_formula as formula


def load_thermal_roll_items(master_id: int) -> List[Dict[str, Any]]:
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
                ORDER BY CAST(quantity AS UNSIGNED) DESC
                """,
                (master_id, UNIT_ROLLS, PACKING_METHOD_ROLLS),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def calculate_thermal_roll_type_and_capacity(
    form01_id: int,
    product_code: str,
    workorder_items: List[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[int]]:
    """WO-level default roll type (from max size qty) — display / fallback only."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_THERMAL:
        return None, None

    max_qty = max_wo_quantity(workorder_items)
    if max_qty <= 0:
        return None, None

    roll_items = load_thermal_roll_items(master['id'])
    if not roll_items:
        return None, None

    selected = select_best_capacity_fit(roll_items, max_qty)
    if not selected:
        return None, None

    try:
        capacity = int(selected['quantity']) if selected.get('quantity') else 0
    except (TypeError, ValueError):
        capacity = 0

    roll_type = selected.get('box_type')
    if not roll_type or capacity <= 0:
        return None, None

    return roll_type, capacity


def master_has_thermal_rolls(master_id: int) -> bool:
    return len(load_thermal_roll_items(master_id)) > 0


def is_thermal_roll_type(box_type: Optional[str]) -> bool:
    return bool(box_type) and box_type in THERMAL_ROLL_TYPES


def calculate_thermal_roll_count(size_quantity: int, roll_capacity: int) -> int:
    return formula.compute_roll_count(size_quantity, roll_capacity)


def calculate_thermal_pack_units(roll_count: int) -> int:
    return formula.compute_pack_units(roll_count)


def select_thermal_roll_for_quantity(
    roll_items: List[Dict[str, Any]],
    size_quantity: int,
) -> Tuple[Optional[str], int]:
    return formula.select_roll_for_size_qty(roll_items, size_quantity)


def calculate_thermal_roll_for_size_qty(
    form01_id: int,
    product_code: str,
    size_quantity: int,
) -> Tuple[Optional[str], Optional[int]]:
    """Per-size roll selection — canonical path for workorder row recalc."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != DEPARTMENT_THERMAL:
        return None, None
    roll_items = load_thermal_roll_items(master['id'])
    roll_type, capacity = formula.select_roll_for_size_qty(roll_items, size_quantity)
    return roll_type, capacity or None


def build_thermal_size_breakdown(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
) -> List[Dict[str, Any]]:
    master = resolve_packing_list_master(form01_id, product_code)
    if not master:
        return []
    roll_items = load_thermal_roll_items(master['id'])
    if not roll_items:
        return []
    return formula.build_size_breakdown_from_items(wo_items, roll_items)
