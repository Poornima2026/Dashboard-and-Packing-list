"""
Heatseal (HT) roll unit — Group 1 CTN allocation (master inner unit = Rolls only).

For inner Box masters (e.g. LB 2691 C/94 Cold Peel) use heatseal_inner_box_ctn_service.py.
"""
from typing import List, Dict, Any, Optional, Tuple

from Packing.department_config import (
    HEATSEAL_ROLL_TYPE,
    HEATSEAL_ROLL_TYPES_LEGACY,
    PACKING_METHOD_ROLLS,
)
from Packing.services.master_lookup_service import get_packing_list_master_id, resolve_packing_list_master
from Packing.services.heatseal_roll_service import (
    master_has_heatseal_rolls,
    is_heatseal_roll_type,
    calculate_heatseal_roll_count,
    calculate_pack_5000_units,
    build_size_roll_breakdown,
    load_heatseal_roll_items,
)
from Packing.services.heatseal_pack_formula import (
    labels_per_pack_unit,
    split_labels_into_pack_ctn_chunks,
    make_pack_ctn_item,
    partition_multi_pack_chunks,
    group_tail_items_into_combined_ctns,
)


def is_heatseal_roll_allocation(form01_id: int, product_code: str) -> bool:
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') != 'HT':
        return False
    return master_has_heatseal_rolls(master['id'])


def prepare_inner_box_types_for_outer_lookup(inner_box_types: List[str]) -> List[str]:
    expanded = set(t for t in inner_box_types if t)
    if any(is_heatseal_roll_type(t) for t in expanded):
        expanded.add(HEATSEAL_ROLL_TYPE)
        expanded.add(PACKING_METHOD_ROLLS)
        expanded.update(HEATSEAL_ROLL_TYPES_LEGACY)
    return list(expanded)


def outer_sub_box_matches_inner_type(outer_sub_box: Optional[str], inner_box_type: str) -> bool:
    if not inner_box_type:
        return False
    if outer_sub_box == inner_box_type:
        return True
    if is_heatseal_roll_type(inner_box_type):
        roll_outer_values = {HEATSEAL_ROLL_TYPE, PACKING_METHOD_ROLLS, *HEATSEAL_ROLL_TYPES_LEGACY}
        return (outer_sub_box or '') in roll_outer_values
    return False


def load_outer_boxes_for_allocation(
    form01_id: int,
    product_code: str,
    packing_list_master_id: int,
    filter_by_sub_box: bool = False,
    inner_box_types: Optional[List[str]] = None,
) -> List[dict]:
    from Packing.services.ctn_allocation_service import load_outer_boxes

    types = inner_box_types
    if filter_by_sub_box and types and is_heatseal_roll_allocation(form01_id, product_code):
        types = prepare_inner_box_types_for_outer_lookup(types)
    return load_outer_boxes(packing_list_master_id, filter_by_sub_box, types)


def filter_outer_boxes_by_inner_type(
    outer_boxes: List[dict],
    inner_box_type: str,
) -> List[dict]:
    return [
        box for box in outer_boxes
        if outer_sub_box_matches_inner_type(box.get('sub_box'), inner_box_type)
    ]


def _get_labels_per_roll(form01_id: int, product_code: str) -> int:
    master = resolve_packing_list_master(form01_id, product_code)
    if not master:
        return 0
    roll_items = load_heatseal_roll_items(master['id'])
    if not roll_items:
        return 0
    try:
        return int(roll_items[0]['quantity']) or 0
    except (TypeError, ValueError):
        return 0


def _pick_outer_by_type(outer_boxes: List[dict], box_type: str) -> Optional[dict]:
    matches = [b for b in outer_boxes if (b.get('box_type') or '').lower() == box_type.lower()]
    if not matches:
        return None
    return max(matches, key=lambda b: int(b.get('capacity') or 0))


def _is_xs_size(size_no: str) -> bool:
    normalized = (size_no or '').strip().upper().rstrip('/')
    return normalized == 'XS' or normalized.startswith('XS/')


def allocate_heatseal_roll_group01(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """HT Rolls master — Group 1 pack-unit CTN."""
    print("  -> Heatseal Roll Group 1")

    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        return []

    labels_per_roll = _get_labels_per_roll(form01_id, product_code)
    if labels_per_roll <= 0:
        return []

    outer_boxes = load_outer_boxes_for_allocation(
        form01_id, product_code, packing_list_master_id,
        filter_by_sub_box=True,
        inner_box_types=[HEATSEAL_ROLL_TYPE],
    )
    if not outer_boxes:
        from Packing.services.ctn_allocation_service import load_outer_boxes
        outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
    if not outer_boxes:
        return []

    large_outer = _pick_outer_by_type(outer_boxes, 'Large') or max(
        outer_boxes, key=lambda b: int(b.get('capacity') or 0)
    )
    medium_outer = _pick_outer_by_type(outer_boxes, 'Medium')
    large_cap_packs = int(large_outer.get('capacity') or 0)
    breakdown = build_size_roll_breakdown(wo_items, labels_per_roll)

    pending_ctns: List[Tuple[str, Dict[str, Any]]] = []
    pool_items: List[Dict[str, Any]] = []

    for entry in breakdown:
        size_no = entry['size_no']
        base_item = entry['items'][0]
        total_labels = entry['wo_quantity']
        pack_units = entry['pack_5000_units']
        pack_ctn_chunks = split_labels_into_pack_ctn_chunks(
            total_labels, labels_per_roll, large_cap_packs
        )

        if _is_xs_size(size_no) and medium_outer is not None:
            pending_ctns.append((
                'medium_single',
                {
                    'items': [make_pack_ctn_item(base_item, total_labels, labels_per_roll, HEATSEAL_ROLL_TYPE)],
                    'outer_box': medium_outer,
                    'sort_qty': total_labels,
                },
            ))
            continue

        if len(pack_ctn_chunks) > 1:
            full_chunks, tail_chunks = partition_multi_pack_chunks(
                pack_ctn_chunks, labels_per_roll
            )
            for chunk_labels in full_chunks:
                pending_ctns.append((
                    'large_single',
                    {
                        'items': [make_pack_ctn_item(base_item, chunk_labels, labels_per_roll, HEATSEAL_ROLL_TYPE)],
                        'outer_box': large_outer,
                        'sort_qty': chunk_labels,
                    },
                ))
            for chunk_labels in tail_chunks:
                pool_items.append(
                    make_pack_ctn_item(base_item, chunk_labels, labels_per_roll, HEATSEAL_ROLL_TYPE)
                )
            continue

        chunk_labels = pack_ctn_chunks[0]
        if pack_units >= large_cap_packs:
            pending_ctns.append((
                'large_single',
                {
                    'items': [make_pack_ctn_item(base_item, chunk_labels, labels_per_roll, HEATSEAL_ROLL_TYPE)],
                    'outer_box': large_outer,
                    'sort_qty': chunk_labels,
                },
            ))
            continue

        pool_items.append(make_pack_ctn_item(base_item, chunk_labels, labels_per_roll, HEATSEAL_ROLL_TYPE))

    if pool_items:
        per_pack_cap = labels_per_pack_unit(labels_per_roll)
        for bin_items in group_tail_items_into_combined_ctns(
            pool_items, per_pack_cap, large_cap_packs
        ):
            pending_ctns.insert(0, (
                'combined',
                {
                    'items': bin_items,
                    'outer_box': large_outer,
                    'sort_qty': sum(i['labels_in_this_ctn'] for i in bin_items),
                },
            ))

    pending_ctns.sort(key=lambda x: ({'large_single': 0, 'combined': 1, 'medium_single': 99}[x[0]], -x[1]['sort_qty']))

    ctns: List[Dict[str, Any]] = []
    current_ctn = starting_ctn
    for _, payload in pending_ctns:
        items = payload['items']
        total_packs = sum(i.get('pack_5000_count', 0) or 0 for i in items)
        ctns.append({
            'ctn_no': current_ctn,
            'items': items,
            'outer_box': payload['outer_box'],
            'total_inner_boxes': total_packs,
        })
        current_ctn += 1

    return ctns
