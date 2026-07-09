"""Department-specific packing configuration (backend)."""

PFL_INNER_BOX_TYPES = ['Kandy', 'Small', 'Bodyline', 'Large']

# Heatseal: one roll config per reference (qty = labels per roll, e.g. 500)
HEATSEAL_ROLL_TYPE = 'Roll'

# Legacy roll labels (older master data)
HEATSEAL_ROLL_TYPES_LEGACY = ['Large Roll', 'Medium Rolls', 'Small Rolls']

# Thermal roll types (separate list — same labels allowed, scoped by department_code on master)
THERMAL_ROLL_TYPES = ['Large Roll', 'Medium Rolls', 'Small Rolls']

DEPARTMENT_HT = 'HT'
DEPARTMENT_PFL = 'PFL'
DEPARTMENT_THERMAL = 'THERMAL'
DEPARTMENT_RFID = 'RFID'
DEPARTMENT_OFFSET = 'OFFSET'

QTY_WISE_DEPARTMENTS = frozenset({DEPARTMENT_RFID, DEPARTMENT_OFFSET})

PACKING_METHOD_BOX = 'Box'
PACKING_METHOD_ROLLS = 'Rolls'
UNIT_BOXES = 'Boxes'
UNIT_ROLLS = 'Rolls'

# 10 inner rolls = 1 × 5000-pack unit (outer box capacity is in pack units)
HEATSEAL_ROLLS_PER_5000_PACK = 10
