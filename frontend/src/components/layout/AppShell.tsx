import React, { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  Boxes,
  Building2,
  CheckCircle2,
  ClipboardList,
  DollarSign,
  FileSearch,
  FileText,
  GitBranch,
  Globe,
  LayoutDashboard,
  Leaf,
  LogOut,
  MapPinned,
  Navigation,
  Package,
  PackageCheck,
  RefreshCw,
  RotateCcw,
  Scale,
  ScanSearch,
  Search,
  ShieldAlert,
  ShieldCheck,
  ShoppingCart,
  Sliders,
  Thermometer,
  TrendingUp,
  Truck,
  UserCheck,
  Users,
  Warehouse,
  Workflow,
} from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";

interface GlobalSearchItem {
  category: string;
  entity_type: string;
  entity_id: string;
  title: string;
  subtitle?: string | null;
  status?: string | null;
  route: string;
}

interface GlobalSearchResponse {
  query: string;
  total_results: number;
  category_counts: Record<string, number>;
  items: GlobalSearchItem[];
}

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
}

const NAV_GROUPS: { group: string; items: NavItem[] }[] = [
  {
    group: "Command Center",
    items: [
      { to: "/", label: "Executive Overview", icon: LayoutDashboard },
      { to: "/bi", label: "Business Intelligence", icon: BarChart3, permission: "analytics:read" },
      { to: "/ai-forecasting", label: "AI Demand & Optimization", icon: TrendingUp, permission: "analytics:read" },
      { to: "/sop", label: "S&OP Scenarios", icon: Sliders, permission: "analytics:read" },
      { to: "/risk-intelligence", label: "Risk & Delay AI", icon: ShieldAlert, permission: "analytics:read" },
      { to: "/anomaly-detection", label: "Anomaly & Fraud Detection", icon: ScanSearch, permission: "analytics:read" },
      { to: "/sustainability", label: "Carbon & Sustainability", icon: Leaf, permission: "analytics:read" },
    ],
  },
  {
    group: "Monitoring & Automation",
    items: [
      { to: "/notifications", label: "Notification Console", icon: Bell, permission: "notifications:read" },
      { to: "/automation", label: "Automation Console", icon: Workflow, permission: "automation:read" },
    ],
  },
  {
    group: "Supply & Procurement",
    items: [
      { to: "/orders", label: "Customer Orders", icon: ShoppingCart, permission: "orders:read" },
      { to: "/suppliers", label: "Suppliers", icon: Users, permission: "suppliers:read" },
      { to: "/contracts", label: "Contracts", icon: FileText, permission: "contracts:read" },
      { to: "/compliance", label: "Compliance & Audits", icon: Scale, permission: "compliance:read" },
      { to: "/procurement", label: "Procurement", icon: ClipboardList, permission: "procurement:read" },
      { to: "/finance", label: "Supply Chain Finance", icon: DollarSign, permission: "finance:read" },
      { to: "/vendor-payments", label: "Vendor Payments", icon: DollarSign, permission: "finance:read" },
      { to: "/products", label: "Product Catalog", icon: Package, permission: "products:read" },
    ],
  },
  {
    group: "Warehouse & Stock",
    items: [
      { to: "/warehouses", label: "Warehouses (WMS)", icon: Warehouse, permission: "warehouses:read" },
      { to: "/warehouse-labor", label: "Labor & Shifts", icon: Users, permission: "warehouses:read" },
      { to: "/inventory", label: "Inventory Control", icon: Boxes, permission: "inventory:read" },
      { to: "/quality", label: "Quality Control", icon: CheckCircle2, permission: "quality:read" },
      { to: "/traceability", label: "Product Traceability", icon: GitBranch, permission: "traceability:read" },
      { to: "/recalls", label: "Product Recalls", icon: AlertTriangle, permission: "traceability:read" },
      { to: "/cold-chain", label: "Cold Chain", icon: Thermometer, permission: "coldchain:read" },
    ],
  },
  {
    group: "Logistics & Fleet",
    items: [
      { to: "/shipments", label: "Shipments", icon: Truck, permission: "shipments:read" },
      { to: "/tracking", label: "Shipment Tracking", icon: Navigation, permission: "shipments:read" },
      { to: "/transportation", label: "Transportation", icon: Truck, permission: "fleet:read" },
      { to: "/fleet", label: "Fleet & Dispatch", icon: Truck, permission: "fleet:read" },
      { to: "/drivers", label: "Drivers & Compliance", icon: UserCheck, permission: "fleet:read" },
      { to: "/routes", label: "Route Planning", icon: MapPinned, permission: "fleet:read" },
      { to: "/deliveries", label: "Deliveries & POD", icon: PackageCheck, permission: "deliveries:read" },
      { to: "/freight", label: "Freight & Audit", icon: DollarSign, permission: "freight:read" },
      { to: "/returns", label: "Returns (RMA)", icon: RotateCcw, permission: "returns:read" },
      { to: "/reverse-logistics", label: "Reverse Logistics", icon: RefreshCw, permission: "returns:read" },
      { to: "/import-export", label: "Import / Export", icon: Globe, permission: "trade:read" },
      { to: "/trade-documents", label: "Trade Documents", icon: FileText, permission: "trade:read" },
      { to: "/network", label: "Distribution Network", icon: Building2, permission: "network:read" },
    ],
  },
  {
    group: "Administration",
    items: [
      { to: "/admin", label: "Org & Access Control", icon: ShieldCheck, permission: "org:read" },
      { to: "/audit-logs", label: "Audit Explorer", icon: FileSearch, permission: "audit:read" },
    ],
  },
];

export const AppShell: React.FC = () => {
  const { user, organization, logout, hasPermission } = useAuth();
  const navigate = useNavigate();

  const [unreadCount, setUnreadCount] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<GlobalSearchItem[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchLoading, setSearchLoading] = useState(false);
  const [activeIdx, setActiveIdx] = useState(-1);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const canReadNotifications = hasPermission("notifications:read");

  useEffect(() => {
    if (!canReadNotifications) return;
    let active = true;
    apiRequest<{ unread_count: number }>("/notifications/unread-count")
      .then((res) => {
        if (active && typeof res?.unread_count === "number") {
          setUnreadCount(res.unread_count);
        }
      })
      .catch(() => {
        /* non-blocking badge poll */
      });
    return () => {
      active = false;
    };
  }, [canReadNotifications]);

  useEffect(() => {
    const onGlobalKey = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onGlobalKey);
    return () => window.removeEventListener("keydown", onGlobalKey);
  }, []);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSearchResults([]);
      setActiveIdx(-1);
      return;
    }
    const timer = window.setTimeout(() => {
      setSearchLoading(true);
      apiRequest<GlobalSearchResponse>(`/search?q=${encodeURIComponent(trimmed)}&page_size=12`)
        .then((res) => {
          setSearchResults(res.items || []);
          setActiveIdx(res.items?.length ? 0 : -1);
          setSearchOpen(true);
        })
        .catch(() => {
          setSearchResults([]);
        })
        .finally(() => setSearchLoading(false));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  const handleSelectResult = (item: GlobalSearchItem) => {
    setSearchOpen(false);
    setSearchQuery("");
    navigate(item.route);
  };

  const handleSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Escape") {
      setSearchOpen(false);
      return;
    }
    if (!searchResults.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((prev) => (prev + 1) % searchResults.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((prev) => (prev <= 0 ? searchResults.length - 1 : prev - 1));
    } else if (e.key === "Enter" && activeIdx >= 0 && searchResults[activeIdx]) {
      e.preventDefault();
      handleSelectResult(searchResults[activeIdx]);
    }
  };

  const groupedResults = searchResults.reduce<Record<string, GlobalSearchItem[]>>((acc, item) => {
    if (!acc[item.category]) acc[item.category] = [];
    acc[item.category].push(item);
    return acc;
  }, {});

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800 bg-slate-900 text-slate-200">
        <div className="flex h-14 items-center gap-2.5 border-b border-slate-800 px-4">
          <div className="flex h-7 w-7 items-center justify-center rounded bg-brand-600 text-xs font-bold text-white">
            SS
          </div>
          <div className="leading-tight">
            <div className="text-sm font-semibold tracking-tight text-white">SupplySync</div>
            <div className="text-[11px] text-slate-400">Enterprise SCM Platform</div>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((section) => {
            const visibleItems = section.items.filter(
              (item) => !item.permission || hasPermission(item.permission)
            );
            if (visibleItems.length === 0) return null;
            return (
              <div key={section.group}>
                <div className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  {section.group}
                </div>
                <ul className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <li key={item.to}>
                        <NavLink
                          to={item.to}
                          end={item.to === "/"}
                          className={({ isActive }) =>
                            `flex items-center gap-2.5 rounded px-2.5 py-2 text-sm font-medium transition-colors ${
                              isActive
                                ? "bg-brand-600 text-white"
                                : "text-slate-300 hover:bg-slate-800 hover:text-white"
                            }`
                          }
                        >
                          <Icon className="h-4 w-4 shrink-0" />
                          <span>{item.label}</span>
                        </NavLink>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-3 text-xs text-slate-400">
          <div className="flex items-center gap-2 text-slate-200">
            <Building2 className="h-3.5 w-3.5 text-slate-400" />
            <span className="truncate font-medium">{organization?.name ?? "Tenant"}</span>
          </div>
          <div className="mt-0.5 truncate pl-5 text-[11px] text-slate-400">
            {organization?.base_currency ?? "USD"} · {organization?.slug}
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between gap-4 border-b border-slate-200 bg-white px-6">
          <div className="flex items-center gap-4">
            <div className="hidden text-xs font-medium text-slate-500 sm:block">
              Organization:{" "}
              <span className="font-semibold text-slate-800">{organization?.name}</span>
            </div>
            <div className="relative w-64 sm:w-80">
              <div className="flex items-center rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1 focus-within:border-slate-500 focus-within:bg-white">
                <Search className="mr-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  ref={searchInputRef}
                  type="search"
                  aria-label="Global search"
                  value={searchQuery}
                  onFocus={() => searchQuery.trim() && setSearchOpen(true)}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setSearchOpen(true);
                  }}
                  onKeyDown={handleSearchKeyDown}
                  placeholder="Search SKUs, orders, suppliers, POs (/)..."
                  className="w-full bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
                />
              </div>
              {searchOpen && searchQuery.trim() && (
                <div
                  role="listbox"
                  aria-label="Search suggestions"
                  className="absolute left-0 top-10 z-50 max-h-80 w-full overflow-y-auto rounded-md border border-slate-200 bg-white p-2 shadow-lg"
                >
                  {searchLoading && (
                    <div className="px-2 py-2 text-xs text-slate-500">Searching workspace...</div>
                  )}
                  {!searchLoading && searchResults.length === 0 && (
                    <div className="px-2 py-2 text-xs text-slate-500">No matching records found.</div>
                  )}
                  {!searchLoading &&
                    Object.entries(groupedResults).map(([category, groupItems]) => (
                      <div key={category} className="mb-2 last:mb-0">
                        <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                          {category.replace("_", " ")}
                        </div>
                        {groupItems.map((item) => {
                          const flatIndex = searchResults.indexOf(item);
                          const isActive = flatIndex === activeIdx;
                          return (
                            <button
                              key={`${item.entity_type}-${item.entity_id}`}
                              type="button"
                              onClick={() => handleSelectResult(item)}
                              className={`flex w-full items-center justify-between rounded px-2 py-1.5 text-left text-xs ${
                                isActive ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"
                              }`}
                            >
                              <div className="min-w-0">
                                <p className="truncate font-medium">{item.title}</p>
                                {item.subtitle && (
                                  <p className={`truncate text-[11px] ${isActive ? "text-slate-300" : "text-slate-400"}`}>
                                    {item.subtitle}
                                  </p>
                                )}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    ))}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-4">
            {canReadNotifications && (
              <NavLink
                to="/notifications"
                aria-label="Open notifications"
                className="relative inline-flex items-center rounded-md border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span
                    data-testid="unread-notification-badge"
                    className="ml-1 rounded-full bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold leading-none text-white"
                  >
                    {unreadCount}
                  </span>
                )}
              </NavLink>
            )}
            <div className="text-right leading-tight">
              <div className="text-xs font-semibold text-slate-800">{user?.full_name}</div>
              <div className="text-[11px] text-slate-500">{user?.email}</div>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
