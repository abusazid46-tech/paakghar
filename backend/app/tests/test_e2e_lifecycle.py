"""End-to-End Lifecycle Tests: QR -> Order -> KDS -> Waiter -> Split Payment -> Inventory -> Analytics -> Super Admin."""
import hashlib
import hmac
import json
import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_complete_restaurant_lifecycle(client):
    # 1. Register Restaurant
    reg = await client.post(
        "/api/v1/auth/register-restaurant",
        json={
            "restaurant_name": "Majuli Heritage Kitchen",
            "brand_name_assamese": "মাজুলী",
            "owner_name": "Bikash Kalita",
            "email": "bikash@majulikitchen.in",
            "password": "Password@123",
            "plan_code": "ENTERPRISE",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    slug = reg.json()["tenant"]["slug"]
    branch_id = reg.json()["branch"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create Ingredients & Menu + Recipe
    chicken = (
        await client.post(
            "/api/v1/inventory/ingredients",
            json={
                "branch_id": branch_id,
                "name": "Chicken",
                "unit": "g",
                "opening_stock": 5000,
                "reorder_level": 1000,
                "cost_per_unit": 0.25,
            },
            headers=headers,
        )
    ).json()
    rice = (
        await client.post(
            "/api/v1/inventory/ingredients",
            json={
                "branch_id": branch_id,
                "name": "Basmati Rice",
                "unit": "g",
                "opening_stock": 5000,
                "reorder_level": 1000,
                "cost_per_unit": 0.12,
            },
            headers=headers,
        )
    ).json()

    stations = (await client.get(f"/api/v1/kitchen/stations?branch_id={branch_id}", headers=headers)).json()
    main_station_id = next(s["id"] for s in stations if s["code"] == "MAIN")

    cat = (
        await client.post(
            "/api/v1/menu/categories",
            json={"name": "Assamese & Biryani", "name_assamese": "বিৰিয়ানি"},
            headers=headers,
        )
    ).json()

    biryani = (
        await client.post(
            "/api/v1/menu/items",
            json={
                "category_id": cat["id"],
                "name": "Chicken Biryani",
                "dietary_type": "non_veg",
                "base_price": 300.00,
                "kitchen_station_id": main_station_id,
            },
            headers=headers,
        )
    ).json()

    chai = (
        await client.post(
            "/api/v1/menu/items",
            json={
                "category_id": cat["id"],
                "name": "Assam Masala Chai",
                "dietary_type": "veg",
                "base_price": 50.00,
                "kitchen_station_id": main_station_id,
            },
            headers=headers,
        )
    ).json()

    recipe_res = await client.post(
        "/api/v1/recipes",
        json={
            "menu_item_id": biryani["id"],
            "ingredients": [
                {"ingredient_id": chicken["id"], "quantity_required": 200},
                {"ingredient_id": rice["id"], "quantity_required": 150},
            ],
        },
        headers=headers,
    )
    assert recipe_res.status_code == 201

    # 3. Create Table T-01 with QR
    tbl = (
        await client.post(
            "/api/v1/tables",
            json={"branch_id": branch_id, "table_number": "T-01", "capacity": 4},
            headers=headers,
        )
    ).json()
    qr_token = tbl["qr_token"]

    # 4. Customer scans QR
    qr_res = await client.post("/api/v1/qr/resolve", json={"token": qr_token, "guest_count": 2})
    assert qr_res.status_code == 200
    session_token = qr_res.json()["session_token"]
    session_id = qr_res.json()["session_id"]

    # 5. Customer browses public menu
    pub_menu = await client.get(f"/api/v1/public/menu/{slug}")
    assert pub_menu.status_code == 200
    assert len(pub_menu.json()["categories"][0]["items"]) == 2

    # 6. Customer places QR order (2x Biryani) + idempotency replay check
    order_payload = {
        "session_token": session_token,
        "items": [{"menu_item_id": biryani["id"], "quantity": 2}],
        "idempotency_key": "qr-idem-001",
    }
    o1 = await client.post("/api/v1/public/orders", json=order_payload)
    assert o1.status_code == 201
    order1_id = o1.json()["id"]

    o1_replay = await client.post("/api/v1/public/orders", json=order_payload)
    assert o1_replay.status_code == 201
    assert o1_replay.json()["idempotent_replay"] is True

    # 7. Kitchen accepts and marks item READY
    tickets = (await client.get(f"/api/v1/kitchen/tickets?branch_id={branch_id}", headers=headers)).json()
    assert len(tickets) == 1
    ticket_id = tickets[0]["id"]
    ticket_item_id = tickets[0]["items"][0]["ticket_item_id"]

    acc = await client.post(f"/api/v1/kitchen/tickets/{ticket_id}/accept", headers=headers)
    assert acc.status_code == 200

    rdy = await client.patch(
        f"/api/v1/kitchen/tickets/{ticket_id}/items/{ticket_item_id}/status",
        json={"status": "READY"},
        headers=headers,
    )
    assert rdy.status_code == 200
    assert rdy.json()["order_status"] == "READY"

    # 8. Waiter sees notification & serves order
    notifs = (await client.get(f"/api/v1/waiters/notifications?branch_id={branch_id}", headers=headers)).json()
    assert any(n["event_type"] == "order.ready" for n in notifs)

    srv = await client.post(f"/api/v1/waiters/orders/{order1_id}/serve", headers=headers)
    assert srv.status_code == 200

    # 9. Customer places additional order (1x Chai)
    o2 = await client.post(
        "/api/v1/public/orders",
        json={"session_token": session_token, "items": [{"menu_item_id": chai["id"], "quantity": 1}]},
    )
    assert o2.status_code == 201

    # 10. Customer requests bill
    bill_req = await client.post(
        f"/api/v1/public/sessions/{session_token}/assistance",
        json={"request_type": "bill"},
    )
    assert bill_req.status_code == 200

    # 11. Generate consolidated GST Invoice (600 + 50 = 650 subtotal + 5% GST = 682.50)
    inv_res = await client.post(
        "/api/v1/invoices",
        json={"table_session_id": session_id},
        headers=headers,
    )
    assert inv_res.status_code == 201
    inv = inv_res.json()
    assert inv["subtotal"] == 650.0
    assert inv["grand_total"] == 682.5
    inv_id = inv["id"]

    # 12. Split Payment: 300 Cash + 382.50 UPI
    p1 = await client.post(
        "/api/v1/payments/create",
        json={"invoice_id": inv_id, "method": "cash", "amount": 300.0},
        headers=headers,
    )
    assert p1.status_code == 201
    assert p1.json()["invoice_status"] == "partially_paid"
    assert p1.json()["balance_due"] == 382.5

    p2 = await client.post(
        "/api/v1/payments/create",
        json={"invoice_id": inv_id, "method": "upi", "amount": 382.5},
        headers=headers,
    )
    assert p2.status_code == 201
    assert p2.json()["invoice_status"] == "paid"
    assert p2.json()["balance_due"] == 0.0

    # Verify table is now available again
    tables_after = (await client.get(f"/api/v1/tables?branch_id={branch_id}", headers=headers)).json()
    assert tables_after[0]["status"] == "available"

    # Verify Inventory deducted: 2x Biryani -> Chicken -400g (4600g), Rice -300g (4700g)
    ings = (await client.get(f"/api/v1/inventory/ingredients?branch_id={branch_id}", headers=headers)).json()
    chicken_after = next(i for i in ings if i["name"] == "Chicken")
    rice_after = next(i for i in ings if i["name"] == "Basmati Rice")
    assert chicken_after["current_stock"] == 4600.0
    assert rice_after["current_stock"] == 4700.0

    # 13. Analytics & AI Recommendations
    ov = (await client.get("/api/v1/analytics/overview", headers=headers)).json()
    assert ov["total_orders"] == 2
    assert ov["total_revenue"] == 682.5

    sales = (await client.get("/api/v1/analytics/sales", headers=headers)).json()
    assert sales["gross_sales"] == 650.0
    assert sales["actual_payments_received"] == 682.5

    csv_res = await client.get("/api/v1/analytics/sales/export", headers=headers)
    assert csv_res.status_code == 200
    assert "Invoice Number" in csv_res.text

    ai_res = await client.get("/api/v1/ai/recommendations", headers=headers)
    assert ai_res.status_code == 200

    # 14. Webhook HMAC signature verification & idempotency
    wh_body = json.dumps({"event_id": "evt_test_001", "status": "captured"}).encode("utf-8")
    sig = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"), wh_body, hashlib.sha256).hexdigest()
    wh_res = await client.post(
        "/api/v1/payments/webhook/razorpay",
        content=wh_body,
        headers={"x-razorpay-signature": sig, "Content-Type": "application/json"},
    )
    assert wh_res.status_code == 200
    assert wh_res.json()["status"] == "processed"

    wh_dup = await client.post(
        "/api/v1/payments/webhook/razorpay",
        content=wh_body,
        headers={"x-razorpay-signature": sig, "Content-Type": "application/json"},
    )
    assert wh_dup.status_code == 200
    assert wh_dup.json()["status"] == "already_processed"

    # 15. Super Admin Panel
    sa_login = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.SUPER_ADMIN_EMAIL, "password": settings.SUPER_ADMIN_PASSWORD},
    )
    assert sa_login.status_code == 200
    sa_headers = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}
    sa_ov = await client.get("/api/v1/admin/overview", headers=sa_headers)
    assert sa_ov.status_code == 200
    assert sa_ov.json()["total_tenants"] >= 1

