from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import date as date_type, datetime

# Customer Address Models
class CustomerAddressBase(BaseModel):
    customer_id: Optional[int] = None
    address: str
    city: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    is_default: bool = False

class CustomerAddressCreate(CustomerAddressBase):
    pass

class CustomerAddress(CustomerAddressBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# Form 01 Item Model
class Form01Item(BaseModel):
    item_name: str
    quantity: int = 0
    unit: str = "Pcs"
    description: Optional[str] = None

# Work Order Confirm Request Model
class WorkOrderConfirmRequest(BaseModel):
    form01_id: int
    workorder_items: List[dict]

# Form 01 Update Model (partial update for E Number, Date, etc.)
class Form01Update(BaseModel):
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    e_number: Optional[str] = None
    date: Optional[date_type] = None
    shipping_mode: Optional[str] = None
    vessel_date: Optional[date_type] = None
    vessel_name: Optional[str] = None
    delivery_terms: Optional[str] = None
    payment_terms: Optional[str] = None

# Form 01 Request Model
class Form01Request(BaseModel):
    customer_id: Optional[int] = None
    customer_name: str
    customer_address: Optional[str] = None
    e_number: Optional[str] = None
    workorder_numbers: List[str] = []  # Array of work order numbers from Excel upload
    date: Optional[date_type] = None
    shipping_mode: Optional[str] = None  # 'Sea', 'Air', 'Courier'
    vessel_date: Optional[date_type] = None
    vessel_name: Optional[str] = None
    delivery_terms: Optional[str] = None  # 'EX-Work', 'FOB', 'C&F'
    payment_terms: Optional[str] = None  # '30 days', '60 days', '90 days'
    created_by: Optional[str] = "system"
    items: List[Form01Item] = []

# Form 01 Response Model
class Form01Response(BaseModel):
    id: int
    customer_id: Optional[int] = None
    customer_name: str
    customer_address: Optional[str] = None
    e_number: Optional[str] = None
    workorder_numbers: List[str] = []  # Array of work order numbers
    date: Optional[date_type] = None
    shipping_mode: Optional[str] = None
    vessel_date: Optional[date_type] = None
    vessel_name: Optional[str] = None
    delivery_terms: Optional[str] = None
    payment_terms: Optional[str] = None
    created_by: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    items: List[Form01Item] = []

    class Config:
        from_attributes = True


class PackingListFinalRowInput(BaseModel):
    form01_id: int
    header_id: Optional[int] = None
    workorderno: str
    main_workorder_no: Optional[str] = None  # Added for CTN grouping
    ctn_number: Optional[int] = None
    dimension_l: Optional[float] = None
    dimension_w: Optional[float] = None
    dimension_h: Optional[float] = None
    outer_box_type: Optional[str] = None  # Added outer_box_type
    net_weight: Optional[float] = None
    gross_weight: Optional[float] = None
    po_number: Optional[str] = None
    salesorderno: Optional[str] = None  # Added salesorderno
    product_code: Optional[str] = None
    wo_color: Optional[str] = None
    item_type: Optional[str] = None
    outer_box_weight: Optional[float] = None
    size_data: Dict[str, int] = {}


class PackingListFinalSaveRequest(BaseModel):
    rows: List[PackingListFinalRowInput]


class PreviewWeightsRequest(BaseModel):
    workorderno: str
    item_type: str
    product_code: Optional[str] = None
    wo_color: Optional[str] = None

