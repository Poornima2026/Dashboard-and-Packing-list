from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class CustomerBase(BaseModel):
    """Base model for customer"""
    customer_name: str
    account_no: Optional[str] = None
    address: Optional[str] = None

class CustomerCreate(CustomerBase):
    """Model for creating a customer"""
    pass

class CustomerUpdate(BaseModel):
    """Model for updating a customer"""
    customer_name: Optional[str] = None
    account_no: Optional[str] = None
    address: Optional[str] = None

class Customer(CustomerBase):
    """Model for customer response"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Label Weight Master Models
class LabelWeightBase(BaseModel):
    """Base model for label weight"""
    reference: str
    label_name: str
    label_type: str
    per_weight: float


class LabelWeightCreate(LabelWeightBase):
    """Model for creating a label weight"""
    pass


class LabelWeightUpdate(BaseModel):
    """Model for updating a label weight"""
    reference: Optional[str] = None
    label_name: Optional[str] = None
    label_type: Optional[str] = None
    per_weight: Optional[float] = None


class LabelWeight(LabelWeightBase):
    """Model for label weight response"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

