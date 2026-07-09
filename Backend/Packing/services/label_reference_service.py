"""Label reference names from visitorpass.labelreferences."""
from typing import List

from database import get_visitorpass_connection


def search_label_reference_names(search: str = "", limit: int = 100) -> List[str]:
    """
    Distinct reference names from visitorpass.labelreferences (active rows only).
    Requires at least 2 characters — the master has 8000+ references.
    Results are ranked: exact match, then starts-with, then contains.
    """
    limit = max(1, min(int(limit or 100), 500))
    term = (search or "").strip()
    if len(term) < 2:
        return []

    prefix = f"{term}%"
    contains = f"%{term}%"

    conn = get_visitorpass_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT TRIM(name) AS name
                FROM labelreferences
                WHERE deleted_at IS NULL
                  AND TRIM(name) != ''
                  AND (
                    TRIM(name) LIKE %s
                    OR TRIM(code) LIKE %s
                  )
                ORDER BY
                  CASE
                    WHEN TRIM(name) = %s OR TRIM(code) = %s THEN 0
                    WHEN TRIM(name) LIKE %s OR TRIM(code) LIKE %s THEN 1
                    ELSE 2
                  END,
                  LENGTH(TRIM(name)),
                  name
                LIMIT %s
                """,
                (contains, contains, term, term, prefix, prefix, limit),
            )
            rows = cursor.fetchall()
            return [str(r["name"]).strip() for r in rows if r.get("name")]
    finally:
        conn.close()
