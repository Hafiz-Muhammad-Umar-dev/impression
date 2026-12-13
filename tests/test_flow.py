import os; os.environ["DATABASE_URL"] = "sqlite:///./test.db"
import pytest
from fastapi.testclient import TestClient
from app import seed
from app.main import app
def test_checkout_flow():
    seed.run()
    with TestClient(app) as c:
        p = c.get("/api/products").json()["items"]; assert len(p) == 3
        d = c.get("/api/products/linen-wrap-dress").json(); v = d["variants"][0]["id"]
        sm = c.get("/api/shipping-methods?emirate=Dubai").json()[0]["id"]
        body = {"items": [{"variant_id": v, "quantity": 2}], "coupon": "WELCOME10", "emirate": "Dubai", "shipping_method_id": sm}
        q = c.post("/api/quote", json=body).json(); assert q["subtotal"] == 578.0 and q["discount"] == 57.8 and q["shipping"] == 0
        bad = c.post("/api/orders", json=body | {"email": "a@b.ae", "full_name": "Test User", "phone": "12345", "address": {"building": "1", "street": "s", "area": "a", "emirate": "Dubai"}})
        assert bad.status_code == 422
        ok = c.post("/api/orders", json=body | {"email": "a@b.ae", "full_name": "Test User", "phone": "050 123 4567", "address": {"building": "1", "street": "s", "area": "a", "emirate": "Dubai"}})
        assert ok.status_code == 201, ok.text
        assert c.get("/api/products/linen-wrap-dress").json()["variants"][0]["stock"] == 8
        over = c.post("/api/orders", json=body | {"items": [{"variant_id": v, "quantity": 9}], "coupon": None, "email": "a@b.ae", "full_name": "T U", "phone": "0501234567", "address": {"building": "1", "street": "s", "area": "a", "emirate": "Dubai"}})
        assert over.status_code == 409   
        t = c.post("/api/auth/login", json={"email": "admin@impressionfashion.ae", "password": "ChangeMe123!"}).json()["token"]
        dash = c.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {t}"}).json(); assert dash["total_orders"] == 1
        assert c.get("/api/admin/dashboard").status_code == 401

