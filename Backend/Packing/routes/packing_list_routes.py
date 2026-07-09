from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from Packing.models.packing_list import PackingListCreate, ExportPFLRequest, PFLMasterSearchRequest
from Packing.models.form01 import (
    Form01Request,
    Form01Update,
    CustomerAddressCreate,
    WorkOrderConfirmRequest,
    PackingListFinalSaveRequest,
    PreviewWeightsRequest,
)
from Packing.services.packing_list_service import (
    insert_packing_list,
    get_packing_lists_data,
    get_packing_lists_for_export,
    get_packing_list_statistics
)
from Packing.services.pfl_master_service import pfl_master_service
from Packing.services.form01_service import (
    create_form01,
    update_form01,
    delete_form01_completely,
    get_all_form01,
    get_form01_by_id,
    create_customer_address,
    get_customer_addresses,
    check_workorder_completion_status
)
from Packing.services.workorder_service import (
    get_workorder_details,
    get_workorder_summary
)
from Packing.services.workorder_service_clean import (
    save_confirmed_workorder_items_clean,
    get_confirmed_workorder_items_clean,
    recalculate_inner_boxes_for_form01,
    ensure_workorder_items_from_form01,
)
from database import get_packinglist_connection
from utils.excel_exporter import generate_excel
from Packing.services.final_packing_list_service import (
    get_final_packing_list,
    get_final_packing_list_full,
    get_ctn_allocation_status_data,
    save_final_packing_list,
    export_final_packing_list,
    preview_ctn_weights_for_workorder,
    calculate_summary,
    calculate_carton_details,
    get_shipping_details,
    get_outer_box_dimensions
)
from Packing.services.master_data_view_service import (
    get_all_master_data_with_items,
    get_master_data_summary,
    delete_master_data,
    update_master_data
)
from Packing.services.label_reference_service import search_label_reference_names
from typing import Optional
import tempfile
from datetime import datetime

router = APIRouter()

# Test endpoint to verify database data directly
@router.get("/form01/{form01_id}/test-data")
def test_form01_data(form01_id: int):
    """Test endpoint to directly check database data"""
    from database import get_packinglist_connection
    
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Direct query to check what's in the database
            cursor.execute(
                """
                SELECT workorderno, product_code, wo_color, form01_id
                FROM packing_list_workorder_items
                WHERE form01_id = %s
                LIMIT 10
                """,
                (form01_id,)
            )
            rows = cursor.fetchall()
            
            return {
                "success": True,
                "form01_id": form01_id,
                "row_count": len(rows),
                "sample_data": rows[:5] if rows else [],
                "message": "Direct database query results"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        conn.close()

@router.post("/packing-list/create")
def create_packing_list(data: PackingListCreate):
    """Create a new packing list"""
    try:
        packing_list_id = insert_packing_list(data)
        
        return {
            "success": True,
            "message": "Packing list created successfully",
            "packing_list_id": packing_list_id
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating packing list: {str(e)}")

@router.get("/packing-list")
def get_packing_lists(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    type: Optional[str] = None,
    department: Optional[str] = None
):
    """Fetch packing lists with optional filters"""
    try:
        packing_lists = get_packing_lists_data(start_date, end_date, type, department)
        
        return {
            "success": True,
            "data": packing_lists
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching packing lists: {str(e)}")

@router.get("/packing-list/download")
def download_packing_list(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    type: Optional[str] = None,
    department: Optional[str] = None
):
    """Download packing list as Excel file"""
    try:
        results = get_packing_lists_for_export(start_date, end_date, type, department)
        
        # Prepare data for Excel
        result_dict = {"packing_lists": results}
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result_dict, tmp.name)
            return FileResponse(
                tmp.name,
                filename=f"Packing_List_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error downloading packing list: {str(e)}")

@router.get("/packing-list/stats")
def get_packing_list_stats():
    """Get statistics for packing lists"""
    try:
        stats = get_packing_list_statistics()
        
        return {
            "success": True,
            "data": stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching stats: {str(e)}")

# Export PFL specific routes
@router.post("/export-pfl/create")
def create_export_pfl_packing_list(data: ExportPFLRequest):
    """Create a new Export PFL packing list and save to PFLMaster.xlsx"""
    try:
        print(f"\n{'='*60}")
        print(f"=== RECEIVED REQUEST ===")
        print(f"Customer ID: {data.customer_id}")
        print(f"Customer Name: {data.customer_name}")
        print(f"Reference No: {data.reference_no}")
        print(f"Items count: {len(data.items)}")

        # Print each item in detail
        for idx, item in enumerate(data.items):
            print(f"\n--- Item {idx + 1} ---")
            item_dict = item.dict()
            for key, value in item_dict.items():
                print(f"  {key}: {value}")

        # Prepare data for PFL Master
        packing_list_data = {
            'form_type': data.form_type,
            'customer_id': data.customer_id,
            'customer_name': data.customer_name,
            'reference_no': data.reference_no,
            'department': data.department or 'PFL',
            'items': [item.dict() for item in data.items],
            'remarks': data.remarks,
            'created_by': data.created_by or 'system'
        }

        print(f"=== CALLING PFL MASTER SERVICE ===")
        # Add to PFL Master file
        success = pfl_master_service.add_packing_list_to_master(packing_list_data)

        if success:
            print(f"=== SUCCESS ===")
            return {
                "success": True,
                "message": "Export PFL packing list created and saved to PFLMaster.xlsx successfully",
                "data": {
                    "customer_name": data.customer_name,
                    "reference_no": data.reference_no,
                    "items_count": len(data.items)
                }
            }
        else:
            print(f"=== FAILED ===")
            raise HTTPException(status_code=500, detail="Failed to save to PFL Master file")

    except Exception as e:
        print(f"=== ERROR ===")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error creating Export PFL packing list: {str(e)}")

@router.get("/export-pfl/stats")
def get_pfl_master_stats():
    """Get statistics from PFL Master file"""
    try:
        stats = pfl_master_service.get_pfl_master_stats()
        
        return {
            "success": True,
            "data": stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching PFL Master stats: {str(e)}")

@router.post("/export-pfl/search")
def search_pfl_master_data(search_request: PFLMasterSearchRequest):
    """Search PFL Master data with filters"""
    try:
        # Convert request to dictionary for the service
        search_params = {
            "search_term": search_request.search_term,
            "customer_name": search_request.customer_name,
            "department": search_request.department,
            "start_date": search_request.start_date,
            "end_date": search_request.end_date
        }

        results = pfl_master_service.search_pfl_data(search_params)

        return {
            "success": True,
            "data": results,
            "count": len(results)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching PFL Master data: {str(e)}")

@router.get("/export-pfl/download")
def download_pfl_master():
    """Download PFL Master file"""
    try:
        output_path = pfl_master_service.export_pfl_master()
        
        return FileResponse(
            output_path,
            filename=f"PFL_Master_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error downloading PFL Master: {str(e)}")

@router.get("/export-pfl/master-data")
def get_master_data():
    """Get master data for use in other forms"""
    try:
        master_data = pfl_master_service.get_master_data_for_forms()
        
        return {
            "success": True,
            "data": master_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching master data: {str(e)}")

@router.get("/export-pfl/form-types")
def get_form_types():
    """Get available form types"""
    try:
        form_types = pfl_master_service.get_form_types()

        return {
            "success": True,
            "data": form_types
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching form types: {str(e)}")

# Form 01 Routes
@router.post("/form01/create")
def create_form01_entry(data: Form01Request):
    """Create a new Form 01 packing list entry"""
    try:
        form_data = data.model_dump()
        form01_id = create_form01(form_data)

        return {
            "success": True,
            "message": "Form 01 created successfully",
            "form01_id": form01_id
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating Form 01: {str(e)}")

@router.put("/form01/{form01_id}")
def update_form01_entry_put(form01_id: int, data: Form01Update):
    """Update Form 01 entry (E Number, Date, etc.)"""
    return _update_form01_impl(form01_id, data)

@router.post("/form01/{form01_id}/update")
def update_form01_entry_post(form01_id: int, data: Form01Update):
    """Update Form 01 entry (E Number, Date, etc.) - POST alternative for PUT."""
    return _update_form01_impl(form01_id, data)

def _update_form01_impl(form01_id: int, data: Form01Update):
    try:
        update_data = data.model_dump(exclude_unset=True)
        # Convert date objects to string for DB
        for k, v in update_data.items():
            if hasattr(v, 'isoformat'):
                update_data[k] = v.isoformat() if v else None
        success = update_form01(form01_id, update_data)
        return {
            "success": success,
            "message": "Form 01 updated successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating Form 01: {str(e)}")

@router.delete("/form01/{form01_id}")
def delete_form01_entry(form01_id: int):
    """Delete a Form 01 entry and every related row across all tables."""
    try:
        deletions = delete_form01_completely(form01_id)
        if deletions.get('packing_list_form01', 0) == 0:
            raise HTTPException(status_code=404, detail=f"Form 01 #{form01_id} not found")
        total = sum(deletions.values())
        return {
            "success": True,
            "message": f"Deleted Form 01 #{form01_id} and {total - 1} related rows across all tables",
            "deletions": deletions,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting Form 01: {str(e)}")

@router.get("/form01/all")
def get_all_form01_entries():
    """Get all Form 01 entries"""
    try:
        entries = get_all_form01()

        return {
            "success": True,
            "data": entries,
            "count": len(entries)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching Form 01 entries: {str(e)}")

@router.get("/form01/{form01_id}")
def get_form01_entry(form01_id: int):
    """Get a specific Form 01 entry by ID"""
    try:
        entry = get_form01_by_id(form01_id)

        if not entry:
            raise HTTPException(status_code=404, detail="Form 01 entry not found")
        return {
            "success": True,
            "data": entry
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching Form 01 entry: {str(e)}")

@router.get("/form01/{form01_id}/workorder-status")
def get_form01_workorder_status(form01_id: int):
    """Check if work orders for a Form 01 are completed"""
    try:
        status = check_workorder_completion_status(form01_id)

        return {
            "success": True,
            "data": status
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking work order status: {str(e)}")


@router.get("/form01/{form01_id}/final/debug")
def debug_form01_final_packing_list(form01_id: int):
    """Debug endpoint to check CTN data and identify issues"""
    try:
        from database import get_packinglist_connection
        
        conn = get_packinglist_connection()
        debug_info = {
            "form01_id": form01_id,
            "ctn_allocation": {},
            "saved_rows": {},
            "workorder_items": {}
        }
        
        try:
            with conn.cursor() as cursor:
                # Check CTN allocation
                cursor.execute(
                    "SELECT COUNT(*) as total, COUNT(ctn_no) as with_ctn FROM packing_list_workorder_items WHERE form01_id = %s",
                    (form01_id,)
                )
                ctn_info = cursor.fetchone()
                debug_info["ctn_allocation"] = {
                    "total_items": ctn_info.get('total', 0),
                    "items_with_ctn": ctn_info.get('with_ctn', 0)
                }
                
                # Check saved rows
                cursor.execute(
                    "SELECT COUNT(*) as total, COUNT(ctn_number) as with_ctn FROM packing_list_final_rows WHERE form01_id = %s",
                    (form01_id,)
                )
                saved_info = cursor.fetchone()
                debug_info["saved_rows"] = {
                    "total": saved_info.get('total', 0),
                    "with_ctn": saved_info.get('with_ctn', 0)
                }
                
                # Sample workorder items with CTN
                cursor.execute(
                    "SELECT workorderno, ctn_no, dimension_h, dimension_w, dimension_l FROM packing_list_workorder_items WHERE form01_id = %s AND ctn_no IS NOT NULL LIMIT 5",
                    (form01_id,)
                )
                debug_info["workorder_items"] = cursor.fetchall()
        finally:
            conn.close()
        
        return {"success": True, "debug": debug_info}
    except Exception as e:
        import traceback
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


@router.get("/form01/{form01_id}/final")
def get_form01_final_packing_list(form01_id: int):
    """Get generated final packing list rows for a Form 01"""
    try:
        data = get_final_packing_list(form01_id)
        
        return {
            "success": True,
            "data": data
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        error_msg = str(e)
        print(f"\n{'='*80}")
        print(f"❌ ERROR in get_form01_final_packing_list for form01_id={form01_id}")
        print(f"Error: {error_msg}")
        print(f"Traceback:\n{error_trace}")
        print(f"{'='*80}\n")
        
        # Try to log to file
        try:
            import os
            log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'logs')
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)
            log_file = os.path.join(log_dir, 'backend_error.log')
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(f"\n{'='*80}\n")
                f.write(f"Error in get_form01_final_packing_list for form01_id={form01_id}\n")
                f.write(f"Time: {__import__('datetime').datetime.now()}\n")
                f.write(f"Error: {error_msg}\n")
                f.write(f"Traceback:\n{error_trace}\n")
                f.write(f"{'='*80}\n")
        except Exception as log_err:
            print(f"⚠️  Could not write to log file: {log_err}")
        
        raise HTTPException(
            status_code=500, 
            detail=f"Error loading final packing list: {error_msg}. Check logs/backend_error.log for details."
        )


@router.get("/form01/{form01_id}/final/full")
def get_form01_final_packing_list_full(form01_id: int):
    """Combined final packing list payload (rows + summary + carton + shipping + CTN status)."""
    try:
        data = get_final_packing_list_full(form01_id)
        return {"success": True, "data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error loading final packing list: {str(e)}",
        )


@router.post("/form01/{form01_id}/final/preview-weights")
def preview_form01_weights(form01_id: int, payload: PreviewWeightsRequest):
    """Calculate gross/net per CTN from Label Weight Master when item type is selected."""
    try:
        result = preview_ctn_weights_for_workorder(
            form01_id,
            payload.workorderno,
            payload.item_type,
            payload.product_code,
            payload.wo_color,
        )
        if not result.get('success'):
            return {"success": False, "message": result.get('message'), "data": result}
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating weights: {str(e)}")


@router.post("/form01/{form01_id}/final")
def save_form01_final_packing_list(form01_id: int, payload: PackingListFinalSaveRequest):
    """Persist final packing list rows"""
    try:
        rows = payload.rows or []
        for row in rows:
            row.form01_id = form01_id
        saved = save_final_packing_list(form01_id, [row.model_dump() for row in rows])
        return {
            "success": True,
            "message": f"Successfully saved {saved} rows for Form 01 #{form01_id}",
            "rows_saved": saved
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving final packing list: {str(e)}")


@router.delete("/form01/{form01_id}/final")
def delete_form01_final_packing_list(form01_id: int):
    """Delete saved final packing list data to force regeneration"""
    try:
        from .final_packing_list_service import delete_saved_packing_list
        deleted = delete_saved_packing_list(form01_id)
        return {
            "success": True,
            "message": f"Successfully deleted {deleted} saved rows for Form 01 #{form01_id}",
            "rows_deleted": deleted
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting saved packing list: {str(e)}")


@router.get("/form01/{form01_id}/final/download")
def download_form01_final_packing_list(form01_id: int):
    """Download final packing list as Excel"""
    try:
        return export_final_packing_list(form01_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error downloading final packing list: {str(e)}")


@router.get("/form01/{form01_id}/final/summary")
def get_form01_summary(form01_id: int):
    """Get summary calculations for final packing list"""
    try:
        summary_data = calculate_summary(form01_id)
        return {
            "success": True,
            "data": summary_data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating summary: {str(e)}")


@router.get("/form01/{form01_id}/final/carton-details")
def get_form01_carton_details(form01_id: int):
    """Get Number of Carton table data grouped by dimensions"""
    try:
        carton_data = calculate_carton_details(form01_id)
        return {
            "success": True,
            "data": carton_data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating carton details: {str(e)}")


@router.get("/form01/{form01_id}/final/shipping-details")
def get_form01_shipping_details(form01_id: int):
    """Get Shipping Details from form01 and carton data"""
    try:
        shipping_data = get_shipping_details(form01_id)
        return {
            "success": True,
            "data": shipping_data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting shipping details: {str(e)}")


# Customer Address Routes
@router.post("/customer-addresses/create")
def create_address(data: CustomerAddressCreate):
    """Create a new customer address"""
    try:
        address_data = data.model_dump()
        address_id = create_customer_address(address_data)

        return {
            "success": True,
            "message": "Customer address created successfully",
            "address_id": address_id
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating customer address: {str(e)}")

@router.get("/customer-addresses")
def get_addresses(customer_id: Optional[int] = None):
    """Get customer addresses, optionally filtered by customer_id"""
    try:
        addresses = get_customer_addresses(customer_id)

        return {
            "success": True,
            "data": addresses,
            "count": len(addresses)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching customer addresses: {str(e)}")

# Work Order Routes
@router.post("/workorders/details")
def get_workorders_details(workorder_numbers: list[str]):
    """Get work order details from visitorpass database"""
    try:
        if not workorder_numbers:
            raise HTTPException(status_code=400, detail="Work order numbers are required")

        details = get_workorder_details(workorder_numbers)

        return {
            "success": True,
            "data": details,
            "count": len(details)
        }

    except Exception as e:
        # Safely encode error message to avoid Unicode encoding issues
        error_msg = str(e).encode('ascii', 'replace').decode('ascii')
        raise HTTPException(status_code=500, detail=f"Error fetching work order details: {error_msg}")

@router.post("/workorders/summary")
def get_workorders_summary(workorder_numbers: list[str]):
    """Get work order summary grouped by work order number"""
    try:
        if not workorder_numbers:
            raise HTTPException(status_code=400, detail="Work order numbers are required")

        summary = get_workorder_summary(workorder_numbers)

        return {
            "success": True,
            "data": summary
        }

    except Exception as e:
        # Safely encode error message to avoid Unicode encoding issues
        error_msg = str(e).encode('ascii', 'replace').decode('ascii')
        raise HTTPException(status_code=500, detail=f"Error fetching work order summary: {error_msg}")

@router.post("/workorders/confirm-v2")
async def confirm_workorder_items_v2(request: Request):
    """Save confirmed work order items for a Form 01."""
    import json

    try:
        body_bytes = await request.body()
        body_str = body_bytes.decode('utf-8', errors='replace')
        data = json.loads(body_str)

        form01_id = data.get('form01_id')
        workorder_items = data.get('workorder_items', [])

        if not form01_id:
            return JSONResponse(
                status_code=200,
                content={
                    "success": False,
                    "message": "Form 01 ID is required",
                    "items_saved": 0,
                },
            )

        if not workorder_items:
            return JSONResponse(
                status_code=200,
                content={
                    "success": False,
                    "message": "Work order items are required",
                    "items_saved": 0,
                },
            )

        items_saved = save_confirmed_workorder_items_clean(form01_id, workorder_items)
        if items_saved <= 0:
            return JSONResponse(
                status_code=200,
                content={
                    "success": False,
                    "message": "No work order items were saved",
                    "items_saved": 0,
                },
            )

        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "message": f"Work order items saved successfully ({items_saved} rows)",
                "items_saved": items_saved,
            },
        )
    except ValueError as e:
        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "message": str(e),
                "items_saved": 0,
            },
        )
    except Exception as e:
        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "message": f"Error saving work order items: {str(e)}",
                "items_saved": 0,
            },
        )


@router.post("/workorders/confirm")
async def confirm_workorder_items(request: Request):
    """OLD ENDPOINT - Redirect to new endpoint"""
    # Just redirect to the new v2 endpoint
    return await confirm_workorder_items_v2(request)


@router.post("/form01/{form01_id}/recalculate-inner-boxes")
def recalculate_inner_boxes(form01_id: int):
    """Recalculate roll/box counts for confirmed work order rows (e.g. after master fix)."""
    try:
        updated = recalculate_inner_boxes_for_form01(form01_id)
        return {"success": True, "message": f"Recalculated {updated} work order row(s)", "updated": updated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _ctn_allocation_response(form01_id: int, ctn_result: dict, include_full: bool = False) -> dict:
    """Build allocate/reallocate response; full page payload is optional (slow)."""
    from Packing.services.final_packing_list_service import (
        _delete_saved_final_rows,
        get_final_packing_list_full,
    )

    _delete_saved_final_rows(form01_id)
    payload = {
        "total_ctns": ctn_result.get("total_ctns", 0),
        "total_items_updated": ctn_result.get("total_items_updated", 0),
    }
    if include_full:
        payload["full"] = get_final_packing_list_full(form01_id)
    return {
        "success": True,
        "message": ctn_result.get("message", "CTN allocation completed successfully"),
        "data": payload,
    }


@router.post("/form01/{form01_id}/allocate-ctn")
def allocate_ctn_for_form01(form01_id: int):
    """
    Allocate CTN numbers and outer box dimensions for all work orders in a form01

    Implements the TWO GROUP approach:
    - GROUP 1: "Same as WO NOT included" (Scenarios 01 & 02)
    - GROUP 2: "Same as Order included" (Scenarios 03 & 04)
    """
    try:
        from database import get_packinglist_connection
        from Packing.services.ctn_allocation_service import calculate_and_assign_ctn_dimensions

        items_count = ensure_workorder_items_from_form01(form01_id)
        if items_count == 0:
            raise HTTPException(
                status_code=404,
                detail="No work order items found. Please confirm work orders first.",
            )

        # Perform CTN allocation
        ctn_result = calculate_and_assign_ctn_dimensions(form01_id)
        if ctn_result.get('status') == 'error':
            raise HTTPException(status_code=400, detail=ctn_result.get('message', 'CTN allocation failed'))
        return _ctn_allocation_response(form01_id, ctn_result, include_full=False)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error allocating CTN: {str(e)}")


@router.post("/form01/{form01_id}/reallocate-ctn")
def reallocate_ctn_for_form01(form01_id: int):
    """
    Clear existing CTN allocations and re-allocate CTN numbers and dimensions

    Implements the TWO GROUP approach:
    - GROUP 1: "Same as WO NOT included" (Scenarios 01 & 02)
    - GROUP 2: "Same as Order included" (Scenarios 03 & 04)
    """
    try:
        from Packing.services.ctn_allocation_service import calculate_and_assign_ctn_dimensions

        items_count = ensure_workorder_items_from_form01(form01_id)
        if items_count == 0:
            raise HTTPException(
                status_code=404,
                detail="No work order items found. Please confirm work orders first.",
            )

        ctn_result = calculate_and_assign_ctn_dimensions(form01_id, clear_first=True)
        if ctn_result.get('status') == 'error':
            raise HTTPException(status_code=400, detail=ctn_result.get('message', 'CTN allocation failed'))
        return _ctn_allocation_response(form01_id, ctn_result, include_full=False)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error re-allocating CTN: {str(e)}")


@router.get("/form01/{form01_id}/ctn-status")
def get_ctn_allocation_status(form01_id: int):
    """
    Check if CTN allocation has been done for a form01
    Returns status and count of allocated CTNs
    """
    try:
        return {
            "success": True,
            "data": get_ctn_allocation_status_data(form01_id),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking CTN status: {str(e)}")


@router.get("/form01/{form01_id}/ctn/{ctn_no}/outer-boxes")
def get_available_outer_boxes(form01_id: int, ctn_no: int):
    """
    Get available outer boxes for a specific CTN
    Returns list of outer boxes with their dimensions and capacities
    """
    try:
        from database import get_packinglist_connection

        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get product_code for this CTN
        cursor.execute("""
            SELECT DISTINCT product_code
            FROM packing_list_workorder_items
            WHERE form01_id = %s AND ctn_no = %s
            LIMIT 1
        """, (form01_id, ctn_no))

        result = cursor.fetchone()
        if not result:
            raise HTTPException(status_code=404, detail=f"No items found for CTN {ctn_no}")

        product_code = result['product_code']

        # Fetch all available outer boxes for this product
        cursor.execute("""
            SELECT outer_box_type, dimension_h, dimension_w, dimension_l, capacity
            FROM product_outer_boxes
            WHERE product_code = %s
            ORDER BY capacity ASC
        """, (product_code,))

        outer_boxes = cursor.fetchall()
        conn.close()

        if not outer_boxes:
            return {
                "success": True,
                "data": [],
                "message": f"No outer boxes found for product {product_code}"
            }

        return {
            "success": True,
            "data": [
                {
                    "outer_box_type": box['outer_box_type'],
                    "dimensions": {
                        "h": float(box['dimension_h']),
                        "w": float(box['dimension_w']),
                        "l": float(box['dimension_l'])
                    },
                    "capacity": box['capacity'],
                    "display": f"{box['outer_box_type']} ({box['dimension_h']}x{box['dimension_w']}x{box['dimension_l']}) - Cap: {box['capacity']}"
                }
                for box in outer_boxes
            ],
            "product_code": product_code
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching outer boxes: {str(e)}")


@router.post("/form01/{form01_id}/update-outer-box")
def update_outer_box_selection(form01_id: int, payload: dict):
    """
    Update outer box selection for a CTN and automatically calculate dimensions

    Payload:
    {
        "ctn_no": 1,
        "outer_box_type": "Large"
    }
    """
    try:
        from database import get_packinglist_connection

        ctn_no = payload.get('ctn_no')
        outer_box_type = payload.get('outer_box_type')

        if not ctn_no or not outer_box_type:
            raise HTTPException(status_code=400, detail="ctn_no and outer_box_type are required")

        # Fetch outer box dimensions from product_outer_boxes table
        conn = get_packinglist_connection()
        cursor = conn.cursor()

        # Get product_code for this CTN
        cursor.execute("""
            SELECT DISTINCT product_code
            FROM packing_list_workorder_items
            WHERE form01_id = %s AND ctn_no = %s
            LIMIT 1
        """, (form01_id, ctn_no))

        result = cursor.fetchone()
        if not result:
            raise HTTPException(status_code=404, detail=f"No items found for CTN {ctn_no}")

        product_code = result['product_code']

        # Fetch outer box dimensions
        cursor.execute("""
            SELECT outer_box_type, dimension_h, dimension_w, dimension_l
            FROM product_outer_boxes
            WHERE product_code = %s AND outer_box_type = %s
        """, (product_code, outer_box_type))

        outer_box = cursor.fetchone()
        if not outer_box:
            raise HTTPException(status_code=404, detail=f"Outer box '{outer_box_type}' not found for product {product_code}")

        # Update all items in this CTN with the selected outer box dimensions
        cursor.execute("""
            UPDATE packing_list_workorder_items
            SET outer_box_type = %s,
                dimension_h = %s,
                dimension_w = %s,
                dimension_l = %s
            WHERE form01_id = %s AND ctn_no = %s
        """, (
            outer_box['outer_box_type'],
            outer_box['dimension_h'],
            outer_box['dimension_w'],
            outer_box['dimension_l'],
            form01_id,
            ctn_no
        ))

        rows_updated = cursor.rowcount
        conn.commit()
        conn.close()

        return {
            "success": True,
            "message": f"Updated {rows_updated} items in CTN {ctn_no}",
            "ctn_no": ctn_no,
            "outer_box_type": outer_box['outer_box_type'],
            "dimensions": {
                "h": float(outer_box['dimension_h']),
                "w": float(outer_box['dimension_w']),
                "l": float(outer_box['dimension_l'])
            },
            "rows_updated": rows_updated
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating outer box: {str(e)}")

@router.get("/workorders/confirmed/{form01_id}")
def get_confirmed_items(form01_id: int):
    """Get confirmed work order items for a specific Form 01 - Clean version"""
    try:
        items = get_confirmed_workorder_items_clean(form01_id)

        return {
            "success": True,
            "data": items,
            "count": len(items)
        }

    except Exception:
        raise HTTPException(status_code=500, detail="Error fetching confirmed items")


@router.get("/outer-box-dimensions")
def get_outer_box_dimensions_api():
    """Get all outer box types with their dimensions and weights"""
    try:
        dimensions = get_outer_box_dimensions()
        return {
            "success": True,
            "data": dimensions
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching outer box dimensions: {str(e)}")


# ==================== MASTER DATA VIEW ENDPOINTS ====================

@router.get("/label-references")
def get_label_reference_names(search: Optional[str] = "", limit: int = 100):
    """Searchable label reference names from visitorpass.labelreferences.name"""
    try:
        names = search_label_reference_names(search or "", limit)
        return {
            "success": True,
            "data": names,
            "count": len(names),
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching label references: {str(e)}",
        )


@router.get("/master-data/view")
def get_master_data_view(
    customer_id: Optional[int] = None,
    reference_no: Optional[str] = None,
    department_code: Optional[str] = None
):
    """
    Get all saved master data with their associated items (inner and outer boxes)
    Returns master data from packing_list_master and packing_list_items tables
    """
    try:
        master_data = get_all_master_data_with_items(customer_id, reference_no, department_code)
        return {
            "success": True,
            "data": master_data,
            "count": len(master_data)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching master data: {str(e)}")


@router.get("/master-data/summary")
def get_master_data_summary_api():
    """Get summary statistics of master data"""
    try:
        summary = get_master_data_summary()
        return {
            "success": True,
            "data": summary
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching master data summary: {str(e)}")


@router.put("/master-data/{master_id}")
def update_master_data_api(master_id: int, data: ExportPFLRequest):
    """Update a master data record and its box items"""
    try:
        packing_list_data = {
            'form_type': data.form_type,
            'customer_id': data.customer_id,
            'customer_name': data.customer_name,
            'reference_no': data.reference_no,
            'department': data.department or 'PFL',
            'items': [item.dict() for item in data.items],
            'remarks': data.remarks,
            'created_by': data.created_by or 'system'
        }

        updated = update_master_data(master_id, packing_list_data)
        if not updated:
            raise HTTPException(status_code=404, detail="Master data not found")

        return {
            "success": True,
            "message": "Master data updated successfully",
            "data": {
                "master_id": master_id,
                "customer_name": data.customer_name,
                "reference_no": data.reference_no,
                "department": data.department,
                "items_count": len(data.items)
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating master data: {str(e)}")


@router.delete("/master-data/{master_id}")
def delete_master_data_api(master_id: int):
    """Delete a master data record and all its associated items"""
    try:
        deleted = delete_master_data(master_id)
        if deleted:
            return {
                "success": True,
                "message": f"Master data {master_id} deleted successfully"
            }
        else:
            raise HTTPException(status_code=404, detail="Master data not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting master data: {str(e)}")
