export interface ShipmentItem {
  id: string;
  shipment_id: string;
  product_id?: string | null;
  sku_snapshot: string;
  description: string;
  quantity_shipped: number;
  unit_weight_kg?: string | null;
  lot_number?: string | null;
}

export interface ShipmentDocument {
  id: string;
  shipment_id: string;
  document_type: string;
  document_number: string;
  title: string;
  file_url?: string | null;
  issued_at: string;
}

export interface Shipment {
  id: string;
  organization_id: string;
  shipment_number: string;
  purchase_order_id?: string | null;
  origin_name: string;
  origin_city?: string | null;
  origin_country: string;
  origin_lat?: number | null;
  origin_lng?: number | null;
  destination_name: string;
  destination_city?: string | null;
  destination_country: string;
  destination_lat?: number | null;
  destination_lng?: number | null;
  carrier_name?: string | null;
  priority: string;
  status: string;
  expected_delivery_at?: string | null;
  estimated_delivery_at?: string | null;
  actual_delivery_at?: string | null;
  total_weight_kg: string;
  total_volume_cbm: string;
  items: ShipmentItem[];
  documents: ShipmentDocument[];
  created_at: string;
}

export interface TrackingEvent {
  id: string;
  shipment_id: string;
  event_type: string;
  status_snapshot: string;
  location_name: string;
  latitude?: number | null;
  longitude?: number | null;
  event_timestamp: string;
  source: string;
  is_simulated: boolean;
  delay_minutes: number;
  description?: string | null;
}

export interface ShipmentTrackingSummary {
  shipment: Shipment;
  is_delayed: boolean;
  total_delay_minutes: number;
  latest_location?: string | null;
  contains_simulated_gps: boolean;
  events: TrackingEvent[];
}

export interface ShipmentMilestone {
  id: string;
  shipment_id: string;
  sequence_order: number;
  milestone_name: string;
  milestone_type: string;
  location_name?: string | null;
  planned_at?: string | null;
  actual_at?: string | null;
  status: string;
}

export interface ShipmentException {
  id: string;
  shipment_id: string;
  exception_type: string;
  severity: string;
  status: string;
  reported_at: string;
  resolved_at?: string | null;
  description: string;
  resolution_notes?: string | null;
}

export interface Transporter {
  id: string;
  code: string;
  name: string;
  service_modes: string;
  country: string;
  city?: string | null;
  base_rate_per_km: string;
  currency: string;
  on_time_pct: string;
  rating: string;
  status: string;
}

export interface Vehicle {
  id: string;
  registration_number: string;
  make: string;
  model: string;
  year: number;
  capacity_weight_kg: string;
  capacity_volume_cbm: string;
  odometer_km: number;
  status: string;
}

export interface Driver {
  id: string;
  employee_code: string;
  full_name: string;
  phone?: string | null;
  email?: string | null;
  license_number: string;
  license_class: string;
  license_expiry_date: string;
  availability_status: string;
  safety_score: string;
  on_time_rate: string;
  pii_redacted: boolean;
}

export interface FleetAssignment {
  id: string;
  vehicle_id: string;
  driver_id: string;
  shipment_id?: string | null;
  assigned_at: string;
  status: string;
}

export interface RouteStop {
  id: string;
  sequence_order: number;
  location_name: string;
  latitude: number;
  longitude: number;
  stop_type: string;
  demand_weight_kg: string;
  estimated_arrival_offset_min: number;
}

export interface RoutePlan {
  id: string;
  route_code: string;
  name: string;
  origin_name: string;
  origin_lat: number;
  origin_lng: number;
  destination_name: string;
  destination_lat: number;
  destination_lng: number;
  total_distance_km: string;
  estimated_duration_minutes: number;
  estimated_cost: string;
  currency: string;
  is_optimized: boolean;
  is_estimated_only: boolean;
  status: string;
  stops: RouteStop[];
}

export interface Delivery {
  id: string;
  delivery_number: string;
  shipment_id?: string | null;
  recipient_name: string;
  delivery_address: string;
  city?: string | null;
  scheduled_date: string;
  status: string;
  total_units: number;
  delivered_units: number;
  customer_notified_at?: string | null;
}

export interface FreightRate {
  id: string;
  rate_name: string;
  origin_region: string;
  destination_region: string;
  transport_mode: string;
  base_fee: string;
  rate_per_km: string;
  fuel_surcharge_pct: string;
  currency: string;
}

export interface FreightInvoice {
  id: string;
  invoice_number: string;
  invoice_date: string;
  due_date: string;
  estimated_amount: string;
  billed_amount: string;
  variance_amount: string;
  currency: string;
  audit_status: string;
  payment_reference?: string | null;
}

export interface LogisticsDashboard {
  analytics: {
    total_shipments: number;
    in_transit_shipments: number;
    delivered_shipments: number;
    delayed_shipments: number;
    on_time_delivery_pct: number;
    total_routes: number;
    optimized_routes: number;
    fleet_utilization_pct: number;
    total_freight_billed: string;
    total_transport_expenses: string;
  };
  active_deliveries: number;
  pending_deliveries: number;
  open_shipment_exceptions: number;
  open_delivery_exceptions: number;
  disputed_freight_invoices: number;
  expiring_driver_credentials: number;
  attention_alerts: {
    category: string;
    severity: string;
    title: string;
    reference_id: string;
  }[];
}
