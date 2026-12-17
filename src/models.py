from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=4)
    password: str = Field(min_length=4)


class ReassignManagerRequest(BaseModel):
    manager_id: str = Field(min_length=3)


class OnboardTenantRequest(BaseModel):
    building_id: str
    room_id: str
    full_name: str = Field(min_length=2)
    email: str = Field(min_length=4)
    phone: str = Field(min_length=5)
    nationality: str = Field(default="UAE")
    id_reference: str = Field(default="SYN-ID-2026")
    monthly_rent_aed: float = Field(gt=0)
    payment_frequency: Literal["Monthly", "Quarterly", "Semi-Annual", "Annual"] = "Monthly"
    security_deposit_aed: float = Field(ge=0)
    start_date: str = Field(description="YYYY-MM-DD")
    end_date: str = Field(description="YYYY-MM-DD")
    initial_payment_aed: float = Field(default=0.0, ge=0)
    payment_method: str = Field(default="Bank Transfer")


class RenewAgreementRequest(BaseModel):
    new_end_date: str = Field(description="YYYY-MM-DD")
    new_monthly_rent_aed: float | None = Field(default=None, gt=0)


class CheckoutRequest(BaseModel):
    deposit_deduction_aed: float = Field(default=0.0, ge=0)
    settlement_note: str = Field(default="Unit inspection completed; deposit settled.")


class RecordPaymentRequest(BaseModel):
    amount_aed: float = Field(gt=0)
    payment_method: str = Field(default="Bank Transfer")
    reference_no: str = Field(default="")


class CreateExpenseRequest(BaseModel):
    building_id: str
    category: str = Field(min_length=2)
    description: str = Field(min_length=3)
    amount_aed: float = Field(gt=0)
    expense_date: str = Field(description="YYYY-MM-DD")


class CreateMaintenanceRequest(BaseModel):
    building_id: str
    room_id: str
    title: str = Field(min_length=3)
    description: str = Field(min_length=3)
    category: str = Field(default="HVAC / AC")
    assigned_to: str = Field(default="Waha Facilities Team A")
    priority: Literal["Low", "Medium", "High", "Urgent"] = "High"
    mark_room_unavailable: bool = True
    estimated_cost_aed: float = Field(default=0.0, ge=0)


class UpdateMaintenanceRequest(BaseModel):
    assigned_to: str | None = None
    priority: Literal["Low", "Medium", "High", "Urgent"] | None = None
    status: Literal["Open", "In Progress", "Completed"] | None = None
    actual_cost_aed: float | None = Field(default=None, ge=0)


class AskAIRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)
