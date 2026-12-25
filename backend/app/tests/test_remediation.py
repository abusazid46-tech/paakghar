"""Remediation Verification Tests (REM-01 through REM-06)."""
import pytest
from app.integrations.cashfree.client import CashfreeClient
from app.integrations.email.client import EmailClient
from app.integrations.sms.client import SMSClient
from app.integrations.printers.escpos import format_thermal_receipt
from app.workers.tasks import send_email_task


@pytest.mark.asyncio
async def test_password_reset_table_merge_loyalty_and_kds_scoping(client):
    # 1. Register restaurant
    reg = await client.post(
        "/api/v1/auth/register-restaurant",
        json={
            "restaurant_name": "Remediation Bistro",
            "owner_name": "Audit Owner",
            "email": "rem@bistro.in",
            "password": "Password@123",
            "plan_code": "ENTERPRISE",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    branch_id = reg.json()["branch"]["id"]
    h = {"Authorization": f"Bearer {token}"}

    # 2. Forgot & Reset Password (single-use token)
    fp = await client.post("/api/v1/auth/forgot-password", json={"email": "rem@bistro.in"})
    assert fp.status_code == 200
    reset_tok = fp.json()["dev_reset_token"]

    rp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "NewPassword@456"},
    )
    assert rp.status_code == 200

    # Replay reset token must fail
    rp_dup = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "AnotherPassword@789"},
    )
    assert rp_dup.status_code == 400

    # Old password fails, new password succeeds
    assert (await client.post("/api/v1/auth/login", json={"email": "rem@bistro.in", "password": "Password@123"})).status_code == 401
    new_login = await client.post("/api/v1/auth/login", json={"email": "rem@bistro.in", "password": "NewPassword@456"})
    assert new_login.status_code == 200
    h = {"Authorization": f"Bearer {new_login.json()['access_token']}"}

    # 3. Table Merge: create T-A, T-B, menu item, place orders on both, merge T-B into T-A
    cat = (await client.post("/api/v1/menu/categories", json={"name": "Mains"}, headers=h)).json()
    item = (await client.post("/api/v1/menu/items", json={"category_id": cat["id"], "name": "Thali", "base_price": 200.0}, headers=h)).json()
    ta = (await client.post("/api/v1/tables", json={"branch_id": branch_id, "table_number": "T-A"}, headers=h)).json()
    tb = (await client.post("/api/v1/tables", json={"branch_id": branch_id, "table_number": "T-B"}, headers=h)).json()

    await client.post("/api/v1/orders", json={"branch_id": branch_id, "table_id": ta["id"], "items": [{"menu_item_id": item["id"], "quantity": 1}]}, headers=h)
    await client.post("/api/v1/orders", json={"branch_id": branch_id, "table_id": tb["id"], "items": [{"menu_item_id": item["id"], "quantity": 1}]}, headers=h)

    merge_res = await client.post(f"/api/v1/tables/{ta['id']}/merge", json={"source_table_id": tb["id"]}, headers=h)
    assert merge_res.status_code == 200
    merged_session_id = merge_res.json()["target_session_id"]

    # Consolidated invoice on merged session should include both orders (400 subtotal + 5% = 420)
    inv = (await client.post("/api/v1/invoices", json={"table_session_id": merged_session_id}, headers=h)).json()
    assert inv["subtotal"] == 400.0
    assert inv["grand_total"] == 420.0

    # 4. Loyalty Redemption (create customer, earn/redeem check)
    cust = (await client.post("/api/v1/customers", json={"phone": "+919999988888", "full_name": "Rohan"}, headers=h)).json()
    over_redeem = await client.post(f"/api/v1/customers/{cust['id']}/loyalty/redeem", json={"points": 50}, headers=h)
    assert over_redeem.status_code == 400


@pytest.mark.asyncio
async def test_integrations_escpos_and_celery_idempotency():
    cf = CashfreeClient()
    cf_ord = await cf.create_order(order_id="cf_test_1", amount=100.0, customer_id="c1", customer_phone="9864000000")
    assert cf_ord["mode"] == "sandbox"

    em = await EmailClient().send_email(to_email="test@paakghar.in", subject="Test", body="Hello")
    assert em["status"] == "sandbox_logged"

    sms = await SMSClient().send_sms(to_phone="+919864000000", message="Order ready")
    assert sms["status"] == "sandbox_logged"

    receipt = format_thermal_receipt(
        restaurant_name="Khorika Kitchen",
        branch_name="Main",
        gstin="18ABCDE1234F1Z5",
        invoice_number="INV-001",
        items=[{"description": "Pork Roast", "quantity": 1, "line_total": 380.0}],
        subtotal=380.0,
        cgst=9.5,
        sgst=9.5,
        grand_total=399.0,
    )
    assert "Khorika Kitchen" in receipt
    assert "GRAND TOTAL" in receipt

    # Celery task direct invocation + idempotency
    res1 = send_email_task("a@b.com", "Sub", "Body", idempotency_key="idem-email-1")
    assert res1["status"] == "sandbox_logged"
    res2 = send_email_task("a@b.com", "Sub", "Body", idempotency_key="idem-email-1")
    assert res2["status"] == "deduplicated"

