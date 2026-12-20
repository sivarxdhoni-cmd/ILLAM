"""Live HTTP end-to-end verification script (uses stdlib urllib, no httpx needed)."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


def main():
    tmp = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmp.name, "e2e.db")
    env = os.environ.copy()
    env["ILLAM_DB_PATH"] = db_path
    env["ILLAM_SECRET_KEY"] = "e2e-secret-test"
    env["PYTHONPATH"] = "backend"

    def start_server():
        return subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8017"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def wait_up():
        for _ in range(50):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8017/health", timeout=1) as r:
                    if r.status == 200:
                        return
            except Exception:
                time.sleep(0.15)
        raise RuntimeError("Server failed to start")

    def call(method, path, body=None, token=None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"http://127.0.0.1:8017{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read().decode()
                return r.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            return e.code, (json.loads(raw) if raw else None)

    proc = start_server()
    try:
        wait_up()
        # 1. Health & auth enforcement
        assert call("GET", "/health")[0] == 200
        assert call("GET", "/api/v1/projects")[0] == 401

        # 2. Register roles
        st, c1 = call("POST", "/api/v1/auth/register", {"email": "c1@test.com", "password": "pass1234", "full_name": "C1", "role": "customer"})
        assert st == 201, c1
        st, c2 = call("POST", "/api/v1/auth/register", {"email": "c2@test.com", "password": "pass1234", "full_name": "C2", "role": "customer"})
        assert st == 201, c2
        st, sup = call("POST", "/api/v1/auth/register", {"email": "sup@test.com", "password": "pass1234", "full_name": "Sup", "role": "supplier"})
        assert st == 201, sup
        assert call("POST", "/api/v1/auth/register", {"email": "c1@test.com", "password": "pass1234", "full_name": "Dup", "role": "customer"})[0] == 409
        assert call("POST", "/api/v1/auth/login", {"email": "c1@test.com", "password": "wrong"})[0] == 401
        t1, t2, ts = c1["access_token"], c2["access_token"], sup["access_token"]

        # 3. Project creation + ownership isolation
        st, p1 = call(
            "POST",
            "/api/v1/projects",
            {"name": "Villa 1", "location": "Adyar", "budget": 4000000, "bedrooms": 3, "dimensions": {"plot_length_ft": 50, "plot_width_ft": 30, "floors": 2}},
            t1,
        )
        assert st == 201, p1
        p1_id = p1["project_id"]
        assert call("GET", f"/api/v1/projects/{p1_id}", token=t2)[0] == 403

        # 4. Planning evaluate (cents)
        st, plan = call("POST", "/api/v1/planning/evaluate", {"land_area": 3.5, "land_unit": "cents", "budget": 4000000, "floors": 2, "bedrooms": 3, "bathrooms": 3}, t1)
        assert st == 200 and len(plan["alternatives"]) == 3, plan
        alt = plan["alternatives"][1]

        # 5. Design create + immutable approve
        st, d1 = call(
            "POST",
            f"/api/v1/projects/{p1_id}/designs",
            {
                "title": alt["title"],
                "style": alt["style"],
                "land_area_sqft": alt["land_area_sqft"],
                "built_up_sqft": alt["built_up_sqft"],
                "floors": alt["floors"],
                "bedrooms": alt["bedrooms"],
                "layout": alt["layout"],
                "exterior": alt["exterior"],
                "estimated_cost": alt["estimated_cost"],
            },
            t1,
        )
        assert st == 201, d1
        d1_id = d1["design_id"]
        st, appr = call("POST", f"/api/v1/designs/{d1_id}/approve", token=t1)
        assert st == 200 and appr["status"] == "Approved", appr
        assert call("PATCH", f"/api/v1/designs/{d1_id}", {"title": "Edit"}, t1)[0] == 409

        # 6. Supplier create + public privacy + self-verify blocked
        st, s1 = call(
            "POST",
            "/api/v1/suppliers",
            {
                "business_name": "Cement Hub",
                "contact_info": "9999900000",
                "location": {"latitude": 13.08, "longitude": 80.27, "city": "Chennai"},
                "materials": [{"category": "Cement", "product_name": "OPC 53", "unit": "bag", "price": 380, "delivery_available": True}],
            },
            ts,
        )
        assert st == 201, s1
        sup_id = s1["supplier_id"]
        st, pub_s = call("GET", f"/api/v1/suppliers/{sup_id}")
        assert st == 200 and "contact_info" not in pub_s, pub_s
        st, own_s = call("GET", f"/api/v1/suppliers/{sup_id}", token=ts)
        assert st == 200 and own_s["contact_info"] == "9999900000", own_s
        assert call("PATCH", f"/api/v1/suppliers/{sup_id}/verification", {"new_status": "Verified"}, ts)[0] == 403

        # 7. Orders quote flow
        st, o1 = call(
            "POST",
            "/api/v1/orders",
            {"project_id": p1_id, "supplier_id": sup_id, "material_name": "OPC 53", "category": "Cement", "quantity": 50, "unit": "bag"},
            t1,
        )
        assert st == 201, o1
        oid = o1["order_id"]
        st, q1 = call("PATCH", f"/api/v1/orders/{oid}/quote", {"unit_price": 375, "transport_cost": 500}, ts)
        assert st == 200 and q1["estimated_total"] == 19250.0, q1

        # 8. Progress + upload validation + budget
        assert (
            call("POST", f"/api/v1/projects/{p1_id}/progress/upload-photo", {"content_type": "text/plain", "data_base64": base64.b64encode(b"x").decode()}, t1)[0]
            == 415
        )
        st, pr = call(
            "POST",
            f"/api/v1/projects/{p1_id}/progress",
            {"summary": "Foundation done", "labour_count": 6, "daily_expense": 12000, "is_significant_deviation": True},
            t1,
        )
        assert st == 201, pr
        st, bud = call("GET", f"/api/v1/projects/{p1_id}/budget", token=t1)
        assert st == 200 and bud["total_spent"] == 12000.0, bud

        # 9. AI status check (no path leak)
        st, ai_st = call("GET", "/api/ai/status")
        assert st == 200 and "C:\\" not in str(ai_st), ai_st

        print("PASS 1-9: All live HTTP API workflows passed!")
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    # 10. Restart server & verify SQLite persistence!
    proc2 = start_server()
    try:
        wait_up()
        st, login_r = call("POST", "/api/v1/auth/login", {"email": "c1@test.com", "password": "pass1234"})
        assert st == 200, login_r
        tok = login_r["access_token"]
        st, plist = call("GET", "/api/v1/projects", token=tok)
        assert st == 200 and len(plist) == 1 and plist[0]["name"] == "Villa 1", plist
        pid = plist[0]["project_id"]
        st, dlist = call("GET", f"/api/v1/projects/{pid}/designs", token=tok)
        assert st == 200 and len(dlist) == 1 and dlist[0]["status"] == "Approved", dlist
        print("PASS 10: SQLite persistence across full server restart verified!")
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)
        tmp.cleanup()


if __name__ == "__main__":
    main()
