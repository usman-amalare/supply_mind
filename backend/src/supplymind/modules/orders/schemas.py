"""Order and delivery request/response models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from supplymind.db.enums import OrderStatus


class OrderLineCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    qty_ordered: Decimal = Field(max_digits=14, decimal_places=3)


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_id: UUID
    order_date: date
    expected_date: date
    lines: list[OrderLineCreate] = Field(min_length=1, max_length=200)


class OrderLineView(BaseModel):
    id: UUID
    product_id: UUID
    qty_ordered: Decimal
    qty_received: Decimal
    qty_outstanding: Decimal


class OrderView(BaseModel):
    id: UUID
    vendor_id: UUID
    order_date: date
    expected_date: date
    actual_delivery_date: date | None
    status: OrderStatus
    is_late: bool
    lines: list[OrderLineView]
    created_at: datetime


class ReceiptLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    qty: Decimal = Field(max_digits=14, decimal_places=3)


class OrderReceiptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lines: list[ReceiptLine] = Field(min_length=1, max_length=200)
    actual_delivery_date: date | None = None
    complete: bool = False


class VendorDeliveryObservation(BaseModel):
    order_id: UUID
    order_date: date
    expected_date: date
    actual_delivery_date: date
    lead_time_days: int
    lateness_days: int
    on_time: bool


class VendorDeliveryPerformance(BaseModel):
    vendor_id: UUID
    delivered_order_count: int
    on_time_count: int
    late_count: int
    mean_lead_time_days: Decimal | None
    mean_lateness_days: Decimal | None
    on_time_rate: Decimal | None
    evidence_status: str
    observations: list[VendorDeliveryObservation]
