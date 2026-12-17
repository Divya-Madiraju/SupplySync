"""Full Phase 3 End-to-End Logistics & Transportation workflow integration tests (PR #28)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_and_auth(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Global Supply Co",
            "organization_slug": "global-supply-co",
            "admin_full_name": "Ops Director",
            "admin_email": "ops@globalsupply.example",
            "admin_password": "Password123!",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_phase3_logistics_lifecycle_e2e(client: TestClient) -> None:
    """Exercise supplier -> PO -> shipment -> tracking -> fleet -> route -> delivery -> POD -> freight -> analytics."""
    headers = _register_and_auth(client)

    # 1. Create Supplier, Product, Warehouse, Purchase Order
    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": "SUP-E2E", "name": "Apex Manufacturing", "country": "United States"},
    )
    assert sup.status_code == 201, sup.text
    supplier_id = sup.json()["id"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": "SKU-E2E-100",
            "name": "Industrial Valve Assembly",
            "unit_of_measure": "unit",
            "standard_cost": "125.00",
        },
    )
    assert prod.status_code == 201, prod.text
    product_id = prod.json()["id"]

    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": "WH-CHI", "name": "Chicago Hub", "country": "United States"},
    )
    assert wh.status_code == 201, wh.text
    warehouse_id = wh.json()["id"]

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "po_number": "PO-E2E-1001",
            "supplier_id": supplier_id,
            "warehouse_id": warehouse_id,
            "order_date": "2026-12-17",
            "currency": "USD",
            "items": [
                {
                    "product_id": product_id,
                    "sku_snapshot": "SKU-E2E-100",
                    "description": "Industrial Valve Assembly",
                    "quantity_ordered": 20,
                    "unit_price": "120.00",
                }
            ],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]

    # 2. Register Transporter & Contract
    trn = client.post(
        "/api/v1/transportation/transporters",
        headers=headers,
        json={
            "code": "TRN-E2E",
            "name": "Summit Freight Carriers",
            "service_modes": "road,ftl",
            "base_rate_per_km": "2.10",
        },
    )
    assert trn.status_code == 201, trn.text
    transporter_id = trn.json()["id"]

    ctr = client.post(
        f"/api/v1/transportation/transporters/{transporter_id}/contracts",
        headers=headers,
        json={
            "contract_number": "CTR-E2E-01",
            "title": "Annual Midwest FTL Contract",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "committed_capacity_shipments": 200,
            "rate_per_km": "2.05",
        },
    )
    assert ctr.status_code == 201, ctr.text

    # 3. Vehicle, Driver, and Fleet Assignment
    veh = client.post(
        "/api/v1/fleet/vehicles",
        headers=headers,
        json={
            "transporter_id": transporter_id,
            "home_warehouse_id": warehouse_id,
            "registration_number": "IL-55019",
            "make": "Volvo",
            "model": "VNL 860",
            "year": 2025,
            "capacity_weight_kg": "20000",
            "capacity_volume_cbm": "72",
            "odometer_km": 15000,
        },
    )
    assert veh.status_code == 201, veh.text
    vehicle_id = veh.json()["id"]

    drv = client.post(
        "/api/v1/fleet/drivers",
        headers=headers,
        json={
            "transporter_id": transporter_id,
            "employee_code": "DRV-E2E-1",
            "full_name": "Marcus Vance",
            "phone": "555-0199",
            "email": "marcus@globalsupply.example",
            "license_number": "CDL-998811",
            "license_expiry_date": "2028-06-30",
        },
    )
    assert drv.status_code == 201, drv.text
    driver_id = drv.json()["id"]

    # 4. Shipment from PO -> Tracking Events (Simulated GPS + Milestone + Exception)
    shp = client.post(
        "/api/v1/shipments",
        headers=headers,
        json={
            "purchase_order_id": po_id,
            "origin_name": "Newark Port Terminal",
            "origin_lat": 40.7357,
            "origin_lng": -74.1724,
            "destination_name": "Chicago Hub",
            "destination_lat": 41.8781,
            "destination_lng": -87.6298,
            "carrier_name": "Summit Freight Carriers",
            "priority": "high",
            "items": [
                {
                    "product_id": product_id,
                    "sku_snapshot": "SKU-E2E-100",
                    "description": "Industrial Valve Assembly",
                    "quantity_shipped": 20,
                    "unit_weight_kg": "12.5",
                }
            ],
        },
    )
    assert shp.status_code == 201, shp.text
    shipment_id = shp.json()["id"]

    asn = client.post(
        "/api/v1/fleet/assignments",
        headers=headers,
        json={"vehicle_id": vehicle_id, "driver_id": driver_id, "shipment_id": shipment_id},
    )
    assert asn.status_code == 201, asn.text
    assignment_id = asn.json()["id"]

    ev_sim = client.post(
        f"/api/v1/shipments/{shipment_id}/simulate-gps",
        headers=headers,
        json={"progress_pct": 45.0, "location_name": "Cleveland Corridor Checkpoint", "delay_minutes": 35},
    )
    assert ev_sim.status_code == 201, ev_sim.text
    assert ev_sim.json()["is_simulated"] is True

    track = client.get(f"/api/v1/shipments/{shipment_id}/tracking", headers=headers)
    assert track.status_code == 200, track.text
    assert track.json()["contains_simulated_gps"] is True
    assert track.json()["is_delayed"] is True

    ms = client.post(
        f"/api/v1/shipments/{shipment_id}/milestones",
        headers=headers,
        json={"sequence_order": 1, "milestone_name": "Origin Dispatch", "milestone_type": "pickup"},
    )
    assert ms.status_code == 201, ms.text

    # 5. Plan and Optimize Multi-Stop Route (Explicitly Estimated Non-Live Traffic)
    rt = client.post(
        "/api/v1/routes",
        headers=headers,
        json={
            "route_code": "RT-E2E-MW",
            "name": "Newark-Chicago Corridor",
            "vehicle_id": vehicle_id,
            "origin_name": "Newark",
            "origin_lat": 40.7357,
            "origin_lng": -74.1724,
            "destination_name": "Chicago",
            "destination_lat": 41.8781,
            "destination_lng": -87.6298,
            "stops": [
                {"location_name": "Toledo", "latitude": 41.6528, "longitude": -83.5379},
                {"location_name": "Pittsburgh", "latitude": 40.4406, "longitude": -79.9959},
                {"location_name": "Cleveland", "latitude": 41.4993, "longitude": -81.6944},
            ],
        },
    )
    assert rt.status_code == 201, rt.text
    route_id = rt.json()["id"]
    assert rt.json()["is_estimated_only"] is True

    opt = client.post(f"/api/v1/routes/{route_id}/optimize", headers=headers)
    assert opt.status_code == 200, opt.text
    assert opt.json()["route"]["is_optimized"] is True

    # 6. Delivery Scheduling, Assignment, Proof of Delivery (Syncs Shipment Status -> delivered)
    delivery = client.post(
        "/api/v1/deliveries",
        headers=headers,
        json={
            "shipment_id": shipment_id,
            "route_id": route_id,
            "recipient_name": "Chicago Hub Dock B",
            "delivery_address": "1200 W Fulton St",
            "city": "Chicago",
            "scheduled_date": "2026-12-20",
            "total_units": 20,
        },
    )
    assert delivery.status_code == 201, delivery.text
    delivery_id = delivery.json()["id"]

    del_assign = client.post(
        f"/api/v1/deliveries/{delivery_id}/assign",
        headers=headers,
        json={"driver_id": driver_id, "vehicle_id": vehicle_id},
    )
    assert del_assign.status_code == 200, del_assign.text

    pod = client.post(
        f"/api/v1/deliveries/{delivery_id}/pod",
        headers=headers,
        json={
            "signed_by_name": "R. Patel",
            "delivered_units": 20,
            "condition_status": "intact",
        },
    )
    assert pod.status_code == 201, pod.text

    shp_after = client.get(f"/api/v1/shipments/{shipment_id}", headers=headers)
    assert shp_after.json()["status"] == "delivered"

    # Release fleet assignment
    rel = client.post(f"/api/v1/fleet/assignments/{assignment_id}/complete", headers=headers)
    assert rel.status_code == 200, rel.text

    # 7. Freight Rate, Estimate, and Invoice Audit + Payment
    fr_rate = client.post(
        "/api/v1/freight/rates",
        headers=headers,
        json={
            "transporter_id": transporter_id,
            "rate_name": "Midwest Contract FTL",
            "origin_region": "US-East",
            "destination_region": "US-Midwest",
            "base_fee": "100.00",
            "rate_per_km": "2.05",
            "fuel_surcharge_pct": "10.0",
        },
    )
    assert fr_rate.status_code == 201, fr_rate.text
    rate_id = fr_rate.json()["id"]

    est = client.post(
        "/api/v1/freight/estimate",
        headers=headers,
        json={"freight_rate_id": rate_id, "distance_km": "1000", "toll_amount": "50"},
    )
    assert est.status_code == 200, est.text
    est_total = est.json()["estimated_total_cost"]

    inv = client.post(
        "/api/v1/freight/invoices",
        headers=headers,
        json={
            "invoice_number": "FRT-E2E-1001",
            "transporter_id": transporter_id,
            "shipment_id": shipment_id,
            "invoice_date": "2026-12-20",
            "due_date": "2027-01-19",
            "estimated_amount": est_total,
            "billed_amount": est_total,
        },
    )
    assert inv.status_code == 201, inv.text
    assert inv.json()["audit_status"] == "approved"

    pay = client.post(
        f"/api/v1/freight/invoices/{inv.json()['id']}/pay",
        headers=headers,
        json={"payment_reference": "WIRE-E2E-99"},
    )
    assert pay.status_code == 200, pay.text
    assert pay.json()["audit_status"] == "paid"

    # 8. Verify Logistics Analytics & Executive Dashboard Aggregation
    dash = client.get("/api/v1/logistics/dashboard", headers=headers)
    assert dash.status_code == 200, dash.text
    body = dash.json()
    assert body["analytics"]["total_shipments"] == 1
    assert body["analytics"]["delivered_shipments"] == 1
    assert body["analytics"]["optimized_routes"] == 1
