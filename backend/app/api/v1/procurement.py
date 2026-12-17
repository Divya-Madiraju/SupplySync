"""Procurement Management REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.pagination import PaginatedResponse, PaginationParams
from app.core.security import require_permissions
from app.models.auth import User
from app.models.procurement import PurchaseInvoice, PurchaseRequisition, RequestForQuotation
from app.schemas.procurement import (
    BudgetCreate,
    BudgetResponse,
    GoodsReceiptCreate,
    GoodsReceiptResponse,
    ProcurementSummaryResponse,
    PurchaseInvoiceCreate,
    PurchaseInvoiceResponse,
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    QuotationCreate,
    QuotationResponse,
    RequisitionCreate,
    RequisitionResponse,
    RfqCreate,
    RfqResponse,
)
from app.services.procurement_service import (
    add_supplier_quotation,
    approve_purchase_order,
    approve_requisition,
    create_budget,
    create_purchase_order,
    create_requisition,
    create_rfq,
    get_procurement_summary,
    get_purchase_order,
    list_budgets,
    list_purchase_orders,
    receive_purchase_order_goods,
    record_purchase_invoice,
)

router = APIRouter(prefix="/procurement")


@router.get("/summary", response_model=ProcurementSummaryResponse)
def procurement_summary(
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> ProcurementSummaryResponse:
    return get_procurement_summary(db, organization_id=current_user.organization_id)


@router.get("/budgets", response_model=list[BudgetResponse])
def get_budgets(
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> list[BudgetResponse]:
    return [
        BudgetResponse.model_validate(b)
        for b in list_budgets(db, organization_id=current_user.organization_id)
    ]


@router.post("/budgets", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def post_budget(
    payload: BudgetCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> BudgetResponse:
    return create_budget(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/requisitions", response_model=list[RequisitionResponse])
def get_requisitions(
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> list[RequisitionResponse]:
    rows = (
        db.execute(
            select(PurchaseRequisition)
            .where(PurchaseRequisition.organization_id == current_user.organization_id)
            .order_by(PurchaseRequisition.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [RequisitionResponse.model_validate(r) for r in rows]


@router.post("/requisitions", response_model=RequisitionResponse, status_code=status.HTTP_201_CREATED)
def post_requisition(
    payload: RequisitionCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> RequisitionResponse:
    return create_requisition(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/requisitions/{requisition_id}/approve", response_model=RequisitionResponse)
def post_approve_requisition(
    requisition_id: str,
    current_user: User = Depends(require_permissions("procurement:approve")),
    db: Session = Depends(get_db),
) -> RequisitionResponse:
    return approve_requisition(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        requisition_id=requisition_id,
    )


@router.get("/rfqs", response_model=list[RfqResponse])
def get_rfqs(
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> list[RfqResponse]:
    rows = (
        db.execute(
            select(RequestForQuotation)
            .where(RequestForQuotation.organization_id == current_user.organization_id)
            .options(selectinload(RequestForQuotation.quotations))
            .order_by(RequestForQuotation.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [RfqResponse.model_validate(r) for r in rows]


@router.post("/rfqs", response_model=RfqResponse, status_code=status.HTTP_201_CREATED)
def post_rfq(
    payload: RfqCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> RfqResponse:
    return create_rfq(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/rfqs/{rfq_id}/quotations", response_model=QuotationResponse, status_code=status.HTTP_201_CREATED)
def post_rfq_quotation(
    rfq_id: str,
    payload: QuotationCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> QuotationResponse:
    return add_supplier_quotation(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        rfq_id=rfq_id,
        payload=payload,
    )


@router.get("/purchase-orders", response_model=PaginatedResponse[PurchaseOrderResponse])
def get_purchase_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PurchaseOrderResponse]:
    rows, meta = list_purchase_orders(
        db,
        organization_id=current_user.organization_id,
        pagination=pagination,
        status_filter=status_filter,
        search=search,
    )
    return PaginatedResponse[PurchaseOrderResponse](
        items=[PurchaseOrderResponse.model_validate(po) for po in rows],
        meta=meta,
    )


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def post_purchase_order(
    payload: PurchaseOrderCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return create_purchase_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )


@router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order_detail(
    po_id: str,
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return get_purchase_order(db, organization_id=current_user.organization_id, po_id=po_id)


@router.post("/purchase-orders/{po_id}/approve", response_model=PurchaseOrderResponse)
def post_approve_po(
    po_id: str,
    current_user: User = Depends(require_permissions("procurement:approve")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return approve_purchase_order(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
    )


@router.post("/purchase-orders/{po_id}/receive", response_model=GoodsReceiptResponse, status_code=status.HTTP_201_CREATED)
def post_receive_goods(
    po_id: str,
    payload: GoodsReceiptCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> GoodsReceiptResponse:
    return receive_purchase_order_goods(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        po_id=po_id,
        payload=payload,
    )


@router.get("/invoices", response_model=list[PurchaseInvoiceResponse])
def get_invoices(
    current_user: User = Depends(require_permissions("procurement:read")),
    db: Session = Depends(get_db),
) -> list[PurchaseInvoiceResponse]:
    rows = (
        db.execute(
            select(PurchaseInvoice)
            .where(PurchaseInvoice.organization_id == current_user.organization_id)
            .order_by(PurchaseInvoice.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [PurchaseInvoiceResponse.model_validate(inv) for inv in rows]


@router.post("/invoices", response_model=PurchaseInvoiceResponse, status_code=status.HTTP_201_CREATED)
def post_invoice(
    payload: PurchaseInvoiceCreate,
    current_user: User = Depends(require_permissions("procurement:write")),
    db: Session = Depends(get_db),
) -> PurchaseInvoiceResponse:
    return record_purchase_invoice(
        db,
        organization_id=current_user.organization_id,
        actor=current_user,
        payload=payload,
    )
