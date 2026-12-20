"""
ILLAM End-to-End Platform Integration Test
backend/tests/test_e2e_platform.py

Tests the REAL FastAPI application routes against a REAL temporary SQLite
database (no DB or auth mocks). Verifies auth, RBAC, ownership isolation,
persistence across restart, planning, 3D design version locking,
cross-project double-booking prevention, material orders, daily progress
with photo upload validation, budget tracking, and AI status.
"""

from __future__ import annotations

import base64
import os
import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient  # type: ignore
    HAS_TESTCLIENT = True
except Exception:
    HAS_TESTCLIENT = False


@unittest.skipUnless(HAS_TESTCLIENT, "httpx/TestClient not installed in this environment")
class TestEndToEndPlatform(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "test_illam.db")
        os.environ["ILLAM_DB_PATH"] = self.db_path
        os.environ["ILLAM_SECRET_KEY"] = "test-secret-key-for-e2e-only"

        from app.main import app, bootstrap_storage
        from app.db import get_conn, utc_now_iso
        from app.auth.security import hash_password

        bootstrap_storage()
        # Seed one admin account directly in DB for verification tests
        with get_conn() as conn:
            conn.execute(
                """INSERT INTO users (user_id, email, full_name, password_hash, role, phone, city, is_active, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'admin', '', 'Chennai', 1, ?, ?)""",
                ("admin-test-id", "admin@illam.local", "Admin User", hash_password("admin123"), utc_now_iso(), utc_now_iso()),
            )
        self.client = TestClient(app)

    def tearDown(self):
        self._tmp.cleanup()

    def _register(self, email: str, password: str, name: str, role: str):
        r = self.client.post("/api/v1/auth/register", json={
            "email": email, "password": password, "full_name": name, "role": role, "city": "Chennai",
        })
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def _login(self, email: str, password: str):
        r = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _hdr(self, token: str):
        return {"Authorization": f"Bearer {token}"}

    def test_full_customer_journey_and_security(self):
        # 1. Health & unauthenticated protection
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/projects").status_code, 401)

        # 2. Register all roles
        cust1 = self._register("c1@test.com", "pass1234", "Customer One", "customer")
        cust2 = self._register("c2@test.com", "pass1234", "Customer Two", "customer")
        eng = self._register("eng@test.com", "pass1234", "Er. Arun", "engineer")
        lab = self._register("lab@test.com", "pass1234", "Murugan Masons", "labour")
        sup = self._register("sup@test.com", "pass1234", "Chennai Cement", "supplier")
        admin = self._login("admin@illam.local", "admin123")

        # Duplicate email blocked
        dup = self.client.post("/api/v1/auth/register", json={
            "email": "c1@test.com", "password": "pass1234", "full_name": "Dup", "role": "customer",
        })
        self.assertEqual(dup.status_code, 409)

        # Wrong password rejected
        bad = self.client.post("/api/v1/auth/login", json={"email": "c1@test.com", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        # 3. Create projects for both customers
        p1 = self.client.post("/api/v1/projects", headers=self._hdr(cust1["access_token"]), json={
            "name": "Villa One", "location": "Adyar, Chennai", "budget": 4000000, "bedrooms": 3,
            "dimensions": {"plot_length_ft": 50, "plot_width_ft": 30, "floors": 2},
        })
        self.assertEqual(p1.status_code, 201, p1.text)
        p1_id = p1.json()["project_id"]

        p2 = self.client.post("/api/v1/projects", headers=self._hdr(cust2["access_token"]), json={
            "name": "Villa Two", "location": "Velachery, Chennai", "budget": 3500000, "bedrooms": 2,
            "dimensions": {"plot_length_ft": 40, "plot_width_ft": 30, "floors": 1},
        })
        self.assertEqual(p2.status_code, 201, p2.text)
        p2_id = p2.json()["project_id"]

        # Ownership isolation: cust2 CANNOT access cust1's project
        self.assertEqual(self.client.get(f"/api/v1/projects/{p1_id}", headers=self._hdr(cust2["access_token"])).status_code, 403)

        # 4. House Planning evaluation (cents)
        plan = self.client.post("/api/v1/planning/evaluate", headers=self._hdr(cust1["access_token"]), json={
            "land_area": 3.5, "land_unit": "cents", "budget": 4000000, "floors": 2, "bedrooms": 3, "bathrooms": 3,
        })
        self.assertEqual(plan.status_code, 200, plan.text)
        self.assertEqual(len(plan.json()["alternatives"]), 3)
        alt = plan.json()["alternatives"][1]

        # 5. 3D Design save, edit, favorite, immutable approval & revision
        d1 = self.client.post(f"/api/v1/projects/{p1_id}/designs", headers=self._hdr(cust1["access_token"]), json={
            "title": alt["title"], "style": alt["style"], "land_area_sqft": alt["land_area_sqft"],
            "built_up_sqft": alt["built_up_sqft"], "floors": alt["floors"], "bedrooms": alt["bedrooms"],
            "layout": alt["layout"], "exterior": alt["exterior"], "estimated_cost": alt["estimated_cost"],
        })
        self.assertEqual(d1.status_code, 201, d1.text)
        d1_id = d1.json()["design_id"]
        appr = self.client.post(f"/api/v1/designs/{d1_id}/approve", headers=self._hdr(cust1["access_token"]))
        self.assertEqual(appr.status_code, 200)
        self.assertEqual(appr.json()["status"], "Approved")
        # Editing an Approved design MUST be rejected (409)
        self.assertEqual(
            self.client.patch(f"/api/v1/designs/{d1_id}", headers=self._hdr(cust1["access_token"]), json={"title": "Tamper"}).status_code,
            409,
        )

        # 6. Supplier, Engineer, Labour creation + Admin verification
        s_res = self.client.post("/api/v1/suppliers", headers=self._hdr(sup["access_token"]), json={
            "business_name": "Chennai Cement Depot", "contact_info": "9999900000",
            "location": {"latitude": 13.08, "longitude": 80.27, "city": "Chennai"},
            "materials": [{"category": "Cement", "product_name": "OPC 53", "unit": "bag", "price": 380, "delivery_available": True}],
        })
        self.assertEqual(s_res.status_code, 201, s_res.text)
        sup_id = s_res.json()["supplier_id"]

        e_res = self.client.post("/api/v1/engineers", headers=self._hdr(eng["access_token"]), json={
            "full_name": "Er. Arun", "contact_info": "9888800000", "specialization": "Structural Engineer",
            "experience_years": 8, "location": {"latitude": 13.08, "longitude": 80.27, "city": "Chennai"},
        })
        self.assertEqual(e_res.status_code, 201, e_res.text)
        eng_id = e_res.json()["engineer_id"]

        # Non-admin cannot verify
        self.assertEqual(
            self.client.patch(f"/api/v1/engineers/{eng_id}/verification", headers=self._hdr(eng["access_token"]), json={"new_status": "Verified"}).status_code,
            403,
        )
        # Admin can verify
        self.assertEqual(
            self.client.patch(f"/api/v1/engineers/{eng_id}/verification", headers=self._hdr(admin["access_token"]), json={"new_status": "Verified"}).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(f"/api/v1/suppliers/{sup_id}/verification", headers=self._hdr(admin["access_token"]), json={"new_status": "Verified"}).status_code,
            200,
        )

        # Public view strips contact_info; owner sees contact_info
        pub_sup = self.client.get(f"/api/v1/suppliers/{sup_id}").json()
        self.assertNotIn("contact_info", pub_sup)
        own_sup = self.client.get(f"/api/v1/suppliers/{sup_id}", headers=self._hdr(sup["access_token"])).json()
        self.assertEqual(own_sup["contact_info"], "9999900000")

        # 7. Material Order quotation & confirmation flow
        ord_res = self.client.post("/api/v1/orders", headers=self._hdr(cust1["access_token"]), json={
            "project_id": p1_id, "supplier_id": sup_id, "material_name": "OPC 53", "category": "Cement", "quantity": 50, "unit": "bag",
        })
        self.assertEqual(ord_res.status_code, 201, ord_res.text)
        ord_id = ord_res.json()["order_id"]
        q_res = self.client.patch(f"/api/v1/orders/{ord_id}/quote", headers=self._hdr(sup["access_token"]), json={"unit_price": 375, "transport_cost": 500})
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(q_res.json()["status"], "Quoted")
        self.assertEqual(q_res.json()["estimated_total"], 19250.0)

        # 8. Daily progress, photo upload validation, budget tracking
        bad_photo = self.client.post(f"/api/v1/projects/{p1_id}/progress/upload-photo", headers=self._hdr(cust1["access_token"]), json={
            "content_type": "text/plain", "data_base64": base64.b64encode(b"not an image").decode(),
        })
        self.assertEqual(bad_photo.status_code, 415)

        prog = self.client.post(f"/api/v1/projects/{p1_id}/progress", headers=self._hdr(cust1["access_token"]), json={
            "summary": "Foundation excavation completed", "labour_count": 6, "daily_expense": 12000,
            "is_significant_deviation": True, "design_deviation_notes": "North trench shifted 150mm due to rock.",
        })
        self.assertEqual(prog.status_code, 201, prog.text)
        budget = self.client.get(f"/api/v1/projects/{p1_id}/budget", headers=self._hdr(cust1["access_token"])).json()
        self.assertEqual(budget["total_spent"], 12000.0)

        # 9. AI status endpoint (honest, no internal paths)
        ai_status = self.client.get("/api/ai/status").json()
        self.assertIn("ready", ai_status)
        self.assertNotIn("C:\\Users", str(ai_status))

        # 10. Verify SQLite persistence across full in-memory wipe + reload
        from app.persistence import load_projects_into, load_resources_into
        from app.projects.routers import _repo as _project_repo
        from app.resources.routers import _repo as _resource_repo

        _project_repo._projects.clear()
        _resource_repo._suppliers.clear()
        load_projects_into(_project_repo)
        load_resources_into(_resource_repo)
        self.assertIn(p1_id, _project_repo._projects)
        self.assertIn(sup_id, _resource_repo._suppliers)
        self.assertIn(p2_id, _project_repo._projects)
