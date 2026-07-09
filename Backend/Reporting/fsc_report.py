import io
import re
import tempfile
from collections import defaultdict
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

import pandas as pd
from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from database import get_visitorpass_connection

router = APIRouter()

PRODUCT_REF_COL = 9   # Column I (1-based Excel)
RM_QUALITY_COL = 10   # Column J
GRS_COL = 11          # Column K
FSC_COL = 12          # Column L
BATCH_SIZE = 500

PRODUCT_REF_IDX = PRODUCT_REF_COL - 1
RM_QUALITY_IDX = RM_QUALITY_COL - 1
GRS_IDX = GRS_COL - 1
FSC_IDX = FSC_COL - 1

PRODUCT_REF_HEADERS = {"productref", "productreference"}
RM_QUALITY_HEADERS = {"rmqulaity", "rmquality"}
# Alternate sales layouts use column J for FSC metadata — those sheets must be skipped.
CONFLICTING_J_HEADERS = {
    "fsccertificate",
    "fscexpirydate",
    "fscinfo",
    "fscproductclassification",
}
HEADER_SCAN_ROWS = 20


class SheetLayout(NamedTuple):
    header_row: int
    product_ref_col: int
    rm_quality_col: int
    grs_col: int
    fsc_col: int


class RefEnrichment(NamedTuple):
    rm_quality: str
    grs: str
    fsc: str


def _normalize_ref(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _grs_flag(rm_quality: str) -> str:
    if not rm_quality:
        return ""
    text = str(rm_quality)
    if re.search(r"recycle", text, re.IGNORECASE):
        return "Yes"
    if re.search(r"rs\.rs", text, re.IGNORECASE):
        return "Yes"
    if re.search(r"\brs\b", text, re.IGNORECASE):
        return "Yes"
    return ""


def _fsc_flag(rm_quality: str) -> str:
    if not rm_quality:
        return ""
    if re.search(r"fsc", str(rm_quality), re.IGNORECASE):
        return "Yes"
    return ""


def _read_excel_file(contents: bytes) -> pd.ExcelFile:
    for engine in ("calamine", "openpyxl"):
        try:
            return pd.ExcelFile(io.BytesIO(contents), engine=engine)
        except (ValueError, ImportError):
            continue
    raise ValueError("Unable to read Excel file. Install python-calamine for faster processing.")


def _normalize_header(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip().lower().replace(" ", "")


def _find_col_on_row(df: pd.DataFrame, row_idx: int, headers: Set[str]) -> Optional[int]:
    for col_idx in range(df.shape[1]):
        if _normalize_header(df.iat[row_idx, col_idx]) in headers:
            return col_idx
    return None


def _insert_columns(df: pd.DataFrame, at_col: int, count: int) -> pd.DataFrame:
    left = df.iloc[:, :at_col].copy()
    inserted = pd.DataFrame([[None] * count for _ in range(len(df))])
    right = df.iloc[:, at_col:].copy()
    return pd.concat([left, inserted, right], axis=1, ignore_index=True)


def _is_conflicting_fsc_metadata_header(value) -> bool:
    return _normalize_header(value) in CONFLICTING_J_HEADERS


def _prepare_sheet_layout(df: pd.DataFrame, max_scan_rows: int = HEADER_SCAN_ROWS) -> Tuple[pd.DataFrame, Optional[SheetLayout]]:
    limit = min(max_scan_rows, len(df))
    for row_idx in range(limit):
        product_ref_col = _find_col_on_row(df, row_idx, PRODUCT_REF_HEADERS)
        if product_ref_col is None:
            continue

        rm_quality_col = _find_col_on_row(df, row_idx, RM_QUALITY_HEADERS)
        if rm_quality_col is not None:
            grs_col = _find_col_on_row(df, row_idx, {"grs"})
            if grs_col is None:
                grs_col = rm_quality_col + 1
            fsc_col = _find_col_on_row(df, row_idx, {"fsc"})
            if fsc_col is None:
                fsc_col = grs_col + 1
            return df, SheetLayout(
                header_row=row_idx,
                product_ref_col=product_ref_col,
                rm_quality_col=rm_quality_col,
                grs_col=grs_col,
                fsc_col=fsc_col,
            )

        rm_quality_col = product_ref_col + 1
        if rm_quality_col >= df.shape[1]:
            extra = rm_quality_col + 2 - df.shape[1]
            for _ in range(extra):
                df[df.shape[1]] = None

        rm_header = df.iat[row_idx, rm_quality_col]
        if _is_conflicting_fsc_metadata_header(rm_header):
            df = _insert_columns(df, rm_quality_col, 3)
            df.iat[row_idx, rm_quality_col] = "RM Qulaity"
            df.iat[row_idx, rm_quality_col + 1] = "GRS"
            df.iat[row_idx, rm_quality_col + 2] = "FSC"
            return df, SheetLayout(
                header_row=row_idx,
                product_ref_col=product_ref_col,
                rm_quality_col=rm_quality_col,
                grs_col=rm_quality_col + 1,
                fsc_col=rm_quality_col + 2,
            )

        if not _is_valid_rm_quality_header(rm_header):
            continue

        grs_col = _find_col_on_row(df, row_idx, {"grs"})
        if grs_col is None:
            grs_col = rm_quality_col + 1
        fsc_col = _find_col_on_row(df, row_idx, {"fsc"})
        if fsc_col is None:
            fsc_col = grs_col + 1

        if not _normalize_header(rm_header):
            df.iat[row_idx, rm_quality_col] = "RM Qulaity"
        if grs_col < df.shape[1] and not _normalize_header(df.iat[row_idx, grs_col]):
            df.iat[row_idx, grs_col] = "GRS"
        if fsc_col < df.shape[1] and not _normalize_header(df.iat[row_idx, fsc_col]):
            df.iat[row_idx, fsc_col] = "FSC"

        return df, SheetLayout(
            header_row=row_idx,
            product_ref_col=product_ref_col,
            rm_quality_col=rm_quality_col,
            grs_col=grs_col,
            fsc_col=fsc_col,
        )

    return df, None


def _find_sheet_layout(df: pd.DataFrame, max_scan_rows: int = HEADER_SCAN_ROWS) -> Optional[SheetLayout]:
    _, layout = _prepare_sheet_layout(df, max_scan_rows=max_scan_rows)
    return layout


def _find_header_row(df: pd.DataFrame, max_scan_rows: int = HEADER_SCAN_ROWS) -> Optional[int]:
    layout = _find_sheet_layout(df, max_scan_rows=max_scan_rows)
    return layout.header_row if layout else None


def _is_valid_rm_quality_header(value) -> bool:
    normalized = _normalize_header(value)
    if not normalized:
        return True
    if normalized in RM_QUALITY_HEADERS:
        return True
    return normalized not in CONFLICTING_J_HEADERS


def _is_fsc_data_sheet(df: pd.DataFrame) -> bool:
    return _find_sheet_layout(df) is not None


def _sheet_header_preview(df: pd.DataFrame, row_idx: int, limit: int = 15) -> str:
    cells = []
    for col_idx in range(min(limit, df.shape[1])):
        value = df.iat[row_idx, col_idx]
        if value is None or (isinstance(value, float) and pd.isna(value)):
            continue
        col_letter = chr(65 + col_idx) if col_idx < 26 else f"C{col_idx}"
        cells.append(f"{col_letter}={value}")
    return ", ".join(cells) if cells else "(empty row)"


def _diagnose_workbook(contents: bytes) -> str:
    excel = _read_excel_file(contents)
    product_ref_found = False
    has_refs = False
    sheet_previews: List[str] = []

    for name in excel.sheet_names:
        df = pd.read_excel(excel, sheet_name=name, header=None)
        df, layout = _prepare_sheet_layout(df)
        if layout is None:
            if df.shape[0] > 0:
                sheet_previews.append(f"'{name}': {_sheet_header_preview(df, 0)}")
            continue

        product_ref_found = True
        refs = _collect_refs_from_sheet(df, layout)
        if refs:
            has_refs = True

    if not product_ref_found:
        preview = " | ".join(sheet_previews[:3])
        return (
            "No sheet with a 'Product Ref' header was found in the first 20 rows. "
            f"First-row preview: {preview}"
        )
    if not has_refs:
        return "A 'Product Ref' header was found, but no product reference values exist below it."
    return "No qualifying data sheets were processed."


def _ensure_columns(df: pd.DataFrame, layout: SheetLayout) -> pd.DataFrame:
    needed = max(layout.rm_quality_col, layout.grs_col, layout.fsc_col) + 1
    if df.shape[1] >= needed:
        return df
    extra = needed - df.shape[1]
    for _ in range(extra):
        df[df.shape[1]] = None
    return df


def _collect_refs_from_sheet(df: pd.DataFrame, layout: Optional[SheetLayout] = None) -> List[str]:
    layout = layout or _find_sheet_layout(df)
    if layout is None:
        return []
    series = df.iloc[layout.header_row + 1 :, layout.product_ref_col].map(_normalize_ref)
    return [ref for ref in series if ref]


def _fetch_enrichment_map(product_refs: List[str]) -> Dict[str, RefEnrichment]:
    refs = sorted({_normalize_ref(r) for r in product_refs if _normalize_ref(r)})
    if not refs:
        return {}

    grouped: Dict[str, Set[str]] = defaultdict(set)
    conn = get_visitorpass_connection()

    query = """
        SELECT
            TRIM(lr.name) AS product_ref,
            TRIM(i.name) AS item_name
        FROM labelreferences lr
        INNER JOIN item_labelreferences ilr ON lr.id = ilr.labelreference_id
        INNER JOIN items i ON ilr.item_id = i.id
        WHERE TRIM(lr.name) IN ({placeholders})
          AND lr.deleted_at IS NULL
          AND TRIM(i.name) != ''
        ORDER BY TRIM(lr.name), TRIM(i.name)
    """

    with conn:
        with conn.cursor() as cursor:
            for start in range(0, len(refs), BATCH_SIZE):
                batch = refs[start : start + BATCH_SIZE]
                placeholders = ",".join(["%s"] * len(batch))
                cursor.execute(query.format(placeholders=placeholders), batch)
                for row in cursor.fetchall():
                    product_ref = _normalize_ref(row.get("product_ref"))
                    item_name = _normalize_ref(row.get("item_name"))
                    if product_ref and item_name:
                        grouped[product_ref].add(item_name)

    result: Dict[str, RefEnrichment] = {}
    for ref, names in grouped.items():
        rm_quality = ", ".join(sorted(names))
        result[ref] = RefEnrichment(
            rm_quality=rm_quality,
            grs=_grs_flag(rm_quality),
            fsc=_fsc_flag(rm_quality),
        )
    return result


def _enrich_sheet(df: pd.DataFrame, enrichment_map: Dict[str, RefEnrichment], layout: SheetLayout) -> Tuple[pd.DataFrame, int]:
    df = _ensure_columns(df, layout)
    data_slice = slice(layout.header_row + 1, None)
    refs = df.iloc[data_slice, layout.product_ref_col].map(_normalize_ref)

    rm_values = []
    grs_values = []
    fsc_values = []
    updated_rows = 0

    for ref in refs:
        if not ref:
            rm_values.append(None)
            grs_values.append(None)
            fsc_values.append(None)
            continue
        updated_rows += 1
        enrichment = enrichment_map.get(ref)
        if enrichment is None:
            rm_values.append(None)
            grs_values.append(None)
            fsc_values.append(None)
        else:
            rm_values.append(enrichment.rm_quality or None)
            grs_values.append(enrichment.grs or None)
            fsc_values.append(enrichment.fsc or None)

    df.iloc[data_slice, layout.rm_quality_col] = rm_values
    df.iloc[data_slice, layout.grs_col] = grs_values
    df.iloc[data_slice, layout.fsc_col] = fsc_values
    return df, updated_rows


def _process_workbook(contents: bytes) -> Tuple[bytes, int, int]:
    excel = _read_excel_file(contents)

    # Only load sheets that match the sales-report layout (not pivot/summary tabs).
    sheets: Dict[str, Tuple[pd.DataFrame, SheetLayout]] = {}
    for name in excel.sheet_names:
        df = pd.read_excel(excel, sheet_name=name, header=None)
        df, layout = _prepare_sheet_layout(df)
        if layout is not None:
            sheets[name] = (df, layout)

    if not sheets:
        return b"", 0, 0

    product_refs: List[str] = []
    for df, layout in sheets.values():
        product_refs.extend(_collect_refs_from_sheet(df, layout))

    if not product_refs:
        return b"", 0, 0

    enrichment_map = _fetch_enrichment_map(product_refs)
    processed_sheets = 0
    updated_rows = 0
    output_sheets: Dict[str, pd.DataFrame] = {}

    for sheet_name, (df, layout) in sheets.items():
        enriched_df, row_count = _enrich_sheet(df, enrichment_map, layout)
        if row_count > 0:
            processed_sheets += 1
            updated_rows += row_count
        output_sheets[sheet_name[:31]] = enriched_df

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        for sheet_name, df in output_sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False, header=False)

    buffer.seek(0)
    return buffer.getvalue(), processed_sheets, updated_rows


@router.post("/fsc/upload")
async def upload_fsc_report(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        return JSONResponse(status_code=400, content={"error": "Only .xlsx or .xlsm files are supported."})

    try:
        contents = await file.read()
        output_bytes, processed_sheets, _updated_rows = _process_workbook(contents)

        if processed_sheets == 0:
            return JSONResponse(
                status_code=400,
                content={"error": _diagnose_workbook(contents)},
            )

        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(output_bytes)
            tmp.flush()
            return FileResponse(
                tmp.name,
                filename="FSC_Report.xlsx",
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})
