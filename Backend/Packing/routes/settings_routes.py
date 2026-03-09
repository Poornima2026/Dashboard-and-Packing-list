from fastapi import APIRouter, HTTPException
from Packing.models.settings import (
    CustomerCreate, CustomerUpdate, Customer,
    LabelWeightCreate, LabelWeightUpdate, LabelWeight
)
from Packing.services.final_packing_list_service import get_item_options
from Packing.services.settings_service import (
    create_customers_table,
    create_customer,
    get_all_customers,
    get_customer_by_id,
    update_customer,
    delete_customer,
    create_label_weight_master_table,
    create_label_weight,
    get_all_label_weights,
    get_label_weight_by_id,
    update_label_weight,
    delete_label_weight
)
from typing import List

router = APIRouter(prefix="/settings", tags=["Settings"])

# Initialize tables on module load
try:
    create_customers_table()
    create_label_weight_master_table()
except Exception as e:
    print(f"Warning: Could not create settings tables: {e}")

@router.get("/customers")
def get_customers():
    """Get all customers"""
    try:
        customers = get_all_customers()
        return {
            "success": True,
            "data": customers,
            "count": len(customers)
        }
    except Exception as e:
        err_msg = str(e)
        if "connect" in err_msg.lower() or "connection" in err_msg.lower() or "refused" in err_msg.lower():
            err_msg = f"Database connection failed. Check DB_HOST in .env (use 127.0.0.1 for local MySQL). {err_msg}"
        raise HTTPException(status_code=500, detail=err_msg)

@router.get("/customers/{customer_id}")
def get_customer(customer_id: int):
    """Get a customer by ID"""
    try:
        customer = get_customer_by_id(customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {
            "success": True,
            "data": customer
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/customers")
def create_new_customer(customer: CustomerCreate):
    """Create a new customer"""
    try:
        new_customer = create_customer(customer)
        return {
            "success": True,
            "message": "Customer created successfully",
            "data": new_customer
        }
    except Exception as e:
        if "Duplicate entry" in str(e):
            raise HTTPException(status_code=400, detail="Account number already exists")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/customers/{customer_id}")
def update_existing_customer(customer_id: int, customer: CustomerUpdate):
    """Update a customer"""
    try:
        updated_customer = update_customer(customer_id, customer)
        if not updated_customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {
            "success": True,
            "message": "Customer updated successfully",
            "data": updated_customer
        }
    except HTTPException:
        raise
    except Exception as e:
        if "Duplicate entry" in str(e):
            raise HTTPException(status_code=400, detail="Account number already exists")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/customers/{customer_id}")
def delete_existing_customer(customer_id: int):
    """Delete a customer"""
    try:
        success = delete_customer(customer_id)
        if not success:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {
            "success": True,
            "message": "Customer deleted successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== LABEL WEIGHT MASTER ====================
# Use separate tag so they appear as distinct section in Swagger UI

@router.get("/label-type-options", tags=["Label Weight"])
def get_label_type_options():
    """Get label type options for dropdowns (defaults + distinct from label_weight_master)"""
    try:
        options = get_item_options()
        return {"success": True, "data": options}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/label-weight-lookup", tags=["Label Weight"])
def debug_label_weight_lookup(product_code: str = "", item_type: str = ""):
    """Debug: Test label_weight lookup. Returns per_weight from label_weight_master for given product_code and item_type."""
    from Packing.services.final_packing_list_service import _get_label_weight_from_master
    from database import get_packinglist_connection
    try:
        conn = get_packinglist_connection()
        with conn.cursor() as cursor:
            per_weight = _get_label_weight_from_master(product_code or "PWLB-165 C/1", item_type or "CARE LABEL", cursor)
        return {
            "success": True,
            "product_code": product_code or "PWLB-165 C/1",
            "item_type": item_type or "CARE LABEL",
            "per_weight": per_weight,
            "message": f"Found per_weight={per_weight}" if per_weight is not None else "No match in label_weight_master"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/label-weight-master", tags=["Label Weight"])
def get_label_weights():
    """Get all label weight entries"""
    try:
        items = get_all_label_weights()
        return {
            "success": True,
            "data": items,
            "count": len(items)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/label-weight-master/{label_id}", tags=["Label Weight"])
def get_label_weight(label_id: int):
    """Get a label weight by ID"""
    try:
        item = get_label_weight_by_id(label_id)
        if not item:
            raise HTTPException(status_code=404, detail="Label weight not found")
        return {
            "success": True,
            "data": item
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/label-weight-master", tags=["Label Weight"])
def create_new_label_weight(label: LabelWeightCreate):
    """Create a new label weight entry"""
    try:
        new_item = create_label_weight(label)
        return {
            "success": True,
            "message": "Label weight created successfully",
            "data": new_item
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/label-weight-master/{label_id}", tags=["Label Weight"])
def update_existing_label_weight(label_id: int, label: LabelWeightUpdate):
    """Update a label weight"""
    try:
        updated_item = update_label_weight(label_id, label)
        if not updated_item:
            raise HTTPException(status_code=404, detail="Label weight not found")
        return {
            "success": True,
            "message": "Label weight updated successfully",
            "data": updated_item
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/label-weight-master/{label_id}", tags=["Label Weight"])
def delete_existing_label_weight(label_id: int):
    """Delete a label weight"""
    try:
        success = delete_label_weight(label_id)
        if not success:
            raise HTTPException(status_code=404, detail="Label weight not found")
        return {
            "success": True,
            "message": "Label weight deleted successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

