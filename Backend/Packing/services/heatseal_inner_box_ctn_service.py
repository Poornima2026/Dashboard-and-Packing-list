"""
Heatseal (HT) inner BOX — Group 1 pack CTN allocation.

For references like LB 2691 C/94 Cold Peel (master inner = Box, Large = 1000 labels):
  - Inner box per size (Large / Kandy), NOT Rolls unit on master
  - 10 inner units = 1 pack; multi-pack sizes → one CTN per pack unit
  - Example: M=36706 → CTNs show 10000, 10000, 10000, 6706
"""
from typing import List, Dict, Any, Optional, Tuple

from Packing.department_config import PFL_INNER_BOX_TYPES
from Packing.services.master_lookup_service import get_packing_list_master_id, resolve_packing_list_master
from Packing.services.heatseal_inner_box_service import (
    is_heatseal_inner_box_pack_allocation,
    is_heatseal_box_type,
    build_heatseal_box_size_breakdown,
)
from Packing.services.heatseal_pack_formula import (
    split_labels_into_pack_ctn_chunks,
    make_pack_ctn_item,
    labels_per_pack_unit,
    partition_multi_pack_chunks,
    group_tail_items_into_combined_ctns,
)


def prepare_inner_box_types_for_outer_lookup(inner_box_types: List[str]) -> List[str]:
    expanded = set(t for t in inner_box_types if t)
    if any(is_heatseal_box_type(t) for t in expanded):
        expanded.update(PFL_INNER_BOX_TYPES)
    return list(expanded)


def outer_sub_box_matches_inner_type(outer_sub_box: Optional[str], inner_box_type: str) -> bool:
    if not inner_box_type:
        return False
    return (outer_sub_box or '') == inner_box_type


def load_outer_boxes_for_allocation(
    form01_id: int,
    product_code: str,
    packing_list_master_id: int,
    filter_by_sub_box: bool = False,
    inner_box_types: Optional[List[str]] = None,
) -> List[dict]:
    from Packing.services.ctn_allocation_service import load_outer_boxes

    types = inner_box_types
    if filter_by_sub_box and types and is_heatseal_inner_box_pack_allocation(form01_id, product_code):
        types = prepare_inner_box_types_for_outer_lookup(types)
    return load_outer_boxes(packing_list_master_id, filter_by_sub_box, types)


def _pick_outer_by_type(outer_boxes: List[dict], box_type: str) -> Optional[dict]:
    matches = [b for b in outer_boxes if (b.get('box_type') or '').lower() == box_type.lower()]
    if not matches:
        return None
    return max(matches, key=lambda b: int(b.get('capacity') or 0))


def _is_xs_size(size_no: str) -> bool:
    normalized = (size_no or '').strip().upper().rstrip('/')
    return normalized == 'XS' or normalized.startswith('XS/')


def allocate_heatseal_inner_box_pack_group01(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """HT inner Box Group 1 — pack-unit CTN rows (Cold Peel pattern)."""
    print("  -> Heatseal Inner Box Group 1 (pack-unit CTN per size)")

    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print("    WARN: No packing list master for product")
        return []

    breakdown = build_heatseal_box_size_breakdown(wo_items, form01_id, product_code)
    if not breakdown:
        print("    WARN: No inner box breakdown")
        return []

    inner_types = list({row['inner_box_type'] for row in breakdown})
    outer_boxes = load_outer_boxes_for_allocation(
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

    large_outer = _pick_outer_by_type(outer_boxes, 'Large') or max(
        outer_boxes, key=lambda b: int(b.get('capacity') or 0)
    )
    medium_outer = _pick_outer_by_type(outer_boxes, 'Medium')
    large_cap_packs = int(large_outer.get('capacity') or 0)

    pending_ctns: List[Tuple[str, Dict[str, Any]]] = []
    pool_items: List[Dict[str, Any]] = []

    for entry in breakdown:
        size_no = entry['size_no']
        base_item = entry['items'][0]
        total_labels = int(entry['wo_quantity'] or 0)
        labels_per_unit = int(entry['labels_per_unit'] or 0)
        inner_type = entry['inner_box_type']
        pack_units = int(entry['pack_5000_units'] or 0)
        pack_ctn_chunks = split_labels_into_pack_ctn_chunks(
            total_labels, labels_per_unit, large_cap_packs
        )

        print(
            f"       Size {size_no}: qty={total_labels}, inner={inner_type} "
            f"({labels_per_unit}/unit), units={entry['inner_unit_count']}, "
            f"packs={pack_units}, ctn_chunks={pack_ctn_chunks}"
        )

        if _is_xs_size(size_no) and medium_outer is not None:
            pending_ctns.append((
                'medium_single',
                {
                    'items': [make_pack_ctn_item(base_item, total_labels, labels_per_unit, inner_type)],
                    'outer_box': medium_outer,
                    'sort_qty': total_labels,
                },
            ))
            continue

        if len(pack_ctn_chunks) > 1:
            full_chunks, tail_chunks = partition_multi_pack_chunks(
                pack_ctn_chunks, labels_per_unit
            )
            for chunk_labels in full_chunks:
                pending_ctns.append((
                    'large_single',
                    {
                        'items': [make_pack_ctn_item(base_item, chunk_labels, labels_per_unit, inner_type)],
                        'outer_box': large_outer,
                        'sort_qty': chunk_labels,
                    },
                ))
            for chunk_labels in tail_chunks:
                pool_items.append(
                    make_pack_ctn_item(base_item, chunk_labels, labels_per_unit, inner_type)
                )
            continue

        chunk_labels = pack_ctn_chunks[0]
        if pack_units >= large_cap_packs:
            pending_ctns.append((
                'large_single',
                {
                    'items': [make_pack_ctn_item(base_item, chunk_labels, labels_per_unit, inner_type)],
                    'outer_box': large_outer,
                    'sort_qty': chunk_labels,
                },
            ))
            continue

        pool_items.append(make_pack_ctn_item(base_item, chunk_labels, labels_per_unit, inner_type))

    if pool_items:
        max_labels_per_unit = max(
            (int(e['labels_per_unit']) for e in breakdown),
            default=1000,
        )
        per_pack_cap = labels_per_pack_unit(max_labels_per_unit)
        for bin_items in group_tail_items_into_combined_ctns(
            pool_items, per_pack_cap, large_cap_packs
        ):
            pool_labels = sum(i['labels_in_this_ctn'] for i in bin_items)
            pending_ctns.insert(0, (
                'combined',
                {
                    'items': bin_items,
                    'outer_box': large_outer,
                    'sort_qty': pool_labels,
                },
            ))

    def _sort_key(item: Tuple[str, Dict[str, Any]]) -> Tuple[int, int]:
        kind, payload = item
        kind_order = {'large_single': 0, 'combined': 1, 'medium_single': 99}
        return (kind_order.get(kind, 9), -payload.get('sort_qty', 0))

    pending_ctns.sort(key=_sort_key)

    ctns: List[Dict[str, Any]] = []
    current_ctn = starting_ctn
    for _, payload in pending_ctns:
        outer = payload['outer_box']
        items = payload['items']
        total_packs = sum(i.get('pack_5000_count', 0) or 0 for i in items)
        size_list = ', '.join(
            f"{i.get('size_no')}:{i.get('labels_in_this_ctn')}" for i in items
        )
        ctns.append({
            'ctn_no': current_ctn,
            'items': items,
            'outer_box': outer,
            'total_inner_boxes': total_packs,
        })
        print(
            f"       OK CTN {current_ctn}: {outer.get('box_type')} "
            f"packs={total_packs} [{size_list}]"
        )
        current_ctn += 1

    return ctns
