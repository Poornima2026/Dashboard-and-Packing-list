from database import get_packinglist_connection
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
import json
import pandas as pd

from Packing.services.packing_weight_utils import (
    INNER_BOX_EMPTY_WEIGHT_GM,
    get_inner_packaging_empty_weight_gm,
)
from Packing.services.workorder_service import get_workorder_details
from Packing.services.flds_service import resolve_display_colour, get_workorders_missing_flds
from Packing.services.qty_wise_ctn_service import is_rfid_allocation
from Packing.services.master_lookup_service import resolve_packing_list_master

_header_id_cache: Dict[Tuple[int, str], int] = {}

_preview_cache_var: ContextVar[Optional[Dict[int, Dict[str, Any]]]] = ContextVar(
    "packing_preview_cache", default=None
)


@contextmanager
def preview_cache_scope():
    """Avoid rebuilding the same packing list preview multiple times per request."""
    token = _preview_cache_var.set({})
    try:
        yield
    finally:
        _preview_cache_var.reset(token)


def _resolve_header_id(
    form01_id: int,
    workorderno: Optional[str],
    cursor,
    provided: Optional[int] = None,
) -> Optional[int]:
    """Resolve visitorpass header_id for a work order (required by packing_list_final_rows)."""
    if provided is not None:
        try:
            return int(provided)
        except (TypeError, ValueError):
            pass
    wo = str(workorderno or '').strip()
    if not wo:
        return None
    cache_key = (form01_id, wo)
    if cache_key in _header_id_cache:
        return _header_id_cache[cache_key]
    cursor.execute(
        """
        SELECT header_id FROM packing_list_workorder_items
        WHERE form01_id = %s AND workorderno = %s AND header_id IS NOT NULL
        LIMIT 1
        """,
        (form01_id, wo),
    )
    row = cursor.fetchone()
    if row and row.get('header_id') is not None:
        hid = int(row['header_id'])
        _header_id_cache[cache_key] = hid
        return hid
    try:
        details = get_workorder_details([wo])
        if details and details[0].get('header_id') is not None:
            hid = int(details[0]['header_id'])
            _header_id_cache[cache_key] = hid
            return hid
    except Exception:
        pass
    return None


def _should_split_preview_row_by_colour(
    form01_id: int,
    product_code: Optional[str],
    item: Dict[str, Any],
) -> bool:
    """
    Offset-only: separate final rows by colour within each CTN.
    Sizes are summed per (CTN, WO, colour) — never across cartons.
    """
    product = str(product_code or item.get('product_code') or '').strip()
    if not product:
        return False
    master = resolve_packing_list_master(form01_id, product)
    if not master or master.get('department_code') != 'OFFSET':
        return False
    return bool(str(item.get('wo_color') or '').strip())


def _preview_row_group_key(
    form01_id: int,
    item: Dict[str, Any],
) -> Tuple[Any, ...]:
    workorderno = item.get('workorderno')
    ctn_no = item.get('ctn_no')
    if workorderno and _should_split_preview_row_by_colour(
        form01_id, item.get('product_code'), item
    ):
        colour = str(item.get('wo_color') or '').strip()
        return (ctn_no, workorderno, colour)
    return (ctn_no, workorderno, None)

# Windows consoles can choke on emoji prints; make prints safe.
_builtin_print = print


def _safe_print(*args, **kwargs):
    try:
        _builtin_print(*args, **kwargs)
    except (UnicodeEncodeError, OSError):
        safe_args = []
        for arg in args:
            if isinstance(arg, str):
                safe_args.append(arg.encode("ascii", "ignore").decode())
            else:
                safe_args.append(str(arg).encode("ascii", "ignore").decode())
        try:
            _builtin_print(*safe_args, **kwargs)
        except Exception:
            # Last resort: swallow print failures to avoid breaking API calls.
            pass


print = _safe_print
import tempfile
from fastapi.responses import FileResponse
import re
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter
import os


SIZE_PRIORITY = [
    "XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL",
    "XXS/XXP", "XS/XP", "S/P", "M/M", "L/G", "XL/XG", "XXL/XXG",
    "6", "7", "8", "9", "10", "12", "14", "16", "18", "20", "22", "24",
    "30", "32", "34", "36", "38", "40", "42", "44"
]

ITEM_OPTIONS_DEFAULT = ["Stickers", "Heatseal", "paper", "CARE LABEL", "Main Label", "RFID", "SWIFT ATTACH"]


def get_item_options() -> List[str]:
    """Get label type options: Label Weight Master + default list (Stickers, Heatseal, etc.)"""
    result = list(ITEM_OPTIONS_DEFAULT)
    try:
        conn = get_packinglist_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT DISTINCT label_type FROM label_weight_master WHERE label_type IS NOT NULL AND label_type != '' ORDER BY label_type"
                )
                rows = cursor.fetchall()
                for r in rows:
                    lt = str(r.get('label_type', '')).strip()
                    if lt and lt not in result:
                        result.append(lt)
        finally:
            conn.close()
    except Exception:
        pass
    return result


def get_outer_box_dimensions() -> List[Dict[str, Any]]:
    """
    Fetch all outer box types with their dimensions and weights from packing_list_items table.
    Returns a list of dictionaries with box_type, dimension_h, dimension_w, dimension_l, and weight.
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT
                    box_type,
                    dimension,
                    weight
                FROM packing_list_items
                WHERE box_category = 'outer'
                AND box_type IS NOT NULL
                AND dimension IS NOT NULL
                ORDER BY box_type
            """)
            rows = cursor.fetchall()

            result = []
            for row in rows:
                box_type = row['box_type']
                dimension_str = row['dimension']
                weight = float(row['weight']) if row['weight'] else 0.0

                # Parse dimension string like "25(H) * 30(W) * 40(L)"
                dimension_h = None
                dimension_w = None
                dimension_l = None

                if dimension_str:
                    # Extract H, W, L values using regex
                    h_match = re.search(r'(\d+(?:\.\d+)?)\s*\(H\)', dimension_str)
                    w_match = re.search(r'(\d+(?:\.\d+)?)\s*\(W\)', dimension_str)
                    l_match = re.search(r'(\d+(?:\.\d+)?)\s*\(L\)', dimension_str)

                    if h_match:
                        dimension_h = float(h_match.group(1))
                    if w_match:
                        dimension_w = float(w_match.group(1))
                    if l_match:
                        dimension_l = float(l_match.group(1))

                result.append({
                    'box_type': box_type,
                    'dimension_h': dimension_h,
                    'dimension_w': dimension_w,
                    'dimension_l': dimension_l,
                    'weight': weight,
                    'dimension_display': dimension_str
                })

            return result
    finally:
        conn.close()


def _fetch_workorder_items(form01_id: int) -> List[Dict[str, Any]]:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    id, form01_id, workorderno, main_workorder_no, header_id,
                    ponumber, salesorderno, product_code, wo_color, item_type, label_weight,
                    size_no, wo_quantity, inner_box_type, inner_box_count,
                    ctn_no, dimension_h, dimension_w, dimension_l, outer_box_type, outer_box_weight,
                    packing_list_master_id, created_at, updated_at
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                ORDER BY COALESCE(main_workorder_no, header_id), workorderno, size_no
                """,
                (form01_id,)
            )
            rows = cursor.fetchall()
    finally:
        conn.close()

    if rows:
        # Convert tuple to list and enrich with missing data if needed
        rows_list = list(rows) if isinstance(rows, tuple) else rows
        rows_list = _enrich_with_workorder_details(rows_list)
        return rows_list

    # Fallback: try to load items using workorder numbers for the Form01
    rows_from_workorders = _fetch_workorder_items_by_workorders(form01_id)
    if rows_from_workorders:
        return rows_from_workorders

    return _fetch_workorder_items_from_numbers(form01_id)


def _enrich_with_workorder_details(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Enrich items with product_code and wo_color from visitorpass database if missing"""
    workorder_numbers_to_fetch = []
    for item in items:
        if not item.get('product_code') or not item.get('wo_color'):
            wo_no = item.get('workorderno')
            if wo_no and wo_no not in workorder_numbers_to_fetch:
                workorder_numbers_to_fetch.append(wo_no)
    
    if not workorder_numbers_to_fetch:
        return items
    
    try:
        workorder_details = get_workorder_details(workorder_numbers_to_fetch)
        wo_details_map = {}
        for detail in workorder_details:
            wo_no = detail.get('workorderno')
            if wo_no:
                wo_details_map[wo_no] = {
                    'product_code': detail.get('product_code'),
                        'wo_color': detail.get('wo_color'),
                        'ponumber': detail.get('ponumber'),
                        'salesorderno': detail.get('salesorderno'),
                    }
    except Exception as e:
        print(f"Error enriching workorder details: {e}")
        wo_details_map = {}
    
    # Enrich items with missing data
    for item in items:
        wo_no = item.get('workorderno')
        if wo_no in wo_details_map:
            if not item.get('product_code'):
                item['product_code'] = wo_details_map[wo_no].get('product_code')
            if not item.get('wo_color'):
                item['wo_color'] = wo_details_map[wo_no].get('wo_color')
            if not item.get('ponumber'):
                item['ponumber'] = wo_details_map[wo_no].get('ponumber')
            if not item.get('salesorderno'):
                item['salesorderno'] = wo_details_map[wo_no].get('salesorderno')
    
    return items


def _fetch_workorder_items_from_numbers(form01_id: int) -> List[Dict[str, Any]]:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT workorder_no
                FROM work_order_numbers
                WHERE form01_id = %s
                ORDER BY id
                """,
                (form01_id,)
            )
            rows = cursor.fetchall()
    finally:
        conn.close()

    workorder_numbers = [
        row['workorder_no'] for row in rows
        if row.get('workorder_no')
    ]

    if not workorder_numbers:
        return []

    details = get_workorder_details(workorder_numbers)
    formatted = []
    for detail in details:
        # Ensure product_code and wo_color are properly extracted
        product_code = detail.get('product_code') or detail.get('reference') or ''
        wo_color = detail.get('wo_color') or detail.get('colour_code') or detail.get('color') or ''
        
        formatted.append({
            'form01_id': form01_id,
            'workorderno': detail.get('workorderno'),
            'main_workorder_no': detail.get('main_workorder_no'),
            'header_id': detail.get('header_id'),
            'ponumber': detail.get('ponumber'),
            'salesorderno': detail.get('salesorderno'),
            'product_code': product_code,  # Ensure it's not None
            'wo_color': wo_color,  # Ensure it's not None
            'size_no': detail.get('size_no'),
            'wo_quantity': detail.get('wo_quantity'),
        })
    return formatted


def _fetch_workorder_items_by_workorders(form01_id: int) -> List[Dict[str, Any]]:
    """Fetch packing_list_workorder_items by workorder numbers for a Form01."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT workorder_no
                FROM work_order_numbers
                WHERE form01_id = %s
                ORDER BY id
                """,
                (form01_id,)
            )
            workorder_rows = cursor.fetchall()
    finally:
        conn.close()

    workorder_numbers = [
        row['workorder_no'] for row in workorder_rows
        if row.get('workorder_no')
    ]
    if not workorder_numbers:
        return []

    placeholders = ", ".join(["%s"] * len(workorder_numbers))
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    id, form01_id, workorderno, main_workorder_no, header_id,
                    ponumber, salesorderno, product_code, wo_color, item_type, label_weight,
                    size_no, wo_quantity, inner_box_type, inner_box_count,
                    ctn_no, dimension_h, dimension_w, dimension_l, outer_box_type, outer_box_weight,
                    packing_list_master_id, created_at, updated_at
                FROM packing_list_workorder_items
                WHERE workorderno IN ({placeholders})
                ORDER BY COALESCE(main_workorder_no, header_id), workorderno, size_no
                """,
                tuple(workorder_numbers)
            )
            rows = cursor.fetchall()
    finally:
        conn.close()

    if not rows:
        return []

    rows_list = list(rows) if isinstance(rows, tuple) else rows
    # Ensure form01_id is set for downstream usage
    for row in rows_list:
        if not row.get('form01_id'):
            row['form01_id'] = form01_id
    rows_list = _enrich_with_workorder_details(rows_list)
    return rows_list


def _normalize_reference(ref: str) -> str:
    return (ref or '').strip().upper()


def _fetch_inner_box_details(reference_numbers: List[str]) -> Dict[str, Dict[str, Any]]:
    """Fetch inner box details (capacity per box) for given reference numbers"""
    normalized_refs = list({ _normalize_reference(ref) for ref in reference_numbers if ref })
    if not normalized_refs:
        return {}

    placeholders = ','.join(['%s'] * len(normalized_refs))
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT plm.reference_no,
                       pli.box_type,
                       pli.quantity AS capacity_per_box,
                       pli.dimension
                FROM packing_list_master plm
                JOIN packing_list_items pli
                  ON pli.packing_list_id = plm.id
                WHERE UPPER(plm.reference_no) IN ({placeholders})
                  AND pli.box_category = 'inner'
                """,
                normalized_refs
            )
            rows = cursor.fetchall()
            result = {}
            for row in rows:
                ref = _normalize_reference(row['reference_no'])
                box_type = row.get('box_type', '').strip()
                if ref not in result:
                    result[ref] = {}
                if box_type:
                    result[ref][box_type] = {
                        'capacity_per_box': row.get('capacity_per_box', 0) or 0,
                        'dimension': row.get('dimension')
                    }
            return result
    finally:
        conn.close()


def _fetch_outer_box_details(reference_numbers: List[str]) -> Dict[str, Dict[str, Any]]:
    """Fetch outer box details including capacity for inner boxes"""
    normalized_refs = list({ _normalize_reference(ref) for ref in reference_numbers if ref })
    if not normalized_refs:
        return {}

    placeholders = ','.join(['%s'] * len(normalized_refs))
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT plm.reference_no,
                       pli.dimension,
                       pli.weight,
                       pli.box_type,
                       pli.sub_box,
                       pli.quantity AS capacity_inner_boxes
                FROM packing_list_master plm
                JOIN packing_list_items pli
                  ON pli.packing_list_id = plm.id
                WHERE UPPER(plm.reference_no) IN ({placeholders})
                  AND pli.box_category = 'outer'
                """,
                normalized_refs
            )
            rows = cursor.fetchall()
            result = {}
            for row in rows:
                ref = _normalize_reference(row['reference_no'])
                box_type = row.get('box_type', '').strip()
                sub_box = row.get('sub_box', '').strip()

                # Convert weight to float to avoid Decimal type issues
                weight = row.get('weight', 0) or 0
                weight = float(weight) if weight else 0.0

                capacity = row.get('capacity_inner_boxes', 0) or 0
                capacity = int(capacity) if capacity else 0

                if ref not in result:
                    result[ref] = {
                        'dimension': None,
                        'weight': 0.0,
                        'box_type': None,
                        'outer_boxes': {}  # Store outer box capacities by (box_type, sub_box)
                    }

                # Store outer box capacity information
                key = f"{box_type}_{sub_box}" if sub_box else box_type
                result[ref]['outer_boxes'][key] = {
                    'box_type': box_type,
                    'sub_box': sub_box,
                    'capacity_inner_boxes': capacity,
                    'dimension': row.get('dimension'),
                    'weight': weight
                }

                # Set default dimension and weight from first outer box (for backward compatibility)
                if not result[ref]['dimension']:
                    result[ref]['dimension'] = row.get('dimension')
                    result[ref]['weight'] = weight
                    result[ref]['box_type'] = box_type

            return result
    finally:
        conn.close()


def _get_default_outer_box_dimensions(form01_id: int, product_code: str) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """
    Get default H, W, L dimensions from the first available outer box for this form01's
    customer and product. Used when CTN is not yet allocated.
    """
    if not product_code or not product_code.strip():
        return (None, None, None)
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT pli.dimension
                FROM packing_list_form01 plf
                JOIN packing_list_master plm ON plm.customer_id = plf.customer_id
                    AND UPPER(TRIM(plm.reference_no)) = UPPER(TRIM(%s))
                JOIN packing_list_items pli ON pli.packing_list_id = plm.id
                    AND pli.box_category = 'outer'
                    AND pli.dimension IS NOT NULL
                    AND pli.dimension != ''
                WHERE plf.id = %s
                ORDER BY pli.id
                LIMIT 1
                """,
                (product_code.strip(), form01_id)
            )
            row = cursor.fetchone()
            if row and row.get('dimension'):
                dim_str = str(row['dimension'])
                h_match = re.search(r'(\d+(?:\.\d+)?)\s*\(H\)', dim_str, re.IGNORECASE)
                w_match = re.search(r'(\d+(?:\.\d+)?)\s*\(W\)', dim_str, re.IGNORECASE)
                l_match = re.search(r'(\d+(?:\.\d+)?)\s*\(L\)', dim_str, re.IGNORECASE)
                h = float(h_match.group(1)) if h_match else None
                w = float(w_match.group(1)) if w_match else None
                l_val = float(l_match.group(1)) if l_match else None
                return (h, w, l_val)
    except Exception as e:
        print(f"   [WARN] Could not fetch default dimensions: {e}")
    finally:
        conn.close()
    return (None, None, None)


def _split_dimension(dimension: str) -> Tuple[float, float, float]:
    if not dimension:
        return (0.0, 0.0, 0.0)
    text = str(dimension).lower().replace('×', 'x')

    labelled = re.findall(r'(\d+(?:\.\d+)?)\s*\((l|w|h)\)', text, re.IGNORECASE)
    if labelled:
        mapping: Dict[str, float] = {'l': 0.0, 'w': 0.0, 'h': 0.0}
        for value, axis in labelled:
            axis = axis.lower()
            if axis in mapping:
                mapping[axis] = float(value)
        return (mapping['l'], mapping['w'], mapping['h'])

    values = re.findall(r'\d+(?:\.\d+)?', text)
    if len(values) >= 3:
        try:
            return (float(values[0]), float(values[1]), float(values[2]))
        except ValueError:
            return (0.0, 0.0, 0.0)
    return (0.0, 0.0, 0.0)


def _normalize_size_name(size_str: str) -> str:
    """
    Normalize size name by stripping whitespace, trailing slashes, pipes, and normalizing case.
    This ensures "L/", "L |", and "L" are treated as the same size.
    Examples:
    - "L/" -> "L"
    - "L |" -> "L"
    - "L" -> "L"
    - "XL/" -> "XL"
    - "XS |" -> "XS"
    - "XXL/" -> "XXL"
    """
    if size_str is None:
        return ""
    # Strip whitespace and trailing slashes/pipes
    # Keep original case to match frontend expectations (frontend uses cleanSize as-is)
    # This ensures "L/", "L |", and "L" are treated the same, but preserves case
    normalized = str(size_str).strip().rstrip('/| ')
    return normalized

def _sort_sizes(sizes: List[str]) -> List[str]:
    """Sort sizes based on priority list, extracting base size for lookup."""
    priority_map = {size: idx for idx, size in enumerate(SIZE_PRIORITY)}
    
    def get_sort_key(s: str):
        # Extract base size (e.g., 'S' from 'S/' or 'T-SMALL/')
        # We use a simplified version of the old mapping for PRIORITY lookup only
        base = s.strip().rstrip('/').upper()
        mapping = {
            'T-SMALL': 'S', 'T-MEDIUM': 'M', 'T-LARGE': 'L',
            'X-LARGE': 'XL', 'X-SMALL': 'XS', '2XL': 'XXL',
            'DOUBLE EXTRA LARGE': 'XXL', 'EXTRA LARGE': 'XL',
            'EXTRA SMALL': 'XS', 'LARGE': 'L', 'MEDIUM': 'M', 'SMALL': 'S'
        }
        lookup = mapping.get(base, base)
        return priority_map.get(lookup, len(SIZE_PRIORITY) + ord(s[:1] if s else 'Z'))

    return sorted(sizes, key=get_sort_key)


def _format_ctn_display(ctn_no: Any) -> Any:
    if ctn_no is None:
        return None
    try:
        return str(int(ctn_no)).zfill(2)
    except (TypeError, ValueError):
        return ctn_no


def _format_row(row: Dict[str, Any], size_columns: List[str]) -> Dict[str, Any]:
    # Ensure product_code and wo_color are not None - use empty string if missing
    product_code = row.get('product_code') or ''
    wo_color = row.get('wo_color') or ''
    
    size_data = row.get('size_data', {})
    
    # Safely get required fields with defaults
    form01_id = row.get('form01_id')
    header_id = row.get('header_id')
    workorderno = row.get('workorderno', 'UNKNOWN')
    
    if not form01_id or not header_id or not workorderno:
        print(f"⚠️  WARNING: Missing required fields in row: form01_id={form01_id}, header_id={header_id}, workorderno={workorderno}")
    
    formatted = {
        'id': row.get('id'),
        'form01_id': form01_id,
        'header_id': header_id,
        'workorderno': workorderno,
        'main_workorder_no': row.get('main_workorder_no'),
        'salesorderno': row.get('salesorderno'),
        'ctn_number': row.get('ctn_number'),
        'ctn_display': _format_ctn_display(row.get('ctn_display') or row.get('ctn_number')),
        'dimension_l': row.get('dimension_l'),
        'dimension_w': row.get('dimension_w'),
        'dimension_h': row.get('dimension_h'),
        'outer_box_type': row.get('outer_box_type'),
        # Gross/net only shown when Item Type is selected (saved after user selects)
        'net_weight': row.get('net_weight') if row.get('item_type') else None,
        'gross_weight': row.get('gross_weight') if row.get('item_type') else None,
        'po_number': row.get('po_number'),
        'product_code': product_code,
        'wo_color': wo_color,
        'item_type': row.get('item_type'),
        'outer_box_weight': row.get('outer_box_weight') or 0,
        'size_data': size_data,
        'grand_total': row.get('grand_total', 0)
    }
    
    # Add size columns to row object for Ant Design dataIndex access
    # Both size_columns and size_data keys are normalized the same way (no slashes, preserve case)
    # Frontend uses cleanSize (trimmed, no slashes) as dataIndex, so we need exact match
    row_sum = 0
    workorderno = row.get('workorderno', 'UNKNOWN')
    
    # Debug: Log size_data keys and size_columns for comparison
    size_data_keys = list(size_data.keys())
    print(f"   [FORMAT] Work Order {workorderno}:")
    print(f"      size_data keys: {size_data_keys}")
    print(f"      size_columns: {size_columns}")
    print(f"      size_data dict: {size_data}")
    
    for size in size_columns:
        # Values in size_data are keyed by normalized sizes (e.g., "L", "M", "XL" - no slashes)
        # size_columns are also normalized the same way, so lookup should work
        # Frontend will use this exact 'size' value as dataIndex after cleaning
        val = size_data.get(size, 0)
        
        # Debug: Check if key exists
        if size in size_data:
            actual_val = size_data[size]
            print(f"      ✓ Found '{size}' in size_data = {actual_val}")
            formatted[size] = actual_val
            row_sum += actual_val
        else:
            print(f"      ✗ '{size}' NOT in size_data (returning 0)")
            print(f"         Available keys: {size_data_keys}")
            formatted[size] = 0
    
    # Recalculate grand_total from sizes to ensure it matches what's visible
    # We strictly use row_sum to avoid "mystery" quantities from DB being included
    formatted['grand_total'] = row_sum
    
    return formatted


def _build_ctn_map_by_dimensions(ctn_groups: Dict[str, List[Dict[str, Any]]],
                                  ctn_dimensions: Dict[str, Tuple]) -> Dict[str, List[int]]:
    """
    Build CTN map based on main_workorder_no AND dimensions.
    Items with the same main_workorder_no but DIFFERENT dimensions get DIFFERENT CTN numbers.

    Returns:
        Dict mapping group_key to list of CTN numbers (one per unique dimension set)
    """
    ctn_counter = 1
    group_ctn_map = {}  # Maps group_key to list of (dimension_tuple, ctn_number)

    for group_key, group_items in ctn_groups.items():
        if not group_items:
            continue

        # Get dimensions for this group
        dimensions = ctn_dimensions.get(group_key, (None, None, None, 0))
        dim_tuple = (dimensions[0], dimensions[1], dimensions[2])  # (L, W, H)

        # Check if this group_key already has CTN assignments
        if group_key not in group_ctn_map:
            group_ctn_map[group_key] = []

        # Check if we already have a CTN for these dimensions
        existing_ctn = None
        for existing_dim, existing_ctn_num in group_ctn_map[group_key]:
            if existing_dim == dim_tuple:
                existing_ctn = existing_ctn_num
                break

        if existing_ctn is None:
            # New dimension set - assign new CTN number
            group_ctn_map[group_key].append((dim_tuple, ctn_counter))
            ctn_counter += 1

    return group_ctn_map


def _build_ctn_map(items: List[Dict[str, Any]]) -> Tuple[Dict[str, int], Dict[int, int]]:
    """
    DEPRECATED: Old logic that only considers main_workorder_no.
    Kept for backward compatibility with saved data.
    """
    main_wo_ctn: Dict[str, int] = {}
    header_ctn: Dict[int, int] = {}
    ctn_counter = 1

    for item in items:
        main_wo = item.get('main_workorder_no')
        header_id = item.get('header_id')

        # Prefer main_workorder_no for grouping
        if main_wo:
            if main_wo not in main_wo_ctn:
                main_wo_ctn[main_wo] = ctn_counter
                ctn_counter += 1
        elif header_id:
            # Fallback to header_id if main_workorder_no is not available
            if header_id not in header_ctn:
                header_ctn[header_id] = ctn_counter
                ctn_counter += 1

    return (main_wo_ctn, header_ctn)


def _build_packing_list_from_ctn_data(form01_id: int, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Build packing list using CTN dimensions already calculated and stored in database
    This is used when ctn_allocation_service has already assigned CTN numbers and dimensions
    """
    # Collect ALL unique sizes from ALL items AND from database
    # This ensures we include all size_no types from all workorders in this form01_id
    unique_sizes_set = set()
    
    # First, collect from items
    for item in items:
        size_no = item.get('size_no')
        if size_no:
            cleaned_size = _normalize_size_name(size_no)
            if cleaned_size:
                unique_sizes_set.add(cleaned_size)
    
    # Also check size_data in items if they have it
    for item in items:
        size_data = item.get('size_data', {})
        if isinstance(size_data, dict):
            for size_key in size_data.keys():
                cleaned_size = _normalize_size_name(size_key)
                if cleaned_size:
                    unique_sizes_set.add(cleaned_size)
    
    # CRITICAL: Also fetch ALL unique sizes directly from database for this form01_id
    # This ensures we don't miss any sizes that might not be in the current items
    try:
        conn = get_packinglist_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT DISTINCT size_no
                    FROM packing_list_workorder_items
                    WHERE form01_id = %s 
                    AND size_no IS NOT NULL 
                    AND size_no != ''
                    ORDER BY size_no
                    """,
                    (form01_id,)
                )
                db_sizes = cursor.fetchall()
                print(f"📏 Fetched {len(db_sizes)} unique sizes from database for CTN build")
                for db_row in db_sizes:
                    size_no = db_row.get('size_no')
                    if size_no:
                        cleaned_size = _normalize_size_name(size_no)
                        if cleaned_size:
                            unique_sizes_set.add(cleaned_size)
                            print(f"   Added size: {cleaned_size}")
        finally:
            conn.close()
    except Exception as e:
        print(f"⚠️  Error fetching sizes from database: {e}")
    
    unique_sizes = list(unique_sizes_set)
    size_columns = _sort_sizes(unique_sizes)
    
    print(f"📏 Final size columns for CTN build: {size_columns}")
    print(f"   Total unique sizes: {len(size_columns)}")

    # Group items by (ctn_no, workorderno, dimensions)
    # This ensures items with different dimensions are shown in separate rows
    ctn_workorder_dimension_groups = defaultdict(list)
    for item in items:
        ctn_no = item.get('ctn_no')
        workorderno = item.get('workorderno')
        dimension_h = item.get('dimension_h')
        dimension_w = item.get('dimension_w')
        dimension_l = item.get('dimension_l')

        if ctn_no is not None and workorderno:
            # Create a unique key that includes dimensions
            group_key = (ctn_no, workorderno, dimension_h, dimension_w, dimension_l)
            ctn_workorder_dimension_groups[group_key].append(item)

    # Build rows from CTN groups
    rows = []
    for group_key in sorted(ctn_workorder_dimension_groups.keys()):
        ctn_no, workorderno, dimension_h, dimension_w, dimension_l = group_key
        workorder_items = ctn_workorder_dimension_groups[group_key]

        if True:  # Keep indentation consistent
            if not workorder_items:
                continue

            template = workorder_items[0]

            # Debug: Log template before extraction
            print(f"🔍 DEBUG for {workorderno} (CTN {ctn_no}, Dimensions: {dimension_h}x{dimension_w}x{dimension_l}):")
            print(f"   Template keys: {list(template.keys())}")
            print(f"   Template product_code: {repr(template.get('product_code'))}")
            print(f"   Template wo_color: {repr(template.get('wo_color'))}")
            print(f"   Template workorderno: {template.get('workorderno')}")

            # Get CTN dimensions from group_key (already extracted above)
            # dimension_h, dimension_w, dimension_l are already set from group_key
            outer_box_type = template.get('outer_box_type')

            # Get product_code and wo_color from template - CRITICAL: Must get from database
            product_code = template.get('product_code')
            wo_color = template.get('wo_color')
            
            # If still None or empty, try to get from any item in the group
            if not product_code or not wo_color:
                for item in workorder_items:
                    if not product_code and item.get('product_code'):
                        product_code = item.get('product_code')
                    if not wo_color and item.get('wo_color'):
                        wo_color = item.get('wo_color')
                    if product_code and wo_color:
                        break
            
            # Get salesorderno from template first
            salesorderno = template.get('salesorderno')
            
            # CRITICAL: If still missing, fetch DIRECTLY from packing_list_workorder_items FIRST
            # This is the most reliable source since user confirmed data exists there
            if not product_code or not wo_color or not salesorderno:
                try:
                    conn = get_packinglist_connection()
                    try:
                        with conn.cursor() as cursor:
                            cursor.execute(
                                """
                                SELECT DISTINCT product_code, wo_color, salesorderno
                                FROM packing_list_workorder_items
                                WHERE form01_id = %s AND workorderno = %s
                                AND (product_code IS NOT NULL AND product_code != '')
                                AND (wo_color IS NOT NULL AND wo_color != '')
                                LIMIT 1
                                """,
                                (form01_id, workorderno)
                            )
                            db_result = cursor.fetchone()
                            if db_result:
                                if not product_code:
                                    product_code = db_result.get('product_code')
                                if not wo_color:
                                    wo_color = db_result.get('wo_color')
                                if not salesorderno:
                                    salesorderno = db_result.get('salesorderno')
                    finally:
                        conn.close()
                except Exception as e:
                    print(f"   Error fetching from packing_list_workorder_items: {e}")
            
            # Fallback: If still missing, try visitorpass database
            if not product_code or not wo_color or not salesorderno:
                try:
                    wo_details = get_workorder_details([workorderno])
                    if wo_details:
                        wo_detail = wo_details[0]
                        if not product_code:
                            product_code = wo_detail.get('product_code')
                        if not wo_color:
                            wo_color = wo_detail.get('wo_color')
                        if not salesorderno:
                            salesorderno = wo_detail.get('salesorderno')
                except Exception as e:
                    print(f"   Error fetching from visitorpass: {e}")

            # Calculate size breakdown for this work order
            # IMPORTANT: Clean size_no and aggregate quantities correctly
            size_data = {}
            grand_total = 0

            for item in workorder_items:
                size_no = item.get('size_no')
                qty = item.get('wo_quantity', 0) or 0

                if isinstance(qty, str):
                    qty = int(qty) if qty.isdigit() else 0

                if size_no:
                    # Clean size_no to match column names (remove trailing slashes)
                    cleaned_size = _normalize_size_name(size_no)
                    if cleaned_size:
                        # Aggregate quantities for the same size
                        size_data[cleaned_size] = size_data.get(cleaned_size, 0) + qty
                grand_total += qty

            # Final check: Ensure product_code and wo_color are set (should already be set above)
            if not product_code or not wo_color:
                print(f"⚠️  WARNING: Still missing data for {workorderno} after all attempts!")
                print(f"   product_code: {repr(product_code)}, wo_color: {repr(wo_color)}")
            
            # Recalculate grand_total from size_data to ensure accuracy
            recalculated_total = sum(size_data.values())
            if grand_total != recalculated_total:
                print(f"⚠️  Grand total mismatch for {workorderno}: original={grand_total}, recalculated={recalculated_total}")
                grand_total = recalculated_total
            
            # Create row with CTN data from database
            header_id = template.get('header_id')
            if not header_id:
                for item in workorder_items:
                    if item.get('header_id'):
                        header_id = item.get('header_id')
                        break
            if not header_id:
                try:
                    hdr_conn = get_packinglist_connection()
                    try:
                        with hdr_conn.cursor() as hdr_cursor:
                            header_id = _resolve_header_id(
                                form01_id, workorderno, hdr_cursor, header_id
                            )
                    finally:
                        hdr_conn.close()
                except Exception:
                    pass

            row_data = {
                'form01_id': form01_id,
                'header_id': header_id,
                'workorderno': workorderno,
                'main_workorder_no': template.get('main_workorder_no'),
                'salesorderno': salesorderno,  # Use the fetched/enriched salesorderno
                'ctn_number': ctn_no,
                'dimension_l': dimension_l,
                'dimension_w': dimension_w,
                'dimension_h': dimension_h,
                'outer_box_type': outer_box_type,
                'inner_box_type': template.get('inner_box_type'),
                'inner_box_total': sum(
                    int(i.get('inner_box_count') or 0) for i in workorder_items
                ),
                'net_weight': None,
                'gross_weight': None,
                'po_number': template.get('ponumber'),
                'product_code': product_code,  # This MUST have a value now
                'wo_color': wo_color,  # This MUST have a value now
                'item_type': None,
                'size_data': size_data,  # Cleaned size keys
                'grand_total': grand_total  # Sum of all sizes
            }
            
            # Final verification - this should NEVER be None at this point
            if not row_data.get('product_code') or not row_data.get('wo_color'):
                print(f"❌ CRITICAL ERROR: Row data still missing product_code or wo_color!")
                print(f"   product_code: {repr(row_data.get('product_code'))}")
                print(f"   wo_color: {repr(row_data.get('wo_color'))}")
                print(f"   This should not happen - data exists in database!")
            
            # Debug: Verify data before appending
            print(f"📝 Row data for {workorderno}: product_code={repr(row_data.get('product_code'))}, wo_color={repr(row_data.get('wo_color'))}")
            
            rows.append(row_data)

    # Sort rows by CTN number, then by workorderno
    rows.sort(key=lambda r: (r.get('ctn_number') or 0, r.get('workorderno') or ''))
    
    _apply_weights_from_label_master(form01_id, rows)
    
    # Get unique CTN numbers (filter out None values)
    ctn_numbers = sorted(set(r.get('ctn_number') for r in rows if r.get('ctn_number') is not None))
    print(f"✅ Built packing list from CTN data: {len(rows)} rows, CTNs: {ctn_numbers}")
    
    # Final verification: Ensure all rows have product_code and wo_color
    for row in rows[:3]:
        if not row.get('product_code') or not row.get('wo_color'):
            wo_no = row.get('workorderno')
            print(f"⚠️  Final check: Row for {wo_no} still missing data!")
            print(f"   product_code: {repr(row.get('product_code'))}")
            print(f"   wo_color: {repr(row.get('wo_color'))}")
    
    formatted_rows = [_format_row(row, size_columns) for row in rows]
    
    # Final verification after formatting
    for formatted_row in formatted_rows[:3]:
        if not formatted_row.get('product_code') or not formatted_row.get('wo_color'):
            print(f"❌❌❌ CRITICAL: Formatted row missing data!")
            print(f"   workorderno: {formatted_row.get('workorderno')}")
            print(f"   product_code: {repr(formatted_row.get('product_code'))}")
            print(f"   wo_color: {repr(formatted_row.get('wo_color'))}")

    # Ensure size_columns are cleaned (no trailing slashes) before sending to frontend
    cleaned_size_columns = [str(s).strip().rstrip('/') for s in size_columns]
    
    return {
        'rows': formatted_rows,
        'size_columns': cleaned_size_columns,  # Send cleaned sizes to frontend
        'has_saved_data': False,
        'item_options': get_item_options()
    }


def build_packing_list_preview(form01_id: int) -> Dict[str, Any]:
    """
    Build packing list preview from work order items.

    Logic:
    1. Fetch all work order items from packing_list_workorder_items
    2. Get all distinct size_no values (these become horizontal columns)
    3. Group items by workorderno
    4. For each work order, aggregate quantities by size_no
    5. Calculate grand_total = sum of all size quantities for that work order
    6. CTN allocation and dimensions will be implemented later
    """
    cache = _preview_cache_var.get()
    if cache is not None and form01_id in cache:
        return cache[form01_id]

    result = _build_packing_list_preview_impl(form01_id)
    if cache is not None:
        cache[form01_id] = result
    return result


def _build_packing_list_preview_impl(form01_id: int) -> Dict[str, Any]:
    print(f"🏗️  Building packing list preview for form01_id={form01_id}")

    items = _fetch_workorder_items(form01_id)
    if not items:
        print(f"⚠️  No items found for form01_id={form01_id}")
        return {
            'rows': [],
            'size_columns': [],
            'has_saved_data': False,
            'item_options': get_item_options()
        }

    print(f"📦 Fetched {len(items)} items for preview")

    # Step 1: Get all distinct size_no values from all items (these become horizontal columns)
    # _normalize_size_name already handles stripping slashes and uppercasing
    unique_sizes_set = set()
    for item in items:
        size_no = item.get('size_no')
        if size_no:
            # _normalize_size_name already strips slashes and uppercases (e.g., "L/" -> "L", "xL" -> "XL")
            cleaned_size = _normalize_size_name(size_no)
            if cleaned_size:
                unique_sizes_set.add(cleaned_size)
    
    # Also fetch from database to ensure we get all sizes
    try:
        conn = get_packinglist_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT DISTINCT size_no
                    FROM packing_list_workorder_items
                    WHERE form01_id = %s 
                    AND size_no IS NOT NULL 
                    AND size_no != ''
                    ORDER BY size_no
                    """,
                    (form01_id,)
                )
                db_sizes = cursor.fetchall()
                for db_row in db_sizes:
                    size_no = db_row.get('size_no')
                    if size_no:
                        # _normalize_size_name already strips slashes and uppercases
                        cleaned_size = _normalize_size_name(size_no)
                        if cleaned_size:
                            unique_sizes_set.add(cleaned_size)
        finally:
            conn.close()
    except Exception as e:
        print(f"⚠️  Error fetching sizes from database: {e}")
    
    size_columns = _sort_sizes(list(unique_sizes_set))
    print(f"📏 Found {len(size_columns)} unique sizes: {size_columns}")
    print(f"📏 Size columns (normalized): {[str(s) for s in size_columns]}")

    # Step 2: Group preview rows.
    # Default: one row per (CTN, workorderno).
    # Offset colour-split: one row per (CTN, workorderno, wo_color) — sizes summed
    # only within that carton, so each row stays within outer box capacity (~20000).
    ctn_workorder_groups = defaultdict(list)
    for item in items:
        if item.get('workorderno'):
            group_key = _preview_row_group_key(form01_id, item)
            ctn_workorder_groups[group_key].append(item)

    print(f"📋 Grouped into {len(ctn_workorder_groups)} preview row combinations")

    # Batch-fetch missing WO header fields once (avoid per-row visitorpass calls)
    wo_details_cache: Dict[str, Dict[str, Any]] = {}
    wos_needing_details = sorted({
        str(items[0].get('workorderno') or '')
        for items in ctn_workorder_groups.values()
        if items and (
            not items[0].get('product_code') or not items[0].get('wo_color')
        )
    } - {''})
    if wos_needing_details:
        try:
            for detail in get_workorder_details(wos_needing_details):
                wo_no = detail.get('workorderno')
                if wo_no:
                    wo_details_cache[str(wo_no)] = detail
        except Exception as e:
            print(f"⚠️  Error batch-fetching work order details: {e}")

    # Step 3: Build rows - one row per group
    rows = []
    def sort_key(entry):
        group = entry[0]
        ctn_no, workorderno, colour = group
        if ctn_no is None:
            ctn_val = 0
        else:
            try:
                ctn_val = int(ctn_no) if isinstance(ctn_no, (int, str)) else 0
            except (ValueError, TypeError):
                ctn_val = 0
        wo_val = str(workorderno or '') if workorderno is not None else ''
        colour_val = str(colour or '')
        return (ctn_no is None, ctn_val, wo_val, colour_val)

    for group_key, group_items in sorted(ctn_workorder_groups.items(), key=sort_key):
        if not group_items:
            continue

        ctn_no, workorderno, group_colour = group_key

        template = group_items[0]

        # Fetch product_code and wo_color if missing
        product_code = template.get('product_code')
        wo_color = template.get('wo_color')
        if not product_code or not wo_color:
            wo_detail = wo_details_cache.get(str(workorderno or ''))
            if wo_detail:
                if not product_code:
                    product_code = wo_detail.get('product_code')
                if not wo_color:
                    wo_color = wo_detail.get('wo_color')

        if group_colour:
            wo_color = group_colour
        else:
            wo_color = resolve_display_colour(
                group_items, form01_id, product_code or '', workorderno, wo_color or ''
            )

        ctn_display = _format_ctn_display(ctn_no)

        # Step 4: Aggregate quantities by size_no for this group
        # Normalize sizes so "L/" and "L", "XL/" and "xL" are combined into one column
        size_data = {}
        for item in group_items:
            size_no = item.get('size_no')
            qty = item.get('wo_quantity', 0) or 0

            # Convert to int if string
            if isinstance(qty, str):
                qty = int(qty) if qty.isdigit() else 0

            if size_no:
                # Normalize size_no (strip slashes, uppercase)
                cleaned_size_key = _normalize_size_name(size_no)
                if cleaned_size_key:
                    # Aggregate quantities for the same normalized size
                    old_qty = size_data.get(cleaned_size_key, 0)
                    size_data[cleaned_size_key] = old_qty + qty

        # Step 5: Calculate grand_total = sum of all size quantities
        grand_total = sum(size_data.values())

        # Extract dimensions, outer_box_type, and outer_box_weight from items
        # (all items in same CTN+workorder should have same values)
        dimension_h = None
        dimension_w = None
        dimension_l = None
        outer_box_type = None
        outer_box_weight = None

        for item in group_items:
            if item.get('dimension_h') is not None and dimension_h is None:
                dimension_h = item.get('dimension_h')
            if item.get('dimension_w') is not None and dimension_w is None:
                dimension_w = item.get('dimension_w')
            if item.get('dimension_l') is not None and dimension_l is None:
                dimension_l = item.get('dimension_l')
            if item.get('outer_box_type') is not None and outer_box_type is None:
                outer_box_type = item.get('outer_box_type')
            if item.get('outer_box_weight') is not None and outer_box_weight is None:
                outer_box_weight = item.get('outer_box_weight')

        # Convert outer_box_weight to float, default to 0.0 if None
        outer_box_weight = float(outer_box_weight) if outer_box_weight is not None else 0.0

        # Get item_type from template (may be set from previous save)
        item_type = template.get('item_type')

        # Create row data
        row_data = {
            'form01_id': form01_id,
            'header_id': template.get('header_id'),
            'workorderno': workorderno,
            'main_workorder_no': template.get('main_workorder_no'),
            'salesorderno': template.get('salesorderno'),
            'ctn_number': ctn_no,
            'ctn_display': ctn_display,
            'dimension_l': dimension_l,
            'dimension_w': dimension_w,
            'dimension_h': dimension_h,
            'outer_box_type': outer_box_type,
            'net_weight': None,
            'gross_weight': None,
            'outer_box_weight': outer_box_weight,  # Add outer box weight
            'po_number': template.get('ponumber'),
            'product_code': product_code,
            'wo_color': wo_color,
            'item_type': item_type,
            'size_data': size_data,  # Size quantities aggregated by size_no
            'grand_total': grand_total  # Sum of all size quantities
        }
        rows.append(row_data)

    # Sort rows by CTN number, then by workorderno
    # Fix: Don't use .keys() in sort key as it's not sortable
    rows.sort(key=lambda r: (
        r.get('ctn_number') if isinstance(r.get('ctn_number'), (int, float)) else 999,
        r.get('workorderno') or '',
        r.get('wo_color') or '',
    ))

    _apply_weights_from_label_master(form01_id, rows)

    print(f"✅ Built {len(rows)} rows with size breakdown and grand totals")
    print(f"📊 Size columns: {size_columns}")
    
    # Verify: Check if size_data keys match size_columns for first row
    if rows:
        first_row_size_data = rows[0].get('size_data', {})
        print(f"🔍 First row size_data keys: {list(first_row_size_data.keys())}")
        print(f"🔍 Size columns: {size_columns}")
        missing_keys = set(first_row_size_data.keys()) - set(size_columns)
        extra_keys = set(size_columns) - set(first_row_size_data.keys())
        if missing_keys:
            print(f"⚠️  Size_data has keys not in size_columns: {missing_keys}")
        if extra_keys:
            print(f"ℹ️  Size_columns has keys not in size_data (will show 0): {extra_keys}")
    
    # size_columns are already normalized (no slashes, preserve case) from _normalize_size_name
    # size_data keys are also normalized the same way, so they should match
    # No need to clean again - just use size_columns directly
    formatted_rows = [_format_row(row, size_columns) for row in rows]
    
    # Ensure size_columns are strings and properly formatted for frontend
    # Frontend expects clean sizes (no slashes) as dataIndex
    cleaned_size_columns = [str(s).strip() for s in size_columns]
    
    print(f"📤 Sending to frontend:")
    print(f"   size_columns: {cleaned_size_columns}")
    if formatted_rows:
        first_row = formatted_rows[0]
        print(f"   First row workorderno: {first_row.get('workorderno')}")
        print(f"   First row size values: {[(col, first_row.get(col, 'NOT FOUND')) for col in cleaned_size_columns[:5]]}")
    
    return {
        'rows': formatted_rows,
        'size_columns': cleaned_size_columns,  # Clean sizes for frontend dataIndex
        'has_saved_data': False,
        'item_options': get_item_options()
    }


def _apply_weights_from_label_master(form01_id: int, rows: List[Dict[str, Any]]) -> None:
    """Fill gross/net on preview rows when item_type is already set (e.g. from workorder items)."""
    if not rows:
        return
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            for row in rows:
                item_type = row.get('item_type')
                ctn_no = row.get('ctn_number')
                if not item_type or ctn_no is None or row.get('gross_weight') is not None:
                    continue
                lookup_pc = _product_code_for_label_lookup(
                    row.get('product_code') or '', row.get('wo_color')
                )
                per_weight = _get_label_weight_from_master(
                    lookup_pc or row.get('product_code') or '', item_type, cursor
                )
                if per_weight is None:
                    continue
                outer_kg = float(row.get('outer_box_weight') or 0)
                gross = _calculate_gross_weight_for_ctn(
                    form01_id, ctn_no, outer_kg, cursor,
                    per_label_weight_gm=float(per_weight),
                )
                if gross is not None:
                    row['gross_weight'] = round(gross, 2)
                    row['net_weight'] = round(max(0.0, gross - outer_kg), 2)
    finally:
        conn.close()


def _workorder_ctn_signature(form01_id: int) -> Dict[str, Tuple[Any, Any, Any, Any]]:
    """Per-WO CTN + dimensions from packing_list_workorder_items."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT workorderno,
                       MIN(ctn_no) AS ctn_no,
                       MIN(dimension_h) AS dimension_h,
                       MIN(dimension_w) AS dimension_w,
                       MIN(dimension_l) AS dimension_l
                FROM packing_list_workorder_items
                WHERE form01_id = %s AND ctn_no IS NOT NULL
                GROUP BY workorderno
                """,
                (form01_id,),
            )
            rows = cursor.fetchall()
            return {
                str(r['workorderno']): (
                    r.get('ctn_no'),
                    r.get('dimension_h'),
                    r.get('dimension_w'),
                    r.get('dimension_l'),
                )
                for r in rows
                if r.get('workorderno')
            }
    finally:
        conn.close()


def _saved_rows_stale_vs_workorder_ctn(form01_id: int, saved_rows: List[Dict[str, Any]]) -> bool:
    """True when saved final rows CTN/dims do not match current workorder CTN allocation."""
    wo_sig = _workorder_ctn_signature(form01_id)
    if not wo_sig:
        return False

    # Aggregate per-WO using MIN(ctn_number) to mirror _workorder_ctn_signature's
    # SQL MIN(ctn_no) ... GROUP BY workorderno. Skipping NULL-ctn rows (orphans)
    # and keeping the row with the smallest ctn_number prevents false "stale"
    # results on multi-CTN workorders where the iteration order would otherwise
    # leave saved_sig holding a higher CTN number or a NULL from an orphan row.
    saved_sig: Dict[str, Tuple[Any, Any, Any, Any]] = {}
    for row in saved_rows:
        wo = row.get('workorderno')
        if not wo:
            continue
        ctn = row.get('ctn_number')
        if ctn is None:
            continue
        key = str(wo)
        existing = saved_sig.get(key)
        if existing is None or ctn < existing[0]:
            saved_sig[key] = (
                ctn,
                row.get('dimension_h'),
                row.get('dimension_w'),
                row.get('dimension_l'),
            )

    if set(wo_sig.keys()) != set(saved_sig.keys()):
        return True

    for wo, expected in wo_sig.items():
        saved = saved_sig.get(wo)
        if saved is None:
            return True
        for exp_val, sav_val in zip(expected, saved):
            try:
                if exp_val is None and sav_val is None:
                    continue
                if exp_val is None or sav_val is None:
                    return True
                if float(exp_val) != float(sav_val):
                    return True
            except (TypeError, ValueError):
                if str(exp_val) != str(sav_val):
                    return True
    return False


def _delete_saved_final_rows(form01_id: int) -> int:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM packing_list_final_rows WHERE form01_id = %s",
                (form01_id,),
            )
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    finally:
        conn.close()


def _fetch_saved_rows(form01_id: int) -> List[Dict[str, Any]]:
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    id, form01_id, header_id, workorderno, main_workorder_no, ctn_number,
                    dimension_l, dimension_w, dimension_h, outer_box_type,
                    net_weight, gross_weight,
                    po_number, salesorderno, product_code, wo_color, item_type,
                    size_data, grand_total, outer_box_weight,
                    created_at, updated_at
                FROM packing_list_final_rows
                WHERE form01_id = %s
                ORDER BY ctn_number ASC, workorderno ASC, id ASC
                """,
                (form01_id,)
            )
            rows = cursor.fetchall()
            rows_list = list(rows) if isinstance(rows, tuple) else rows
            for row in rows_list:
                size_data = row.get('size_data')
                if isinstance(size_data, str):
                    row['size_data'] = json.loads(size_data)
            return rows_list
    finally:
        conn.close()


def _normalize_saved_ctn(rows: List[Dict[str, Any]]) -> None:
    """
    Normalize CTN numbers using intelligent splitting logic.
    Groups work orders by main_workorder_no, then assigns CTN numbers based on:
    - If all work orders fit in 1 outer box -> Same CTN
    - If not -> Largest work order gets CTN 1, remaining work orders packed optimally
    """
    # If CTNs already exist, keep the original allocation (do not renumber).
    if any(row.get('ctn_number') is not None for row in rows):
        return

    # Group rows by main_workorder_no
    main_wo_groups = defaultdict(list)

    for row in rows:
        main_wo = row.get('main_workorder_no')
        header_id = row.get('header_id')
        group_key = main_wo if main_wo else f"header_{header_id}"
        main_wo_groups[group_key].append(row)

    ctn_counter = 1

    for group_key, row_list in sorted(main_wo_groups.items()):
        # Group by (dimensions, size_breakdown) within this main_workorder_no group
        # This handles cases where work orders have different dimensions/sizes
        dimension_groups = defaultdict(list)

        for row in row_list:
            dim_l = row.get('dimension_l')
            dim_w = row.get('dimension_w')
            dim_h = row.get('dimension_h')

            size_data = row.get('size_data', {})
            if isinstance(size_data, str):
                import json
                size_data = json.loads(size_data)

            size_tuple = tuple(sorted(size_data.items())) if size_data else ()

            dim_key = (dim_l, dim_w, dim_h, size_tuple)
            dimension_groups[dim_key].append(row)

        # Assign CTN numbers to each dimension group
        for dim_key, dim_row_list in sorted(dimension_groups.items()):
            # All rows in this dimension group get the same CTN
            for row in dim_row_list:
                row['ctn_number'] = ctn_counter
            ctn_counter += 1


def get_final_packing_list(form01_id: int) -> Dict[str, Any]:
    print(f"\n{'='*80}")
    print(f"🚀 get_final_packing_list called for form01_id={form01_id}")
    print(f"{'='*80}")

    # Check if CTN allocation exists in database
    conn = get_packinglist_connection()
    has_ctn_allocation = False
    ctn_count = 0
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) as count 
                FROM packing_list_workorder_items 
                WHERE form01_id = %s AND ctn_no IS NOT NULL
                """,
                (form01_id,)
            )
            result = cursor.fetchone()
            ctn_count = result.get('count', 0) if result else 0
            has_ctn_allocation = ctn_count > 0
            if has_ctn_allocation:
                print(f"✅ CTN allocation found in database: {ctn_count} items with CTN numbers")
    except Exception as e:
        print(f"⚠️  Error checking CTN allocation: {e}")
    finally:
        conn.close()
    
    # Check if there are saved rows first
    saved_rows = _fetch_saved_rows(form01_id)
    if saved_rows:
        print(f"📋 Found {len(saved_rows)} saved rows")
        
        # Check if saved rows are missing CTN data but CTN allocation exists in database
        saved_rows_with_ctn = sum(1 for row in saved_rows if row.get('ctn_number') is not None)
        if has_ctn_allocation and saved_rows_with_ctn == 0:
            print(f"⚠️  CTN allocation exists in database ({ctn_count} items) but saved rows don't have CTN data")
            print(f"🗑️  Deleting saved rows and rebuilding from workorder items to include CTN data...")
            try:
                deleted = _delete_saved_final_rows(form01_id)
                print(f"✅ Deleted {deleted} saved rows without CTN data")
            except Exception as e:
                print(f"⚠️  Error deleting saved rows: {e}")
            print(f"🔄 Rebuilding from workorder items to include CTN data...")
            return build_packing_list_preview(form01_id)

        if has_ctn_allocation and _saved_rows_stale_vs_workorder_ctn(form01_id, saved_rows):
            print(f"⚠️  Saved final rows are out of date vs workorder CTN allocation")
            print(f"🗑️  Deleting stale saved rows and rebuilding from workorder items...")
            try:
                deleted = _delete_saved_final_rows(form01_id)
                print(f"✅ Deleted {deleted} stale saved rows")
            except Exception as e:
                print(f"⚠️  Error deleting saved rows: {e}")
            return build_packing_list_preview(form01_id)

        from Packing.services.workorder_service_clean import has_duplicate_workorder_size_rows
        if has_ctn_allocation and has_duplicate_workorder_size_rows(form01_id):
            print(
                "⚠️  Duplicate WO/size rows in workorder items — "
                "final list may show wrong qty; re-allocate CTN to fix"
            )
        
        # Check if saved rows are missing critical data
        missing_data_count = sum(1 for row in saved_rows if not row.get('product_code') or not row.get('wo_color'))
        if missing_data_count > 0:
            print(f"⚠️  {missing_data_count} out of {len(saved_rows)} saved rows are missing product_code or wo_color")
            print(f"🔄 Attempting to enrich saved rows with data from packing_list_workorder_items...")
            
            # Enrich saved rows with missing product_code and wo_color
            saved_rows = _enrich_saved_rows_with_workorder_details(saved_rows)
            
            # Check again after enrichment
            still_missing = sum(1 for row in saved_rows if not row.get('product_code') or not row.get('wo_color'))
            if still_missing > 0:
                print(f"⚠️  WARNING: {still_missing} rows still missing data after enrichment!")
                print(f"🗑️  Deleting corrupted saved rows and rebuilding from scratch...")
                
                # Delete the corrupted saved rows
                try:
                    conn = get_packinglist_connection()
                    try:
                        with conn.cursor() as cursor:
                            cursor.execute("DELETE FROM packing_list_final_rows WHERE form01_id = %s", (form01_id,))
                            conn.commit()
                            print(f"✅ Deleted {cursor.rowcount} corrupted saved rows")
                    finally:
                        conn.close()
                except Exception as e:
                    print(f"⚠️  Error deleting saved rows: {e}")
                
                # Rebuild from scratch
                print(f"🔄 Rebuilding from scratch using workorder items...")
                return build_packing_list_preview(form01_id)
            else:
                print(f"✅ All rows enriched successfully!")
        else:
            print(f"✅ All saved rows already have product_code and wo_color")
        
        # Debug: Check after enrichment
        if saved_rows:
            first_enriched = saved_rows[0]
            print(f"🔍 After enrichment - First row:")
            print(f"   workorderno: {first_enriched.get('workorderno')}")
            print(f"   product_code: {repr(first_enriched.get('product_code'))}")
            print(f"   wo_color: {repr(first_enriched.get('wo_color'))}")
        
        _normalize_saved_ctn(saved_rows)
        size_set = set()
        for row in saved_rows:
            size_set.update(row.get('size_data', {}).keys())
        size_columns = _sort_sizes(list(size_set))
        
        formatted_rows = [_format_row(row, size_columns) for row in saved_rows]
        
        # Debug: Check formatted rows
        if formatted_rows:
            first_formatted = formatted_rows[0]
            print(f"🔍 After formatting - First row:")
            print(f"   product_code: {repr(first_formatted.get('product_code'))}")
            print(f"   wo_color: {repr(first_formatted.get('wo_color'))}")
        
        # Use the actual size names (preserving slashes if they exist)
        cleaned_size_columns = [str(s).strip() for s in size_columns]
        
        return {
            'rows': formatted_rows,
            'size_columns': cleaned_size_columns,  # Send cleaned sizes to frontend
            'has_saved_data': True,
            'item_options': get_item_options()
        }
    
    print(f"📋 No saved rows found, building preview from workorder items...")
    result = build_packing_list_preview(form01_id)
    try:
        from Packing.services.workorder_service_clean import has_duplicate_workorder_size_rows
        if has_duplicate_workorder_size_rows(form01_id):
            result['ctn_warning'] = (
                'Packing quantities may be wrong (duplicate size rows). '
                'Click Re-allocate CTN to refresh.'
            )
    except Exception:
        pass
    return result


def get_ctn_allocation_status_data(form01_id: int) -> Dict[str, Any]:
    """CTN allocation status for a form01 (used by combined load endpoint)."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    COUNT(*) as total_items,
                    COUNT(ctn_no) as allocated_items,
                    MAX(ctn_no) as max_ctn
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                """,
                (form01_id,),
            )
            result = cursor.fetchone()

            if not result or result['total_items'] == 0:
                return {
                    "has_allocation": False,
                    "total_items": 0,
                    "allocated_items": 0,
                    "total_ctns": 0,
                    "message": "No work order items found",
                }

            total_items = result['total_items']
            allocated_items = result['allocated_items'] or 0
            max_ctn = result['max_ctn'] or 0
            has_allocation = allocated_items > 0

            return {
                "has_allocation": has_allocation,
                "total_items": total_items,
                "allocated_items": allocated_items,
                "total_ctns": max_ctn,
                "message": (
                    f"{max_ctn} cartons allocated"
                    if has_allocation
                    else "CTN not allocated yet"
                ),
            }
    finally:
        conn.close()


def get_final_packing_list_full(form01_id: int) -> Dict[str, Any]:
    """Single payload for final view: rows, summary, carton, shipping, CTN status."""
    from Packing.services.master_lookup_service import master_cache_scope

    with master_cache_scope():
        with preview_cache_scope():
            packing_list = get_final_packing_list(form01_id)
            rows = packing_list.get("rows", [])
            size_columns = packing_list.get("size_columns", [])
            carton_details = _build_carton_details_from_rows(rows)
            return {
                "rows": rows,
                "size_columns": size_columns,
                "has_saved_data": packing_list.get("has_saved_data", False),
                "item_options": packing_list.get("item_options", []),
                "summary": _build_summary_from_rows(rows, size_columns),
                "carton_details": carton_details,
                "shipping_details": get_shipping_details(form01_id, carton_details),
                "ctn_status": get_ctn_allocation_status_data(form01_id),
            }


def _enrich_saved_rows_with_workorder_details(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Enrich saved rows with product_code and wo_color from packing_list_workorder_items first,
    then fallback to visitorpass if still missing
    """
    # Collect work order numbers and form01_id that need enrichment
    workorder_numbers_to_fetch = []
    form01_id = None
    for row in rows:
        if not row.get('product_code') or not row.get('wo_color'):
            wo_no = row.get('workorderno')
            if wo_no and wo_no not in workorder_numbers_to_fetch:
                workorder_numbers_to_fetch.append(wo_no)
            if not form01_id:
                form01_id = row.get('form01_id')
    
    if not workorder_numbers_to_fetch:
        print(f"✅ All saved rows already have product_code and wo_color")
        return rows  # All rows already have the data
    
    print(f"🔍 Enriching {len(workorder_numbers_to_fetch)} work orders for saved rows...")
    
    # FIRST: Try to fetch from packing_list_workorder_items (where data definitely exists)
    wo_details_map = {}
    if form01_id:
        print(f"🔍 Fetching from packing_list_workorder_items for form01_id={form01_id}")
        print(f"   Work orders to fetch: {workorder_numbers_to_fetch[:5]}...")
        try:
            conn = get_packinglist_connection()
            try:
                with conn.cursor() as cursor:
                    # First, check if data exists at all for this form01_id
                    cursor.execute(
                        """
                        SELECT COUNT(*) as count, 
                               COUNT(DISTINCT workorderno) as wo_count,
                               COUNT(DISTINCT CASE WHEN product_code IS NOT NULL THEN workorderno END) as wo_with_product_code,
                               COUNT(DISTINCT CASE WHEN wo_color IS NOT NULL THEN workorderno END) as wo_with_wo_color
                        FROM packing_list_workorder_items
                        WHERE form01_id = %s
                        """,
                        (form01_id,)
                    )
                    stats = cursor.fetchone()
                    if stats:
                        print(f"📊 Stats for form01_id={form01_id}:")
                        print(f"   Total items: {stats.get('count')}")
                        print(f"   Unique work orders: {stats.get('wo_count')}")
                        print(f"   Work orders with product_code: {stats.get('wo_with_product_code')}")
                        print(f"   Work orders with wo_color: {stats.get('wo_with_wo_color')}")
                    
                    # Now fetch the actual data (including salesorderno)
                    placeholders = ', '.join(['%s'] * len(workorder_numbers_to_fetch))
                    query = f"""
                        SELECT DISTINCT workorderno, product_code, wo_color, salesorderno
                        FROM packing_list_workorder_items
                        WHERE form01_id = %s
                        AND workorderno IN ({placeholders})
                    """
                    print(f"🔍 Executing query: {query[:100]}...")
                    print(f"   Parameters: form01_id={form01_id}, workorders={workorder_numbers_to_fetch[:3]}...")
                    
                    cursor.execute(query, [form01_id] + workorder_numbers_to_fetch)
                    db_rows = cursor.fetchall()
                    print(f"📦 Fetched {len(db_rows)} rows from packing_list_workorder_items")
                    
                    if not db_rows:
                        print(f"⚠️  WARNING: No rows found! Checking if workorders exist...")
                        # Check if workorders exist at all
                        cursor.execute(
                            """
                            SELECT DISTINCT workorderno, product_code, wo_color
                            FROM packing_list_workorder_items
                            WHERE form01_id = %s
                            LIMIT 10
                            """,
                            (form01_id,)
                        )
                        sample_rows = cursor.fetchall()
                        print(f"   Sample rows for form01_id={form01_id}: {len(sample_rows)}")
                        for sample in sample_rows[:3]:
                            print(f"   Sample: {sample.get('workorderno')} -> product_code={sample.get('product_code')}, wo_color={sample.get('wo_color')}")
                    
                    for db_row in db_rows:
                        wo_no = db_row.get('workorderno')
                        if wo_no:
                            wo_details_map[wo_no] = {
                                'product_code': db_row.get('product_code'),
                                'wo_color': db_row.get('wo_color'),
                                'salesorderno': db_row.get('salesorderno'),
                            }
                            print(f"   ✅ {wo_no}: product_code={repr(db_row.get('product_code'))}, wo_color={repr(db_row.get('wo_color'))}, salesorderno={repr(db_row.get('salesorderno'))}")
            finally:
                conn.close()
        except Exception as e:
            print(f"⚠️  Error fetching from packing_list_workorder_items: {e}")
            import traceback
            print(f"   Traceback: {traceback.format_exc()}")
    else:
        print(f"⚠️  WARNING: form01_id is None! Cannot fetch from packing_list_workorder_items")
    
    # SECOND: Fill in any still missing from visitorpass database
    still_missing = [wo_no for wo_no in workorder_numbers_to_fetch if wo_no not in wo_details_map]
    if still_missing:
        print(f"🔍 Still missing {len(still_missing)} work orders, fetching from visitorpass...")
        try:
            workorder_details = get_workorder_details(still_missing)
            for detail in workorder_details:
                wo_no = detail.get('workorderno')
                if wo_no and wo_no not in wo_details_map:
                    wo_details_map[wo_no] = {
                        'product_code': detail.get('product_code'),
                        'wo_color': detail.get('wo_color'),
                    }
                    print(f"   ✅ From visitorpass {wo_no}: product_code={detail.get('product_code')}, wo_color={detail.get('wo_color')}")
        except Exception as e:
            print(f"⚠️  Error fetching work order details from visitorpass: {e}")
    
    # Enrich rows with missing data
    enriched_rows = []
    enriched_count = 0
    for row in rows:
        enriched_row = row.copy()
        wo_no = row.get('workorderno')
        
        # Fill in missing product_code
        if not enriched_row.get('product_code') and wo_no in wo_details_map:
            enriched_row['product_code'] = wo_details_map[wo_no].get('product_code')
            enriched_count += 1
            print(f"✅ Enriched saved row {wo_no}: product_code = {enriched_row['product_code']}")
        
        # Fill in missing wo_color
        if not enriched_row.get('wo_color') and wo_no in wo_details_map:
            enriched_row['wo_color'] = wo_details_map[wo_no].get('wo_color')
            enriched_count += 1
            print(f"✅ Enriched saved row {wo_no}: wo_color = {enriched_row['wo_color']}")
        
        # Fill in missing salesorderno
        if not enriched_row.get('salesorderno') and wo_no in wo_details_map:
            enriched_row['salesorderno'] = wo_details_map[wo_no].get('salesorderno')
            enriched_count += 1
            print(f"✅ Enriched saved row {wo_no}: salesorderno = {enriched_row['salesorderno']}")
        
        enriched_rows.append(enriched_row)
    
    if enriched_count > 0:
        print(f"✅ Successfully enriched {enriched_count} fields across {len(enriched_rows)} saved rows")
    else:
        print(f"⚠️  No fields were enriched - check if data exists in packing_list_workorder_items")
    
    return enriched_rows


def calculate_summary(form01_id: int) -> Dict[str, Any]:
    """
    Calculate summary data for final packing list
    Returns summary grouped by item_type (e.g., Paper labels, Stickers, Care Labels, Heatseal)
    """
    saved_rows = _fetch_saved_rows(form01_id)

    if not saved_rows:
        preview_data = build_packing_list_preview(form01_id)
        rows = preview_data.get('rows', [])
        size_columns = preview_data.get('size_columns', [])
    else:
        _normalize_saved_ctn(saved_rows)
        size_set = set()
        for row in saved_rows:
            size_set.update(row.get('size_data', {}).keys())
        size_columns = _sort_sizes(list(size_set))
        rows = [_format_row(row, size_columns) for row in saved_rows]

    return _build_summary_from_rows(rows, size_columns)


def _build_summary_from_rows(
    rows: List[Dict[str, Any]],
    size_columns: List[str],
) -> Dict[str, Any]:
    if not rows:
        return {
            'summary': [],
            'size_columns': size_columns or [],
            'total_summary': {
                'total_ctn': 0,
                'total_gw': 0,
                'total_nw': 0,
                'total_quantity': 0
            }
        }

    # Group by item_type (e.g., "Paper labels", "Stickers", "Care Labels", "Heatseal")
    def _make_item_type_group() -> Dict[str, Any]:
        return {
            'ctn_numbers': set(),
            'gross_weight': 0.0,
            'net_weight': 0.0,
            'grand_total': 0.0,
            'size_totals': defaultdict(int)
        }
    item_type_groups: Dict[str, Dict[str, Any]] = defaultdict(_make_item_type_group)

    for row in rows:
        # Get item_type, fallback to product_code, then 'Unknown' if not set
        item_type = row.get('item_type') or row.get('product_code') or 'Unknown'
        ctn_number = row.get('ctn_number')

        gross_weight = row.get('gross_weight', 0) or 0
        net_weight = row.get('net_weight', 0) or 0
        grand_total = row.get('grand_total', 0) or 0

        # Convert to float if Decimal
        if hasattr(gross_weight, '__float__'):
            gross_weight = float(gross_weight)
        if hasattr(net_weight, '__float__'):
            net_weight = float(net_weight)
        if hasattr(grand_total, '__float__'):
            grand_total = float(grand_total)

        if ctn_number:
            item_type_groups[item_type]['ctn_numbers'].add(ctn_number)

        item_type_groups[item_type]['gross_weight'] += gross_weight
        item_type_groups[item_type]['net_weight'] += net_weight
        item_type_groups[item_type]['grand_total'] += grand_total

        # Aggregate size totals
        size_data = row.get('size_data', {})
        for size, qty in size_data.items():
            item_type_groups[item_type]['size_totals'][size] += (qty or 0)

    # Format summary data
    summary = []
    total_ctn = 0
    total_gw = 0
    total_nw = 0
    total_quantity = 0
    total_size_totals = defaultdict(int)

    for item_type, data in item_type_groups.items():
        ctn_count = len(data['ctn_numbers'])
        gw = data['gross_weight']
        nw = data['net_weight']
        qty = data['grand_total']

        row_item = {
            'reference': item_type,  # Keep key as 'reference' for frontend compatibility
            'ctn': ctn_count,
            'gw': round(gw, 2),
            'nw': round(nw, 2),
            'total': qty
        }

        # Add size breakdowns to the summary row
        for size, s_qty in data['size_totals'].items():
            row_item[size] = s_qty
            total_size_totals[size] += s_qty

        summary.append(row_item)

        total_ctn += ctn_count
        total_gw += gw
        total_nw += nw
        total_quantity += qty

    # Add total row
    total_row = {
        'reference': 'TOTAL',
        'ctn': total_ctn,
        'gw': round(total_gw, 2),
        'nw': round(total_nw, 2),
        'total': total_quantity
    }

    for size, s_qty in total_size_totals.items():
        total_row[size] = s_qty

    summary.append(total_row)

    return {
        'summary': summary,
        'size_columns': size_columns,
        'total_summary': {
            'total_ctn': total_ctn,
            'total_gw': round(total_gw, 2),
            'total_nw': round(total_nw, 2),
            'total_quantity': total_quantity
        }
    }


def _rows_for_summary_and_carton(form01_id: int) -> List[Dict[str, Any]]:
    """Rows for summary/carton tables — saved final rows, or CTN preview with weights."""
    saved_rows = _fetch_saved_rows(form01_id)
    if saved_rows:
        _normalize_saved_ctn(saved_rows)
        size_set = set()
        for row in saved_rows:
            size_set.update(row.get('size_data', {}).keys())
        size_columns = _sort_sizes(list(size_set))
        return [_format_row(row, size_columns) for row in saved_rows]
    preview_data = build_packing_list_preview(form01_id)
    return preview_data.get('rows', [])


def calculate_carton_details(form01_id: int) -> Dict[str, Any]:
    """
    Calculate Number of Carton table data grouped by dimensions
    """
    rows = _rows_for_summary_and_carton(form01_id)
    return _build_carton_details_from_rows(rows)


def _build_carton_details_from_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {
            'carton_details': [],
            'total': {
                'number_of_carton': 0,
                'gw_kgs': 0,
                'nw_kgs': 0,
                'volume_cbm': 0
            }
        }

    # Group by dimensions (H × W × L)
    # Key: (dimension_h, dimension_w, dimension_l)
    def _make_dimension_group() -> Dict[str, Any]:
        return {
            'ctn_numbers': set(),
            'gross_weight': 0.0,
            'net_weight': 0.0,
            'dimension_h': 0.0,
            'dimension_w': 0.0,
            'dimension_l': 0.0
        }
    dimension_groups: Dict[Tuple[float, float, float], Dict[str, Any]] = defaultdict(_make_dimension_group)

    for row in rows:
        dim_h = row.get('dimension_h')
        dim_w = row.get('dimension_w')
        dim_l = row.get('dimension_l')
        ctn_number = row.get('ctn_number')

        # Skip rows without dimensions
        if not all([dim_h, dim_w, dim_l]):
            continue

        # Convert Decimal to float, ensuring values are not None
        # We already checked that all are not None above, but type checker needs explicit conversion
        dim_h = float(dim_h) if dim_h is not None else 0.0
        dim_w = float(dim_w) if dim_w is not None else 0.0
        dim_l = float(dim_l) if dim_l is not None else 0.0

        # Create dimension key
        dim_key = (dim_h, dim_w, dim_l)

        # Add CTN number to set (for unique count per dimension group)
        if ctn_number:
            dimension_groups[dim_key]['ctn_numbers'].add(ctn_number)

        # Store dimension values
        dimension_groups[dim_key]['dimension_h'] = dim_h
        dimension_groups[dim_key]['dimension_w'] = dim_w
        dimension_groups[dim_key]['dimension_l'] = dim_l

        # Sum weights once per CTN (only first row per carton has gross/net)
        if ctn_number and ctn_number not in dimension_groups[dim_key].get('ctn_weights_seen', set()):
            if 'ctn_weights_seen' not in dimension_groups[dim_key]:
                dimension_groups[dim_key]['ctn_weights_seen'] = set()
            dimension_groups[dim_key]['ctn_weights_seen'].add(ctn_number)
            gross_weight = row.get('gross_weight', 0) or 0
            net_weight = row.get('net_weight', 0) or 0
            if hasattr(gross_weight, '__float__'):
                gross_weight = float(gross_weight)
            if hasattr(net_weight, '__float__'):
                net_weight = float(net_weight)
            dimension_groups[dim_key]['gross_weight'] += gross_weight
            dimension_groups[dim_key]['net_weight'] += net_weight

    # Format carton details data
    carton_details = []
    total_cartons = 0
    total_gw = 0
    total_nw = 0
    total_volume = 0

    for dim_key, data in dimension_groups.items():
        ctn_count = len(data['ctn_numbers'])
        gw = data['gross_weight']
        nw = data['net_weight']
        dim_h = data['dimension_h']
        dim_w = data['dimension_w']
        dim_l = data['dimension_l']

        # Calculate volume: (Number of cartons × H × W × L) / 1,000,000
        volume_cbm = (ctn_count * dim_h * dim_w * dim_l) / 1000000

        carton_details.append({
            'number_of_carton': ctn_count,
            'gw_kgs': round(gw, 2),
            'nw_kgs': round(nw, 2),
            'dimension_h': int(dim_h),
            'dimension_w': int(dim_w),
            'dimension_l': int(dim_l),
            'volume_cbm': round(volume_cbm, 2)
        })

        total_cartons += ctn_count
        total_gw += gw
        total_nw += nw
        total_volume += volume_cbm

    # Sort by dimensions (H, W, L)
    carton_details.sort(key=lambda x: (x['dimension_h'], x['dimension_w'], x['dimension_l']))

    return {
        'carton_details': carton_details,
        'total': {
            'number_of_carton': total_cartons,
            'gw_kgs': round(total_gw, 2),
            'nw_kgs': round(total_nw, 2),
            'volume_cbm': round(total_volume, 2)
        }
    }


def delete_saved_packing_list(form01_id: int) -> int:
    """Delete saved packing list data for a form01_id"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM packing_list_final_rows WHERE form01_id = %s", (form01_id,))
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    finally:
        conn.close()


def _product_code_for_label_lookup(product_code: str, wo_color: Optional[str] = None) -> str:
    """Extract product_code only for label_weight_master lookup.
    Strips wo_color suffix if appended (e.g. 'PWLB-165 C/1 QCQ' -> 'PWLB-165 C/1').
    Maps only product_code, not product_code+wo_color.
    """
    pc = str(product_code or '').strip()
    if not pc:
        return ''
    if wo_color:
        wc = str(wo_color).strip()
        suffix = ' ' + wc
        if wc and pc.endswith(suffix):
            return pc[:-len(suffix)].strip()
    return pc


def _get_label_weight_from_master(product_code: str, item_type: str, cursor) -> Optional[float]:
    """Get per_weight from label_weight_master.
    Tries: (1) exact reference=product_code, (2) reference as prefix of product_code (e.g. PWLB-165 C/1 matches PWLB-165 C/1 QCQ),
    (3) label_type only (generic match).
    """
    if not item_type:
        return None
    it = str(item_type).strip()
    if not it:
        return None
    pc = str(product_code).strip() if product_code else ''

    # 1. Try exact match: reference=product_code AND label_type=item_type
    if pc:
        cursor.execute(
            """
            SELECT per_weight FROM label_weight_master
            WHERE TRIM(reference) = %s AND TRIM(label_type) = %s
            LIMIT 1
            """,
            (pc, it)
        )
        row = cursor.fetchone()
        if row and row.get('per_weight') is not None:
            return float(row['per_weight'])
        # Case-insensitive
        cursor.execute(
            """
            SELECT per_weight FROM label_weight_master
            WHERE LOWER(TRIM(reference)) = LOWER(%s) AND LOWER(TRIM(label_type)) = LOWER(%s)
            LIMIT 1
            """,
            (pc, it)
        )
        row = cursor.fetchone()
        if row and row.get('per_weight') is not None:
            return float(row['per_weight'])
        # 2. Try reference as prefix (product_code "PWLB-165 C/1 QCQ" matches reference "PWLB-165 C/1")
        cursor.execute(
            """
            SELECT per_weight, reference FROM label_weight_master
            WHERE LOWER(TRIM(label_type)) = LOWER(%s)
            AND %s LIKE CONCAT(TRIM(reference), '%%')
            ORDER BY LENGTH(TRIM(reference)) DESC
            LIMIT 1
            """,
            (it, pc)
        )
        row = cursor.fetchone()
        if row and row.get('per_weight') is not None:
            return float(row['per_weight'])

    # 3. Fallback: match by label_type only (generic)
    cursor.execute(
        """
        SELECT per_weight FROM label_weight_master
        WHERE LOWER(TRIM(label_type)) = LOWER(%s)
        LIMIT 1
        """,
        (it,)
    )
    row = cursor.fetchone()
    if row and row.get('per_weight') is not None:
        return float(row['per_weight'])
    return None


def _get_inner_box_empty_weight_gm(
    inner_box_type: Optional[str],
    packing_list_master_id: Optional[int] = None,
    cursor=None,
) -> float:
    """Get empty weight in grams for inner box / roll type."""
    if cursor is not None:
        return get_inner_packaging_empty_weight_gm(
            inner_box_type, packing_list_master_id, cursor
        )
    if not inner_box_type:
        return 0.0
    key = str(inner_box_type).strip()
    return INNER_BOX_EMPTY_WEIGHT_GM.get(key, INNER_BOX_EMPTY_WEIGHT_GM.get(key.title(), 0.0))


def _calculate_gross_weight_for_ctn(
    form01_id: int,
    ctn_number: Optional[Any],
    outer_box_weight_kg: float,
    cursor,
    per_label_weight_gm: Optional[float] = None,
) -> Optional[float]:
    """
    Calculate gross weight (kg) for a CTN using (CTN same = all work orders in that CTN):
    Gross Weight = (label weight) + (inner packaging weight) + outer_box_weight

    Formula breakdown:
    1. Label weight (g) = sum of (wo_quantity * label_weight per label) for all items in CTN
    2. Inner packaging (g):
       - PFL / Heatseal Box: inner_box_empty_weight (fixed by type) * inner_box_count
       - Heatseal Roll: none — roll weight is already in step 1 (label qty × per-label weight)
    3. outer_box_weight = weight of outer carton in kg (from master, stored on WO item)
    Net Weight = Gross Weight - outer_box_weight
    """
    if ctn_number is None:
        return None
    cursor.execute(
        """
        SELECT wo_quantity, label_weight, inner_box_type, inner_box_count, packing_list_master_id
        FROM packing_list_workorder_items
        WHERE form01_id = %s AND ctn_no = %s
        """,
        (form01_id, ctn_number)
    )
    rows = cursor.fetchall()
    if not rows:
        return None

    label_weight_gm = 0.0
    inner_box_weight_gm = 0.0
    for r in rows:
        qty = float(r.get('wo_quantity') or 0)
        if per_label_weight_gm is not None:
            lw = float(per_label_weight_gm)
        else:
            lw = float(r.get('label_weight') or 0) if r.get('label_weight') is not None else 0.0
        label_weight_gm += qty * lw
        inner_box_type = r.get('inner_box_type')
        master_id = r.get('packing_list_master_id')
        inner_box_ew = _get_inner_box_empty_weight_gm(inner_box_type, master_id, cursor)
        inner_count = float(r.get('inner_box_count') or 0)
        inner_box_weight_gm += inner_count * inner_box_ew

    outer_box_kg = float(outer_box_weight_kg) if outer_box_weight_kg is not None else 0.0
    gross_weight_gm = label_weight_gm + inner_box_weight_gm
    gross_weight_kg = (gross_weight_gm / 1000.0) + outer_box_kg
    return gross_weight_kg


def _calculate_gross_weight_for_row(
    form01_id: int,
    workorderno: str,
    ctn_number: Optional[Any],
    grand_total: float,
    outer_box_weight_kg: float,
    cursor
) -> Optional[float]:
    """
    Legacy: Calculate gross weight for a single (CTN, workorder) row.
    Prefer _calculate_gross_weight_for_ctn for CTN-aggregated calculation.
    """
    outer_kg = float(outer_box_weight_kg) if outer_box_weight_kg is not None else 0.0
    gw = _calculate_gross_weight_for_ctn(form01_id, ctn_number, outer_kg, cursor)
    return gw


def _update_workorder_items_with_ctn_dimensions(form01_id: int, rows: List[Dict[str, Any]], cursor) -> None:
    """
    Update packing_list_workorder_items table with CTN numbers and dimensions from saved rows.
    Also populates label_weight from label_weight_master using product_code=reference, item_type=label_type.
    """
    # Group rows by (workorderno, ctn_number) to get unique combinations
    ctn_dimension_map = {}
    # Track item_type and product_code by PO number (since item_type applies to all rows with same PO)
    po_item_type_map = {}  # po_number -> (item_type, product_code)
    # Also track by workorderno for fallback when ponumber doesn't match
    wo_item_type_map = {}  # workorderno -> (item_type, product_code)

    for row in rows:
        workorderno = row.get('workorderno')
        ctn_number = row.get('ctn_number')
        po_number = row.get('po_number')
        item_type = row.get('item_type')
        product_code = row.get('product_code')

        if workorderno and ctn_number is not None:
            key = (workorderno, ctn_number)
            if key not in ctn_dimension_map:
                ctn_dimension_map[key] = {
                    'dimension_h': row.get('dimension_h'),
                    'dimension_w': row.get('dimension_w'),
                    'dimension_l': row.get('dimension_l'),
                    'outer_box_type': row.get('outer_box_type')
                }

        # Track item_type and product_code by PO number
        if po_number and item_type:
            po_item_type_map[str(po_number).strip()] = (item_type, product_code or '')
        if workorderno and item_type:
            wo_item_type_map[str(workorderno).strip()] = (item_type, product_code or '')

    # Update dimensions on items already assigned to each CTN (do not overwrite ctn_no — breaks per-size allocation)
    if ctn_dimension_map:
        update_query = """
            UPDATE packing_list_workorder_items
            SET dimension_h = %s,
                dimension_w = %s,
                dimension_l = %s,
                outer_box_type = %s,
                updated_at = NOW()
            WHERE form01_id = %s AND workorderno = %s AND ctn_no = %s
        """
        updated_count = 0
        for (workorderno, ctn_number), dimensions in ctn_dimension_map.items():
            cursor.execute(
                update_query,
                (
                    dimensions['dimension_h'],
                    dimensions['dimension_w'],
                    dimensions['dimension_l'],
                    dimensions['outer_box_type'],
                    form01_id,
                    workorderno,
                    ctn_number,
                )
            )
            updated_count += cursor.rowcount
        print(f"   [OK] Updated {updated_count} items in packing_list_workorder_items with dimensions")
    else:
        print(f"   [WARN] No CTN/dimension data to update (skipping dimension update)")

    # Update item_type and label_weight - use workorderno (primary) since it's always present
    if wo_item_type_map or po_item_type_map:
        # Get ALL workorder items for this form01 - match by workorderno (most reliable)
        cursor.execute(
            """
            SELECT id, ponumber, product_code, wo_color, workorderno
            FROM packing_list_workorder_items
            WHERE form01_id = %s
            """,
            (form01_id,)
        )
        workorder_items = cursor.fetchall()
        print(f"   [DEBUG] Found {len(workorder_items)} workorder items for form01_id={form01_id}")

        item_type_updated_count = 0
        for item in workorder_items:
            workorderno = str(item.get('workorderno') or '').strip()
            po_number = str(item.get('ponumber') or '').strip()
            product_code_raw = item.get('product_code') or ''
            wo_color = item.get('wo_color')
            # Use product_code ONLY for lookup - strip wo_color if appended
            product_code = _product_code_for_label_lookup(product_code_raw, wo_color)
            # Get item_type: workorderno first (from rows), then po_number
            if workorderno and workorderno in wo_item_type_map:
                item_type = wo_item_type_map[workorderno][0]
            elif po_number and po_number in po_item_type_map:
                item_type = po_item_type_map[po_number][0]
            elif wo_item_type_map:
                item_type = next(iter(wo_item_type_map.values()))[0]
            elif po_item_type_map:
                item_type = next(iter(po_item_type_map.values()))[0]
            else:
                continue
            # Lookup per_weight from label_weight_master (reference=product_code, label_type=item_type)
            label_weight = _get_label_weight_from_master(product_code, item_type, cursor)
            cursor.execute(
                """
                UPDATE packing_list_workorder_items
                SET item_type = %s,
                    label_weight = %s,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (item_type, label_weight, item['id'])
            )
            item_type_updated_count += cursor.rowcount
        print(f"   [OK] Updated {item_type_updated_count} items with item_type and label_weight")


def _fetch_outer_box_weights_by_form01(form01_id: int) -> Dict[str, float]:
    """
    Fetch outer box weights from packing_list_items table based on form01_id.
    Uses packing_list_master_id from workorder items for efficient lookup.
    Returns a dictionary mapping outer_box_type to its weight.
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Get all distinct packing_list_master_ids from workorder items
            cursor.execute("""
                SELECT DISTINCT packing_list_master_id
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                AND packing_list_master_id IS NOT NULL
            """, (form01_id,))

            master_ids = [row['packing_list_master_id'] for row in cursor.fetchall()]

            if not master_ids:
                print(f"⚠️ No packing_list_master_id found for form01_id {form01_id}")
                return {}

            # Fetch all outer box types and their weights from packing_list_items
            placeholders = ','.join(['%s'] * len(master_ids))
            cursor.execute(f"""
                SELECT box_type, weight
                FROM packing_list_items
                WHERE packing_list_id IN ({placeholders})
                AND box_category = 'outer'
                AND box_type IS NOT NULL
            """, master_ids)

            rows = cursor.fetchall()
            result = {}
            for row in rows:
                box_type = row.get('box_type', '').strip()
                weight = row.get('weight', 0) or 0
                weight = float(weight) if weight else 0.0
                if box_type:
                    result[box_type] = weight
                    print(f"📦 Outer box '{box_type}' weight: {weight} kg")

            return result
    except Exception as e:
        print(f"❌ Error fetching outer box weights: {e}")
        return {}
    finally:
        conn.close()


def preview_ctn_weights_for_workorder(
    form01_id: int,
    workorderno: str,
    item_type: str,
    product_code: Optional[str] = None,
    wo_color: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Preview gross/net weight per CTN using Label Weight Master (per_weight × label qty).
    Works for any form01_id / work order — no save required.
    """
    wo = str(workorderno or '').strip()
    it = str(item_type or '').strip()
    if not wo or not it:
        return {'success': False, 'message': 'workorderno and item_type are required'}

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            pc = product_code
            if not pc:
                cursor.execute(
                    """
                    SELECT product_code, wo_color
                    FROM packing_list_workorder_items
                    WHERE form01_id = %s AND workorderno = %s
                    LIMIT 1
                    """,
                    (form01_id, wo),
                )
                row = cursor.fetchone()
                if row:
                    pc = row.get('product_code')
                    wo_color = wo_color or row.get('wo_color')

            lookup_pc = _product_code_for_label_lookup(pc or '', wo_color)
            per_weight = _get_label_weight_from_master(lookup_pc or pc or '', it, cursor)
            if per_weight is None:
                return {
                    'success': False,
                    'message': (
                        f'No per_weight in Label Weight Master for reference '
                        f'"{lookup_pc or pc}" and label type "{it}"'
                    ),
                    'product_code': lookup_pc or pc,
                    'item_type': it,
                }

            cursor.execute(
                """
                SELECT DISTINCT ctn_no, outer_box_weight
                FROM packing_list_workorder_items
                WHERE form01_id = %s AND workorderno = %s AND ctn_no IS NOT NULL
                ORDER BY ctn_no
                """,
                (form01_id, wo),
            )
            ctn_rows = cursor.fetchall()
            if not ctn_rows:
                return {
                    'success': False,
                    'message': 'CTN not allocated yet — allocate CTN before calculating weights',
                    'per_weight': float(per_weight),
                }

            weights_by_ctn: Dict[Any, Dict[str, float]] = {}
            for ctn_row in ctn_rows:
                ctn_no = ctn_row['ctn_no']
                outer_kg = float(ctn_row.get('outer_box_weight') or 0)
                gross = _calculate_gross_weight_for_ctn(
                    form01_id, ctn_no, outer_kg, cursor,
                    per_label_weight_gm=float(per_weight),
                )
                if gross is not None:
                    weights_by_ctn[ctn_no] = {
                        'gross_weight': round(gross, 2),
                        'net_weight': round(max(0.0, gross - outer_kg), 2),
                    }

            return {
                'success': True,
                'per_weight': float(per_weight),
                'product_code': lookup_pc or pc,
                'item_type': it,
                'weights_by_ctn': weights_by_ctn,
            }
    finally:
        conn.close()


def save_final_packing_list(form01_id: int, rows: List[Dict[str, Any]]) -> int:
    if not rows:
        return 0

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT workorderno, product_code
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                """,
                (form01_id,),
            )
            wo_rows = cursor.fetchall() or []
    finally:
        conn.close()

    rfid_wos = sorted({
        r['workorderno'] for r in wo_rows
        if r.get('workorderno')
        and is_rfid_allocation(form01_id, r.get('product_code') or '')
    })
    if rfid_wos:
        missing = get_workorders_missing_flds(rfid_wos)
        if missing:
            raise ValueError(
                'RFID work orders require FLDS colour/size data. '
                f'Missing FLDS rows for: {", ".join(missing)}'
            )

    # Group rows by CTN to identify first row of each CTN
    # Only the first row of each CTN should have net_weight and gross_weight
    ctn_first_row_indices = {}
    for idx, row in enumerate(rows):
        ctn_number = row.get('ctn_number')
        if ctn_number is not None and ctn_number not in ctn_first_row_indices:
            ctn_first_row_indices[ctn_number] = idx

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM packing_list_final_rows WHERE form01_id = %s", (form01_id,))

            # Update workorder items with CTN, dimensions, item_type, and label_weight FIRST
            # so label_weight is available for gross_weight calculation
            print(f"\n[INFO] Updating packing_list_workorder_items with CTN, dimensions, item_type, label_weight...")
            _update_workorder_items_with_ctn_dimensions(form01_id, rows, cursor)
            conn.commit()

            insert_query = """
                INSERT INTO packing_list_final_rows
                (form01_id, header_id, workorderno, main_workorder_no, ctn_number,
                 dimension_l, dimension_w, dimension_h, outer_box_type,
                 net_weight, gross_weight,
                 po_number, salesorderno, product_code, wo_color, item_type,
                 size_data, grand_total, outer_box_weight)
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            saved = 0
            for idx, row in enumerate(rows):
                product_code = row.get('product_code')
                wo_color = row.get('wo_color')
                ctn_number = row.get('ctn_number')
                outer_box_type = row.get('outer_box_type')

                # Check if this is the first row of this CTN
                is_first_row_of_ctn = (ctn_number is not None and
                                       ctn_first_row_indices.get(ctn_number) == idx)

                # Get outer box weight directly from the row data (populated during CTN allocation)
                outer_weight = row.get('outer_box_weight', 0.0)
                outer_weight = float(outer_weight) if outer_weight is not None else 0.0

                # Debug: Log what we're saving
                if saved < 3:
                    print(f"💾 Saving row {saved + 1}:")
                    print(f"   workorderno: {row.get('workorderno')}")
                    print(f"   ctn_number: {ctn_number}")
                    print(f"   is_first_row_of_ctn: {is_first_row_of_ctn}")
                    print(f"   outer_box_type: {repr(outer_box_type)}")
                    print(f"   outer_weight: {outer_weight} kg")
                    print(f"   product_code: {repr(product_code)}")
                    print(f"   wo_color: {repr(wo_color)}")
                    print(f"   po_number: {repr(row.get('po_number'))}")
                    print(f"   salesorderno: {repr(row.get('salesorderno'))}")

                # Convert size_data and grand_total early (used for both gross_weight calc and insert)
                size_data = row.get('size_data') or {}
                grand_total = sum(size_data.values()) if isinstance(size_data, dict) else 0

                # Only save net_weight and gross_weight for the first row of each CTN
                # Gross/net are calculated ONLY when Item Type is selected - they appear after save
                if is_first_row_of_ctn:
                    item_type_selected = bool(row.get('item_type') and str(row.get('item_type')).strip())
                    if item_type_selected:
                        calculated_gw = _calculate_gross_weight_for_ctn(form01_id, ctn_number, outer_weight, cursor)
                        if calculated_gw is not None and calculated_gw > 0:
                            gross_weight = round(calculated_gw, 2)
                            net_weight = round(max(0.0, gross_weight - outer_weight), 2)
                        else:
                            gross_weight = None
                            net_weight = None
                    else:
                        gross_weight = None
                        net_weight = None
                else:
                    # Set to None (NULL in database) for non-first rows
                    net_weight = None
                    gross_weight = None

                # Convert dimensions to float
                dimension_l = row.get('dimension_l')
                dimension_l = float(dimension_l) if dimension_l is not None else None

                dimension_w = row.get('dimension_w')
                dimension_w = float(dimension_w) if dimension_w is not None else None

                dimension_h = row.get('dimension_h')
                dimension_h = float(dimension_h) if dimension_h is not None else None

                cursor.execute(
                    insert_query,
                    (
                        form01_id,
                        _resolve_header_id(
                            form01_id, row.get('workorderno'), cursor, row.get('header_id')
                        ),
                        row.get('workorderno'),
                        row.get('main_workorder_no'),  # Added main_workorder_no
                        row.get('ctn_number'),
                        dimension_l,
                        dimension_w,
                        dimension_h,
                        row.get('outer_box_type'),  # Added outer_box_type
                        net_weight,
                        gross_weight,
                        row.get('po_number'),
                        row.get('salesorderno'),  # Added salesorderno
                        product_code,  # This should have the value
                        wo_color,  # This should have the value
                        row.get('item_type'),
                        json.dumps(size_data),
                        grand_total,
                        outer_weight
                    )
                )
                saved += 1
                
                # Debug: Verify what was actually inserted
                if saved <= 3:
                    print(f"   ✅ Inserted: product_code={product_code}, wo_color={wo_color}")

            conn.commit()

            return saved
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def build_dataframe(rows: List[Dict[str, Any]], size_columns: List[str]) -> pd.DataFrame:
    data = []
    for row in rows:
        row_data = {
            "Workorder No": row['workorderno'],
            "CTN": row.get('ctn_number'),
            "Dimension L (cm)": row.get('dimension_l'),
            "Dimension W (cm)": row.get('dimension_w'),
            "Dimension H (cm)": row.get('dimension_h'),
            "Gross Weight (Kg)": row.get('gross_weight'),
            "Net Weight (Kg)": row.get('net_weight'),
            "PO Number": row.get('po_number'),
            "Reference": row.get('product_code'),
            "Colour Code": row.get('wo_color'),
            "Item": row.get('item_type'),
        }
        for size in size_columns:
            row_data[size] = row['size_data'].get(size, 0)
        row_data["Grand Total"] = row['grand_total']
        data.append(row_data)
    return pd.DataFrame(data)


def _add_summary_sections(wb, ws, form01_id: int, form01_data: Dict, start_row: int, last_col: int) -> int:
    """
    Add Summary & Calculations, Number of Carton, Shipping Details, Ship To/Bill To, and Footer Image
    Returns the next available row after all sections
    """
    current_row = start_row + 2  # Add some spacing after the table

    # Define borders and styles
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    bold_font = Font(bold=True, size=11)
    header_font = Font(bold=True, size=12)

    # Get carton details and shipping details
    carton_data = calculate_carton_details(form01_id)
    shipping_details = get_shipping_details(form01_id, carton_data)

    # Get summary data grouped by item_type
    summary_data = calculate_summary(form01_id)
    summary_items = summary_data.get('summary', [])

    # ========== SECTION 1: Summary & Calculations ==========
    ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=last_col)
    summary_cell = ws.cell(row=current_row, column=1)
    summary_cell.value = "SUMMARY & CALCULATIONS"
    summary_cell.font = header_font
    summary_cell.alignment = Alignment(horizontal='center', vertical='center')
    summary_cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
    summary_cell.border = thin_border
    current_row += 1

    # Summary table headers — first column shows item type values (e.g. CARE LABEL)
    summary_headers = ["Item", "CTN", "GW", "NW", "TOTAL"]
    for col_idx, header in enumerate(summary_headers, start=1):
        cell = ws.cell(row=current_row, column=col_idx)
        cell.value = header
        cell.font = bold_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border
        cell.fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
    current_row += 1

    # Summary data rows - grouped by item_type
    for item in summary_items:
        # Item (item_type e.g. CARE LABEL)
        ws.cell(row=current_row, column=1).value = item.get('reference', '')
        ws.cell(row=current_row, column=1).font = bold_font if item.get('reference') == 'TOTAL' else Font(size=10)
        ws.cell(row=current_row, column=1).alignment = Alignment(horizontal='left', vertical='center')
        ws.cell(row=current_row, column=1).border = thin_border

        # CTN
        ws.cell(row=current_row, column=2).value = item.get('ctn', 0)
        ws.cell(row=current_row, column=2).font = bold_font if item.get('reference') == 'TOTAL' else Font(size=10)
        ws.cell(row=current_row, column=2).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=2).border = thin_border

        # GW
        ws.cell(row=current_row, column=3).value = round(item.get('gw', 0), 2)
        ws.cell(row=current_row, column=3).font = bold_font if item.get('reference') == 'TOTAL' else Font(size=10)
        ws.cell(row=current_row, column=3).alignment = Alignment(horizontal='right', vertical='center')
        ws.cell(row=current_row, column=3).border = thin_border

        # NW
        ws.cell(row=current_row, column=4).value = round(item.get('nw', 0), 2)
        ws.cell(row=current_row, column=4).font = bold_font if item.get('reference') == 'TOTAL' else Font(size=10)
        ws.cell(row=current_row, column=4).alignment = Alignment(horizontal='right', vertical='center')
        ws.cell(row=current_row, column=4).border = thin_border

        # TOTAL
        ws.cell(row=current_row, column=5).value = item.get('total', 0)
        ws.cell(row=current_row, column=5).font = bold_font if item.get('reference') == 'TOTAL' else Font(size=10)
        ws.cell(row=current_row, column=5).alignment = Alignment(horizontal='right', vertical='center')
        ws.cell(row=current_row, column=5).border = thin_border

        current_row += 1

    current_row += 1  # Add spacing after summary table

    # ========== SECTION 2: Number of Carton ==========
    ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=last_col)
    carton_title_cell = ws.cell(row=current_row, column=1)
    carton_title_cell.value = "NUMBER OF CARTON"
    carton_title_cell.font = header_font
    carton_title_cell.alignment = Alignment(horizontal='center', vertical='center')
    carton_title_cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
    carton_title_cell.border = thin_border
    current_row += 1

    # Carton table headers
    carton_headers = ["Number of Carton", "GW (KGS)", "NW (KGS)", "L (CM)", "W (CM)", "H (CM)", "Volume (CBM)"]
    for col_idx, header in enumerate(carton_headers, start=1):
        cell = ws.cell(row=current_row, column=col_idx)
        cell.value = header
        cell.font = bold_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border
        cell.fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
    current_row += 1

    # Carton data rows
    for carton in carton_data.get('carton_details', []):
        ws.cell(row=current_row, column=1).value = carton.get('number_of_carton', 0)
        ws.cell(row=current_row, column=1).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=1).border = thin_border

        ws.cell(row=current_row, column=2).value = round(carton.get('gw_kgs', 0), 2)
        ws.cell(row=current_row, column=2).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=2).border = thin_border

        ws.cell(row=current_row, column=3).value = round(carton.get('nw_kgs', 0), 2)
        ws.cell(row=current_row, column=3).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=3).border = thin_border

        ws.cell(row=current_row, column=4).value = carton.get('dimension_l', '')
        ws.cell(row=current_row, column=4).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=4).border = thin_border

        ws.cell(row=current_row, column=5).value = carton.get('dimension_w', '')
        ws.cell(row=current_row, column=5).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=5).border = thin_border

        ws.cell(row=current_row, column=6).value = carton.get('dimension_h', '')
        ws.cell(row=current_row, column=6).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=6).border = thin_border

        ws.cell(row=current_row, column=7).value = round(carton.get('volume_cbm', 0), 3)
        ws.cell(row=current_row, column=7).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=7).border = thin_border
        current_row += 1

    # Carton totals row
    ws.cell(row=current_row, column=1).value = carton_data.get('total', {}).get('number_of_carton', 0)
    ws.cell(row=current_row, column=1).font = bold_font
    ws.cell(row=current_row, column=1).alignment = Alignment(horizontal='center', vertical='center')
    ws.cell(row=current_row, column=1).border = thin_border

    ws.cell(row=current_row, column=2).value = round(carton_data.get('total', {}).get('gw_kgs', 0), 2)
    ws.cell(row=current_row, column=2).font = bold_font
    ws.cell(row=current_row, column=2).alignment = Alignment(horizontal='center', vertical='center')
    ws.cell(row=current_row, column=2).border = thin_border

    ws.cell(row=current_row, column=3).value = round(carton_data.get('total', {}).get('nw_kgs', 0), 2)
    ws.cell(row=current_row, column=3).font = bold_font
    ws.cell(row=current_row, column=3).alignment = Alignment(horizontal='center', vertical='center')
    ws.cell(row=current_row, column=3).border = thin_border

    ws.cell(row=current_row, column=4).value = "TOTAL"
    ws.cell(row=current_row, column=4).font = bold_font
    ws.cell(row=current_row, column=4).alignment = Alignment(horizontal='center', vertical='center')
    ws.cell(row=current_row, column=4).border = thin_border

    ws.cell(row=current_row, column=7).value = round(carton_data.get('total', {}).get('volume_cbm', 0), 3)
    ws.cell(row=current_row, column=7).font = bold_font
    ws.cell(row=current_row, column=7).alignment = Alignment(horizontal='center', vertical='center')
    ws.cell(row=current_row, column=7).border = thin_border
    current_row += 2

    # ========== SECTION 3: Shipping Details ==========
    ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=last_col)
    shipping_title_cell = ws.cell(row=current_row, column=1)
    shipping_title_cell.value = "SHIPPING DETAILS"
    shipping_title_cell.font = header_font
    shipping_title_cell.alignment = Alignment(horizontal='center', vertical='center')
    shipping_title_cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
    shipping_title_cell.border = thin_border
    current_row += 1

    # Shipping details data
    shipping_data = [
        ("CBM", shipping_details.get('cbm', 0)),
        ("NO.CTN", shipping_details.get('no_ctn', 0)),
        ("SHIPPING MODE", shipping_details.get('shipping_mode', 'N/A')),
        ("FLIGHT DATE", shipping_details.get('flight_date', 'N/A')),
        ("FLIGHT NAME", shipping_details.get('flight_name', 'N/A')),
        ("DELIVERY TERMS", shipping_details.get('delivery_terms', 'N/A')),
        ("PAYMENT TERMS", shipping_details.get('payment_terms', 'N/A'))
    ]

    for label, value in shipping_data:
        ws.cell(row=current_row, column=1).value = label
        ws.cell(row=current_row, column=1).font = bold_font
        ws.cell(row=current_row, column=1).alignment = Alignment(horizontal='left', vertical='center')
        ws.cell(row=current_row, column=1).border = thin_border

        ws.merge_cells(start_row=current_row, start_column=2, end_row=current_row, end_column=4)
        ws.cell(row=current_row, column=2).value = value
        ws.cell(row=current_row, column=2).alignment = Alignment(horizontal='left', vertical='center')
        ws.cell(row=current_row, column=2).border = thin_border
        current_row += 1

    current_row += 1

    # ========== SECTION 4: SHIP TO and BILL TO ==========
    ship_to_start_row = current_row

    # SHIP TO section
    ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=int(last_col/2))
    ship_to_title = ws.cell(row=current_row, column=1)
    ship_to_title.value = "SHIP TO:"
    ship_to_title.font = Font(bold=True, size=12)
    ship_to_title.alignment = Alignment(horizontal='left', vertical='center')
    ship_to_title.fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
    ship_to_title.border = thin_border

    # BILL TO section (same row, right side)
    ws.merge_cells(start_row=current_row, start_column=int(last_col/2)+1, end_row=current_row, end_column=last_col)
    bill_to_title = ws.cell(row=current_row, column=int(last_col/2)+1)
    bill_to_title.value = "BILL TO:"
    bill_to_title.font = Font(bold=True, size=12)
    bill_to_title.alignment = Alignment(horizontal='left', vertical='center')
    bill_to_title.fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
    bill_to_title.border = thin_border
    current_row += 1

    # Get customer address from customers table (preferred) or fallback to form01 customer_address
    customer_address = form01_data.get('customer_address_from_table')
    if not customer_address or customer_address.strip() == '':
        # Fallback to customer_address column in form01
        customer_address = form01_data.get('customer_address', 'N/A')
    if not customer_address or customer_address.strip() == '':
        customer_address = 'No address provided'

    # SHIP TO address (left side)
    ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row+4, end_column=int(last_col/2))
    ship_to_address = ws.cell(row=current_row, column=1)
    ship_to_address.value = customer_address
    ship_to_address.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
    ship_to_address.border = thin_border

    # BILL TO address (right side) - same as SHIP TO for now
    ws.merge_cells(start_row=current_row, start_column=int(last_col/2)+1, end_row=current_row+4, end_column=last_col)
    bill_to_address = ws.cell(row=current_row, column=int(last_col/2)+1)
    bill_to_address.value = customer_address
    bill_to_address.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)
    bill_to_address.border = thin_border
    current_row += 5

    current_row += 1

    # ========== SECTION 5: Footer Image ==========
    # Look for footer image
    footer_image_paths = [
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets', 'footer image.png'),
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets', 'footer.png'),
        os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'footer image.png'),
    ]

    footer_added = False
    for footer_path in footer_image_paths:
        if os.path.exists(footer_path):
            try:
                footer_img = XLImage(footer_path)
                # Footer image is 928x96 pixels
                # Scale it to fit Excel width nicely (approximately 700 pixels)
                # Maintain aspect ratio: 928/96 = 9.67
                footer_img.width = 700
                footer_img.height = 72  # 700/9.67 ≈ 72
                ws.add_image(footer_img, f'A{current_row}')
                footer_added = True
                # Add space for footer (72 pixels / 1.33 ≈ 54 points, distribute across 6 rows)
                for i in range(6):
                    ws.row_dimensions[current_row + i].height = 15
                current_row += 6
                break
            except Exception as e:
                print(f"Could not add footer image from {footer_path}: {e}")

    if not footer_added:
        # Add a simple text footer if image not found
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=last_col)
        footer_cell = ws.cell(row=current_row, column=1)
        footer_cell.value = "INTERNATIONAL TRIMMINGS & LABELS LANKA (PVT) LTD"
        footer_cell.font = Font(bold=True, size=10)
        footer_cell.alignment = Alignment(horizontal='center', vertical='center')
        current_row += 1

    return current_row


def export_final_packing_list(form01_id: int) -> FileResponse:
    """Export final packing list with custom formatting and company header"""
    from Packing.services.master_lookup_service import master_cache_scope

    with master_cache_scope(), preview_cache_scope():
        return _export_final_packing_list_impl(form01_id)


def _export_final_packing_list_impl(form01_id: int) -> FileResponse:
    # Get packing list data
    data = get_final_packing_list(form01_id)
    if not data['rows']:
        raise ValueError("No packing list data available for export")
    
    # Enrich rows with salesorderno if missing (for Excel export)
    # This ensures Excel export always has salesorderno even if saved rows don't
    rows_to_enrich = [row for row in data['rows'] if not row.get('salesorderno')]
    if rows_to_enrich:
        workorders_to_fetch = [row.get('workorderno') for row in rows_to_enrich if row.get('workorderno')]
        if workorders_to_fetch:
            try:
                conn = get_packinglist_connection()
                try:
                    with conn.cursor() as cursor:
                        placeholders = ', '.join(['%s'] * len(workorders_to_fetch))
                        cursor.execute(f"""
                            SELECT DISTINCT workorderno, salesorderno
                            FROM packing_list_workorder_items
                            WHERE form01_id = %s
                            AND workorderno IN ({placeholders})
                            AND salesorderno IS NOT NULL
                        """, [form01_id] + workorders_to_fetch)
                        wo_sales_map = {row.get('workorderno'): row.get('salesorderno') 
                                       for row in cursor.fetchall() if row.get('workorderno')}
                        
                        # Update rows with salesorderno
                        for row in data['rows']:
                            wo = row.get('workorderno')
                            if wo in wo_sales_map and not row.get('salesorderno'):
                                row['salesorderno'] = wo_sales_map[wo]
                finally:
                    conn.close()
            except Exception as e:
                print(f"Warning: Could not enrich salesorderno for export: {e}")

    # Get form01 details for header information and addresses
    # Join with customers table to get the customer address
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    f.customer_name,
                    f.e_number,
                    f.date,
                    f.shipping_mode,
                    f.customer_address,
                    f.vessel_date,
                    f.vessel_name,
                    f.delivery_terms,
                    f.payment_terms,
                    f.customer_id,
                    c.address as customer_address_from_table
                FROM packing_list_form01 f
                LEFT JOIN customers c ON f.customer_id = c.id
                WHERE f.id = %s
            """, (form01_id,))
            form01_data = cursor.fetchone()
    finally:
        conn.close()

    if not form01_data:
        raise ValueError("Form 01 data not found")

    # Create workbook
    wb = Workbook()
    ws = wb.active
    if not ws:
        raise ValueError("Failed to create workbook worksheet")
    ws.title = "Packing List"

    # Set column widths
    ws.column_dimensions['A'].width = 12  # IT NO
    ws.column_dimensions['B'].width = 8   # CTN
    ws.column_dimensions['C'].width = 12  # DIMENSION
    ws.column_dimensions['D'].width = 12  # GROSS WEIGHT
    ws.column_dimensions['E'].width = 12  # NET WEIGHT
    ws.column_dimensions['F'].width = 15  # PO NO
    ws.column_dimensions['G'].width = 15  # REF
    ws.column_dimensions['H'].width = 15  # Sales Order
    ws.column_dimensions['I'].width = 12  # Item
    ws.column_dimensions['L'].width = 12  # Colour Code

    current_row = 1

    # Add company header image
    # Look for header image in multiple possible locations
    # The file is located at: Backend/assets/header image.png
    # This service file is at: Backend/Packing/modules/packing_list/final_packing_list_service.py
    # So we need to go up 3 levels: .. (packing_list) -> .. (modules) -> .. (Packing) -> assets
    header_image_paths = [
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets', 'header image.png'),
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets', 'company_header.png'),
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'assets', 'header.png'),
        os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'header image.png'),
    ]

    header_added = False
    for header_path in header_image_paths:
        if os.path.exists(header_path):
            try:
                img = XLImage(header_path)
                # The header image is 962x161 pixels
                # Scale it to fit Excel width nicely (approximately 700 pixels for good quality)
                # Maintain aspect ratio: 962/161 = 5.975
                img.width = 700  # Width in pixels
                img.height = 117  # Height in pixels (700/5.975 ≈ 117)
                ws.add_image(img, 'A1')
                header_added = True
                # Set row heights for header area to accommodate the image
                # Total height needed: 117 pixels / 1.33 (Excel points to pixels) ≈ 88 points
                # Distribute across 6 rows: 88/6 ≈ 15 points per row
                ws.row_dimensions[1].height = 18
                ws.row_dimensions[2].height = 18
                ws.row_dimensions[3].height = 18
                ws.row_dimensions[4].height = 18
                ws.row_dimensions[5].height = 18
                ws.row_dimensions[6].height = 18
                current_row = 7  # Start content after header image
                break
            except Exception as e:
                print(f"Could not add header image from {header_path}: {e}")

    if not header_added:
        # Fallback: Create text-based header if image not found
        ws.merge_cells(f'A{current_row}:G{current_row}')
        company_cell = ws[f'A{current_row}']
        company_cell.value = "INTERNATIONAL TRIMMINGS & LABELS LANKA (PVT) LTD"
        company_cell.font = Font(name='Arial', size=11, bold=True)
        company_cell.alignment = Alignment(horizontal='left', vertical='top')
        current_row += 1

        ws.merge_cells(f'A{current_row}:G{current_row}')
        address_cell = ws[f'A{current_row}']
        address_cell.value = "No 272 D, Hokandara Road, Thalawathugoda, Sri Lanka."
        address_cell.font = Font(name='Arial', size=9)
        address_cell.alignment = Alignment(horizontal='left', vertical='top')
        current_row += 1

        ws.merge_cells(f'A{current_row}:G{current_row}')
        reg_cell = ws[f'A{current_row}']
        reg_cell.value = "Company Reg: Pv 10817"
        reg_cell.font = Font(name='Arial', size=9)
        reg_cell.alignment = Alignment(horizontal='left', vertical='top')
        current_row += 1

        ws.merge_cells(f'H1:I1')
        contact_cell = ws['H1']
        contact_cell.value = "t +94 114 404979, +94 112 775011\nf +94 114 404978\ne srilanka@itl-group.lk\nwww.itl-group.com"
        contact_cell.font = Font(name='Arial', size=8)
        contact_cell.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)

    # Add a horizontal line (border) after header
    for col in range(1, 10):
        ws.cell(row=current_row, column=col).border = Border(bottom=Side(style='thin'))
    current_row += 1

    # Main heading: SHIPMENT FOR [Customer Name]
    ws.merge_cells(f'A{current_row}:I{current_row}')
    shipment_cell = ws[f'A{current_row}']
    customer_name = form01_data.get('customer_name', 'N/A')
    shipment_cell.value = f"SHIPMENT FOR {customer_name.upper()}"
    shipment_cell.font = Font(name='Arial', size=14, bold=True, underline='single')
    shipment_cell.alignment = Alignment(horizontal='center', vertical='center')
    current_row += 2

    # PACKING LIST heading
    ws.merge_cells(f'A{current_row}:I{current_row}')
    packing_cell = ws[f'A{current_row}']
    packing_cell.value = "PACKING LIST"
    packing_cell.font = Font(name='Arial', size=12, bold=True, underline='single')
    packing_cell.alignment = Alignment(horizontal='center', vertical='center')
    current_row += 2

    # Shipment via, E Number, and Date in one row
    vessel_name = form01_data.get('vessel_name', 'N/A')
    ws[f'A{current_row}'] = f"Shipment via - {vessel_name}"
    ws[f'A{current_row}'].font = Font(name='Arial', size=10, bold=True)

    e_number = form01_data.get('e_number', 'N/A')
    ws.merge_cells(f'E{current_row}:F{current_row}')
    ws[f'E{current_row}'] = f"E- {e_number}"
    ws[f'E{current_row}'].font = Font(name='Arial', size=10, bold=True)
    ws[f'E{current_row}'].alignment = Alignment(horizontal='center', vertical='center')
    ws[f'E{current_row}'].border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    date_value = form01_data.get('date')
    if date_value:
        date_str = date_value.strftime('%Y/%m/%d') if hasattr(date_value, 'strftime') else str(date_value)
    else:
        date_str = 'N/A'
    ws.merge_cells(f'H{current_row}:I{current_row}')
    ws[f'H{current_row}'] = f"Date       {date_str}"
    ws[f'H{current_row}'].font = Font(name='Arial', size=10, bold=True)
    ws[f'H{current_row}'].alignment = Alignment(horizontal='right', vertical='center')
    current_row += 2

    # Build the packing list table and get the file response
    return _build_packing_list_table(wb, ws, data, current_row, form01_id, form01_data)


def _build_packing_list_table(wb, ws, data, start_row, form01_id, form01_data):
    """Build the packing list table with data"""
    current_row = start_row

    # Define border style
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    # Header row - Split DIMENSION into 3 columns (L, W, H)
    headers = ['IT NO:', 'CTN', 'L\n(CM)', 'W\n(CM)', 'H\n(CM)', 'GROSS\nWEIGHT\n(KG)', 'NET\nWEIGHT\n(KG)',
               'PO NO:', 'REF:', 'Sales Order', 'Item', 'Colour Code']

    # Add size columns
    size_columns = data.get('size_columns', [])
    headers.extend(size_columns)
    headers.append('Grand Total')

    # Write headers
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=current_row, column=col_idx)
        cell.value = header
        cell.font = Font(name='Arial', size=9, bold=True)
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')
        cell.border = thin_border

    ws.row_dimensions[current_row].height = 40
    current_row += 1

    # Write data rows
    rows = data.get('rows', [])
    for row_data in rows:
        # IT NO (workorderno)
        ws.cell(row=current_row, column=1).value = row_data.get('workorderno', '')
        ws.cell(row=current_row, column=1).border = thin_border
        ws.cell(row=current_row, column=1).alignment = Alignment(horizontal='center', vertical='center')

        # CTN
        ws.cell(row=current_row, column=2).value = row_data.get('ctn_number', '')
        ws.cell(row=current_row, column=2).border = thin_border
        ws.cell(row=current_row, column=2).alignment = Alignment(horizontal='center', vertical='center')

        # L (Length) - Column 3
        l = row_data.get('dimension_l', '')
        ws.cell(row=current_row, column=3).value = l
        ws.cell(row=current_row, column=3).border = thin_border
        ws.cell(row=current_row, column=3).alignment = Alignment(horizontal='center', vertical='center')

        # W (Width) - Column 4
        w = row_data.get('dimension_w', '')
        ws.cell(row=current_row, column=4).value = w
        ws.cell(row=current_row, column=4).border = thin_border
        ws.cell(row=current_row, column=4).alignment = Alignment(horizontal='center', vertical='center')

        # H (Height) - Column 5
        h = row_data.get('dimension_h', '')
        ws.cell(row=current_row, column=5).value = h
        ws.cell(row=current_row, column=5).border = thin_border
        ws.cell(row=current_row, column=5).alignment = Alignment(horizontal='center', vertical='center')

        # GROSS WEIGHT - Column 6
        gross_weight = row_data.get('gross_weight', '')
        ws.cell(row=current_row, column=6).value = gross_weight
        ws.cell(row=current_row, column=6).border = thin_border
        ws.cell(row=current_row, column=6).alignment = Alignment(horizontal='center', vertical='center')

        # NET WEIGHT - Column 7
        net_weight = row_data.get('net_weight', '')
        ws.cell(row=current_row, column=7).value = net_weight
        ws.cell(row=current_row, column=7).border = thin_border
        ws.cell(row=current_row, column=7).alignment = Alignment(horizontal='center', vertical='center')

        # PO NO - Column 8
        ws.cell(row=current_row, column=8).value = row_data.get('po_number', '')
        ws.cell(row=current_row, column=8).border = thin_border
        ws.cell(row=current_row, column=8).alignment = Alignment(horizontal='center', vertical='center')

        # REF (product_code) - Column 9
        ws.cell(row=current_row, column=9).value = row_data.get('product_code', '')
        ws.cell(row=current_row, column=9).border = thin_border
        ws.cell(row=current_row, column=9).alignment = Alignment(horizontal='center', vertical='center')

        # Sales Order - Column 10
        ws.cell(row=current_row, column=10).value = row_data.get('salesorderno', '')
        ws.cell(row=current_row, column=10).border = thin_border
        ws.cell(row=current_row, column=10).alignment = Alignment(horizontal='center', vertical='center')

        # Item - Column 11
        ws.cell(row=current_row, column=11).value = row_data.get('item_type', '')
        ws.cell(row=current_row, column=11).border = thin_border
        ws.cell(row=current_row, column=11).alignment = Alignment(horizontal='center', vertical='center')

        # Colour Code (wo_color) - Column 12
        ws.cell(row=current_row, column=12).value = row_data.get('wo_color', '')
        ws.cell(row=current_row, column=12).border = thin_border
        ws.cell(row=current_row, column=12).alignment = Alignment(horizontal='center', vertical='center')

        # Size columns - Start from Column 13
        size_data = row_data.get('size_data', {})
        for col_idx, size in enumerate(size_columns, start=13):
            qty = size_data.get(size, 0)
            ws.cell(row=current_row, column=col_idx).value = qty if qty else ''
            ws.cell(row=current_row, column=col_idx).border = thin_border
            ws.cell(row=current_row, column=col_idx).alignment = Alignment(horizontal='center', vertical='center')

        # Grand Total
        grand_total_col = 13 + len(size_columns)
        ws.cell(row=current_row, column=grand_total_col).value = row_data.get('grand_total', 0)
        ws.cell(row=current_row, column=grand_total_col).border = thin_border
        ws.cell(row=current_row, column=grand_total_col).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=current_row, column=grand_total_col).font = Font(bold=True)

        current_row += 1

    # Calculate grand_total_col (initialize if no rows processed)
    grand_total_col = 13 + len(size_columns) if size_columns else 13
    
    # Add sections after the packing list table
    current_row = _add_summary_sections(wb, ws, form01_id, form01_data, current_row, grand_total_col)

    # Save to temp file
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    wb.save(tmp.name)
    tmp.close()

    return FileResponse(
        tmp.name,
        filename=f"Packing_List_{form01_id}.xlsx",
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


def get_shipping_details(
    form01_id: int,
    carton_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Get shipping details from packing_list_form01 table and carton details
    Returns:
    - CBM: from Number of Carton total
    - NO.CTN: from Number of Carton total (sum of number_of_carton)
    - SHIPPING MODE: from packing_list_form01.shipping_mode
    - FLIGHT DATE: from packing_list_form01.vessel_date
    - FLIGHT NAME: 
    - DELIVERY TERMS: from packing_list_form01.delivery_terms
    - PAYMENT TERMS: from packing_list_form01.payment_terms
    """
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    shipping_mode,
                    vessel_date,
                    vessel_name,
                    delivery_terms,
                    payment_terms
                FROM packing_list_form01
                WHERE id = %s
            """, (form01_id,))

            form_data = cursor.fetchone()

            if not form_data:
                return {
                    'cbm': 0,
                    'no_ctn': 0,
                    'shipping_mode': None,
                    'flight_date': None,
                    'flight_name': None,
                    'delivery_terms': None,
                    'payment_terms': None
                }

            if carton_data is None:
                carton_data = calculate_carton_details(form01_id)

            vessel_date = form_data.get('vessel_date')
            if vessel_date:
                vessel_date = vessel_date.strftime('%d/%m/%Y') if hasattr(vessel_date, 'strftime') else str(vessel_date)

            return {
                'cbm': carton_data.get('total', {}).get('volume_cbm', 0),
                'no_ctn': carton_data.get('total', {}).get('number_of_carton', 0),
                'shipping_mode': form_data.get('shipping_mode'),
                'flight_date': vessel_date,
                'flight_name': form_data.get('vessel_name'),
                'delivery_terms': form_data.get('delivery_terms'),
                'payment_terms': form_data.get('payment_terms')
            }
    finally:
        conn.close()

