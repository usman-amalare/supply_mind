"""Sales import and daily sales routes."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile

from supplymind.api.deps import Auth, Db, current_request_id, enforce_rate_limit, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.core.pagination import Page
from supplymind.db.enums import CsvRowStatus
from supplymind.modules.sales.parser import DateFormat, DuplicatePolicy
from supplymind.modules.sales.schemas import (
    SalesCoverageView,
    SalesDailyView,
    SalesImportCommitResult,
    SalesImportRowView,
    SalesImportView,
)
from supplymind.modules.sales.service import SalesService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> SalesService:
    return SalesService(
        db,
        auth.tenant,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
        settings=request.app.state.settings,
        clock=request.app.state.clock,
    )


def limit_csv_upload(request: Request) -> None:
    enforce_rate_limit(request, "csv-upload")


@router.post(
    "/sales-imports",
    status_code=201,
    response_model=SalesImportView,
    responses=error_responses(401, 403, 409, 413, 422, 429),
    dependencies=[Depends(limit_csv_upload)],
)
async def upload_sales_import(
    request: Request,
    auth: Auth,
    db: Db,
    file: Annotated[UploadFile, File()],
    date_format: Annotated[DateFormat, Form()] = "iso",
    duplicate_policy: Annotated[DuplicatePolicy, Form()] = "skip",
    deduct_from_stock: Annotated[bool, Form()] = False,
) -> SalesImportView:
    payload = await file.read()
    return _service(request, auth, db).upload(
        filename=file.filename or "sales.csv",
        content_type=file.content_type,
        payload=payload,
        date_format=date_format,
        duplicate_policy=duplicate_policy,
        deduct_from_stock=deduct_from_stock,
    )


@router.get(
    "/sales-imports",
    response_model=Page[SalesImportView],
    responses=error_responses(401, 403, 422),
)
def list_sales_imports(
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[SalesImportView]:
    return _service(request, auth, db).list_imports(page=page, page_size=page_size)


@router.get(
    "/sales-imports/{import_id}",
    response_model=SalesImportView,
    responses=error_responses(401, 403, 404),
)
def get_sales_import(
    import_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> SalesImportView:
    return _service(request, auth, db).get_import(import_id)


@router.get(
    "/sales-imports/{import_id}/rows",
    response_model=Page[SalesImportRowView],
    responses=error_responses(401, 403, 404, 422),
)
def list_sales_import_rows(
    import_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[CsvRowStatus | None, Query()] = None,
) -> Page[SalesImportRowView]:
    return _service(request, auth, db).list_rows(
        import_id,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.post(
    "/sales-imports/{import_id}/commit",
    response_model=SalesImportCommitResult,
    responses=error_responses(401, 403, 404, 409, 422),
)
def commit_sales_import(
    import_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> SalesImportCommitResult:
    return _service(request, auth, db).commit(import_id)


@router.get(
    "/products/{product_id}/sales-daily",
    response_model=Page[SalesDailyView],
    responses=error_responses(401, 403, 404, 422),
)
def list_product_sales_daily(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> Page[SalesDailyView]:
    return _service(request, auth, db).list_sales_daily(
        product_id,
        page=page,
        page_size=page_size,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/products/{product_id}/sales-coverage",
    response_model=SalesCoverageView,
    responses=error_responses(401, 403, 404),
)
def get_product_sales_coverage(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> SalesCoverageView:
    return _service(request, auth, db).get_coverage(product_id)
