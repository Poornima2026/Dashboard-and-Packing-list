"""Resolve packing_list_master by customer + reference (each reference is department-specific)."""
import re
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional, Dict, Any, List, Tuple

from database import get_packinglist_connection

_master_cache_var: ContextVar[Optional["MasterLookupCache"]] = ContextVar(
    "master_lookup_cache", default=None
)


def _normalize_reference(reference: str) -> str:
    """Strip, collapse repeated spaces, uppercase — WO refs often have extra spaces."""
    return re.sub(r'\s+', ' ', (reference or '').strip()).upper()


class MasterLookupCache:
    """Request-scoped cache to avoid repeated DB lookups for the same form/product."""

    def __init__(self):
        self._customer_ids: Dict[int, Optional[int]] = {}
        self._masters: Dict[Tuple[int, str], Optional[Dict[str, Any]]] = {}
        self._master_lists: Dict[int, List[Dict[str, Any]]] = {}

    def get_customer_id(self, form01_id: int) -> Optional[int]:
        if form01_id not in self._customer_ids:
            conn = get_packinglist_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT customer_id FROM packing_list_form01 WHERE id = %s",
                        (form01_id,),
                    )
                    row = cursor.fetchone()
                    self._customer_ids[form01_id] = row['customer_id'] if row else None
            finally:
                conn.close()
        return self._customer_ids[form01_id]

    def get_masters_for_customer(self, customer_id: int) -> List[Dict[str, Any]]:
        if customer_id not in self._master_lists:
            conn = get_packinglist_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT id, department_code, reference_no
                        FROM packing_list_master
                        WHERE customer_id = %s
                        ORDER BY created_at DESC
                        """,
                        (customer_id,),
                    )
                    self._master_lists[customer_id] = cursor.fetchall()
            finally:
                conn.close()
        return self._master_lists[customer_id]

    def resolve(self, form01_id: int, product_code: str) -> Optional[Dict[str, Any]]:
        normalized_product = _normalize_reference(product_code)
        cache_key = (form01_id, normalized_product)
        if cache_key in self._masters:
            return self._masters[cache_key]

        master = _resolve_master_uncached(form01_id, product_code, self)
        self._masters[cache_key] = master
        return master


@contextmanager
def master_cache_scope():
    """Enable cached master lookups for the duration of a heavy operation."""
    cache = MasterLookupCache()
    token = _master_cache_var.set(cache)
    try:
        yield cache
    finally:
        _master_cache_var.reset(token)


def _active_cache() -> Optional[MasterLookupCache]:
    return _master_cache_var.get()


def get_customer_id_for_form01(form01_id: int) -> Optional[int]:
    cache = _active_cache()
    if cache is not None:
        return cache.get_customer_id(form01_id)

    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT customer_id FROM packing_list_form01 WHERE id = %s",
                (form01_id,),
            )
            row = cursor.fetchone()
            return row['customer_id'] if row else None
    finally:
        conn.close()


def _resolve_master_uncached(
    form01_id: int,
    product_code: str,
    cache: Optional[MasterLookupCache] = None,
) -> Optional[Dict[str, Any]]:
    if cache is not None:
        customer_id = cache.get_customer_id(form01_id)
    else:
        customer_id = get_customer_id_for_form01(form01_id)

    if not customer_id or not product_code:
        return None

    normalized_product = _normalize_reference(product_code)

    if cache is not None:
        masters = cache.get_masters_for_customer(customer_id)
    else:
        conn = get_packinglist_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, department_code, reference_no
                    FROM packing_list_master
                    WHERE customer_id = %s
                    ORDER BY created_at DESC
                    """,
                    (customer_id,),
                )
                masters = cursor.fetchall()
        finally:
            conn.close()

    if not masters:
        return None

    for master in masters:
        if _normalize_reference(master.get('reference_no')) == normalized_product:
            return master

    best_match = None
    best_len = 0
    for master in masters:
        ref = _normalize_reference(master.get('reference_no'))
        if not ref:
            continue
        if normalized_product.startswith(ref) and len(ref) > best_len:
            best_match = master
            best_len = len(ref)

    return best_match


def resolve_packing_list_master(
    form01_id: int,
    product_code: str,
) -> Optional[Dict[str, Any]]:
    """
    Find packing_list_master for customer + product/reference.

    WO product codes often include extra text (e.g. 'LB 2691 C/94 Hot Peel')
    while master reference is shorter ('LB 2691 C/94') — prefix match supported.
    """
    cache = _active_cache()
    if cache is not None:
        return cache.resolve(form01_id, product_code)
    return _resolve_master_uncached(form01_id, product_code)


def get_packing_list_master_id(form01_id: int, product_code: str) -> Optional[int]:
    master = resolve_packing_list_master(form01_id, product_code)
    return master['id'] if master else None


def get_master_department_code(form01_id: int, product_code: str) -> Optional[str]:
    master = resolve_packing_list_master(form01_id, product_code)
    return master.get('department_code') if master else None


def get_missing_master_references(form01_id: int) -> List[str]:
    """Product codes on this form with no packing_list_master for the form's customer."""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT product_code
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                  AND COALESCE(wo_quantity, 0) > 0
                  AND product_code IS NOT NULL
                  AND TRIM(product_code) != ''
                """,
                (form01_id,),
            )
            product_codes = [
                row['product_code']
                for row in (cursor.fetchall() or [])
                if row.get('product_code')
            ]
    finally:
        conn.close()

    missing = []
    seen = set()
    for product_code in product_codes:
        normalized = _normalize_reference(product_code)
        if normalized in seen:
            continue
        seen.add(normalized)
        if not resolve_packing_list_master(form01_id, product_code):
            missing.append(product_code.strip())
    return sorted(missing, key=str.upper)
