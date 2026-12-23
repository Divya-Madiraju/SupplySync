"""Versioned API v1 router registry."""

from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.coldchain import router as coldchain_router
from app.api.v1.compliance import router as compliance_router
from app.api.v1.contracts import router as contracts_router
from app.api.v1.deliveries import router as deliveries_router
from app.api.v1.finance import router as finance_router
from app.api.v1.fleet import router as fleet_router
from app.api.v1.freight import router as freight_router
from app.api.v1.health import router as health_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.logistics import router as logistics_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.network import router as network_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.procurement import router as procurement_router
from app.api.v1.products import router as products_router
from app.api.v1.quality import router as quality_router
from app.api.v1.returns import router as returns_router
from app.api.v1.routes import router as routes_router
from app.api.v1.shipments import router as shipments_router
from app.api.v1.suppliers import router as suppliers_router
from app.api.v1.traceability import router as traceability_router
from app.api.v1.trade import router as trade_router
from app.api.v1.transportation import router as transportation_router
from app.api.v1.warehouses import router as warehouses_router
from app.api.v1.automation import metrics_router, router as automation_router
from app.api.v1.orders import router as orders_router
from app.api.v1.search import router as search_router
from app.api.v1.sop import router as sop_router
from app.api.v1.warehouse_labor import router as warehouse_labor_router
from app.api.v1.workflows import router as workflows_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router, tags=["System Health"])
api_v1_router.include_router(auth_router, tags=["Authentication"])
api_v1_router.include_router(organizations_router, tags=["Organizations & RBAC"])
api_v1_router.include_router(products_router, tags=["Product Catalog"])
api_v1_router.include_router(suppliers_router, tags=["Supplier Management"])
api_v1_router.include_router(procurement_router, tags=["Procurement Management"])
api_v1_router.include_router(warehouses_router, tags=["Warehouse Management (WMS)"])
api_v1_router.include_router(inventory_router, tags=["Inventory Control"])
api_v1_router.include_router(shipments_router, tags=["Shipment Management"])
api_v1_router.include_router(transportation_router, tags=["Transportation Management"])
api_v1_router.include_router(fleet_router, tags=["Fleet Management"])
api_v1_router.include_router(routes_router, tags=["Route Planning"])
api_v1_router.include_router(deliveries_router, tags=["Delivery Management"])
api_v1_router.include_router(freight_router, tags=["Freight Management"])
api_v1_router.include_router(logistics_router, tags=["Logistics Analytics"])
api_v1_router.include_router(contracts_router, tags=["Contract Lifecycle Management"])
api_v1_router.include_router(quality_router, tags=["Quality Control Management"])
api_v1_router.include_router(compliance_router, tags=["Supply Chain Compliance"])
api_v1_router.include_router(returns_router, tags=["Reverse Logistics & Returns"])
api_v1_router.include_router(trade_router, tags=["Import & Export Trade"])
api_v1_router.include_router(finance_router, tags=["Supply Chain Finance"])
api_v1_router.include_router(traceability_router, tags=["Product Traceability & Recalls"])
api_v1_router.include_router(coldchain_router, tags=["Cold Chain Management"])
api_v1_router.include_router(network_router, tags=["Distribution Network"])
api_v1_router.include_router(analytics_router, tags=["Business Intelligence & Analytics"])
api_v1_router.include_router(intelligence_router, tags=["AI/ML Intelligence Engines"])
api_v1_router.include_router(monitoring_router, tags=["Monitoring & Alert Rules"])
api_v1_router.include_router(notifications_router, tags=["Notifications & Delivery History"])
api_v1_router.include_router(workflows_router, tags=["Approval Workflows"])
api_v1_router.include_router(automation_router, tags=["Automation Engine & Jobs"])
api_v1_router.include_router(metrics_router, tags=["Observability & Prometheus Metrics"])
api_v1_router.include_router(orders_router, tags=["Customer Orders & Allocation"])
api_v1_router.include_router(search_router, tags=["Global Search"])
api_v1_router.include_router(sop_router, tags=["S&OP & Scenario Simulation"])
api_v1_router.include_router(warehouse_labor_router, tags=["Warehouse Labor & Productivity"])
