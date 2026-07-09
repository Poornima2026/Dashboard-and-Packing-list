"""
Thermal department — Group 1 roll CTN allocation.

Uses thermal_roll_formula for all math. Rules:
  - Group 1 only — each WO standalone, never same-as
  - Per size: own roll type + roll count (formula module)
  - 1 WO → 1 CTN with all sizes when total packs fit chosen outer
  - Split WO across CTNs when total packs exceed large outer capacity
  - Outer: best-fit Small / Medium / Large by total pack units
"""
from typing import List, Dict, Any, Optional

from Packing.department_config import THERMAL_ROLL_TYPES, PACKING_METHOD_ROLLS
from Packing.services.master_lookup_service import (
    get_packing_list_master_id,
    resolve_packing_list_master,
)
from Packing.services.thermal_roll_service import (
    master_has_thermal_rolls,
    is_thermal_roll_type,
    build_thermal_size_breakdown,
    load_thermal_roll_items,
)
from Packing.services import thermal_roll_formula as formula


def is_thermal_roll_allocation(form01_id: int, product_code: str) -> bool:
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != 'THERMAL':
        return False
    return master_has_thermal_rolls(master['id'])


def prepare_thermal_inner_types_for_outer_lookup(inner_box_types: List[str]) -> List[str]:
    expanded = set(t for t in inner_box_types if t)
    if any(is_thermal_roll_type(t) for t in expanded):
        expanded.update(THERMAL_ROLL_TYPES)
        expanded.add(PACKING_METHOD_ROLLS)
    return list(expanded)


def outer_sub_box_matches_thermal_inner(outer_sub_box: Optional[str], inner_box_type: str) -> bool:
    if not inner_box_type:
        return False
    if outer_sub_box == inner_box_type:
        return True
    if is_thermal_roll_type(inner_box_type):
        return (outer_sub_box or '') in {*THERMAL_ROLL_TYPES, PACKING_METHOD_ROLLS}
    return False


def load_outer_boxes_for_thermal_allocation(
    form01_id: int,
    product_code: str,
    packing_list_master_id: int,
    filter_by_sub_box: bool = False,
    inner_box_types: Optional[List[str]] = None,
) -> List[dict]:
    from Packing.services.ctn_allocation_service import load_outer_boxes

    types = inner_box_types
    if filter_by_sub_box and types and is_thermal_roll_allocation(form01_id, product_code):
        types = prepare_thermal_inner_types_for_outer_lookup(types)
    return load_outer_boxes(packing_list_master_id, filter_by_sub_box, types)


def _pick_outer_by_type(outer_boxes: List[dict], box_type: str) -> Optional[dict]:
    matches = [b for b in outer_boxes if (b.get('box_type') or '').lower() == box_type.lower()]
    if not matches:
        return None
    return max(matches, key=lambda b: int(b.get('capacity') or 0))


def _select_outer_for_packs(total_packs: int, outer_boxes: List[dict]) -> Optional[dict]:
    from Packing.services.ctn_allocation_service import select_best_fit_outer_box

    if total_packs <= 0 or not outer_boxes:
        return None
    selected = select_best_fit_outer_box(total_packs, outer_boxes)
    if selected:
        return selected
    return max(outer_boxes, key=lambda b: int(b.get('capacity') or 0))


def _pick_outer_for_roll_type(outer_boxes: List[dict], roll_type: str) -> Optional[dict]:
    """Match outer box to roll type from master (e.g. Large Roll → cap 12, not 20)."""
    large_matches = [
        b for b in outer_boxes
        if (b.get('box_type') or '').lower() == 'large'
        and outer_sub_box_matches_thermal_inner(b.get('sub_box'), roll_type)
    ]
    if large_matches:
        return max(large_matches, key=lambda b: int(b.get('capacity') or 0))
    matches = [
        b for b in outer_boxes
        if outer_sub_box_matches_thermal_inner(b.get('sub_box'), roll_type)
    ]
    if matches:
        return max(matches, key=lambda b: int(b.get('capacity') or 0))
    return _pick_outer_by_type(outer_boxes, 'Large')


def allocate_thermal_roll_group01(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """Thermal roll CTN — Group 1, all sizes per WO, outer by total packs."""
    print("  -> Thermal Roll Group 1 (per-size rolls, all sizes per CTN)")

    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print("    WARN: No packing list master for product")
        return []

    breakdown = build_thermal_size_breakdown(wo_items, form01_id, product_code)
    if not breakdown:
        print("    WARN: No thermal roll breakdown")
        return []

    roll_items = load_thermal_roll_items(packing_list_master_id)
    totals = formula.aggregate_wo_totals(breakdown)
    total_packs = totals['total_packs']

    inner_types = list({row['inner_box_type'] for row in breakdown})
    outer_boxes = load_outer_boxes_for_thermal_allocation(
        form01_id, product_code, packing_list_master_id,
        filter_by_sub_box=True,
        inner_box_types=inner_types,
    )
    if not outer_boxes:
        from Packing.services.ctn_allocation_service import load_outer_boxes
        outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
    if not outer_boxes:
        print("    WARN: No outer boxes on master")
        return []

    primary_roll_type = breakdown[0]['inner_box_type']
    large_outer = _pick_outer_for_roll_type(outer_boxes, primary_roll_type) or max(
        outer_boxes, key=lambda b: int(b.get('capacity') or 0)
    )
    large_cap_packs = int(large_outer.get('capacity') or 0)
    if large_cap_packs <= 0:
        print("    WARN: Large outer capacity is zero")
        return []

    for entry in breakdown:
        print(
            f"       Size {entry['size_no']}: qty={entry['wo_quantity']}, "
            f"roll={entry['inner_box_type']} ({entry['labels_per_roll']}/roll), "
            f"rolls={entry['roll_count']}, packs={entry['pack_5000_units']}"
        )
    print(
        f"       WO totals: labels={totals['total_labels']}, packs={total_packs}, "
        f"max_labels/ctn={formula._min_labels_per_pack_across_breakdown(breakdown)}, "
        f"large_cap_packs={large_cap_packs}"
    )

    chunk_lists = formula.split_wo_into_ctn_chunks(breakdown, roll_items, large_cap_packs)

    ctns: List[Dict[str, Any]] = []
    current_ctn = starting_ctn

    for chunk in chunk_lists:
        chunk_packs = sum(int(r.get('pack_5000_units') or 0) for r in chunk)
        outer = _select_outer_for_packs(chunk_packs, outer_boxes) or large_outer
        ctn_items = [
            formula.make_ctn_item_from_allocation(row['items'][0], row)
            for row in chunk
            if row.get('items')
        ]
        size_list = ', '.join(
            f"{i['size_no']}:{i['labels_in_this_ctn']}" for i in ctn_items
        )
        ctns.append({
            'ctn_no': current_ctn,
            'items': ctn_items,
            'outer_box': outer,
            'total_inner_boxes': chunk_packs,
        })
        print(
            f"       OK CTN {current_ctn}: {outer.get('box_type')} "
            f"packs={chunk_packs} [{size_list}]"
        )
        current_ctn += 1

    return ctns
