import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AdminPage } from "./pages/AdminPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ModulePlaceholderPage } from "./pages/ModulePlaceholderPage";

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
        <Route
          path="/suppliers"
          element={
            <ModulePlaceholderPage
              title="Supplier Management"
              description="Supplier profiles, onboarding, contracts, and performance ratings"
            />
          }
        />
        <Route
          path="/procurement"
          element={
            <ModulePlaceholderPage
              title="Procurement Management"
              description="Purchase requisitions, RFQs, purchase orders, and receiving"
            />
          }
        />
        <Route
          path="/products"
          element={
            <ModulePlaceholderPage
              title="Product Catalog"
              description="SKUs, categories, pricing, and lead-time specifications"
            />
          }
        />
        <Route
          path="/warehouses"
          element={
            <ModulePlaceholderPage
              title="Warehouse Management (WMS)"
              description="Warehouses, storage bins, capacity, and fulfillment operations"
            />
          }
        />
        <Route
          path="/inventory"
          element={
            <ModulePlaceholderPage
              title="Inventory Control"
              description="Real-time stock balances, lot tracking, transfers, and low-stock alerts"
            />
          }
        />
        <Route
          path="/shipments"
          element={
            <ModulePlaceholderPage
              title="Shipment Tracking"
              description="End-to-end shipment visibility, milestones, and exception tracking"
            />
          }
        />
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
