"""
Thermal department — standardized inner roll and CTN packing formulas.

Inner rolls (per size):
  1. roll_type, labels_per_roll = nearest_fit(master rolls, size_qty)
  2. roll_count = CEIL(size_qty / labels_per_roll)   — each size starts fresh rolls
  3. pack_units = CEIL(roll_count / 10)              — 10 rolls = 1 pack

Outer / CTN (per WO, Group 1 only):
  4. total_packs = SUM(pack_units per size)
  5. outer = best-fit Small / Medium / Large where capacity >= total_packs
  6. IF total_packs fits → 1 CTN with all sizes
     ELSE split WO into chunks <= large outer capacity (proportional size qty, recalc rolls)
"""
import math
from typing import List, Dict, Any, Optional, Tuple

from Packing.department_config import HEATSEAL_ROLLS_PER_5000_PACK
from Packing.services.inner_box_calc_utils import select_best_capacity_fit
from Packing.services.heatseal_pack_formula import labels_per_pack_unit


def compute_roll_count(size_quantity: int, labels_per_roll: int) -> int:
    if labels_per_roll <= 0 or size_quantity <= 0:
        return 0
    return math.ceil(size_quantity / labels_per_roll)


def compute_pack_units(roll_count: int) -> int:
    if roll_count <= 0:
        return 0
    return math.ceil(roll_count / HEATSEAL_ROLLS_PER_5000_PACK)


def select_roll_for_size_qty(
    roll_items: List[Dict[str, Any]],
    size_quantity: int,
) -> Tuple[Optional[str], int]:
    """Nearest-capacity roll type for a single size quantity."""
    if size_quantity <= 0 or not roll_items:
        return None, 0
    selected = select_best_capacity_fit(roll_items, size_quantity)
    if not selected:
        return None, 0
    try:
        capacity = int(selected['quantity']) if selected.get('quantity') else 0
    except (TypeError, ValueError):
        capacity = 0
    roll_type = selected.get('box_type')
    if not roll_type or capacity <= 0:
        return None, 0
    return roll_type, capacity


def compute_size_roll_allocation(
    roll_items: List[Dict[str, Any]],
    size_no: str,
    size_quantity: int,
    base_items: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Full inner roll result for one size."""
    roll_type, labels_per_roll = select_roll_for_size_qty(roll_items, size_quantity)
    if not roll_type or labels_per_roll <= 0:
        return None
    roll_count = compute_roll_count(size_quantity, labels_per_roll)
    pack_units = compute_pack_units(roll_count)
    return {
        'size_no': size_no,
        'wo_quantity': size_quantity,
        'items': base_items or [],
        'inner_box_type': roll_type,
        'labels_per_roll': labels_per_roll,
        'roll_count': roll_count,
        'pack_5000_units': pack_units,
    }


def build_size_breakdown_from_items(
    wo_items: List[Dict[str, Any]],
    roll_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Aggregate workorder rows by size and apply per-size roll formula."""
    by_size: Dict[str, Dict[str, Any]] = {}
    for item in wo_items:
        size_no = str(item.get('size_no') or 'UNKNOWN')
        qty = int(item.get('wo_quantity') or 0)
        if qty <= 0:
            continue
        if size_no not in by_size:
            by_size[size_no] = {'size_no': size_no, 'wo_quantity': 0, 'items': []}
        by_size[size_no]['wo_quantity'] += qty
        by_size[size_no]['items'].append(item)

    breakdown: List[Dict[str, Any]] = []
    for entry in by_size.values():
        row = compute_size_roll_allocation(
            roll_items,
            entry['size_no'],
            int(entry['wo_quantity']),
            entry['items'],
        )
        if row:
            breakdown.append(row)

    breakdown.sort(key=lambda row: row['wo_quantity'], reverse=True)
    return breakdown


def aggregate_wo_totals(breakdown: List[Dict[str, Any]]) -> Dict[str, int]:
    return {
        'total_labels': sum(int(r.get('wo_quantity') or 0) for r in breakdown),
        'total_rolls': sum(int(r.get('roll_count') or 0) for r in breakdown),
        'total_packs': sum(int(r.get('pack_5000_units') or 0) for r in breakdown),
    }


def _split_integer(total: int, parts: int) -> List[int]:
    """Split total into `parts` whole numbers (remainder on first chunks)."""
    if parts <= 0 or total <= 0:
        return []
    if parts == 1:
        return [total]
    base, rem = divmod(total, parts)
    return [base + (1 if i < rem else 0) for i in range(parts)]


def _min_labels_per_pack_across_breakdown(breakdown: List[Dict[str, Any]]) -> int:
    """Strictest pack label cap when mixing sizes (10 rolls × labels/roll)."""
    caps = [
        labels_per_pack_unit(int(row['labels_per_roll']))
        for row in breakdown
        if int(row.get('labels_per_roll') or 0) > 0
    ]
    return min(caps) if caps else 0


def compute_wo_ctn_count(breakdown: List[Dict[str, Any]], max_packs_per_ctn: int) -> int:
    """
    Cartons needed for a WO — split when labels or packs exceed master limits.
    Example: VSLB4S 46275 labels, Large Roll 2000 → 20000/CTN → 3 cartons.
    """
    totals = aggregate_wo_totals(breakdown)
    total_packs = totals['total_packs']
    total_labels = totals['total_labels']
    if total_packs <= 0 or total_labels <= 0:
        return 0

    num_ctns = 1
    per_pack_labels = _min_labels_per_pack_across_breakdown(breakdown)
    if per_pack_labels > 0 and total_labels > per_pack_labels:
        num_ctns = max(num_ctns, math.ceil(total_labels / per_pack_labels))
    if max_packs_per_ctn > 0 and total_packs > max_packs_per_ctn:
        num_ctns = max(num_ctns, math.ceil(total_packs / max_packs_per_ctn))
    return num_ctns


def split_wo_into_ctn_chunks(
    breakdown: List[Dict[str, Any]],
    roll_items: List[Dict[str, Any]],
    max_packs_per_ctn: int,
) -> List[List[Dict[str, Any]]]:
    """
    Split a WO across cartons when total labels or packs exceed master limits.
    Each size qty is divided proportionally; rolls recalculated per chunk.
    """
    num_ctns = compute_wo_ctn_count(breakdown, max_packs_per_ctn)
    if num_ctns <= 0:
        return []
    if num_ctns <= 1:
        return [breakdown]

    chunk_lists: List[List[Dict[str, Any]]] = [[] for _ in range(num_ctns)]

    for row in breakdown:
        size_no = row['size_no']
        base_items = row.get('items') or []
        qty_parts = _split_integer(int(row['wo_quantity']), num_ctns)
        for i, part_qty in enumerate(qty_parts):
            if part_qty <= 0:
                continue
            alloc = compute_size_roll_allocation(roll_items, size_no, part_qty, base_items)
            if alloc:
                chunk_lists[i].append(alloc)

    return [chunk for chunk in chunk_lists if chunk]


def make_ctn_item_from_allocation(
    base_item: Dict[str, Any],
    allocation: Dict[str, Any],
) -> Dict[str, Any]:
    """Build a CTN line item from a size allocation row."""
    labels = int(allocation['wo_quantity'])
    return {
        **base_item,
        'size_no': allocation['size_no'],
        'labels_in_this_ctn': labels,
        'wo_quantity': labels,
        'qty_in_this_ctn': allocation['roll_count'],
        'inner_box_count': allocation['roll_count'],
        'pack_5000_count': allocation['pack_5000_units'],
        'inner_box_type': allocation['inner_box_type'],
    }
