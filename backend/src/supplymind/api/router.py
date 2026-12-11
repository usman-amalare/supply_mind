"""Versioned API router."""

from __future__ import annotations

from fastapi import APIRouter

from supplymind.modules.alerts.router import router as alerts_router
from supplymind.modules.audit.router import router as audit_router
from supplymind.modules.catalog.router import router as catalog_router
from supplymind.modules.explanations.router import router as explanations_router
from supplymind.modules.identity.router import protected_router, public_router
from supplymind.modules.inventory.router import router as inventory_router
from supplymind.modules.onboarding.router import router as onboarding_router
from supplymind.modules.orders.router import router as orders_router
from supplymind.modules.platform_admin.router import router as platform_admin_router
from supplymind.modules.risk.router import router as risk_router
from supplymind.modules.sales.router import router as sales_router
from supplymind.modules.signals.router import router as signals_router
from supplymind.modules.workspaces.router import router as workspace_router

api_router = APIRouter()
api_router.include_router(public_router)
api_router.include_router(protected_router)
api_router.include_router(workspace_router)
api_router.include_router(onboarding_router)
api_router.include_router(catalog_router)
api_router.include_router(inventory_router)
api_router.include_router(sales_router)
api_router.include_router(orders_router)
api_router.include_router(risk_router)
api_router.include_router(signals_router)
api_router.include_router(alerts_router)
api_router.include_router(explanations_router)
api_router.include_router(audit_router)
api_router.include_router(platform_admin_router)
