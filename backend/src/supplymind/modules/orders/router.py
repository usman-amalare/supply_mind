"""Order and vendor delivery-performance routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.core.pagination import Page
from supplymind.db.enums import OrderStatus
from supplymind.modules.orders.schemas import (
    OrderCreate,
    OrderReceiptRequest,
    OrderView,
    VendorDeliveryPerformance,
)
from supplymind.modules.orders.service import OrderService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> OrderService:
    return OrderService(
        db,
        auth.tenant,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
        clock=request.app.state.clock,
        settings=request.app.state.settings,
    )


@router.post(
    "/orders",
    status_code=201,
    response_model=OrderView,
    responses=error_responses(401, 403, 404, 409, 422),
)
def create_order(
    body: OrderCreate,
    request: Request,
    auth: Auth,
    db: Db,
) -> OrderView:
    return _service(request, auth, db).create(body)


@router.get(
    "/orders",
    response_model=Page[OrderView],
    responses=error_responses(401, 403, 404, 422),
)
def list_orders(
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    vendor_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[OrderStatus | None, Query()] = None,
) -> Page[OrderView]:
    return _service(request, auth, db).list(
        page=page,
        page_size=page_size,
        vendor_id=vendor_id,
        status=status,
    )


@router.get(
    "/orders/{order_id}",
    response_model=OrderView,
    responses=error_responses(401, 403, 404),
)
def get_order(
    order_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> OrderView:
    return _service(request, auth, db).get(order_id)


@router.post(
    "/orders/{order_id}/receipts",
    response_model=OrderView,
    responses=error_responses(401, 403, 404, 409, 422),
)
def receive_order(
    order_id: UUID,
    body: OrderReceiptRequest,
    request: Request,
    auth: Auth,
    db: Db,
) -> OrderView:
    return _service(request, auth, db).receive(order_id, body)


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderView,
    responses=error_responses(401, 403, 404, 409),
)
def cancel_order(
    order_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> OrderView:
    return _service(request, auth, db).cancel(order_id)


@router.get(
    "/vendors/{vendor_id}/delivery-performance",
    response_model=VendorDeliveryPerformance,
    responses=error_responses(401, 403, 404),
)
def vendor_delivery_performance(
    vendor_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> VendorDeliveryPerformance:
    return _service(request, auth, db).vendor_delivery_performance(vendor_id)
