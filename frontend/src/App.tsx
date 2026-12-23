import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AdminPage } from "./pages/AdminPage";
import { AnomalyDetectionPage } from "./pages/AnomalyDetectionPage";
import { AutomationConsolePage } from "./pages/AutomationConsolePage";
import { BusinessIntelligencePage } from "./pages/BusinessIntelligencePage";
import { ColdChainPage } from "./pages/ColdChainPage";
import { CompliancePage } from "./pages/CompliancePage";
import { ContractDetailsPage } from "./pages/ContractDetailsPage";
import { ContractsPage } from "./pages/ContractsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DeliveriesPage } from "./pages/DeliveriesPage";
import { DemandForecastingPage } from "./pages/DemandForecastingPage";
import { DistributionNetworkPage } from "./pages/DistributionNetworkPage";
import { DriversPage } from "./pages/DriversPage";
import { FleetPage } from "./pages/FleetPage";
import { FreightManagementPage } from "./pages/FreightManagementPage";
import { ImportExportPage } from "./pages/ImportExportPage";
import { InspectionDetailsPage } from "./pages/InspectionDetailsPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { NotificationsConsolePage } from "./pages/NotificationsConsolePage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProcurementPage } from "./pages/ProcurementPage";
import { ProductRecallPage } from "./pages/ProductRecallPage";
import { ProductsPage } from "./pages/ProductsPage";
import { ProductTraceabilityPage } from "./pages/ProductTraceabilityPage";
import { QualityControlPage } from "./pages/QualityControlPage";
import { ReturnsPage } from "./pages/ReturnsPage";
import { ReverseLogisticsPage } from "./pages/ReverseLogisticsPage";
import { RiskIntelligencePage } from "./pages/RiskIntelligencePage";
import { RoutePlanningPage } from "./pages/RoutePlanningPage";
import { ShipmentDetailsPage } from "./pages/ShipmentDetailsPage";
import { ShipmentsPage } from "./pages/ShipmentsPage";
import { ShipmentTrackingPage } from "./pages/ShipmentTrackingPage";
import { SupplierAuditPage } from "./pages/SupplierAuditPage";
import { SuppliersPage } from "./pages/SuppliersPage";
import { SupplyChainFinancePage } from "./pages/SupplyChainFinancePage";
import { SustainabilityPage } from "./pages/SustainabilityPage";
import { TradeDocumentsPage } from "./pages/TradeDocumentsPage";
import { TransportationPage } from "./pages/TransportationPage";
import { VendorPaymentsPage } from "./pages/VendorPaymentsPage";
import { WarehousesPage } from "./pages/WarehousesPage";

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
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/bi" element={<BusinessIntelligencePage />} />
        <Route path="/ai-forecasting" element={<DemandForecastingPage />} />
        <Route path="/risk-intelligence" element={<RiskIntelligencePage />} />
        <Route path="/anomaly-detection" element={<AnomalyDetectionPage />} />
        <Route path="/sustainability" element={<SustainabilityPage />} />
        <Route path="/suppliers" element={<SuppliersPage />} />
        <Route path="/orders" element={<OrdersPage />} />
        <Route path="/procurement" element={<ProcurementPage />} />
        <Route path="/products" element={<ProductsPage />} />
        <Route path="/warehouses" element={<WarehousesPage />} />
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
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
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
