import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { LoginPage } from "./pages/LoginPage";

const lazyPage = <K extends string>(
  loader: () => Promise<{ [P in K]: React.ComponentType }>,
  exportName: K
) =>
  lazy(async () => {
    const mod = await loader();
    return { default: mod[exportName] };
  });

const DashboardPage = lazyPage(() => import("./pages/DashboardPage"), "DashboardPage");
const BusinessIntelligencePage = lazyPage(() => import("./pages/BusinessIntelligencePage"), "BusinessIntelligencePage");
const DemandForecastingPage = lazyPage(() => import("./pages/DemandForecastingPage"), "DemandForecastingPage");
const RiskIntelligencePage = lazyPage(() => import("./pages/RiskIntelligencePage"), "RiskIntelligencePage");
const AnomalyDetectionPage = lazyPage(() => import("./pages/AnomalyDetectionPage"), "AnomalyDetectionPage");
const SustainabilityPage = lazyPage(() => import("./pages/SustainabilityPage"), "SustainabilityPage");
const SopScenariosPage = lazyPage(() => import("./pages/SopScenariosPage"), "SopScenariosPage");
const NotificationsConsolePage = lazyPage(() => import("./pages/NotificationsConsolePage"), "NotificationsConsolePage");
const AutomationConsolePage = lazyPage(() => import("./pages/AutomationConsolePage"), "AutomationConsolePage");
const SuppliersPage = lazyPage(() => import("./pages/SuppliersPage"), "SuppliersPage");
const OrdersPage = lazyPage(() => import("./pages/OrdersPage"), "OrdersPage");
const ProcurementPage = lazyPage(() => import("./pages/ProcurementPage"), "ProcurementPage");
const ProductsPage = lazyPage(() => import("./pages/ProductsPage"), "ProductsPage");
const WarehousesPage = lazyPage(() => import("./pages/WarehousesPage"), "WarehousesPage");
const WarehouseLaborPage = lazyPage(() => import("./pages/WarehouseLaborPage"), "WarehouseLaborPage");
const InventoryPage = lazyPage(() => import("./pages/InventoryPage"), "InventoryPage");
const ShipmentsPage = lazyPage(() => import("./pages/ShipmentsPage"), "ShipmentsPage");
const ShipmentDetailsPage = lazyPage(() => import("./pages/ShipmentDetailsPage"), "ShipmentDetailsPage");
const ShipmentTrackingPage = lazyPage(() => import("./pages/ShipmentTrackingPage"), "ShipmentTrackingPage");
const TransportationPage = lazyPage(() => import("./pages/TransportationPage"), "TransportationPage");
const FleetPage = lazyPage(() => import("./pages/FleetPage"), "FleetPage");
const DriversPage = lazyPage(() => import("./pages/DriversPage"), "DriversPage");
const RoutePlanningPage = lazyPage(() => import("./pages/RoutePlanningPage"), "RoutePlanningPage");
const DeliveriesPage = lazyPage(() => import("./pages/DeliveriesPage"), "DeliveriesPage");
const FreightManagementPage = lazyPage(() => import("./pages/FreightManagementPage"), "FreightManagementPage");
const ContractsPage = lazyPage(() => import("./pages/ContractsPage"), "ContractsPage");
const ContractDetailsPage = lazyPage(() => import("./pages/ContractDetailsPage"), "ContractDetailsPage");
const QualityControlPage = lazyPage(() => import("./pages/QualityControlPage"), "QualityControlPage");
const InspectionDetailsPage = lazyPage(() => import("./pages/InspectionDetailsPage"), "InspectionDetailsPage");
const CompliancePage = lazyPage(() => import("./pages/CompliancePage"), "CompliancePage");
const SupplierAuditPage = lazyPage(() => import("./pages/SupplierAuditPage"), "SupplierAuditPage");
const ReturnsPage = lazyPage(() => import("./pages/ReturnsPage"), "ReturnsPage");
const ReverseLogisticsPage = lazyPage(() => import("./pages/ReverseLogisticsPage"), "ReverseLogisticsPage");
const ImportExportPage = lazyPage(() => import("./pages/ImportExportPage"), "ImportExportPage");
const TradeDocumentsPage = lazyPage(() => import("./pages/TradeDocumentsPage"), "TradeDocumentsPage");
const SupplyChainFinancePage = lazyPage(() => import("./pages/SupplyChainFinancePage"), "SupplyChainFinancePage");
const VendorPaymentsPage = lazyPage(() => import("./pages/VendorPaymentsPage"), "VendorPaymentsPage");
const ProductTraceabilityPage = lazyPage(() => import("./pages/ProductTraceabilityPage"), "ProductTraceabilityPage");
const ProductRecallPage = lazyPage(() => import("./pages/ProductRecallPage"), "ProductRecallPage");
const ColdChainPage = lazyPage(() => import("./pages/ColdChainPage"), "ColdChainPage");
const DistributionNetworkPage = lazyPage(() => import("./pages/DistributionNetworkPage"), "DistributionNetworkPage");
const AdminPage = lazyPage(() => import("./pages/AdminPage"), "AdminPage");
const AuditExplorerPage = lazyPage(() => import("./pages/AuditExplorerPage"), "AuditExplorerPage");

const RouteFallback: React.FC = () => (
  <div className="flex h-48 items-center justify-center text-sm text-slate-500">
    Loading workspace module...
  </div>
);

const AppRoutes: React.FC = () => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading SupplySync workspace...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/bi" element={<BusinessIntelligencePage />} />
          <Route path="/ai-forecasting" element={<DemandForecastingPage />} />
          <Route path="/risk-intelligence" element={<RiskIntelligencePage />} />
          <Route path="/anomaly-detection" element={<AnomalyDetectionPage />} />
          <Route path="/sustainability" element={<SustainabilityPage />} />
          <Route path="/sop" element={<SopScenariosPage />} />
          <Route path="/suppliers" element={<SuppliersPage />} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/procurement" element={<ProcurementPage />} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/warehouses" element={<WarehousesPage />} />
          <Route path="/warehouse-labor" element={<WarehouseLaborPage />} />
          <Route path="/inventory" element={<InventoryPage />} />
          <Route path="/shipments" element={<ShipmentsPage />} />
          <Route path="/shipments/:shipmentId" element={<ShipmentDetailsPage />} />
          <Route path="/tracking" element={<ShipmentTrackingPage />} />
          <Route path="/transportation" element={<TransportationPage />} />
          <Route path="/fleet" element={<FleetPage />} />
          <Route path="/drivers" element={<DriversPage />} />
          <Route path="/routes" element={<RoutePlanningPage />} />
          <Route path="/deliveries" element={<DeliveriesPage />} />
          <Route path="/freight" element={<FreightManagementPage />} />
          <Route path="/contracts" element={<ContractsPage />} />
          <Route path="/contracts/:contractId" element={<ContractDetailsPage />} />
          <Route path="/quality" element={<QualityControlPage />} />
          <Route path="/quality/:inspectionId" element={<InspectionDetailsPage />} />
          <Route path="/compliance" element={<CompliancePage />} />
          <Route path="/compliance/audits" element={<SupplierAuditPage />} />
          <Route path="/returns" element={<ReturnsPage />} />
          <Route path="/reverse-logistics" element={<ReverseLogisticsPage />} />
          <Route path="/import-export" element={<ImportExportPage />} />
          <Route path="/trade-documents" element={<TradeDocumentsPage />} />
          <Route path="/finance" element={<SupplyChainFinancePage />} />
          <Route path="/vendor-payments" element={<VendorPaymentsPage />} />
          <Route path="/traceability" element={<ProductTraceabilityPage />} />
          <Route path="/recalls" element={<ProductRecallPage />} />
          <Route path="/cold-chain" element={<ColdChainPage />} />
          <Route path="/network" element={<DistributionNetworkPage />} />
          <Route path="/notifications" element={<NotificationsConsolePage />} />
          <Route path="/automation" element={<AutomationConsolePage />} />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="/audit-logs" element={<AuditExplorerPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
};

export default App;
