"""Colour/size breakdown from visitorpass.flds (fld3=WO, fld4=qty, fld9=size, fld12=colour)."""
from typing import Any, Dict, List, Optional, Set, Tuple

from database import get_visitorpass_connection
from Packing.department_config import DEPARTMENT_RFID, DEPARTMENT_OFFSET, QTY_WISE_DEPARTMENTS
from Packing.services.master_lookup_service import resolve_packing_list_master


def fetch_flds_rows(workorder_numbers: List[str]) -> Dict[str, List[Dict[str, Any]]]:
    """Return {workorderno: [{workorderno, size_no, wo_quantity, colour_code}, ...]}."""
    if not workorder_numbers:
        return {}

    conn = None
    try:
        conn = get_visitorpass_connection()
        cursor = conn.cursor()
        placeholders = ', '.join(['%s'] * len(workorder_numbers))
        cursor.execute(
            f"""
            SELECT
                TRIM(fld3) AS workorderno,
                TRIM(fld9) AS size_no,
                CAST(fld4 AS UNSIGNED) AS wo_quantity,
                TRIM(fld12) AS colour_code
            FROM flds
            WHERE TRIM(fld3) IN ({placeholders})
              AND fld9 IS NOT NULL AND TRIM(fld9) != ''
              AND fld4 IS NOT NULL AND CAST(fld4 AS UNSIGNED) > 0
            ORDER BY fld3, fld9, fld12
            """,
            tuple(workorder_numbers),
        )
        rows = cursor.fetchall() or []
    except Exception as exc:
        raise Exception(f"Error fetching FLDS data: {exc}") from exc
    finally:
        if conn:
            conn.close()

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        wo = str(row.get('workorderno') or '').strip()
        if not wo:
            continue
        grouped.setdefault(wo, []).append({
            'workorderno': wo,
            'size_no': str(row.get('size_no') or '').strip(),
            'wo_quantity': int(row.get('wo_quantity') or 0),
            'colour_code': str(row.get('colour_code') or '').strip(),
        })
    return grouped


def get_workorders_missing_flds(workorder_numbers: List[str]) -> List[str]:
    """WO numbers with zero FLDS rows."""
    if not workorder_numbers:
        return []
    flds_map = fetch_flds_rows(workorder_numbers)
    return sorted(wo for wo in workorder_numbers if not flds_map.get(wo))


def _header_template(items: List[Dict[str, Any]], workorderno: str) -> Dict[str, Any]:
    for item in items:
        if item.get('workorderno') == workorderno:
            return item
    return items[0] if items else {}


def _offset_should_split_by_colour(flds_rows: List[Dict[str, Any]]) -> bool:
    """Offset uses FLDS split only when a WO has multiple non-empty colour codes."""
    colours = {
        str(row.get('colour_code') or '').strip()
        for row in flds_rows
        if str(row.get('colour_code') or '').strip()
    }
    return len(colours) > 1


def expand_items_with_flds(
    items: List[Dict[str, Any]],
    form01_id: int,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    Expand qty-wise department rows using FLDS colour/size breakdown.

    RFID: FLDS required for every WO — returns error listing missing WOs.
    OFFSET: FLDS when present; otherwise keep workorderlines rows for that WO.
    """
    if not items:
        return [], None

    wo_numbers = sorted({str(i.get('workorderno') or '').strip() for i in items if i.get('workorderno')})
    items_by_wo: Dict[str, List[Dict[str, Any]]] = {}
    for item in items:
        wo = str(item.get('workorderno') or '').strip()
        if wo:
            items_by_wo.setdefault(wo, []).append(item)

    product_by_wo: Dict[str, str] = {}
    dept_by_wo: Dict[str, Optional[str]] = {}
    for wo, wo_items in items_by_wo.items():
        pc = str(wo_items[0].get('product_code') or '').strip()
        product_by_wo[wo] = pc
        master = resolve_packing_list_master(form01_id, pc) if pc else None
        dept_by_wo[wo] = master.get('department_code') if master else None

    qty_wise_wos = [wo for wo in wo_numbers if dept_by_wo.get(wo) in QTY_WISE_DEPARTMENTS]
    if not qty_wise_wos:
        return items, None

    flds_map = fetch_flds_rows(qty_wise_wos)
    rfid_wos = [wo for wo in qty_wise_wos if dept_by_wo.get(wo) == DEPARTMENT_RFID]
    missing_rfid = sorted(wo for wo in rfid_wos if not flds_map.get(wo))
    if missing_rfid:
        return items, (
            "RFID work orders require FLDS colour/size data. "
            f"Missing FLDS rows for: {', '.join(missing_rfid)}"
        )

    expanded: List[Dict[str, Any]] = []
    for wo in wo_numbers:
        dept = dept_by_wo.get(wo)
        if dept not in QTY_WISE_DEPARTMENTS:
            expanded.extend(items_by_wo.get(wo, []))
            continue

        flds_rows = flds_map.get(wo) or []
        if dept == DEPARTMENT_OFFSET and not flds_rows:
            expanded.extend(items_by_wo.get(wo, []))
            continue
        if not _qty_wise_uses_flds_rows(dept, flds_rows):
            expanded.extend(items_by_wo.get(wo, []))
            continue

        template = _header_template(items, wo)
        for fld in flds_rows:
            expanded.append({
                **template,
                'workorderno': wo,
                'size_no': fld['size_no'],
                'wo_quantity': fld['wo_quantity'],
                'wo_color': fld['colour_code'],
            })

    return expanded, None


def _qty_wise_uses_flds_rows(
    department_code: Optional[str],
    flds_rows: List[Dict[str, Any]],
) -> bool:
    if department_code == DEPARTMENT_RFID:
        return bool(flds_rows)
    if department_code == DEPARTMENT_OFFSET:
        return bool(flds_rows) and _offset_should_split_by_colour(flds_rows)
    return False


def sync_flds_breakdown_for_form01(
    form01_id: int,
    conn=None,
    commit: bool = True,
) -> int:
    """
    Refresh RFID / colour-split OFFSET rows from visitorpass.flds before CTN allocation.

    Workorder header colour (wo_color) is not per-size — FLDS fld12 is the source of truth.
    """
    from database import get_packinglist_connection
    from Packing.services.workorder_service import get_workorder_details

    own_conn = conn is None
    if own_conn:
        conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT workorderno, product_code
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                ORDER BY workorderno
                """,
                (form01_id,),
            )
            wo_rows = cursor.fetchall() or []
            if not wo_rows:
                return 0

            wo_numbers = sorted({r['workorderno'] for r in wo_rows if r.get('workorderno')})
            flds_map = fetch_flds_rows(wo_numbers)

            wos_to_refresh: List[str] = []
            refresh_meta: Dict[str, Dict[str, Any]] = {}
            for row in wo_rows:
                wo = str(row.get('workorderno') or '').strip()
                product_code = str(row.get('product_code') or '').strip()
                if not wo or not product_code:
                    continue

                master = resolve_packing_list_master(form01_id, product_code)
                dept = master.get('department_code') if master else None
                if dept not in QTY_WISE_DEPARTMENTS:
                    continue

                flds_rows = flds_map.get(wo) or []
                if dept == DEPARTMENT_RFID and not flds_rows:
                    continue
                if not _qty_wise_uses_flds_rows(dept, flds_rows):
                    continue

                wos_to_refresh.append(wo)
                refresh_meta[wo] = {
                    'product_code': product_code,
                    'flds_rows': flds_rows,
                    'master_id': master['id'] if master else None,
                }

            if not wos_to_refresh:
                return 0

            placeholders = ', '.join(['%s'] * len(wos_to_refresh))
            cursor.execute(
                f"""
                SELECT workorderno, ponumber, salesorderno, header_id, main_workorder_no
                FROM packing_list_workorder_items
                WHERE form01_id = %s AND workorderno IN ({placeholders})
                GROUP BY workorderno, ponumber, salesorderno, header_id, main_workorder_no
                """,
                (form01_id, *wos_to_refresh),
            )
            templates = {r['workorderno']: r for r in cursor.fetchall() or []}

            missing_templates = [wo for wo in wos_to_refresh if wo not in templates]
            if missing_templates:
                details = get_workorder_details(missing_templates)
                for detail in details:
                    wo = detail.get('workorderno')
                    if wo:
                        templates[wo] = detail

            cursor.execute(
                f"""
                DELETE FROM packing_list_workorder_items
                WHERE form01_id = %s AND workorderno IN ({placeholders})
                """,
                (form01_id, *wos_to_refresh),
            )

            insert_params: List[Tuple[Any, ...]] = []
            for wo in wos_to_refresh:
                meta = refresh_meta[wo]
                template = templates.get(wo) or {}
                main_wo = str(template.get('main_workorder_no') or wo).strip()
                for fld in meta['flds_rows']:
                    insert_params.append((
                        form01_id,
                        wo,
                        meta['product_code'],
                        fld['colour_code'],
                        fld['size_no'],
                        fld['wo_quantity'],
                        template.get('ponumber'),
                        template.get('salesorderno'),
                        template.get('header_id'),
                        main_wo,
                        None,
                        None,
                        None,
                        meta['master_id'],
                    ))

            if insert_params:
                cursor.executemany(
                    """
                    INSERT INTO packing_list_workorder_items
                    (form01_id, workorderno, product_code, wo_color, size_no, wo_quantity,
                     ponumber, salesorderno, header_id, main_workorder_no,
                     inner_box_type, inner_box_count, pack_5000_count, packing_list_master_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    insert_params,
                )

            if commit:
                conn.commit()
            return len(insert_params)
    finally:
        if own_conn and conn:
            conn.close()


def resolve_display_colour(
    items: List[Dict[str, Any]],
    form01_id: int,
    product_code: str,
    workorderno: str,
    fallback: str = '',
) -> str:
    """Colour column for RFID/OFFSET final rows — fld12 from row data, else fallback."""
    master = resolve_packing_list_master(form01_id, product_code)
    if not master or master.get('department_code') not in QTY_WISE_DEPARTMENTS:
        return fallback

    if master.get('department_code') == DEPARTMENT_OFFSET:
        colours = {
            str(item.get('wo_color') or '').strip()
            for item in items
            if item.get('workorderno') == workorderno
            and str(item.get('wo_color') or '').strip()
        }
        if len(colours) == 1:
            return next(iter(colours))

    colours: Set[str] = set()
    for item in items:
        if item.get('workorderno') == workorderno:
            c = str(item.get('wo_color') or '').strip()
            if c:
                colours.add(c)

    if colours:
        return ', '.join(sorted(colours))
    return fallback
