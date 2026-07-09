"""
Qty-wise CTN allocation for RFID and OFFSET departments.

Rules:
  - Outer capacity from packing_list_items (box_category='outer', quantity field)
  - ctns_needed = ceil(total_wo_qty / chosen_outer_qty)
  - Colour code does NOT drive carton boundaries for RFID
  - OFFSET: strict one colour per carton — never mix colour codes;
    small colour totals pack all sizes in one CTN (e.g. 7URD 2212);
    large colour totals use multiple CTNs for that colour only (e.g. 7WFQ CTN 1,2,3)
"""
import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from Packing.department_config import DEPARTMENT_RFID, DEPARTMENT_OFFSET, QTY_WISE_DEPARTMENTS
from Packing.services.master_lookup_service import (
    get_packing_list_master_id,
    resolve_packing_list_master,
)


def _load_outer_helpers():
    from Packing.services.ctn_allocation_service import (
        load_outer_boxes,
        select_best_fit_outer_box,
        select_largest_outer_box,
    )
    return load_outer_boxes, select_best_fit_outer_box, select_largest_outer_box


def is_qty_wise_department(department_code: Optional[str]) -> bool:
    return (department_code or '') in QTY_WISE_DEPARTMENTS


def is_rfid_allocation(form01_id: int, product_code: str) -> bool:
    master = resolve_packing_list_master(form01_id, product_code)
    return bool(master and master.get('department_code') == DEPARTMENT_RFID)


def is_offset_allocation(form01_id: int, product_code: str) -> bool:
    master = resolve_packing_list_master(form01_id, product_code)
    return bool(master and master.get('department_code') == DEPARTMENT_OFFSET)


def is_qty_wise_allocation(form01_id: int, product_code: str) -> bool:
    master = resolve_packing_list_master(form01_id, product_code)
    return bool(master and is_qty_wise_department(master.get('department_code')))


def _total_qty(items: List[Dict[str, Any]]) -> int:
    return sum(int(i.get('wo_quantity') or 0) for i in items)


def _choose_outer_box(total_qty: int, outer_boxes: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not outer_boxes or total_qty <= 0:
        return None
    _, select_best_fit_outer_box, select_largest_outer_box = _load_outer_helpers()
    chosen = select_best_fit_outer_box(total_qty, outer_boxes)
    if chosen:
        return chosen
    return select_largest_outer_box(outer_boxes)


def _make_ctn_item(base_item: Dict[str, Any], qty: int) -> Dict[str, Any]:
    return {
        **base_item,
        'wo_quantity': qty,
        'qty_in_this_ctn': qty,
        'labels_in_this_ctn': qty,
    }


def _aggregate_by_colour_size(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge rows sharing the same colour code and size; keep source row ids."""
    merged: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for item in items:
        qty = int(item.get('wo_quantity') or 0)
        if qty <= 0:
            continue
        colour = str(item.get('wo_color') or '').strip()
        size = str(item.get('size_no') or '').strip()
        key = (colour, size)
        if key not in merged:
            merged[key] = {
                **item,
                'wo_color': colour,
                'size_no': size,
                'wo_quantity': 0,
                '_sources': [],
            }
        merged[key]['wo_quantity'] += qty
        merged[key]['_sources'].append({**item, 'wo_quantity': qty})
    return list(merged.values())


def _make_ctn_items_for_piece(unit: Dict[str, Any], chunk_qty: int) -> List[Dict[str, Any]]:
    """Emit one CTN line per source DB row when a colour+size unit is packed."""
    unit_total = int(unit.get('wo_quantity') or 0)
    sources = unit.get('_sources') or [{**unit, 'wo_quantity': unit_total}]
    if chunk_qty <= 0:
        return []

    if chunk_qty >= unit_total:
        return [_make_ctn_item(src, int(src.get('wo_quantity') or 0)) for src in sources]

    # Unit split across cartons — allocate chunk proportionally across source rows.
    result: List[Dict[str, Any]] = []
    remaining = chunk_qty
    for idx, src in enumerate(sources):
        src_qty = int(src.get('wo_quantity') or 0)
        if idx == len(sources) - 1:
            take = remaining
        else:
            take = min(src_qty, round(chunk_qty * src_qty / unit_total))
            remaining -= take
        if take > 0:
            result.append(_make_ctn_item(src, take))
    return result


def _chunks_for_atomic_unit(qty: int, cap: int) -> List[int]:
    """Split a colour+size total only when it exceeds carton capacity."""
    if qty <= 0:
        return []
    if qty <= cap:
        return [qty]
    chunks: List[int] = []
    remaining = qty
    while remaining > 0:
        take = min(remaining, cap)
        chunks.append(take)
        remaining -= take
    return chunks


def _pack_colour_group(
    units: List[Dict[str, Any]],
    cap: int,
) -> List[Dict[str, Any]]:
    """
    Pack one colour code only — never mixed with other colours.

    - If entire colour total <= cap → one CTN with all sizes (e.g. 7URD 2212)
    - If colour total > cap → multiple CTNs for that colour only (e.g. 7WFQ in CTN 1,2,3)
    - Same colour+size never split unless that size total > cap
    """
    if not units or cap <= 0:
        return []

    colour_total = sum(int(unit.get('wo_quantity') or 0) for unit in units)
    if colour_total <= cap:
        items: List[Dict[str, Any]] = []
        for unit in units:
            qty = int(unit.get('wo_quantity') or 0)
            if qty > 0:
                items.extend(_make_ctn_items_for_piece(unit, qty))
        if not items:
            return []
        return [{'used': colour_total, 'items': items, '_colour': units[0].get('wo_color', '')}]

    pieces: List[Tuple[Dict[str, Any], int]] = []
    for unit in units:
        qty = int(unit.get('wo_quantity') or 0)
        for chunk_qty in _chunks_for_atomic_unit(qty, cap):
            pieces.append((unit, chunk_qty))

    colour_bins = _pack_pieces_into_bins(pieces, cap)
    merged = _merge_underfull_bins(colour_bins, cap)
    for bin_data in merged:
        bin_data['_colour'] = units[0].get('wo_color', '')
    return merged


def _pack_pieces_into_bins(
    pieces: List[Tuple[Dict[str, Any], int]],
    cap: int,
) -> List[Dict[str, Any]]:
    """First-fit decreasing bin pack for atomic colour+size pieces."""
    if not pieces or cap <= 0:
        return []

    pieces = sorted(pieces, key=lambda piece: piece[1], reverse=True)
    bins: List[Dict[str, Any]] = []

    for unit, chunk_qty in pieces:
        placed = False
        for bin_data in bins:
            if bin_data['used'] + chunk_qty <= cap:
                bin_data['items'].extend(_make_ctn_items_for_piece(unit, chunk_qty))
                bin_data['used'] += chunk_qty
                placed = True
                break
        if not placed:
            bins.append({
                'used': chunk_qty,
                'items': _make_ctn_items_for_piece(unit, chunk_qty),
            })
    return bins


def _merge_underfull_bins(bins: List[Dict[str, Any]], cap: int) -> List[Dict[str, Any]]:
    """Combine partially filled cartons of the same colour when combined qty fits."""
    if len(bins) <= 1:
        return bins

    changed = True
    while changed:
        changed = False
        bins.sort(key=lambda bin_data: bin_data['used'])
        next_bins: List[Dict[str, Any]] = []
        skip = set()

        for i, left in enumerate(bins):
            if i in skip:
                continue
            merged = False
            for j in range(i + 1, len(bins)):
                if j in skip:
                    continue
                right = bins[j]
                if left['used'] + right['used'] <= cap:
                    next_bins.append({
                        'used': left['used'] + right['used'],
                        'items': left['items'] + right['items'],
                    })
                    skip.add(i)
                    skip.add(j)
                    changed = True
                    merged = True
                    break
            if not merged and i not in skip:
                next_bins.append(left)
        bins = next_bins

    return bins


def _distribute_offset_across_ctns(
    items: List[Dict[str, Any]],
    cap: int,
    outer_boxes: List[Dict[str, Any]],
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """
    Offset packing — strict one colour per carton:
      1. Each colour processed separately (7WFQ never with 7URD)
      2. Colour total <= cap → all sizes in one CTN (e.g. 7URD 2212)
      3. Colour total > cap → that colour only uses CTN 1, 2, 3…
      4. Same colour+size never split unless that size qty > cap
    """
    units = _aggregate_by_colour_size(items)
    if not units or cap <= 0:
        return []

    by_colour: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for unit in units:
        by_colour[str(unit.get('wo_color') or '').strip()].append(unit)

    bins: List[Dict[str, Any]] = []
    for colour in sorted(by_colour.keys()):
        colour_bins = _pack_colour_group(by_colour[colour], cap)
        bins.extend(colour_bins)

    _, select_best_fit_outer_box, _ = _load_outer_helpers()
    ctns: List[Dict[str, Any]] = []
    for idx, bin_data in enumerate(bins):
        used = bin_data['used']
        outer = select_best_fit_outer_box(used, outer_boxes) or _choose_outer_box(used, outer_boxes)
        if not outer:
            continue
        ctns.append({
            'ctn_no': starting_ctn + idx,
            'items': bin_data['items'],
            'outer_box': outer,
            'total_inner_boxes': used,
        })
    return ctns


def _distribute_items_across_ctns(
    items: List[Dict[str, Any]],
    cap: int,
    outer_boxes: List[Dict[str, Any]],
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """Greedy fill: pack up to `cap` label qty per carton (RFID)."""
    work = [
        {**item, '_remaining': int(item.get('wo_quantity') or 0)}
        for item in items
        if int(item.get('wo_quantity') or 0) > 0
    ]
    if not work or cap <= 0:
        return []

    ctns: List[Dict[str, Any]] = []
    current_ctn = starting_ctn

    while any(w['_remaining'] > 0 for w in work):
        ctn_items: List[Dict[str, Any]] = []
        used = 0
        for w in work:
            if w['_remaining'] <= 0 or used >= cap:
                continue
            put = min(w['_remaining'], cap - used)
            ctn_items.append(_make_ctn_item(w, put))
            w['_remaining'] -= put
            used += put

        if not ctn_items:
            break

        _, select_best_fit_outer_box, _ = _load_outer_helpers()
        outer = select_best_fit_outer_box(used, outer_boxes) or _choose_outer_box(used, outer_boxes)
        if not outer:
            break

        ctns.append({
            'ctn_no': current_ctn,
            'items': ctn_items,
            'outer_box': outer,
            'total_inner_boxes': used,
        })
        current_ctn += 1

    return ctns


def _colour_groups(items: List[Dict[str, Any]]) -> List[str]:
    return sorted({
        str(item.get('wo_color') or '').strip()
        for item in items
        if str(item.get('wo_color') or '').strip()
    })


def _allocate_qty_wise_core(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
    atomic_colour_size: bool = False,
) -> List[Dict[str, Any]]:
    load_outer_boxes, _, select_largest_outer_box = _load_outer_helpers()
    master_id = get_packing_list_master_id(form01_id, product_code)
    if not master_id:
        print(f"    WARN: No packing list master for product '{product_code}'")
        return []

    outer_boxes = load_outer_boxes(master_id, filter_by_sub_box=False)
    if not outer_boxes:
        print("    WARN: No outer boxes on master")
        return []

    total_qty = _total_qty(wo_items)
    if total_qty <= 0:
        return []

    chosen = _choose_outer_box(total_qty, outer_boxes)
    if not chosen:
        print("    WARN: No suitable outer box")
        return []

    cap = int(chosen.get('capacity') or 0)
    if cap <= 0:
        print("    WARN: Outer box capacity is zero")
        return []

    num_ctns = math.ceil(total_qty / cap)
    print(f"    Total qty={total_qty}, outer cap={cap}, ctns_needed={num_ctns}")

    split_outer = select_largest_outer_box(outer_boxes) or chosen
    split_cap = int(split_outer.get('capacity') or cap)
    if atomic_colour_size:
        return _distribute_offset_across_ctns(wo_items, split_cap, outer_boxes, starting_ctn)

    if num_ctns == 1:
        items = [_make_ctn_item(i, int(i.get('wo_quantity') or 0)) for i in wo_items if int(i.get('wo_quantity') or 0) > 0]
        if not items:
            return []
        return [{
            'ctn_no': starting_ctn,
            'items': items,
            'outer_box': chosen,
            'total_inner_boxes': total_qty,
        }]

    return _distribute_items_across_ctns(wo_items, split_cap, outer_boxes, starting_ctn)


def allocate_qty_wise_group01(
    wo_items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """Single WO — Group 1 qty-wise CTN allocation."""
    print("  -> Qty-wise Group 1 (RFID/OFFSET standalone WO)")

    if is_offset_allocation(form01_id, product_code):
        colours = _colour_groups(wo_items)
        if len(colours) > 1:
            print(f"    Offset colour groups (atomic pack): {', '.join(colours)}")
        return _allocate_qty_wise_core(
            wo_items, form01_id, product_code, starting_ctn, atomic_colour_size=True
        )

    return _allocate_qty_wise_core(wo_items, form01_id, product_code, starting_ctn)


def allocate_qty_wise_sameas(
    wo_items_dict: Dict[str, List[Dict[str, Any]]],
    form01_id: int,
    product_code: str,
    starting_ctn: int,
) -> List[Dict[str, Any]]:
    """OFFSET same-as set — combine all WOs, qty-wise CTN (colour does not split cartons)."""
    print(f"  -> Qty-wise Group 2 same-as ({len(wo_items_dict)} WO(s))")

    all_items: List[Dict[str, Any]] = []
    for wo_no in sorted(wo_items_dict.keys()):
        all_items.extend(wo_items_dict[wo_no])

    if is_offset_allocation(form01_id, product_code):
        colours = _colour_groups(all_items)
        if len(colours) > 1:
            print(f"    Offset same-as colour groups (atomic pack): {', '.join(colours)}")
        return _allocate_qty_wise_core(
            all_items, form01_id, product_code, starting_ctn, atomic_colour_size=True
        )

    return allocate_qty_wise_group01(all_items, form01_id, product_code, starting_ctn)
