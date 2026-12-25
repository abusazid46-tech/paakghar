"""Phase 1 Foundation Tests: Onboarding, Auth, RBAC, Branch Limits, Cross-Tenant Isolation."""
import pytest


@pytest.mark.asyncio
async def test_health_endpoints(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    res_v1 = await client.get("/api/v1/health")
    assert res_v1.status_code == 200
    assert res_v1.json()["service"] == "paakghar-api"


@pytest.mark.asyncio
async def test_restaurant_onboarding_auth_and_tenant_isolation(client):
    # 1. Register Restaurant A (Starter plan: max 1 branch)
    reg_a = await client.post(
        "/api/v1/auth/register-restaurant",
        json={
            "restaurant_name": "Khorikaa Kitchen",
            "brand_name_assamese": "খৰিকা",
            "owner_name": "Pranjal Bora",
            "email": "pranjal@khorikaa.in",
            "phone": "+919864011111",
            "password": "Password@123",
            "branch_name": "GS Road Flagship",
            "plan_code": "STARTER",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    data_a = reg_a.json()
    token_a = data_a["access_token"]
    refresh_a = data_a["refresh_token"]
    branch_a_id = data_a["branch"]["id"]

    # 2. Register Restaurant B (Professional plan: max 3 branches)
    reg_b = await client.post(
        "/api/v1/auth/register-restaurant",
        json={
            "restaurant_name": "Brahmaputra Spice",
            "owner_name": "Ananya Das",
            "email": "ananya@brahmaputraspice.in",
            "password": "Password@123",
            "branch_name": "Uzan Bazar",
            "plan_code": "PROFESSIONAL",
        },
    )
    assert reg_b.status_code == 201, reg_b.text
    data_b = reg_b.json()
    token_b = data_b["access_token"]
    branch_b_id = data_b["branch"]["id"]

    # 3. Verify /auth/me returns only own tenant
    me_a = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    assert me_a.status_code == 200
    assert me_a.json()["tenant"]["name"] == "Khorikaa Kitchen"
    assert len(me_a.json()["branches"]) == 1

    # 4. Cross-tenant isolation: Tenant A cannot update Tenant B's branch
    cross_patch = await client.patch(
        f"/api/v1/branches/{branch_b_id}",
        json={"name": "Hacked Branch"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert cross_patch.status_code == 404

    # 5. Tenant A Starter plan enforces max_branches = 1
    limit_res = await client.post(
        "/api/v1/branches",
        json={"name": "Second Branch", "code": "SEC"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert limit_res.status_code == 403
    assert "Branch limit" in limit_res.json()["detail"]

    # 6. Tenant B Professional plan allows creating a second branch
    b2_res = await client.post(
        "/api/v1/branches",
        json={"name": "Zoo Road", "code": "ZOO"},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert b2_res.status_code == 201

    # 7. Tenant A creates a waiter user with restricted permissions
    waiter_res = await client.post(
        "/api/v1/users",
        json={
            "full_name": "Raju Waiter",
            "email": "raju@khorikaa.in",
            "password": "Password@123",
            "role_code": "waiter",
            "branch_ids": [branch_a_id],
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert waiter_res.status_code == 201

    # 8. Waiter logs in and is blocked from creating branches (RBAC)
    waiter_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "raju@khorikaa.in", "password": "Password@123"},
    )
    assert waiter_login.status_code == 200
    waiter_token = waiter_login.json()["access_token"]

    waiter_branch_attempt = await client.post(
        "/api/v1/branches",
        json={"name": "Illegal", "code": "ILL"},
        headers={"Authorization": f"Bearer {waiter_token}"},
    )
    assert waiter_branch_attempt.status_code == 403

    # 9. Refresh token rotation & logout
    ref_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert ref_res.status_code == 200
    new_refresh = ref_res.json()["refresh_token"]

    # Old refresh token is now revoked
    old_ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert old_ref.status_code == 401

    out_res = await client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
    assert out_res.status_code == 200

