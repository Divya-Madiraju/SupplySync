"""SQLAlchemy ORM models registry."""

from app.models.auth import (
    AuditLog,
    Organization,
    Permission,
    RefreshSession,
    Role,
    User,
    role_permissions,
    user_roles,
)
from app.models.contract import ContractAuditEvent, ContractDocument, ContractVersion
from app.models.delivery import Delivery, DeliveryAssignment, DeliveryException, ProofOfDelivery
from app.models.fleet import (
    Driver,
    DriverDocument,
    FleetAssignment,
    FuelRecord,
    Vehicle,
    VehicleMaintenanceRecord,
    VehicleType,
)
from app.models.freight import FreightInvoice, FreightRate, TransportationExpense
from app.models.procurement import (
    GoodsReceipt,
    GoodsReceiptItem,
    ProcurementBudget,
    PurchaseInvoice,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    RequestForQuotation,
    SupplierQuotation,
)
from app.models.product import Product, ProductCategory
from app.models.route import Route, RouteStop
from app.models.shipment import (
    Shipment,
    ShipmentDocument,
    ShipmentException,
    ShipmentItem,
    ShipmentMilestone,
    ShipmentTrackingEvent,
)
from app.models.supplier import (
    Supplier,
    SupplierContact,
    SupplierContract,
    SupplierPerformanceRecord,
)
from app.models.transportation import TransportContract, Transporter
from app.models.warehouse_inventory import (
    InventoryItem,
    InventoryTransfer,
    StockMovement,
    StorageBin,
    Warehouse,
    WarehouseTask,
)

__all__ = [
    "Organization",
    "Permission",
    "Role",
    "User",
    "RefreshSession",
    "AuditLog",
    "role_permissions",
    "user_roles",
    "ProductCategory",
    "Product",
    "Supplier",
    "SupplierContact",
    "SupplierContract",
    "SupplierPerformanceRecord",
    "ContractVersion",
    "ContractDocument",
    "ContractAuditEvent",
    "ProcurementBudget",
    "PurchaseRequisition",
    "RequestForQuotation",
    "SupplierQuotation",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "GoodsReceipt",
    "GoodsReceiptItem",
    "PurchaseInvoice",
    "Warehouse",
    "StorageBin",
    "InventoryItem",
    "StockMovement",
    "InventoryTransfer",
    "WarehouseTask",
    "Shipment",
    "ShipmentItem",
    "ShipmentDocument",
    "ShipmentTrackingEvent",
    "ShipmentMilestone",
    "ShipmentException",
    "Transporter",
    "TransportContract",
    "VehicleType",
    "Vehicle",
    "VehicleMaintenanceRecord",
    "FuelRecord",
    "Driver",
    "DriverDocument",
    "FleetAssignment",
    "Route",
    "RouteStop",
    "Delivery",
    "DeliveryAssignment",
    "ProofOfDelivery",
    "DeliveryException",
    "FreightRate",
    "TransportationExpense",
    "FreightInvoice",
]
