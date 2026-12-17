"""Service layer for Import/Export Trade & Customs Management."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import PaginationMeta, PaginationParams, paginate_select
from app.models.auth import User
from app.models.procurement import PurchaseOrder
from app.models.shipment import Shipment
from app.models.supplier import Supplier
from app.models.trade import (
    CustomsDeclaration,
    CustomsMilestone,
    TradeComplianceCheck,
    TradeDocument,
    TradeShipmentRecord,
)
from app.schemas.trade import (
    CustomsDeclarationCreate,
    CustomsMilestoneCreate,
    InternationalSupplierSummary,
    TradeAnalyticsResponse,
    TradeComplianceCheckCreate,
    TradeDocumentCreate,
    TradeShipmentCreate,
    TradeStatusUpdate,
)
from app.services.auth_service import record_audit_event


def list_trade_shipments(
    db: Session,
    *,
    organization_id: str,
    pagination: PaginationParams,
    direction: str | None = None,
    customs_status: str | None = None,
    search: str | None = None,
) -> tuple[list[TradeShipmentRecord], PaginationMeta]:
    stmt = (
        select(TradeShipmentRecord)
        .where(TradeShipmentRecord.organization_id == organization_id)
        .options(selectinload(TradeShipmentRecord.milestones))
    )
    if direction:
        stmt = stmt.where(TradeShipmentRecord.direction == direction)
    if customs_status:
        stmt = stmt.where(TradeShipmentRecord.customs_status == customs_status)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                TradeShipmentRecord.trade_number.ilike(term),
                TradeShipmentRecord.hs_code.ilike(term),
                TradeShipmentRecord.broker_name.ilike(term),
            )
        )
    stmt = stmt.order_by(TradeShipmentRecord.created_at.desc())
    return paginate_select(db, stmt, pagination)


def get_trade_shipment(
    db: Session, *, organization_id: str, trade_id: str
) -> TradeShipmentRecord:
    rec = (
        db.execute(
            select(TradeShipmentRecord)
            .where(
                TradeShipmentRecord.organization_id == organization_id,
                TradeShipmentRecord.id == trade_id,
            )
            .options(selectinload(TradeShipmentRecord.milestones))
        )
        .scalar_one_or_none()
    )
    if rec is None:
        raise NotFoundError("Trade shipment record not found", details={"trade_id": trade_id})
    return rec


def create_trade_shipment(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    payload: TradeShipmentCreate,
) -> TradeShipmentRecord:
    prefix = "IMP" if payload.direction == "import" else "EXP"
    trade_number = payload.trade_number or f"{prefix}-{uuid4().hex[:8].upper()}"

    dup = db.execute(
        select(TradeShipmentRecord).where(
            TradeShipmentRecord.organization_id == organization_id,
            TradeShipmentRecord.trade_number == trade_number,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Trade number already exists", details={"trade_number": trade_number})

    if payload.shipment_id:
        shp = db.execute(
            select(Shipment).where(
                Shipment.organization_id == organization_id,
                Shipment.id == payload.shipment_id,
            )
        ).scalar_one_or_none()
        if shp is None:
            raise NotFoundError("Linked shipment not found", details={"shipment_id": payload.shipment_id})

    if payload.supplier_id:
        sup = db.execute(
            select(Supplier).where(
                Supplier.organization_id == organization_id,
                Supplier.id == payload.supplier_id,
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Linked supplier not found", details={"supplier_id": payload.supplier_id})

    if payload.purchase_order_id:
        po = db.execute(
            select(PurchaseOrder).where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.id == payload.purchase_order_id,
            )
        ).scalar_one_or_none()
        if po is None:
            raise NotFoundError(
                "Linked purchase order not found", details={"purchase_order_id": payload.purchase_order_id}
            )

    duty_amt = payload.estimated_duty_amount
    if duty_amt is None:
        duty_amt = (
            (payload.declared_value * payload.duty_rate_percent / Decimal("100"))
            .quantize(Decimal("0.01"))
        )

    rec = TradeShipmentRecord(
        organization_id=organization_id,
        trade_number=trade_number,
        direction=payload.direction,
        shipment_id=payload.shipment_id,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        origin_country=payload.origin_country.upper(),
        destination_country=payload.destination_country.upper(),
        port_of_loading=payload.port_of_loading,
        port_of_discharge=payload.port_of_discharge,
        incoterm=payload.incoterm,
        hs_code=payload.hs_code,
        declared_value=payload.declared_value,
        duty_rate_percent=payload.duty_rate_percent,
        estimated_duty_amount=duty_amt,
        other_charges_amount=payload.other_charges_amount,
        currency=payload.currency.upper(),
        customs_status="pending",
        broker_name=payload.broker_name,
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()

    db.add(
        CustomsMilestone(
            organization_id=organization_id,
            trade_shipment_id=rec.id,
            milestone_code="DOSSIER_CREATED",
            location=payload.port_of_loading,
            status="completed",
            notes=f"{payload.direction.upper()} trade dossier registered (internal customs tracking)",
        )
    )

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.shipment_created",
        entity_type="trade_shipment",
        entity_id=rec.id,
    )
    db.commit()
    return get_trade_shipment(db, organization_id=organization_id, trade_id=rec.id)


def add_customs_milestone(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: CustomsMilestoneCreate,
) -> TradeShipmentRecord:
    rec = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    milestone = CustomsMilestone(
        organization_id=organization_id,
        trade_shipment_id=rec.id,
        milestone_code=payload.milestone_code.upper(),
        location=payload.location,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(milestone)

    if payload.customs_status_override:
        rec.customs_status = payload.customs_status_override
    elif payload.milestone_code.upper() == "CLEARANCE_RELEASED":
        rec.customs_status = "cleared"
    elif payload.milestone_code.upper() == "CUSTOMS_HOLD":
        rec.customs_status = "inspection_hold"

    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.milestone_added",
        entity_type="trade_shipment",
        entity_id=rec.id,
    )
    db.commit()
    return get_trade_shipment(db, organization_id=organization_id, trade_id=rec.id)


def update_customs_status(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: TradeStatusUpdate,
) -> TradeShipmentRecord:
    rec = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    rec.customs_status = payload.customs_status
    if payload.notes:
        rec.notes = f"{rec.notes or ''}\n{payload.notes}".strip()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.status_updated",
        entity_type="trade_shipment",
        entity_id=rec.id,
    )
    db.commit()
    return get_trade_shipment(db, organization_id=organization_id, trade_id=rec.id)


def list_international_suppliers(
    db: Session,
    *,
    organization_id: str,
    home_country: str = "United States",
) -> list[InternationalSupplierSummary]:
    suppliers = (
        db.execute(select(Supplier).where(Supplier.organization_id == organization_id))
        .scalars()
        .all()
    )
    trades = (
        db.execute(
            select(TradeShipmentRecord).where(
                TradeShipmentRecord.organization_id == organization_id
            )
        )
        .scalars()
        .all()
    )
    stats: dict[str, tuple[int, Decimal]] = {}
    for t in trades:
        if t.supplier_id:
            cnt, val = stats.get(t.supplier_id, (0, Decimal("0.00")))
            stats[t.supplier_id] = (cnt + 1, val + t.declared_value)

    summaries: list[InternationalSupplierSummary] = []
    for s in suppliers:
        cnt, val = stats.get(s.id, (0, Decimal("0.00")))
        if s.country.strip().lower() != home_country.strip().lower() or cnt > 0:
            summaries.append(
                InternationalSupplierSummary(
                    supplier_id=s.id,
                    code=s.code,
                    name=s.name,
                    country=s.country,
                    currency=s.currency,
                    trade_count=cnt,
                    total_declared_value=val,
                )
            )
    return summaries


def get_trade_analytics(db: Session, *, organization_id: str) -> TradeAnalyticsResponse:
    rows = (
        db.execute(
            select(TradeShipmentRecord).where(
                TradeShipmentRecord.organization_id == organization_id
            )
        )
        .scalars()
        .all()
    )
    corridors: dict[str, int] = {}
    total_declared = Decimal("0.00")
    total_duty = Decimal("0.00")
    total_other = Decimal("0.00")

    for r in rows:
        key = f"{r.origin_country}->{r.destination_country}"
        corridors[key] = corridors.get(key, 0) + 1
        total_declared += r.declared_value
        total_duty += r.estimated_duty_amount
        total_other += r.other_charges_amount

    cleared = sum(1 for r in rows if r.customs_status in ("cleared", "released"))
    held = sum(1 for r in rows if r.customs_status == "inspection_hold")
    pending = len(rows) - cleared - held

    return TradeAnalyticsResponse(
        total_shipments=len(rows),
        import_count=sum(1 for r in rows if r.direction == "import"),
        export_count=sum(1 for r in rows if r.direction == "export"),
        cleared_count=cleared,
        inspection_hold_count=held,
        pending_count=pending,
        total_declared_value=total_declared,
        total_estimated_duty=total_duty,
        total_other_charges=total_other,
        total_landed_charges=total_duty + total_other,
        clearance_source_note="Internal customs tracking records (no direct government customs authority API connection)",
        corridors=corridors,
    )


def list_customs_declarations(
    db: Session, *, organization_id: str, trade_id: str
) -> list[CustomsDeclaration]:
    get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    return (
        db.execute(
            select(CustomsDeclaration)
            .where(
                CustomsDeclaration.organization_id == organization_id,
                CustomsDeclaration.trade_shipment_id == trade_id,
            )
            .order_by(CustomsDeclaration.filed_at.desc())
        )
        .scalars()
        .all()
    )


def create_customs_declaration(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: CustomsDeclarationCreate,
) -> CustomsDeclaration:
    trade = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    decl_num = payload.declaration_number or f"DEC-{uuid4().hex[:8].upper()}"
    dup = db.execute(
        select(CustomsDeclaration).where(
            CustomsDeclaration.organization_id == organization_id,
            CustomsDeclaration.declaration_number == decl_num,
        )
    ).scalar_one_or_none()
    if dup:
        raise ConflictError("Declaration number already exists", details={"declaration_number": decl_num})

    decl = CustomsDeclaration(
        organization_id=organization_id,
        trade_shipment_id=trade.id,
        declaration_number=decl_num,
        filing_type=payload.filing_type,
        customs_authority=payload.customs_authority,
        duty_assessed=payload.duty_assessed,
        tax_assessed=payload.tax_assessed,
        status="filed",
        is_external_integration=False,
        notes=payload.notes,
    )
    db.add(decl)
    if trade.customs_status == "pending":
        trade.customs_status = "submitted"
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.declaration_filed",
        entity_type="customs_declaration",
        entity_id=decl.id,
    )
    db.commit()
    db.refresh(decl)
    return decl


def list_trade_documents(
    db: Session,
    *,
    organization_id: str,
    trade_id: str | None = None,
    document_type: str | None = None,
) -> list[TradeDocument]:
    stmt = select(TradeDocument).where(TradeDocument.organization_id == organization_id)
    if trade_id:
        stmt = stmt.where(TradeDocument.trade_shipment_id == trade_id)
    if document_type:
        stmt = stmt.where(TradeDocument.document_type == document_type)
    return db.execute(stmt.order_by(TradeDocument.created_at.desc())).scalars().all()


def add_trade_document(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: TradeDocumentCreate,
) -> TradeDocument:
    trade = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    doc = TradeDocument(
        organization_id=organization_id,
        trade_shipment_id=trade.id,
        document_type=payload.document_type,
        document_number=payload.document_number,
        issuer_name=payload.issuer_name,
        issue_date=payload.issue_date,
        file_uri=payload.file_uri,
        verified=False,
        notes=payload.notes,
    )
    db.add(doc)
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.document_added",
        entity_type="trade_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_trade_compliance_checks(
    db: Session, *, organization_id: str, trade_id: str
) -> list[TradeComplianceCheck]:
    get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    return (
        db.execute(
            select(TradeComplianceCheck)
            .where(
                TradeComplianceCheck.organization_id == organization_id,
                TradeComplianceCheck.trade_shipment_id == trade_id,
            )
            .order_by(TradeComplianceCheck.checked_at.desc())
        )
        .scalars()
        .all()
    )


def run_trade_compliance_check(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: TradeComplianceCheckCreate,
) -> TradeComplianceCheck:
    trade = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    check = TradeComplianceCheck(
        organization_id=organization_id,
        trade_shipment_id=trade.id,
        checked_by_user_id=actor.id,
        screening_type=payload.screening_type,
        jurisdiction=payload.jurisdiction,
        result=payload.result,
        notes=payload.notes,
    )
    db.add(check)
    if payload.result == "blocked":
        trade.customs_status = "inspection_hold"
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.compliance_screened",
        entity_type="trade_compliance_check",
        entity_id=check.id,
    )
    db.commit()
    db.refresh(check)
    return check


def verify_trade_document(
    db: Session, *, organization_id: str, actor: User, doc_id: str
) -> TradeDocument:
    doc = db.execute(
        select(TradeDocument).where(
            TradeDocument.organization_id == organization_id,
            TradeDocument.id == doc_id,
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Trade document not found", details={"doc_id": doc_id})
    doc.verified = True
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.document_verified",
        entity_type="trade_document",
        entity_id=doc.id,
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_trade_compliance_checks(
    db: Session, *, organization_id: str, trade_id: str
) -> list[TradeComplianceCheck]:
    get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    return (
        db.execute(
            select(TradeComplianceCheck)
            .where(
                TradeComplianceCheck.organization_id == organization_id,
                TradeComplianceCheck.trade_shipment_id == trade_id,
            )
            .order_by(TradeComplianceCheck.checked_at.desc())
        )
        .scalars()
        .all()
    )


def run_trade_compliance_check(
    db: Session,
    *,
    organization_id: str,
    actor: User,
    trade_id: str,
    payload: TradeComplianceCheckCreate,
) -> TradeComplianceCheck:
    trade = get_trade_shipment(db, organization_id=organization_id, trade_id=trade_id)
    check = TradeComplianceCheck(
        organization_id=organization_id,
        trade_shipment_id=trade.id,
        checked_by_user_id=actor.id,
        screening_type=payload.screening_type,
        jurisdiction=payload.jurisdiction,
        result=payload.result,
        notes=payload.notes,
    )
    db.add(check)
    if payload.result == "blocked":
        trade.customs_status = "inspection_hold"
    db.flush()
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        action="trade.compliance_screened",
        entity_type="trade_compliance_check",
        entity_id=check.id,
    )
    db.commit()
    db.refresh(check)
    return check
