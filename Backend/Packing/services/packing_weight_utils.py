"""Shared gross-weight helpers for inner packaging (PFL boxes vs Heatseal rolls)."""
from typing import Optional

from Packing.department_config import HEATSEAL_ROLL_TYPE

# Empty inner box weights in grams (PFL + Heatseal box method only)
INNER_BOX_EMPTY_WEIGHT_GM = {
    'Small': 0.5,
    'Kandy': 1.0,
    'Bodyline': 1.5,
    'Large': 2.0,
}


def roll_weight_kg(label_qty: float, per_label_weight_gm: float) -> float:
    """Heatseal roll weight (kg) = label qty × per-label weight (g) ÷ 1000."""
    return (float(label_qty or 0) * float(per_label_weight_gm or 0)) / 1000.0


def get_inner_packaging_empty_weight_gm(
    inner_box_type: Optional[str],
    packing_list_master_id: Optional[int] = None,
    cursor=None,
) -> float:
    """
    Grams of empty inner packaging per unit in inner_box_count.

    - PFL / Heatseal Box: fixed dict by box type (Kandy, Small, …)
    - Heatseal Roll: 0 — roll weight is label qty × per-label weight (not empty tare)
    """
    if not inner_box_type:
        return 0.0
    key = str(inner_box_type).strip()
    if key == HEATSEAL_ROLL_TYPE or key.lower() == 'roll':
        return 0.0
    return INNER_BOX_EMPTY_WEIGHT_GM.get(
        key, INNER_BOX_EMPTY_WEIGHT_GM.get(key.title(), 0.0)
    )
