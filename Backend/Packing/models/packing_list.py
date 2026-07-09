from pydantic import BaseModel
from typing import Optional, List

class PackingListItem(BaseModel):
    """Model for packing list item"""
    item_name: str
    quantity: int
    description: Optional[str] = None
    unit: Optional[str] = None
    weight: Optional[float] = None
    # Inner Box Details
    inner_box_size: Optional[str] = None
    inner_box_dimension: Optional[str] = None
    inner_packing_method: Optional[str] = None  # Heatseal: 'Box' or 'Rolls'
    qty_per_inner_box: Optional[int] = None
    max_qty_per_inner_box: Optional[int] = None
    # Outer Box Details
    outer_box_type: Optional[str] = None
    outer_box_sub_type: Optional[str] = None
    outer_box_dimension: Optional[str] = None
    qty_per_outer_box: Optional[int] = None
    max_qty_per_outer_box: Optional[int] = None

class PackingListCreate(BaseModel):
    """Model for creating a new packing list"""
    type: str  # "export" or "local"
    department: str  # "PFL", "HT", "Thermal", "RFID", "Offset"
    customer_name: Optional[str] = None
    reference_no: Optional[str] = None
    items: List[PackingListItem]
    remarks: Optional[str] = None
    created_by: Optional[str] = None

class ExportPFLRequest(BaseModel):
    """Model for Export packing list master data request"""
    form_type: str  # "Master Data", "Test 01", "Test 03"
    customer_id: Optional[int] = None  # ID from customers table
    customer_name: str
    reference_no: str
    department: str = "PFL"  # PFL, HT, THERMAL, RFID, OFFSET
    items: List[PackingListItem]
    remarks: Optional[str] = None
    created_by: Optional[str] = None

class PFLMasterSearchRequest(BaseModel):
    """Model for searching PFL Master data"""
    search_term: Optional[str] = None
    customer_name: Optional[str] = None
    department: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
