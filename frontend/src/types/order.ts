export interface CustomerOrderItem {
  id: string;
  customer_order_id: string;
  product_id: string;
  inventory_item_id: string | null;
  sku_snapshot: string;
  description: string;
  quantity_ordered: number;
  quantity_allocated: number;
  quantity_fulfilled: number;
  unit_price: string;
  line_total: string;
}

export interface CustomerOrder {
  id: string;
  organization_id: string;
  order_number: string;
  customer_name: string;
  customer_email: string | null;
  destination_city: string | null;
  destination_country: string;
  warehouse_id: string;
  linked_shipment_id: string | null;
  priority: string;
  status: string;
  order_date: string;
  requested_delivery_date: string | null;
  currency: string;
  total_amount: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  items: CustomerOrderItem[];
}

export interface OrderAnalytics {
  total_orders: number;
  draft_orders: number;
  confirmed_orders: number;
  allocated_orders: number;
  partially_fulfilled_orders: number;
  fulfilled_orders: number;
  cancelled_orders: number;
  total_order_value: string;
  fulfilled_order_value: string;
  avg_order_value: string;
  allocation_rate_pct: number;
  fulfillment_rate_pct: number;
}
