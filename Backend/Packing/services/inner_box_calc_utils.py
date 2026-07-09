"""
Shared helpers for inner box / roll capacity calculations.

Permanent inner box type rule (PFL, Heatseal Box, Thermal rolls):
1. Per work order, find the size with the highest wo_quantity.
2. Load inner options from packing_list_items (box_category = inner) for that reference.
3. Select the type whose capacity is nearest to that highest quantity.
   Tie-break: prefer the larger capacity when distances are equal.

Examples:
- qty 977, Kandy=200, Large=1000 → Large (|1000-977| < |200-977|)
- qty 648, Kandy=500, Large=1000 → Kandy (|500-648| < |1000-648|)
"""
from typing import List, Dict, Any, Optional


def split_integer_quantity(total: int, weights: List[int]) -> List[int]:
    """
    Split total across weights proportionally; last chunk absorbs rounding remainder.

    Used when one WO/size row is packed across multiple CTNs so wo_quantity is never
    duplicated on every carton row.
    """
    if total <= 0 or not weights:
        return [0] * len(weights)
    total_weight = sum(int(w or 0) for w in weights)
    if total_weight <= 0:
        return [0] * len(weights)
    parts: List[int] = []
    assigned = 0
    for i, weight in enumerate(weights):
        if i == len(weights) - 1:
            parts.append(total - assigned)
        else:
            share = int(total * int(weight or 0) / total_weight)
            parts.append(share)
            assigned += share
    return parts


def wo_quantity_for_ctn_chunk(
    total_wo_qty: int,
    chunk_weight: int,
    total_weight: int,
    remaining_wo_qty: int,
    is_last_chunk: bool,
) -> int:
    """Return label/qty for one CTN chunk; last chunk always takes the remainder."""
    if total_wo_qty <= 0 or chunk_weight <= 0:
        return 0
    if is_last_chunk or chunk_weight >= total_weight:
        return max(0, remaining_wo_qty)
    share = int(total_wo_qty * chunk_weight / total_weight)
    return min(share, remaining_wo_qty)


def max_wo_quantity(workorder_items: List[Dict[str, Any]]) -> int:
    max_qty = 0
    for item in workorder_items:
        try:
            qty = int(item.get('wo_quantity', 0) or 0)
        except (TypeError, ValueError):
            qty = 0
        if qty > max_qty:
            max_qty = qty
    return max_qty


def _row_capacity(row: Dict[str, Any]) -> int:
    try:
        return int(row['quantity']) if row.get('quantity') else 0
    except (TypeError, ValueError):
        return 0


def select_best_capacity_fit(
    inner_items: List[Dict[str, Any]],
    target_qty: int,
) -> Optional[Dict[str, Any]]:
    """
    Pick the inner type whose capacity is nearest to target_qty.

    Example: qty 977 with Kandy=200 and Large=1000 → Large (|1000-977| < |200-977|).
    Tie-break: prefer the larger capacity when distances are equal.
    """
    candidates: List[tuple] = []
    for row in inner_items:
        capacity = _row_capacity(row)
        if capacity <= 0:
            continue
        distance = abs(capacity - target_qty)
        candidates.append((distance, -capacity, row))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]
