"""
CTN Allocation Service - Based on 4 Scenarios

This module implements the CTN allocation logic following the TWO GROUP approach:
- GROUP 1: \"Same as WO NOT included\" (Scenarios 01 & 02)
- GROUP 2: \"Same as Order included\" (Scenarios 03 & 04)
"""

from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import math
import re

# Import database connection - same way as other service files
from database import get_packinglist_connection

# Work orders that are NOT same-as set: always allocate as GROUP 1 (separate CTN each)
# These WOs are excluded from same-as grouping even if they share main_workorder_no
ALWAYS_SEPARATE_CTN_WORK_ORDERS = frozenset({'SW02085272W', 'SW02085292W'})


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
    """
    Step 2: Find Related Packing List (Very Important)
    Outer box definitions depend on the customer and product.
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT plm.id AS packing_list_master_id
                FROM packing_list_workorder_items plwi
                JOIN packing_list_form01 plf ON plf.id = plwi.form01_id
                JOIN packing_list_master plm
                    ON plm.customer_id = plf.customer_id
                    AND plm.reference_no = plwi.product_code
                WHERE plwi.form01_id = %s AND plwi.product_code = %s
                LIMIT 1
            """, (form01_id, product_code))
            result = cursor.fetchone()
            return result['packing_list_master_id'] if result else None
    finally:
        conn.close()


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
    """
    suitable_boxes = [box for box in outer_boxes if box['capacity'] >= total_inner_boxes]

    if not suitable_boxes:
        return None

    # Select box with minimum unused capacity
    best_box = min(suitable_boxes, key=lambda box: box['capacity'] - total_inner_boxes)
    return best_box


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
    print(f"  → Scenario 01: Single WO → Single CTN")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    ⚠️  No packing list found for product {product_code}")
        return []

    # Step 3 & 4: Calculate total inner boxes
    total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in wo_items)

    # Step 5 & 6: Load and filter outer boxes by inner box type
    inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=True, inner_box_types=inner_box_types)

    if not outer_boxes:
        print(f"    ⚠️  No suitable outer boxes found")
        return []

    # Step 7: Select best-fit outer box
    selected_box = select_best_fit_outer_box(total_inner_boxes, outer_boxes)

    if not selected_box:
        print(f"    ⚠️  No outer box can fit {total_inner_boxes} inner boxes")
        return []

    print(f"    ✓ Selected: {selected_box['box_type']} (capacity: {selected_box['capacity']}, used: {total_inner_boxes})")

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
    print(f"  → Scenario 02: Single WO → Multiple CTNs (Size Grouping)")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    ⚠️  No packing list found for product {product_code}")
        return []

    # Step 5: Load outer boxes filtered by sub_box
    inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=True, inner_box_types=inner_box_types)

    if not outer_boxes:
        print(f"    ⚠️  No outer boxes found")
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

    print(f"    📊 Size groups (sorted by quantity):")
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

    print(f"    📦 Large sizes (allocated separately): {len(large_sizes)}")
    print(f"    📦 Small sizes (can be grouped): {len(small_sizes)}")

    # Step 9: Allocate large sizes first (each gets its own CTN or multiple CTNs)
    ctns = []
    current_ctn = starting_ctn

    for size_group in large_sizes:
        size_no = size_group['size_no']
        items = size_group['items']
        total_boxes = size_group['total_inner_boxes']

        print(f"    🔹 Allocating Size {size_no} ({total_boxes} boxes)...")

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
                print(f"       ✓ CTN {current_ctn}: {best_fit['box_type']} (capacity: {best_fit['capacity']}, used: {total_boxes}) - Size {size_no} only")
                current_ctn += 1
        else:
            # Needs multiple CTNs - split this size across multiple CTNs
            remaining_boxes = total_boxes
            items_with_remaining = [{**item, 'remaining_qty': item.get('inner_box_count', 0) or 0} for item in items]

            while remaining_boxes > 0:
                outer_box = select_largest_outer_box(outer_boxes)
                if not outer_box:
                    print(f"       ⚠️  No outer box available")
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
                        ctn_items.append({
                            **item,
                            'qty_in_this_ctn': put_qty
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
                    print(f"       ✓ CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {used_capacity}) - Size {size_no} only")
                    current_ctn += 1
                    remaining_boxes -= used_capacity
                else:
                    break

    # Step 10: Optimize small sizes - group them together
    if small_sizes:
        print(f"    🔸 Grouping small sizes together...")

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
                print(f"       ✓ CTN {current_ctn}: {best_fit['box_type']} (capacity: {best_fit['capacity']}, used: {total_small_boxes}) - Mixed sizes ({size_list})")
                current_ctn += 1
        else:
            # Small sizes still need multiple CTNs
            # Pack size groups as units - each size_no stays together in one CTN
            # Use greedy algorithm with look-ahead to optimize packing
            remaining_size_groups = list(small_sizes)  # Copy the list

            while remaining_size_groups:
                outer_box = select_largest_outer_box(outer_boxes)
                if not outer_box:
                    print(f"       ⚠️  No outer box available")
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
                    print(f"       ✓ CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {used_capacity}) - Mixed sizes ({size_list})")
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
                        print(f"       ✓ CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {size_group['total_inner_boxes']}) - Size {size_group['size_no']} only")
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
    print(f"  → Scenario 03: Same-As WO Set → Single CTN")

    # Step 2: Get packing list master ID
    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    ⚠️  No packing list found for product {product_code}")
        return []

    # Step 4 & 5: Collect all inner boxes from all WOs
    all_items = []
    for _, items in wo_items_dict.items():
        all_items.extend(items)

    total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in all_items)

    # Step 6: Load all outer boxes (Do NOT filter by sub_box)
    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)

    if not outer_boxes:
        print(f"    ⚠️  No outer boxes found")
        return []

    # Step 7: Select best-fit outer box
    selected_box = select_best_fit_outer_box(total_inner_boxes, outer_boxes)

    if not selected_box:
        print(f"    ⚠️  No outer box can fit {total_inner_boxes} inner boxes")
        return []

    print(f"    ✓ Selected: {selected_box['box_type']} (capacity: {selected_box['capacity']}, used: {total_inner_boxes})")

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
    Scenario 04: Same-As WO Set → Multiple CTNs

    GROUPING LOGIC: Inner box type first, then quantity
    1. Group ALL items by inner_box_type (e.g. "Large", "Kandy")
    2. For each inner_box_type group:
       - Get total quantity (sum of inner_box_count)
       - Filter outer boxes by sub_box = inner_box_type
       - If total <= max capacity → one CTN
       - If total > max capacity → split by quantity across multiple CTNs
    """
    print(f"  → Scenario 04: Same-As Set → Group by inner_box_type + quantity")

    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
    if not packing_list_master_id:
        print(f"    ⚠️  No packing list found for product {product_code}")
        return []

    # Step 1: Group ALL items by inner_box_type (ignore WO boundaries)
    type_groups = defaultdict(list)
    for _, items in wo_items_dict.items():
        for item in items:
            inner_type = item.get('inner_box_type') or 'UNKNOWN'
            type_groups[inner_type].append(item)

    # Step 2: Load outer boxes (we filter per type below)
    outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
    if not outer_boxes:
        print(f"    ⚠️  No outer boxes found")
        return []

    ctns = []
    current_ctn = starting_ctn

    # Step 3: For each inner_box_type, allocate by quantity
    for inner_box_type, type_items in type_groups.items():
        total_qty = sum(item.get('inner_box_count', 0) or 0 for item in type_items)
        if total_qty <= 0:
            continue

        # Filter outer boxes by sub_box matching this inner_box_type
        filtered_boxes = [b for b in outer_boxes if b.get('sub_box') == inner_box_type]
        if not filtered_boxes:
            print(f"    ⚠️  No outer boxes for inner_box_type '{inner_box_type}', skipping")
            continue

        max_capacity = max(b['capacity'] for b in filtered_boxes)
        wo_list = ', '.join(sorted(set(item.get('workorderno', '') for item in type_items)))

        print(f"    📦 Inner box type '{inner_box_type}': {total_qty} boxes from {wo_list}")

        if total_qty <= max_capacity:
            # Fits in one CTN
            best_fit = select_best_fit_outer_box(total_qty, filtered_boxes)
            if best_fit:
                ctns.append({
                    'ctn_no': current_ctn,
                    'items': type_items,
                    'outer_box': best_fit,
                    'total_inner_boxes': total_qty
                })
                print(f"       ✓ CTN {current_ctn}: {best_fit['box_type']} (capacity: {best_fit['capacity']}, used: {total_qty})")
                current_ctn += 1
        else:
            # Split by quantity across multiple CTNs
            items_with_remaining = [{**item, 'remaining_qty': item.get('inner_box_count', 0) or 0} for item in type_items]
            remaining_total = total_qty

            while remaining_total > 0:
                outer_box = select_largest_outer_box(filtered_boxes)
                if not outer_box:
                    break
                capacity = outer_box['capacity']
                ctn_items = []
                used = 0

                for item in items_with_remaining:
                    if item['remaining_qty'] <= 0:
                        continue
                    put_qty = min(item['remaining_qty'], capacity - used)
                    if put_qty > 0:
                        ctn_items.append({**item, 'qty_in_this_ctn': put_qty})
                        item['remaining_qty'] -= put_qty
                        used += put_qty
                    if used >= capacity:
                        break

                if ctn_items:
                    ctns.append({
                        'ctn_no': current_ctn,
                        'items': ctn_items,
                        'outer_box': outer_box,
                        'total_inner_boxes': used
                    })
                    print(f"       ✓ CTN {current_ctn}: {outer_box['box_type']} (capacity: {outer_box['capacity']}, used: {used})")
                    current_ctn += 1
                    remaining_total -= used
                else:
                    break

    return ctns


def calculate_and_assign_ctn_dimensions(form01_id: int) -> Dict[str, Any]:
    """
    Main orchestrator function - TWO GROUP APPROACH

    GROUP 1: "Same as WO NOT included" (Scenarios 01 & 02)
    GROUP 2: "Same as Order included" (Scenarios 03 & 04)
    """
    conn = get_packinglist_connection()

    try:
        with conn.cursor() as cursor:
            # Fetch all work order items for this form01
            cursor.execute("""
                SELECT id, workorderno, main_workorder_no, product_code,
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
                    print(f"  → {wo_no} excluded from same-as set (always separate CTN)")

                if len(remaining) == 1:
                    wo_no = list(remaining.keys())[0]
                    standalone_single_wos[wo_no] = remaining
                elif len(remaining) > 1:
                    sameas_sets[main_wo] = {'extracted': extracted, 'remaining': remaining}
                elif extracted:
                    # All WOs extracted - add to standalone so they get processed
                    for wo_no, wo_items in extracted.items():
                        standalone_single_wos[wo_no] = {wo_no: wo_items}

        print(f"\n{'='*60}")
        print(f"CTN ALLOCATION - SAME-AS SET BATCH ORDER")
        print(f"{'='*60}")
        print(f"Same-as sets: {len(sameas_sets)} (CTNs numbered consecutively per set)")
        print(f"Standalone single WOs: {len(standalone_single_wos)}")
        print(f"{'='*60}\n")

        all_ctn_allocations = []
        current_ctn = 1

        def process_single_wo(wo_no: str, wo_items: list, ctn_start: int):
            """Allocate CTN(s) for a single WO. Returns list of CTN allocations."""
            product_code = wo_items[0].get('product_code', '')
            packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
            if not packing_list_master_id:
                return []
            total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in wo_items)
            inner_box_types = list(set(item.get('inner_box_type', '') for item in wo_items if item.get('inner_box_type')))
            outer_boxes_filtered = load_outer_boxes(packing_list_master_id, filter_by_sub_box=True, inner_box_types=inner_box_types)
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

            # 1. Extracted WOs first (always separate CTN) - CTN batch for this set
            for wo_no, wo_items in extracted.items():
                print(f"    → {wo_no} (separate CTN)")
                ctns = process_single_wo(wo_no, wo_items, current_ctn)
                if ctns:
                    all_ctn_allocations.extend(ctns)
                    current_ctn += len(ctns)

            # 2. Remaining same-as set (Scenarios 03 or 04)
            first_item = next(iter(next(iter(remaining.values()))))
            product_code = first_item.get('product_code', '')

            packing_list_master_id = get_packing_list_master_id(form01_id, product_code)
            if not packing_list_master_id:
                print(f"    ⚠️  No packing list found, skipping")
                continue

            outer_boxes = load_outer_boxes(packing_list_master_id, filter_by_sub_box=False)
            if not outer_boxes:
                print(f"    ⚠️  No outer boxes found, skipping")
                continue

            all_items = []
            for wo_no, items in remaining.items():
                all_items.extend(items)
            total_inner_boxes = sum(item.get('inner_box_count', 0) or 0 for item in all_items)

            type_totals = {}
            for _, items in remaining.items():
                for item in items:
                    inner_type = item.get('inner_box_type', 'UNKNOWN')
                    if inner_type not in type_totals:
                        type_totals[inner_type] = 0
                    type_totals[inner_type] += item.get('inner_box_count', 0) or 0

            needs_scenario_04 = False
            for inner_type, type_total in type_totals.items():
                filtered_boxes = [box for box in outer_boxes if box.get('sub_box', '') == inner_type]
                if filtered_boxes:
                    max_capacity = max(box['capacity'] for box in filtered_boxes)
                    if type_total > max_capacity:
                        needs_scenario_04 = True
                        break

            if needs_scenario_04:
                ctns = allocate_scenario_04(remaining, form01_id, product_code, current_ctn)
            else:
                best_fit_box = select_best_fit_outer_box(total_inner_boxes, outer_boxes)
                if best_fit_box:
                    ctns = allocate_scenario_03(remaining, form01_id, product_code, current_ctn)
                else:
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
                        'outer_box': ctn_allocation['outer_box'],
                        'original_item': item
                    })

            # Second pass: Update or split items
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

                    cursor.execute("""
                        UPDATE packing_list_workorder_items
                        SET ctn_no = %s,
                            outer_box_type = %s,
                            outer_box_weight = %s,
                            dimension_h = %s,
                            dimension_w = %s,
                            dimension_l = %s,
                            packing_list_master_id = %s
                        WHERE id = %s
                    """, (
                        alloc['ctn_no'],
                        outer_box['box_type'],
                        outer_box_weight,
                        float(outer_box.get('dimension_h', 0) or 0),
                        float(outer_box.get('dimension_w', 0) or 0),
                        float(outer_box.get('dimension_l', 0) or 0),
                        packing_list_master_id,
                        item_id
                    ))
                    total_items_updated += 1

                else:
                    # Complex case: Item split across multiple CTNs
                    # Strategy: Update first allocation, insert new rows for remaining allocations

                    # Get packing_list_master_id once for all allocations
                    first_alloc = allocations[0]
                    original_item = first_alloc['original_item']
                    product_code = original_item.get('product_code', '')
                    packing_list_master_id = get_packing_list_master_id(form01_id, product_code)

                    for idx, alloc in enumerate(allocations):
                        outer_box = alloc['outer_box']
                        outer_box_weight = float(outer_box.get('weight', 0) or 0)

                        if idx == 0:
                            # Update the original row with first CTN allocation
                            cursor.execute("""
                                UPDATE packing_list_workorder_items
                                SET ctn_no = %s,
                                    outer_box_type = %s,
                                    outer_box_weight = %s,
                                    dimension_h = %s,
                                    dimension_w = %s,
                                    dimension_l = %s,
                                    inner_box_count = %s,
                                    packing_list_master_id = %s
                                WHERE id = %s
                            """, (
                                alloc['ctn_no'],
                                outer_box['box_type'],
                                outer_box_weight,
                                float(outer_box.get('dimension_h', 0) or 0),
                                float(outer_box.get('dimension_w', 0) or 0),
                                float(outer_box.get('dimension_l', 0) or 0),
                                alloc['qty'],
                                packing_list_master_id,
                                item_id
                            ))
                            total_items_updated += 1
                        else:
                            # Insert new row for additional CTN allocation
                            cursor.execute("""
                                INSERT INTO packing_list_workorder_items
                                (form01_id, workorderno, main_workorder_no, product_code, size_no,
                                 wo_quantity, inner_box_type, inner_box_count, ctn_no,
                                 outer_box_type, outer_box_weight, dimension_h, dimension_w, dimension_l,
                                 packing_list_master_id, created_at)
                                SELECT form01_id, workorderno, main_workorder_no, product_code, size_no,
                                       wo_quantity, inner_box_type, %s, %s,
                                       %s, %s, %s, %s, %s, %s, NOW()
                                FROM packing_list_workorder_items
                                WHERE id = %s
                            """, (
                                alloc['qty'],  # inner_box_count for this CTN
                                alloc['ctn_no'],  # ctn_no
                                outer_box['box_type'],  # outer_box_type
                                outer_box_weight,  # outer_box_weight
                                float(outer_box.get('dimension_h', 0) or 0),  # dimension_h
                                float(outer_box.get('dimension_w', 0) or 0),  # dimension_w
                                float(outer_box.get('dimension_l', 0) or 0),  # dimension_l
                                packing_list_master_id,  # packing_list_master_id
                                item_id  # source row
                            ))
                            total_items_created += 1

            conn.commit()

        print(f"✓ Database updated: {total_items_updated} items updated, {total_items_created} items created\n")

        return {
            'status': 'success',
            'message': f'CTN allocation completed successfully. {len(all_ctn_allocations)} cartons allocated.',
            'total_ctns': len(all_ctn_allocations),
            'total_items_updated': total_items_updated,
            'ctn_allocations': all_ctn_allocations
        }

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        conn.close()
