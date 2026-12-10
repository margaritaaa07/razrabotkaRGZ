from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ReturnRequestCreate(BaseModel):
    order_number: str = Field(min_length=1, max_length=64)
    return_amount: float = Field(gt=0)
    reason: str = Field(pattern="^(defect|wrong_item|no_reason|other)$")
    documents_complete: bool = False
    customer_name: str = Field(min_length=1, max_length=255)


class ActionRequest(BaseModel):
    comment: str | None = None
    documents_complete: bool | None = None
    return_amount: float | None = None
    reason: str | None = None


class ReturnRequestOut(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    number: str
    status: str
    order_number: str
    return_amount: float
    reason: str
    documents_complete: bool
    customer_name: str
    warehouse_received: bool
    accounting_refunded: bool
    created_at: datetime


class HistoryOut(BaseModel):
    model_config = {"from_attributes": True}

    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class ListOut(BaseModel):
    items: list[ReturnRequestOut]
    total: int