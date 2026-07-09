"""
Shared Heatseal pack-unit CTN math (used by Roll and Inner Box methods).

Inner material qty on master (e.g. Large = 1000 labels) + 10 units = 1 pack.
"""
import math
from typing import List, Dict, Any, Optional, Tuple

from Packing.department_config import HEATSEAL_ROLLS_PER_5000_PACK


def labels_per_pack_unit(labels_per_inner_unit: int) -> int:
    return HEATSEAL_ROLLS_PER_5000_PACK * labels_per_inner_unit


def unit_count_for_labels(size_quantity: int, labels_per_unit: int) -> int:
    if labels_per_unit <= 0 or size_quantity <= 0:
        return 0
    return math.ceil(size_quantity / labels_per_unit)


def pack_units_for_label_qty(size_quantity: int, labels_per_unit: int) -> int:
    units = unit_count_for_labels(size_quantity, labels_per_unit)
    if units <= 0:
        return 0
    return math.ceil(units / HEATSEAL_ROLLS_PER_5000_PACK)


def split_labels_into_large_chunks(total_labels: int, max_labels_per_carton: int) -> List[int]:
    remaining = total_labels
    chunks: List[int] = []
    while remaining > 0:
        if remaining > max_labels_per_carton:
            chunks.append(max_labels_per_carton)
            remaining -= max_labels_per_carton
        else:
            chunks.append(remaining)
            remaining = 0
    return chunks


def split_labels_into_pack_ctn_chunks(
    total_labels: int,
    labels_per_inner_unit: int,
    large_cap_packs: int,
) -> List[int]:
    """
    One pack unit per CTN row when multi-pack (e.g. M=36706, 1000/unit → 4 CTNs).
    """
    if total_labels <= 0:
        return []
    per_pack = labels_per_pack_unit(labels_per_inner_unit)
    if per_pack <= 0:
        return [total_labels]

    pack_chunks = split_labels_into_large_chunks(total_labels, per_pack)
    max_labels_large = large_cap_packs * per_pack
    if max_labels_large <= 0:
        return pack_chunks

    result: List[int] = []
    for chunk in pack_chunks:
        if chunk > max_labels_large:
            result.extend(split_labels_into_large_chunks(chunk, max_labels_large))
        else:
            result.append(chunk)
    return result


def partition_multi_pack_chunks(
    pack_ctn_chunks: List[int],
    labels_per_inner_unit: int,
) -> Tuple[List[int], List[int]]:
    """Full pack CTNs stay separate; last chunk under one pack unit is a combinable tail."""
    if len(pack_ctn_chunks) <= 1:
        return pack_ctn_chunks, []
    per_pack = labels_per_pack_unit(labels_per_inner_unit)
    if per_pack <= 0:
        return pack_ctn_chunks, []
    full_chunks = pack_ctn_chunks[:-1]
    tail = pack_ctn_chunks[-1]
    if tail < per_pack:
        return full_chunks, [tail]
    return pack_ctn_chunks, []


def group_tail_items_into_combined_ctns(
    pool_items: List[Dict[str, Any]],
    max_labels_per_ctn: int,
    max_packs_per_ctn: int,
) -> List[List[Dict[str, Any]]]:
    """Greedy bin-pack underfull tail chunks (e.g. M 6706 + S 2075 + L 775 → one CTN)."""
    if not pool_items:
        return []

    remaining = sorted(pool_items, key=lambda i: int(i.get('labels_in_this_ctn') or 0), reverse=True)
    bins: List[List[Dict[str, Any]]] = []

    while remaining:
        bin_items: List[Dict[str, Any]] = []
        bin_labels = 0
        bin_packs = 0
        kept: List[Dict[str, Any]] = []
        for item in remaining:
            labels = int(item.get('labels_in_this_ctn') or 0)
            packs = int(item.get('pack_5000_count') or 0)
            if labels <= 0:
                continue
            if bin_items and (
                bin_labels + labels > max_labels_per_ctn
                or bin_packs + packs > max_packs_per_ctn
            ):
                kept.append(item)
                continue
            bin_items.append(item)
            bin_labels += labels
            bin_packs += packs
        if not bin_items:
            bin_items.append(remaining[0])
            kept = remaining[1:]
        bins.append(bin_items)
        remaining = kept
    return bins


def make_pack_ctn_item(
    base_item: Dict[str, Any],
    labels: int,
    labels_per_unit: int,
    inner_box_type: str,
) -> Dict[str, Any]:
    inner_count = unit_count_for_labels(labels, labels_per_unit)
    return {
        **base_item,
        'labels_in_this_ctn': labels,
        'wo_quantity': labels,
        'qty_in_this_ctn': inner_count,
        'inner_box_count': inner_count,
        'pack_5000_count': pack_units_for_label_qty(labels, labels_per_unit),
        'inner_box_type': inner_box_type,
    }
