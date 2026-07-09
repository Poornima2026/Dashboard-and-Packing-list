"""
CTN Allocation Service - Based on 4 Scenarios

TWO GROUP approach (permanent rules for all forms / references):

GROUP 1 — Same-as WO NOT included (standalone WOs):
  Scenario 01: One WO → one outer box (all inner boxes fit)
  Scenario 02: One WO → multiple outers (split by size / capacity)
  Heatseal ROLLS only (master inner method = Rolls): Group 1 roll algorithm — never same-as
  Thermal ROLLS: Group 1 per-size roll CTN — never same-as, sizes not mixed in one CTN

GROUP 2 — Same-as order set (multiple WOs share main_workorder_no):
  Applies to PFL, Thermal Box, and Heatseal BOX references (same inner types as PFL).
  Scenario 03: ALL WOs in the set → ONE outer box when homogeneous type and total fits.
  Scenario 04: Multiple outers — split oversized WOs (Scenario 02), then pack remaining
    whole WOs together into shared cartons when combined count fits (same-as stay together).

Outer box selection (all scenarios):
  - Filter by inner_box_type (sub_box) when the set is homogeneous
  - Best-fit = minimum unused capacity
  - Tie-break: totals < 20 → prefer Medium; totals >= 20 → prefer Large

Always recalculate inner_box_count before allocation.
When a WO/size is split across multiple CTNs, wo_quantity must be split too — never
copy the full order quantity onto every carton row.
Clear stale packing_list_final_rows after CTN re-allocation / on load mismatch.
"""

from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import math
import re

from Packing.services.inner_box_calc_utils import (
    split_integer_quantity,
    wo_quantity_for_ctn_chunk,
)

# Import database connection - same way as other service files
from database import get_packinglist_connection
from Packing.services.master_lookup_service import (
    get_packing_list_master_id as resolve_master_id,
)
from Packing.services.heatseal_roll_ctn_service import (
    load_outer_boxes_for_allocation,
    filter_outer_boxes_by_inner_type,
    is_heatseal_roll_allocation,
    allocate_heatseal_roll_group01,
)
from Packing.services.heatseal_inner_box_ctn_service import (
    is_heatseal_inner_box_pack_allocation,
    allocate_heatseal_inner_box_pack_group01,
)
from Packing.services.thermal_roll_ctn_service import (
    is_thermal_roll_allocation,
    allocate_thermal_roll_group01,
)
from Packing.services.qty_wise_ctn_service import (
    is_rfid_allocation,
    is_qty_wise_allocation,
    allocate_qty_wise_group01,
    allocate_qty_wise_sameas,
)
from Packing.services.flds_service import get_workorders_missing_flds, sync_flds_breakdown_for_form01

# Work orders that are NOT same-as set: always allocate as GROUP 1 (separate CTN each)
# These WOs are excluded from same-as grouping even if they share main_workorder_no
ALWAYS_SEPARATE_CTN_WORK_ORDERS = frozenset({'SW02085272W', 'SW02085292W'})

# When best-fit ties on capacity waste, prefer Large outer from this inner-box total upward
LARGE_OUTER_PREFER_MIN_BOXES = 20


def _wo_total_inner_boxes(items: List[Dict[str, Any]]) -> int:
    return sum(item.get('inner_box_count', 0) or 0 for item in items)


def _sameas_has_mixed_inner_types(wo_items_dict: Dict[str, List[Dict[str, Any]]]) -> bool:
    types_seen = set()
    for items in wo_items_dict.values():
        for item in items:
            types_seen.add(item.get('inner_box_type') or 'UNKNOWN')
    return len(types_seen) > 1


def _outer_boxes_for_homogeneous_inner_type(
    outer_boxes: List[Dict[str, Any]],
    wo_items_dict: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Kandy WOs → Kandy outers only (avoids picking wrong sub_box)."""
    inner_types = {
        item.get('inner_box_type')
        for items in wo_items_dict.values()
        for item in items
        if item.get('inner_box_type')
    }
    if len(inner_types) == 1:
        filtered = filter_outer_boxes_by_inner_type(outer_boxes, next(iter(inner_types)))
        if filtered:
            return filtered
    return outer_boxes


def _sameas_needs_multi_ctn(
    wo_items_dict: Dict[str, List[Dict[str, Any]]],
    outer_boxes: List[Dict[str, Any]],
) -> bool:
    """True when any inner type in the set exceeds one outer carton capacity."""
    if _sameas_has_mixed_inner_types(wo_items_dict):
        return True

    type_totals: Dict[str, int] = defaultdict(int)
    for items in wo_items_dict.values():
        for item in items:
            inner_type = item.get('inner_box_type') or 'UNKNOWN'
            type_totals[inner_type] += item.get('inner_box_count', 0) or 0

    for inner_type, type_total in type_totals.items():
        if type_total <= 0:
            continue
        filtered_boxes = filter_outer_boxes_by_inner_type(outer_boxes, inner_type)
        if not filtered_boxes:
            return True
        max_capacity = max(b['capacity'] for b in filtered_boxes)
        if type_total > max_capacity:
            return True
    return False


def sameas_set_fits_single_outer(
    wo_items_dict: Dict[str, List[Dict[str, Any]]],
    outer_boxes: List[Dict[str, Any]],
) -> bool:
    """
    Group 2 Scenario 03 gate — permanent rule for all future same-as sets.
    All WOs pack into ONE outer when homogeneous type and total inner boxes fit.
    """
    if len(wo_items_dict) < 2:
        return False
    if _sameas_needs_multi_ctn(wo_items_dict, outer_boxes):
        return False

    total_inner_boxes = sum(
        _wo_total_inner_boxes(items) for items in wo_items_dict.values()
    )
    if total_inner_boxes <= 0:
        return False

    boxes_for_fit = _outer_boxes_for_homogeneous_inner_type(outer_boxes, wo_items_dict)
    return select_best_fit_outer_box(total_inner_boxes, boxes_for_fit) is not None


def parse_dimension(dimension_str: str) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """
    Parse dimension string like "25(H) * 30(W) * 40(L)" into (H, W, L) tuple
    Returns (None, None, None) if parsing fails
    """
    if not dimension_str:
        return (None, None, None)

    # Extract H, W, L values using regex
    h_match = re.search(r'(\d+(?:\.\d+)?)\s*\(H\)', dimension_str, re.IGNORECASE)
    w_match = re.search(r'(\d+(?:\.\d+)?)\s*\(W\)', dimension_str, re.IGNORECASE)
    l_match = re.search(r'(\d+(?:\.\d+)?)\s*\(L\)', dimension_str, re.IGNORECASE)

    dimension_h = float(h_match.group(1)) if h_match else None
    dimension_w = float(w_match.group(1)) if w_match else None
    dimension_l = float(l_match.group(1)) if l_match else None

    return (dimension_h, dimension_w, dimension_l)


def get_packing_list_master_id(form01_id: int, product_code: str) -> Optional[int]:
    """Resolve master by customer + reference (reference is department-specific)."""
    return resolve_master_id(form01_id, product_code)


def load_outer_boxes(packing_list_master_id: int, filter_by_sub_box: bool = False,
                     inner_box_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    Step 5/6: Load All Possible Outer Boxes

    Args:
        packing_list_master_id: Packing list master ID
        filter_by_sub_box: If True, filter by inner box types (Scenario 01 only)
        inner_box_types: List of inner box types to filter by
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            if filter_by_sub_box and inner_box_types:
                # Scenario 01: Filter by sub_box
                placeholders = ','.join(['%s'] * len(inner_box_types))
                cursor.execute(f"""
                    SELECT box_type, quantity as capacity, dimension, sub_box, weight
                    FROM packing_list_items
                    WHERE packing_list_id = %s
                      AND box_category = 'outer'
                      AND sub_box IN ({placeholders})
                    ORDER BY quantity ASC
                """, (packing_list_master_id, *inner_box_types))
                rows = cursor.fetchall()
            else:
                # Scenarios 02, 03, 04: Do NOT filter by sub_box
                cursor.execute("""
                    SELECT box_type, quantity as capacity, dimension, sub_box, weight
                    FROM packing_list_items
                    WHERE packing_list_id = %s
                      AND box_category = 'outer'
                    ORDER BY quantity ASC
                """, (packing_list_master_id,))
                rows = cursor.fetchall()

            # Parse dimension string for each row
            result = []
            for row in rows:
                dimension_h, dimension_w, dimension_l = parse_dimension(row.get('dimension', ''))
                weight = row.get('weight', 0) or 0
                weight = float(weight) if weight else 0.0
                result.append({
                    'box_type': row['box_type'],
                    'capacity': row['capacity'],
                    'dimension_h': dimension_h,
                    'dimension_w': dimension_w,
                    'dimension_l': dimension_l,
                    'sub_box': row.get('sub_box'),
                    'weight': weight
                })
            return result
    finally:
        conn.close()


def select_best_fit_outer_box(total_inner_boxes: int, outer_boxes: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Step 7: Select the Most Suitable Outer Box (Best-Fit)
    Choose box where: capacity >= total_inner_boxes
    From those, select: MIN(capacity - total_inner_boxes)
    Ties: totals < 20 prefer Medium; totals >= 20 prefer Large; else smallest volume.
    """
    if total_inner_boxes <= 0:
        return None

    suitable_boxes = [box for box in outer_boxes if box['capacity'] >= total_inner_boxes]

    if not suitable_boxes:
        return None

    min_waste = min(box['capacity'] - total_inner_boxes for box in suitable_boxes)
    candidates = [box for box in suitable_boxes if box['capacity'] - total_inner_boxes == min_waste]
    if len(candidates) == 1:
        return candidates[0]

    if total_inner_boxes >= LARGE_OUTER_PREFER_MIN_BOXES:
        large = [b for b in candidates if (b.get('box_type') or '').lower() == 'large']
        if large:
            return large[0]

    medium = [b for b in candidates if (b.get('box_type') or '').lower() == 'medium']
    if medium:
        return medium[0]

    return min(
        candidates,
        key=lambda box: (
            (box.get('dimension_h') or 0)
            * (box.get('dimension_w') or 0)
            * (box.get('dimension_l') or 0)
        ),
    )


def select_largest_outer_box(outer_boxes: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    For Primary Allocation: Select outer box with largest capacity
    """
    if not outer_boxes:
        return None
    return max(outer_boxes, key=lambda box: box['capacity'])


def allocate_scenario_01(wo_items: List[Dict[str, Any]], form01_id: int, product_code: str,
                         starting_ctn: int) -> List[Dict[str, Any]]:
    """
    Scenario 01: Single WO → Single CTN
    - One work order, all inner boxes fit in one outer box
    - Filter outer boxes by sub_box (inner box type)
    - Select most suitable outer box (minimum unused capacity)
    """
    print(f"  -> Scenario 01: Single WO -> Single CTN")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    WARN: No packing list found for product {product_code}")
        return []

    # Step 3 & 4: Calculate total inner boxes
    total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in wo_items)

    # Step 5 & 6: Load and filter outer boxes by inner box type
    inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
    outer_boxes = load_outer_boxes_for_allocation(
        form01_id, product_code, packing_list_master_id,
        filter_by_sub_box=True, inner_box_types=inner_box_types,
    )

    if not outer_boxes:
        print(f"    WARN: No suitable outer boxes found")
        return []

    # Step 7: Select best-fit outer box
    selected_box = select_best_fit_outer_box(total_inner_boxes, outer_boxes)

    if not selected_box:
        print(f"    WARN: No outer box can fit {total_inner_boxes} inner boxes")
        return []

    print(f"    OK Selected: {selected_box['box_type']} (capacity: {selected_box['capacity']}, used: {total_inner_boxes})")

    # Step 8 & 9: Create single CTN
    return [{
        'ctn_no': starting_ctn,
        'items': wo_items,
        'outer_box': selected_box,
        'total_inner_boxes': total_inner_boxes
    }]


def allocate_scenario_02(wo_items: List[Dict[str, Any]], form01_id: int, product_code: str,
                         starting_ctn: int) -> List[Dict[str, Any]]:
    """
    Scenario 02: Single WO → Multiple CTNs (SIZE GROUPING APPROACH)
    - One work order, inner boxes cannot fit in single outer box
    - Step 1: Group items by size_no
    - Step 2: Sort size groups by total inner_box_count DESC (largest size first)
    - Step 3: For each size group:
        a) Check if it fits in one outer box → allocate to one CTN
        b) If not, split across multiple CTNs
    - Step 4: Optimize remaining small sizes by grouping them together
    """
    print(f"  -> Scenario 02: Single WO -> Multiple CTNs (Size Grouping)")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    WARN: No packing list found for product {product_code}")
        return []

    # Step 5: Load outer boxes filtered by sub_box
    inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
    outer_boxes = load_outer_boxes_for_allocation(
        form01_id, product_code, packing_list_master_id,
        filter_by_sub_box=True, inner_box_types=inner_box_types,
    )

    if not outer_boxes:
        print(f"    WARN: No outer boxes found")
        return []

    # Get largest outer box capacity for reference
    largest_box = select_largest_outer_box(outer_boxes)
    max_capacity = largest_box['capacity'] if largest_box else 0

    # Step 6: Group items by size_no and calculate total inner_box_count per size
    from collections import defaultdict
    size_groups = defaultdict(list)

    for item in wo_items:
        size_no = item.get('size_no', 'UNKNOWN')
        size_groups[size_no].append(item)

    # Calculate total inner_box_count for each size group
    size_totals = []
    for size_no, items in size_groups.items():
        total_boxes = sum(item.get('inner_box_count', 0) or 0 for item in items)
        size_totals.append({
            'size_no': size_no,
            'items': items,
            'total_inner_boxes': total_boxes
        })

    # Step 7: Sort size groups by total_inner_boxes DESC (largest size first)
    size_totals.sort(key=lambda x: x['total_inner_boxes'], reverse=True)

    print(f"    Size groups (sorted by quantity):")
    for sg in size_totals:
        print(f"       Size {sg['size_no']}: {sg['total_inner_boxes']} inner boxes")

    # Step 8: Separate large sizes (need individual CTNs) from small sizes (can be grouped)
    # Threshold: If a size needs more than 50% of max capacity, allocate separately
    threshold = max_capacity * 0.5

    large_sizes = []  # Sizes that need their own CTN(s)
    small_sizes = []  # Sizes that can be grouped together

    for size_group in size_totals:
        if size_group['total_inner_boxes'] > threshold:
            large_sizes.append(size_group)
        else:
            small_sizes.append(size_group)

    print(f"    Large sizes (allocated separately): {len(large_sizes)}")
    print(f"    Small sizes (can be grouped): {len(small_sizes)}")

    # Step 9: Allocate large sizes first (each gets its own CTN or multiple CTNs)
    ctns = []
    current_ctn = starting_ctn

    for size_group in large_sizes:
        size_no = size_group['size_no']
        items = size_group['items']
        total_boxes = size_group['total_inner_boxes']

        print(f"    Allocating Size {size_no} ({total_boxes} boxes)...")

        # Check if this size fits in one outer box
        if total_boxes <= max_capacity:
            # Fits in one CTN
            best_fit = select_best_fit_outer_box(total_boxes, outer_boxes)
            if best_fit:
                ctns.append({
                    'ctn_no': current_ctn,
                    'items': items,
                    'outer_box': best_fit,
                    'total_inner_boxes': total_boxes
                })
                print(f"       OK CTN {current_ctn}: {best_fit['box_type']} (capacity: {best_fit['capacity']}, used: {total_boxes}) - Size {size_no} only")
                current_ctn += 1
        else:
            # Needs multiple CTNs - split this size across multiple CTNs
            remaining_boxes = total_boxes
            items_with_remaining = []
            for item in items:
                total_boxes_for_item = int(item.get('inner_box_count', 0) or 0)
                total_wo_for_item = int(item.get('wo_quantity', 0) or 0)
                items_with_remaining.append({
                    **item,
                    'remaining_qty': total_boxes_for_item,
                    'remaining_wo_qty': total_wo_for_item,
                    '_split_total_boxes': total_boxes_for_item,
                })

            while remaining_boxes > 0:
                outer_box = select_largest_outer_box(outer_boxes)
                if not outer_box:
                    print(f"       WARN: No outer box available")
                    break

                capacity = outer_box['capacity']
                ctn_items = []
                used_capacity = 0

                # Fill this CTN with items from this size group
                for item in items_with_remaining:
                    if item['remaining_qty'] <= 0:
                        continue

                    put_qty = min(item['remaining_qty'], capacity - used_capacity)

                    if put_qty > 0:
                        total_boxes_for_item = int(item.get('_split_total_boxes', 0) or 0)
                        total_wo_for_item = int(item.get('wo_quantity', 0) or 0)
                        is_last_chunk = (item['remaining_qty'] - put_qty) <= 0
                        labels_in_this_ctn = wo_quantity_for_ctn_chunk(
                            total_wo_for_item,
                            put_qty,
                            total_boxes_for_item,
                            int(item.get('remaining_wo_qty', 0) or 0),
                            is_last_chunk,
                        )
                        item['remaining_wo_qty'] = int(item.get('remaining_wo_qty', 0) or 0) - labels_in_this_ctn
                        ctn_items.append({
                            **item,
                            'qty_in_this_ctn': put_qty,
                            'labels_in_this_ctn': labels_in_this_ctn,
                        })
                        item['remaining_qty'] -= put_qty
                        used_capacity += put_qty

                    if used_capacity >= capacity:
                        break

                if ctn_items:
                    ctns.append({
                        'ctn_no': current_ctn,
                        'items': ctn_items,
                        'outer_box': outer_box,
                        'total_inner_boxes': used_capacity
                    })
                    print(f"       OK CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {used_capacity}) - Size {size_no} only")
                    current_ctn += 1
                    remaining_boxes -= used_capacity
                else:
                    break

    # Step 10: Optimize small sizes - group them together
    if small_sizes:
        print(f"    Grouping small sizes together...")

        # Collect all items from small sizes
        all_small_items = []
        for size_group in small_sizes:
            all_small_items.extend(size_group['items'])

        # Calculate total boxes for small sizes
        total_small_boxes = sum(item.get('inner_box_count', 0) or 0 for item in all_small_items)

        # Try to fit in one CTN first
        if total_small_boxes <= max_capacity:
            best_fit = select_best_fit_outer_box(total_small_boxes, outer_boxes)
            if best_fit:
                size_list = ', '.join([sg['size_no'] for sg in small_sizes])
                ctns.append({
                    'ctn_no': current_ctn,
                    'items': all_small_items,
                    'outer_box': best_fit,
                    'total_inner_boxes': total_small_boxes
                })
                print(f"       OK CTN {current_ctn}: {best_fit['box_type']} (capacity: {best_fit['capacity']}, used: {total_small_boxes}) - Mixed sizes ({size_list})")
                current_ctn += 1
        else:
            # Small sizes still need multiple CTNs
            # Pack size groups as units - each size_no stays together in one CTN
            # Use greedy algorithm with look-ahead to optimize packing
            remaining_size_groups = list(small_sizes)  # Copy the list

            while remaining_size_groups:
                outer_box = select_largest_outer_box(outer_boxes)
                if not outer_box:
                    print(f"       WARN: No outer box available")
                    break

                capacity = outer_box['capacity']
                ctn_items = []
                used_capacity = 0
                sizes_in_ctn = []

                # Greedy packing with look-ahead: try to fit as many complete size groups as possible
                i = 0
                while i < len(remaining_size_groups):
                    size_group = remaining_size_groups[i]
                    size_boxes = size_group['total_inner_boxes']

                    # Check if this size group fits in remaining capacity
                    if used_capacity + size_boxes <= capacity:
                        # Add entire size group to this CTN
                        ctn_items.extend(size_group['items'])
                        used_capacity += size_boxes
                        sizes_in_ctn.append(size_group['size_no'])
                        remaining_size_groups.pop(i)
                        # Don't increment i since we removed an element
                    else:
                        # This size doesn't fit - move to next size
                        i += 1

                # Create CTN if we have items
                if ctn_items:
                    size_list = ', '.join(sizes_in_ctn)
                    ctns.append({
                        'ctn_no': current_ctn,
                        'items': ctn_items,
                        'outer_box': outer_box,
                        'total_inner_boxes': used_capacity
                    })
                    print(f"       OK CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {used_capacity}) - Mixed sizes ({size_list})")
                    current_ctn += 1
                else:
                    # No size group fits - this shouldn't happen if logic is correct
                    # But if it does, allocate the first remaining size group alone
                    if remaining_size_groups:
                        size_group = remaining_size_groups.pop(0)
                        ctns.append({
                            'ctn_no': current_ctn,
                            'items': size_group['items'],
                            'outer_box': outer_box,
                            'total_inner_boxes': size_group['total_inner_boxes']
                        })
                        print(f"       OK CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {size_group['total_inner_boxes']}) - Size {size_group['size_no']} only")
                        current_ctn += 1
                    else:
                        break

    return ctns


def allocate_scenario_03(wo_items_dict: Dict[str, List[Dict[str, Any]]], form01_id: int,
                         product_code: str, starting_ctn: int) -> List[Dict[str, Any]]:
    """
    Scenario 03: Same-As WO Set → Single CTN
    - Multiple WOs in one group (main_wo_no)
    - All inner boxes from all WOs combined fit in one outer box
    - Select best-fit outer box (minimum unused capacity)
    - Do NOT filter by sub_box
    """
    print(f"  -> Scenario 03: Same-As WO Set -> Single CTN")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    WARN: No packing list found for product {product_code}")
        return []

    # Step 4 & 5: Collect all inner boxes from all WOs
    all_items = []
    for _, items in wo_items_dict.items():
        all_items.extend(items)

    total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in all_items)

    # Step 6: Load all outer boxes; filter by shared inner_box_type when homogeneous
    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
    if not outer_boxes:
        print(f"    WARN: No outer boxes found")
        return []

    inner_types = {
        item.get('inner_box_type')
        for item in all_items
        if item.get('inner_box_type')
    }
    boxes_for_fit = outer_boxes
    if len(inner_types) == 1:
        inner_type = next(iter(inner_types))
        filtered = filter_outer_boxes_by_inner_type(outer_boxes, inner_type)
        if filtered:
            boxes_for_fit = filtered

    # Step 7: Select best-fit outer box
    selected_box = select_best_fit_outer_box(total_inner_boxes, boxes_for_fit)

    if not selected_box:
        print(f"    WARN: No outer box can fit {total_inner_boxes} inner boxes")
        return []

    print(f"    OK Selected: {selected_box['box_type']} (capacity: {selected_box['capacity']}, used: {total_inner_boxes})")

    # Step 8 & 9: Create single CTN for all WOs
    return [{
        'ctn_no': starting_ctn,
        'items': all_items,
        'outer_box': selected_box,
        'total_inner_boxes': total_inner_boxes
    }]


def allocate_scenario_04(wo_items_dict: Dict[str, List[Dict[str, Any]]], form01_id: int,
                         product_code: str, starting_ctn: int) -> List[Dict[str, Any]]:
    """
    Scenario 04: Same-As WO Set → Multiple CTNs (PFL + Heatseal Box — not Rolls).

    Per inner_box_type:
    1. WOs larger than max outer → Scenario 02 split for that WO only
    2. Remaining WOs → greedy whole-WO packing (combine same-as WOs in one CTN when sum fits)
    """
    print(f"  -> Scenario 04: Same-As Set -> combine WOs when possible, split only if needed")

    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    WARN: No packing list found for product {product_code}")
        return []

    type_wo_map: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for wo_no, items in wo_items_dict.items():
        for item in items:
            inner_type = item.get('inner_box_type') or 'UNKNOWN'
            type_wo_map[inner_type][wo_no].append(item)

    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
    if not outer_boxes:
        print(f"    WARN: No outer boxes found")
        return []

    ctns: List[Dict[str, Any]] = []
    current_ctn = starting_ctn

    type_order = sorted(
        type_wo_map.keys(),
        key=lambda t: sum(
            _wo_total_inner_boxes(items)
            for items in type_wo_map[t].values()
        ),
        reverse=True,
    )

    for inner_box_type in type_order:
        wo_map = type_wo_map[inner_box_type]
        filtered_boxes = filter_outer_boxes_by_inner_type(outer_boxes, inner_box_type)
        if not filtered_boxes:
            print(f"    WARN: No outer boxes for inner_box_type '{inner_box_type}', skipping")
            continue

        max_capacity = max(b['capacity'] for b in filtered_boxes)

        wo_entries = []
        for wo_no, items in wo_map.items():
            total = _wo_total_inner_boxes(items)
            if total > 0:
                wo_entries.append([wo_no, items, total])
        wo_entries.sort(key=lambda x: (-x[2], x[0]))

        if not wo_entries:
            continue

        wo_names = ', '.join(e[0] for e in wo_entries)
        type_total = sum(e[2] for e in wo_entries)
        print(f"    Inner box type '{inner_box_type}': {type_total} boxes from {wo_names}")

        unallocated = list(wo_entries)

        # Step 1: oversized single WOs → Scenario 02
        while unallocated and unallocated[0][2] > max_capacity:
            wo_no, wo_items, wo_total = unallocated[0]
            print(f"       WO {wo_no} ({wo_total} boxes) exceeds max {max_capacity} -> Scenario 02 split")
            sub_ctns = allocate_scenario_02(wo_items, form01_id, product_code, current_ctn)
            ctns.extend(sub_ctns)
            current_ctn += len(sub_ctns)
            unallocated.pop(0)

        # Step 2: pack remaining whole WOs together (same-as stay in shared CTNs when sum fits)
        while unallocated:
            pack_outer = select_largest_outer_box(filtered_boxes)
            if not pack_outer:
                break
            capacity = pack_outer['capacity']
            ctn_items: List[Dict[str, Any]] = []
            wos_in_ctn: List[str] = []
            used = 0
            i = 0
            while i < len(unallocated):
                wo_no, wo_items, wo_total = unallocated[i]
                if used + wo_total <= capacity:
                    ctn_items.extend(wo_items)
                    wos_in_ctn.append(wo_no)
                    used += wo_total
                    unallocated.pop(i)
                else:
                    i += 1

            if not ctn_items:
                wo_no, wo_items, wo_total = unallocated.pop(0)
                best_fit = select_best_fit_outer_box(wo_total, filtered_boxes)
                if not best_fit:
                    print(f"       WARN: No outer box for WO {wo_no} ({wo_total} boxes)")
                    continue
                ctns.append({
                    'ctn_no': current_ctn,
                    'items': wo_items,
                    'outer_box': best_fit,
                    'total_inner_boxes': wo_total,
                })
                print(
                    f"       OK CTN {current_ctn}: {best_fit['box_type']} "
                    f"(capacity: {best_fit['capacity']}, used: {wo_total}) - WO {wo_no}"
                )
                current_ctn += 1
                continue

            best_fit = select_best_fit_outer_box(used, filtered_boxes) or pack_outer
            wo_label = ' + '.join(wos_in_ctn)
            ctns.append({
                'ctn_no': current_ctn,
                'items': ctn_items,
                'outer_box': best_fit,
                'total_inner_boxes': used,
            })
            print(
                f"       OK CTN {current_ctn}: {best_fit['box_type']} "
                f"(capacity: {best_fit['capacity']}, used: {used}) - WOs {wo_label}"
            )
            current_ctn += 1

    return ctns


def calculate_and_assign_ctn_dimensions(
    form01_id: int,
    clear_first: bool = False,
) -> Dict[str, Any]:
    """
    Main orchestrator function - TWO GROUP APPROACH

    GROUP 1: "Same as WO NOT included" (Scenarios 01 & 02)
    GROUP 2: "Same as Order included" (Scenarios 03 & 04)
    """
    from Packing.services.master_lookup_service import master_cache_scope

    with master_cache_scope():
        return _calculate_and_assign_ctn_dimensions_impl(form01_id, clear_first=clear_first)


def _get_workorders_missing_ctn(form01_id: int, cursor) -> List[str]:
    cursor.execute(
        """
        SELECT DISTINCT workorderno
        FROM packing_list_workorder_items
        WHERE form01_id = %s
          AND COALESCE(wo_quantity, 0) > 0
          AND (ctn_no IS NULL OR ctn_no = '')
        ORDER BY workorderno
        """,
        (form01_id,),
    )
    return [r['workorderno'] for r in cursor.fetchall() or [] if r.get('workorderno')]


def _resolve_ctn_chunk_wo_quantity(
    allocations: List[Dict[str, Any]],
    idx: int,
    original_item: Dict[str, Any],
) -> int:
    """Per-CTN wo_quantity when one DB row is split across cartons."""
    alloc = allocations[idx]
    labels_qty = alloc.get('labels_qty')
    if labels_qty is not None:
        return int(labels_qty)
    original_wo_qty = int(original_item.get('wo_quantity', 0) or 0)
    weights = [int(a.get('qty') or 0) for a in allocations]
    return split_integer_quantity(original_wo_qty, weights)[idx]


def _validate_split_wo_quantities(form01_id: int, cursor) -> Optional[str]:
    """
    Ensure split CTN rows for the same WO+size still sum to the source order quantity.
    Prevents duplicated full quantities on every carton row.
    """
    cursor.execute(
        """
        SELECT workorderno, size_no, SUM(wo_quantity) AS total_qty, COUNT(*) AS cnt
        FROM packing_list_workorder_items
        WHERE form01_id = %s
          AND COALESCE(wo_quantity, 0) > 0
        GROUP BY workorderno, size_no
        HAVING COUNT(*) > 1
        """,
        (form01_id,),
    )
    groups = cursor.fetchall() or []
    if not groups:
        return None

    from Packing.services.workorder_service import get_workorder_details

    wo_numbers = sorted({g['workorderno'] for g in groups if g.get('workorderno')})
    source_qty: Dict[Tuple[str, str], int] = {}
    for detail in get_workorder_details(wo_numbers):
        wo = detail.get('workorderno') or ''
        size = detail.get('size_no') or 'Default'
        try:
            qty = int(detail.get('wo_quantity') or 0)
        except (TypeError, ValueError):
            qty = 0
        key = (wo, size)
        source_qty[key] = source_qty.get(key, 0) + qty

    for group in groups:
        wo = group.get('workorderno') or ''
        size = group.get('size_no') or 'Default'
        expected = source_qty.get((wo, size), 0)
        actual = int(group.get('total_qty') or 0)
        if expected > 0 and actual != expected:
            return (
                f"Quantity mismatch for {wo} size {size}: "
                f"CTN rows sum to {actual}, expected {expected}"
            )
    return None


def _cleanup_orphan_workorder_items(form01_id: int, cursor) -> int:
    """Remove orphan duplicate rows: rows where ctn_no IS NULL and a sibling
    row for the same (workorderno, size_no) already has a valid ctn_no.
    Preserves all legitimately CTN-allocated rows (including split-CTN rows)."""
    cursor.execute(
        """
        DELETE wi FROM packing_list_workorder_items wi
        INNER JOIN (
            SELECT workorderno, size_no
            FROM packing_list_workorder_items
            WHERE form01_id = %s
              AND ctn_no IS NOT NULL
              AND ctn_no <> ''
            GROUP BY workorderno, size_no
        ) allocated
          ON wi.workorderno = allocated.workorderno
         AND wi.size_no <=> allocated.size_no
        WHERE wi.form01_id = %s
          AND (wi.ctn_no IS NULL OR wi.ctn_no = '')
        """,
        (form01_id, form01_id),
    )
    return cursor.rowcount


def _calculate_and_assign_ctn_dimensions_impl(
    form01_id: int,
    clear_first: bool = False,
) -> Dict[str, Any]:
    conn = get_packinglist_connection()

    try:
        from Packing.services.master_lookup_service import get_missing_master_references
        from Packing.services.workorder_service_clean import (
            recalculate_inner_boxes_for_form01,
            rebuild_workorder_items_from_form01,
            has_duplicate_workorder_size_rows,
        )

        missing_masters = get_missing_master_references(form01_id)
        if missing_masters:
            preview = ', '.join(missing_masters[:8])
            suffix = '...' if len(missing_masters) > 8 else ''
            return {
                'status': 'error',
                'message': (
                    'Cannot allocate CTN — packing master data is missing for this customer. '
                    f'Add master data for reference(s): {preview}{suffix}'
                ),
                'total_ctns': 0,
                'total_items_updated': 0,
            }

        if clear_first:
            rebuild_workorder_items_from_form01(form01_id)
        elif has_duplicate_workorder_size_rows(form01_id):
            print(
                "WARN: Duplicate WO/size rows detected — rebuilding from source before CTN allocation"
            )
            rebuild_workorder_items_from_form01(form01_id)

        with conn.cursor() as cursor:
            deleted_orphans = _cleanup_orphan_workorder_items(form01_id, cursor)
            if deleted_orphans:
                print(f"Removed {deleted_orphans} orphan workorder item row(s) before CTN allocation")

        synced = sync_flds_breakdown_for_form01(form01_id, conn=conn, commit=False)
        if synced:
            print(f"Synced {synced} FLDS colour/size row(s) before CTN allocation")

        # Commit before recalculate — it uses a separate DB connection and must not wait on our locks
        conn.commit()

        recalculated = recalculate_inner_boxes_for_form01(form01_id)
        if recalculated:
            print(f"Recalculated inner boxes for {recalculated} row(s) before CTN allocation")

        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT workorderno, product_code
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                """,
                (form01_id,),
            )
            wo_product_rows = cursor.fetchall() or []

        rfid_wos = sorted({
            r['workorderno'] for r in wo_product_rows
            if r.get('workorderno')
            and is_rfid_allocation(form01_id, r.get('product_code') or '')
        })
        if rfid_wos:
            missing = get_workorders_missing_flds(rfid_wos)
            if missing:
                return {
                    'status': 'error',
                    'message': (
                        'RFID work orders require FLDS colour/size data. '
                        f'Missing FLDS rows for: {", ".join(missing)}'
                    ),
                    'total_ctns': 0,
                    'total_items_updated': 0,
                }

        with conn.cursor() as cursor:
            # Fetch all work order items for this form01
            cursor.execute("""
                SELECT id, workorderno, main_workorder_no, product_code, wo_color,
                       size_no, wo_quantity, inner_box_type, inner_box_count
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                ORDER BY COALESCE(main_workorder_no, workorderno), workorderno, size_no
            """, (form01_id,))
            all_items = cursor.fetchall()

        if not all_items:
            return {
                'status': 'success',
                'message': 'No work order items found',
                'total_ctns': 0,
                'total_items_updated': 0
            }

        # Group by main_workorder_no
        # SAME-AS SET: Work orders with the SAME main_workorder_no form a "same-as" set.
        # Example: SW02085266W, SW02085268W, SW02085270W, SW02085272W all have main_workorder_no=SW02085266W
        #          → They are one same-as set, packed together (GROUP 2)
        groups = defaultdict(lambda: defaultdict(list))

        for item in all_items:
            main_wo = item.get('main_workorder_no') or item.get('workorderno')
            wo_no = item.get('workorderno')
            groups[main_wo][wo_no].append(item)

        # Heatseal ROLL masters: Group 1 roll CTN
        heatseal_roll_standalone: Dict[str, Dict[str, list]] = {}
        # Heatseal inner BOX masters (e.g. LB 2691 Cold Peel): Group 1 pack CTN
        heatseal_box_pack_standalone: Dict[str, Dict[str, list]] = {}
        # Thermal ROLL masters: Group 1 only — per-size roll CTN, never same-as
        thermal_roll_standalone: Dict[str, Dict[str, list]] = {}
        # RFID: Group 1 only — each WO standalone (never same-as)
        rfid_standalone: Dict[str, Dict[str, list]] = {}
        for main_wo in list(groups.keys()):
            workorders_dict = groups[main_wo]
            for wo_no in list(workorders_dict.keys()):
                items = workorders_dict[wo_no]
                product_code = items[0].get('product_code', '') if items else ''
                if product_code and is_heatseal_roll_allocation(form01_id, product_code):
                    heatseal_roll_standalone[wo_no] = {wo_no: items}
                    del workorders_dict[wo_no]
                elif product_code and is_heatseal_inner_box_pack_allocation(form01_id, product_code):
                    heatseal_box_pack_standalone[wo_no] = {wo_no: items}
                    del workorders_dict[wo_no]
                elif product_code and is_thermal_roll_allocation(form01_id, product_code):
                    thermal_roll_standalone[wo_no] = {wo_no: items}
                    del workorders_dict[wo_no]
                elif product_code and is_rfid_allocation(form01_id, product_code):
                    rfid_standalone[wo_no] = {wo_no: items}
                    del workorders_dict[wo_no]
            if not workorders_dict:
                del groups[main_wo]

        # ========================================
        # SEPARATE INTO TWO GROUPS
        # ========================================
        # GROUP 1: Single WO under main_workorder_no (workorderno = main_workorder_no, or only one WO in set)
        # GROUP 2: Same-as set - multiple WOs share same main_workorder_no (packed together)

        # Same-as sets with extracted WOs: {main_wo: {'extracted': {wo: items}, 'remaining': {wo: items}}}
        # Standalone single WOs: {main_wo: {wo: items}}
        sameas_sets = {}  # main_wo -> {extracted, remaining}
        standalone_single_wos = {}

        for main_wo, workorders_dict in groups.items():
            if len(workorders_dict) == 1:
                standalone_single_wos[main_wo] = workorders_dict
            else:
                remaining = {wo: items for wo, items in workorders_dict.items()
                            if wo not in ALWAYS_SEPARATE_CTN_WORK_ORDERS}
                extracted = {wo: items for wo, items in workorders_dict.items()
                            if wo in ALWAYS_SEPARATE_CTN_WORK_ORDERS}

                for wo_no in extracted:
                    print(f"  -> {wo_no} excluded from same-as set (always separate CTN)")

                if len(remaining) == 1:
                    wo_no = list(remaining.keys())[0]
                    standalone_single_wos[wo_no] = remaining
                elif len(remaining) > 1:
                    sameas_sets[main_wo] = {'extracted': extracted, 'remaining': remaining}
                elif extracted:
                    # All WOs extracted - add to standalone so they get processed
                    for wo_no, wo_items in extracted.items():
                        standalone_single_wos[wo_no] = {wo_no: wo_items}

        standalone_single_wos.update(heatseal_roll_standalone)
        standalone_single_wos.update(heatseal_box_pack_standalone)
        standalone_single_wos.update(thermal_roll_standalone)
        standalone_single_wos.update(rfid_standalone)

        print(f"\n{'='*60}")
        print(f"CTN ALLOCATION - SAME-AS SET BATCH ORDER")
        print(f"{'='*60}")
        print(f"Same-as sets: {len(sameas_sets)} (CTNs numbered consecutively per set)")
        print(f"Standalone single WOs: {len(standalone_single_wos)}")
        print(f"Heatseal roll WOs (Group 1 only): {len(heatseal_roll_standalone)}")
        print(f"Heatseal inner box WOs (Group 1 pack CTN): {len(heatseal_box_pack_standalone)}")
        print(f"Thermal roll WOs (Group 1 only): {len(thermal_roll_standalone)}")
        print(f"RFID WOs (Group 1 only): {len(rfid_standalone)}")
        print(f"{'='*60}\n")

        all_ctn_allocations = []
        current_ctn = 1

        def process_single_wo(wo_no: str, wo_items: list, ctn_start: int):
            """Allocate CTN(s) for a single WO. Returns list of CTN allocations."""
            product_code = wo_items[0].get('product_code', '')
            if is_heatseal_roll_allocation(form01_id, product_code):
                return allocate_heatseal_roll_group01(
                    wo_items, form01_id, product_code, ctn_start
                )
            if is_heatseal_inner_box_pack_allocation(form01_id, product_code):
                return allocate_heatseal_inner_box_pack_group01(
                    wo_items, form01_id, product_code, ctn_start
                )
            if is_thermal_roll_allocation(form01_id, product_code):
                return allocate_thermal_roll_group01(
                    wo_items, form01_id, product_code, ctn_start
                )
            if is_qty_wise_allocation(form01_id, product_code):
                return allocate_qty_wise_group01(
                    wo_items, form01_id, product_code, ctn_start
                )

            packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
            if not packing_list_master_id:
                return []
            total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in wo_items)
            inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
            outer_boxes_filtered = load_outer_boxes_for_allocation(
                form01_id, product_code, packing_list_master_id,
                filter_by_sub_box=True, inner_box_types=inner_box_types,
            )
            best_fit_box = select_best_fit_outer_box(total_inner_boxes, outer_boxes_filtered) if outer_boxes_filtered else None
            if best_fit_box:
                return allocate_scenario_01(wo_items, form01_id, product_code, ctn_start)
            return allocate_scenario_02(wo_items, form01_id, product_code, ctn_start)

        # ========================================
        # PROCESS SAME-AS SETS (each set's CTNs numbered consecutively: 1,2 then 3,4 etc)
        # ========================================
        print(f"Processing Same-As Sets (CTN batch per set)")
        print(f"-" * 60)

        for main_wo, set_data in sameas_sets.items():
            extracted = set_data['extracted']
            remaining = set_data['remaining']
            wo_list = list(remaining.keys()) + list(extracted.keys())
            print(f"  Same-As Set: {main_wo} (WOs: {', '.join(wo_list)})")

            first_item = next(iter(next(iter(remaining.values()))))
            product_code = first_item.get('product_code', '')

            # 1. Extracted WOs first (always separate CTN) - CTN batch for this set
            for wo_no, wo_items in extracted.items():
                print(f"    -> {wo_no} (separate CTN)")
                ctns = process_single_wo(wo_no, wo_items, current_ctn)
                if ctns:
                    all_ctn_allocations.extend(ctns)
                    current_ctn += len(ctns)

            # 2. Remaining same-as set (Scenarios 03 or 04)
            packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
            if not packing_list_master_id:
                print(f"    WARN: No packing list found, skipping")
                continue

            outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
            if not outer_boxes:
                print(f"    WARN: No outer boxes found, skipping")
                continue

            if len(remaining) == 1:
                wo_no = list(remaining.keys())[0]
                ctns = process_single_wo(wo_no, remaining[wo_no], current_ctn)
            elif is_qty_wise_allocation(form01_id, product_code):
                print(f"    -> Qty-wise same-as: combine {len(remaining)} WO(s) by total qty")
                ctns = allocate_qty_wise_sameas(
                    remaining, form01_id, product_code, current_ctn
                )
            elif sameas_set_fits_single_outer(remaining, outer_boxes):
                print(f"    -> Scenario 03: all {len(remaining)} WO(s) fit one outer carton")
                ctns = allocate_scenario_03(remaining, form01_id, product_code, current_ctn)
            else:
                print(f"    -> Scenario 04: multiple cartons required")
                ctns = allocate_scenario_04(remaining, form01_id, product_code, current_ctn)

            if ctns:
                all_ctn_allocations.extend(ctns)
                current_ctn += len(ctns)

        # ========================================
        # PROCESS STANDALONE SINGLE WOs (Scenarios 01 & 02)
        # ========================================
        print(f"\nProcessing Standalone Single WOs (Scenarios 01 & 02)")
        print(f"-" * 60)

        for main_wo, workorders_dict in standalone_single_wos.items():
            wo_no = list(workorders_dict.keys())[0]
            wo_items = workorders_dict[wo_no]
            print(f"  Processing WO: {wo_no} (Product: {wo_items[0].get('product_code', '')})")
            ctns = process_single_wo(wo_no, wo_items, current_ctn)
            if ctns:
                all_ctn_allocations.extend(ctns)
                current_ctn += len(ctns)

        print(f"\nAll CTN allocations complete\n")
        print(f"{'='*60}")
        print(f"TOTAL CTNs ALLOCATED: {len(all_ctn_allocations)}")
        print(f"{'='*60}\n")

        # ========================================
        # UPDATE DATABASE
        # ========================================
        print(f"Updating database...")

        total_items_updated = 0
        total_items_created = 0

        with conn.cursor() as cursor:
            # Track which original items have been processed
            processed_items = {}  # {item_id: [list of (ctn_no, qty_in_ctn)]}

            # First pass: collect all allocations per item
            for ctn_allocation in all_ctn_allocations:
                ctn_no = ctn_allocation['ctn_no']
                items = ctn_allocation['items']

                for item in items:
                    item_id = item['id']
                    qty_in_this_ctn = item.get('qty_in_this_ctn', item.get('inner_box_count', 0))

                    if item_id not in processed_items:
                        processed_items[item_id] = []

                    processed_items[item_id].append({
                        'ctn_no': ctn_no,
                        'qty': qty_in_this_ctn,
                        'labels_qty': item.get('labels_in_this_ctn'),
                        'pack_5000': item.get('pack_5000_count'),
                        'inner_box_type': item.get('inner_box_type'),
                        'outer_box': ctn_allocation['outer_box'],
                        'original_item': item
                    })

            # Second pass: Update or split items
            simple_updates: List[Tuple[Any, ...]] = []
            simple_updates_no_labels: List[Tuple[Any, ...]] = []

            for item_id, allocations in processed_items.items():
                if len(allocations) == 1:
                    # Simple case: Item goes into single CTN
                    alloc = allocations[0]
                    outer_box = alloc['outer_box']

                    # Get packing_list_master_id from the original item
                    original_item = alloc['original_item']
                    product_code = original_item.get('product_code', '')
                    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)

                    # Get outer box weight
                    outer_box_weight = float(outer_box.get('weight', 0) or 0)
                    labels_qty = alloc.get('labels_qty')
                    inner_type = alloc.get('inner_box_type') or original_item.get('inner_box_type')

                    if labels_qty is not None:
                        simple_updates.append((
                            alloc['ctn_no'],
                            outer_box['box_type'],
                            outer_box_weight,
                            float(outer_box.get('dimension_h', 0) or 0),
                            float(outer_box.get('dimension_w', 0) or 0),
                            float(outer_box.get('dimension_l', 0) or 0),
                            packing_list_master_id,
                            labels_qty,
                            inner_type,
                            alloc['qty'],
                            alloc.get('pack_5000'),
                            item_id,
                        ))
                    else:
                        simple_updates_no_labels.append((
                            alloc['ctn_no'],
                            outer_box['box_type'],
                            outer_box_weight,
                            float(outer_box.get('dimension_h', 0) or 0),
                            float(outer_box.get('dimension_w', 0) or 0),
                            float(outer_box.get('dimension_l', 0) or 0),
                            packing_list_master_id,
                            item_id,
                        ))
                    total_items_updated += 1
                else:
                    # Item split across multiple CTNs — update first row, insert for the rest
                    first_alloc = allocations[0]
                    original_item = first_alloc['original_item']
                    product_code = original_item.get('product_code', '')
                    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)

                    for idx, alloc in enumerate(allocations):
                        outer_box = alloc['outer_box']
                        outer_box_weight = float(outer_box.get('weight', 0) or 0)
                        chunk_wo_qty = _resolve_ctn_chunk_wo_quantity(
                            allocations, idx, original_item
                        )

                        if idx == 0:
                            cursor.execute("""
                                UPDATE packing_list_workorder_items
                                SET ctn_no = %s,
                                    outer_box_type = %s,
                                    outer_box_weight = %s,
                                    dimension_h = %s,
                                    dimension_w = %s,
                                    dimension_l = %s,
                                    wo_quantity = %s,
                                    inner_box_type = %s,
                                    inner_box_count = %s,
                                    pack_5000_count = %s,
                                    packing_list_master_id = %s
                                WHERE id = %s
                            """, (
                                alloc['ctn_no'],
                                outer_box['box_type'],
                                outer_box_weight,
                                float(outer_box.get('dimension_h', 0) or 0),
                                float(outer_box.get('dimension_w', 0) or 0),
                                float(outer_box.get('dimension_l', 0) or 0),
                                chunk_wo_qty,
                                alloc.get('inner_box_type') or original_item.get('inner_box_type'),
                                alloc['qty'],
                                alloc.get('pack_5000'),
                                packing_list_master_id,
                                item_id
                            ))
                            total_items_updated += 1
                        else:
                            cursor.execute("""
                                INSERT INTO packing_list_workorder_items
                                (form01_id, workorderno, main_workorder_no, header_id, ponumber, salesorderno,
                                 product_code, wo_color, size_no,
                                 wo_quantity, inner_box_type, inner_box_count, pack_5000_count, ctn_no,
                                 outer_box_type, outer_box_weight, dimension_h, dimension_w, dimension_l,
                                 packing_list_master_id, created_at)
                                SELECT form01_id, workorderno, main_workorder_no, header_id, ponumber, salesorderno,
                                       product_code, wo_color, size_no,
                                       %s, %s, %s, %s, %s,
                                       %s, %s, %s, %s, %s, %s, NOW()
                                FROM packing_list_workorder_items
                                WHERE id = %s
                            """, (
                                chunk_wo_qty,
                                alloc.get('inner_box_type') or original_item.get('inner_box_type'),
                                alloc['qty'],
                                alloc.get('pack_5000'),
                                alloc['ctn_no'],
                                outer_box['box_type'],
                                outer_box_weight,
                                float(outer_box.get('dimension_h', 0) or 0),
                                float(outer_box.get('dimension_w', 0) or 0),
                                float(outer_box.get('dimension_l', 0) or 0),
                                packing_list_master_id,
                                item_id
                            ))
                            total_items_created += 1

            if simple_updates:
                cursor.executemany(
                    """
                    UPDATE packing_list_workorder_items
                    SET ctn_no = %s,
                        outer_box_type = %s,
                        outer_box_weight = %s,
                        dimension_h = %s,
                        dimension_w = %s,
                        dimension_l = %s,
                        packing_list_master_id = %s,
                        wo_quantity = %s,
                        inner_box_type = %s,
                        inner_box_count = %s,
                        pack_5000_count = %s
                    WHERE id = %s
                    """,
                    simple_updates,
                )
            if simple_updates_no_labels:
                cursor.executemany(
                    """
                    UPDATE packing_list_workorder_items
                    SET ctn_no = %s,
                        outer_box_type = %s,
                        outer_box_weight = %s,
                        dimension_h = %s,
                        dimension_w = %s,
                        dimension_l = %s,
                        packing_list_master_id = %s
                    WHERE id = %s
                    """,
                    simple_updates_no_labels,
                )

            cursor.execute(
                """
                UPDATE packing_list_workorder_items wi
                INNER JOIN (
                    SELECT form01_id, workorderno,
                           MAX(header_id) AS header_id,
                           MAX(ponumber) AS ponumber,
                           MAX(salesorderno) AS salesorderno,
                           MAX(wo_color) AS wo_color
                    FROM packing_list_workorder_items
                    WHERE form01_id = %s
                      AND (header_id IS NOT NULL OR ponumber IS NOT NULL)
                    GROUP BY form01_id, workorderno
                ) src ON wi.form01_id = src.form01_id AND wi.workorderno = src.workorderno
                SET wi.header_id = COALESCE(wi.header_id, src.header_id),
                    wi.ponumber = COALESCE(NULLIF(wi.ponumber, ''), src.ponumber),
                    wi.salesorderno = COALESCE(NULLIF(wi.salesorderno, ''), src.salesorderno),
                    wi.wo_color = COALESCE(NULLIF(wi.wo_color, ''), src.wo_color)
                WHERE wi.form01_id = %s
                  AND (wi.header_id IS NULL OR wi.ponumber IS NULL OR wi.ponumber = ''
                       OR wi.wo_color IS NULL OR wi.wo_color = '')
                """,
                (form01_id, form01_id),
            )

            post_orphans = _cleanup_orphan_workorder_items(form01_id, cursor)
            if post_orphans:
                print(f"Removed {post_orphans} orphan workorder item row(s) after CTN allocation")

            missing_ctn = _get_workorders_missing_ctn(form01_id, cursor)
            if missing_ctn:
                conn.rollback()
                preview = ', '.join(missing_ctn[:15])
                suffix = '...' if len(missing_ctn) > 15 else ''
                return {
                    'status': 'error',
                    'message': (
                        'CTN allocation incomplete — re-allocate again and wait until finished. '
                        f'Missing CTN for: {preview}{suffix}'
                    ),
                    'total_ctns': len(all_ctn_allocations),
                    'total_items_updated': 0,
                }

            qty_error = _validate_split_wo_quantities(form01_id, cursor)
            if qty_error:
                conn.rollback()
                return {
                    'status': 'error',
                    'message': (
                        'CTN allocation failed — split quantities do not match work order total. '
                        f'{qty_error}'
                    ),
                    'total_ctns': len(all_ctn_allocations),
                    'total_items_updated': 0,
                }

            conn.commit()

        print(f"OK Database updated: {total_items_updated} items updated, {total_items_created} items created\n")

        return {
            'status': 'success',
            'message': f'CTN allocation completed successfully. {len(all_ctn_allocations)} cartons allocated.',
            'total_ctns': len(all_ctn_allocations),
            'total_items_updated': total_items_updated,
            'ctn_allocations': all_ctn_allocations
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        conn.close()
