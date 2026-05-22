"""
smoke_test.py
-------------
End-to-end smoke test for the CCRTS API.

Usage:
    1. Start the backend in another shell:
         py -m uvicorn backend.main:app --reload
    2. Run this:
         py backend\\smoke_test.py
       Optional base URL override:
         py backend\\smoke_test.py http://localhost:8000

Prints a PASS / FAIL line for every check and exits non-zero on any failure.

Covers (positive + negative):
    - /health
    - /auth: register, login, /me, logout
    - /categories
    - /complaints: create, list, get, get-by-code, assign, status, resolve,
                   reopen, history, attachments (upload + list + download),
                   feedback, check-sla
    - /notifications: list, unread-count, mark-read
    - /dashboard: stats, agents
    - /search/complaints
    - Negative: missing 401, bad 422, role 403, not-found 404
"""
from __future__ import annotations

import io
import sys
from dataclasses import dataclass

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

# Demo credentials seeded by backend/seed.py
ADMIN = ("admin@ccrts.example.com", "password123")
SUPERVISOR = ("supervisor@ccrts.example.com", "password123")
AGENT = ("aman.agent@ccrts.example.com", "password123")
CUSTOMER = ("rahul@example.com", "password123")


@dataclass
class Result:
    passed: int = 0
    failed: int = 0
    failures: list[str] = None

    def __post_init__(self):
        self.failures = []

    def ok(self, name: str):
        print(f"  PASS  {name}")
        self.passed += 1

    def bad(self, name: str, msg: str):
        print(f"  FAIL  {name}  -- {msg}")
        self.failed += 1
        self.failures.append(name)


R = Result()


def hdr(label: str):
    print(f"\n=== {label} ===")


def assert_eq(name: str, got, want):
    if got == want:
        R.ok(f"{name} (={got!r})")
    else:
        R.bad(name, f"got {got!r}, want {want!r}")


def assert_status(name: str, resp, want: int):
    if resp.status_code == want:
        R.ok(f"{name} -> {resp.status_code}")
    else:
        body = ""
        try:
            body = resp.json()
        except Exception:
            body = resp.text[:200]
        R.bad(name, f"status={resp.status_code} body={body}")


def login(email: str, password: str) -> str:
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": password}, timeout=10)
    r.raise_for_status()
    return r.json()["token"]


def H(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    hdr("Health")
    r = requests.get(f"{BASE}/health", timeout=5)
    assert_status("GET /health", r, 200)
    assert_eq("health.status", r.json().get("status"), "ok")

    hdr("Auth")
    # Negative: bad email -> 422
    r = requests.post(f"{BASE}/auth/register", json={"name": "X", "email": "bad", "password": "abcdef"})
    assert_status("POST /auth/register bad email -> 422", r, 422)

    # Positive: login as each role
    t_admin = login(*ADMIN)
    t_super = login(*SUPERVISOR)
    t_agent = login(*AGENT)
    t_cust = login(*CUSTOMER)
    R.ok("login as admin / supervisor / agent / customer")

    # Missing token -> 401
    r = requests.get(f"{BASE}/complaints")
    assert_status("GET /complaints no token -> 401", r, 401)

    # /auth/me
    r = requests.get(f"{BASE}/auth/me", headers=H(t_cust))
    assert_status("GET /auth/me", r, 200)
    assert_eq("/auth/me.role", r.json()["role"], "customer")

    hdr("Categories")
    r = requests.get(f"{BASE}/categories", headers=H(t_cust))
    assert_status("GET /categories", r, 200)
    cats = r.json()
    if not cats:
        R.bad("categories non-empty", "no categories returned")
        return 1
    cat_id = cats[0]["id"]

    hdr("Complaint lifecycle")
    # Create as customer
    payload = {
        "subject": "Smoke test complaint",
        "description": "Created by smoke_test.py",
        "category_id": cat_id,
        "priority": "high",
    }
    r = requests.post(f"{BASE}/complaints", headers=H(t_cust), json=payload)
    assert_status("POST /complaints", r, 201)
    complaint = r.json()
    cid = complaint["id"]
    code = complaint["complaint_code"]

    # Validation: short subject -> 422
    r = requests.post(f"{BASE}/complaints", headers=H(t_cust), json={"subject": "x", "description": "y", "category_id": cat_id})
    assert_status("POST /complaints short subject -> 422", r, 422)

    # Get + get-by-code
    r = requests.get(f"{BASE}/complaints/{cid}", headers=H(t_cust))
    assert_status(f"GET /complaints/{cid}", r, 200)
    r = requests.get(f"{BASE}/complaints/code/{code}", headers=H(t_cust))
    assert_status(f"GET /complaints/code/{code}", r, 200)

    # 404 for non-existent
    r = requests.get(f"{BASE}/complaints/9999999", headers=H(t_admin))
    assert_status("GET /complaints/9999999 -> 404", r, 404)

    # Customer cannot assign -> 403
    r = requests.post(f"{BASE}/complaints/{cid}/assign", headers=H(t_cust), json={"agent_id": 3})
    assert_status("POST /complaints/{id}/assign as customer -> 403", r, 403)

    # Supervisor assigns to agent (id=3 by seed)
    r = requests.post(f"{BASE}/complaints/{cid}/assign", headers=H(t_super), json={"agent_id": 3})
    assert_status("POST /complaints/{id}/assign as supervisor", r, 200)

    # Agent moves to in_progress
    r = requests.post(f"{BASE}/complaints/{cid}/status", headers=H(t_agent),
                      json={"status": "in_progress", "note": "Investigating"})
    assert_status("POST /complaints/{id}/status in_progress", r, 200)

    # Illegal transition: closed -> open should 400
    r = requests.post(f"{BASE}/complaints/{cid}/status", headers=H(t_agent),
                      json={"status": "open"})
    assert_status("POST /complaints/{id}/status open -> 422 (validation)", r, 422)

    # Resolve
    r = requests.post(f"{BASE}/complaints/{cid}/resolve", headers=H(t_agent),
                      json={"resolution_notes": "Fixed via smoke test"})
    assert_status("POST /complaints/{id}/resolve", r, 200)
    assert_eq("status after resolve", r.json()["status"], "resolved")

    # Feedback
    r = requests.post(f"{BASE}/complaints/{cid}/feedback", headers=H(t_cust),
                      json={"rating": 5, "comments": "Smooth"})
    assert_status("POST /complaints/{id}/feedback", r, 201)
    # Out-of-range rating -> 422
    r = requests.post(f"{BASE}/complaints/{cid}/feedback", headers=H(t_cust),
                      json={"rating": 7})
    assert_status("POST /complaints/{id}/feedback rating=7 -> 422", r, 422)

    # Reopen
    r = requests.post(f"{BASE}/complaints/{cid}/reopen", headers=H(t_cust))
    assert_status("POST /complaints/{id}/reopen", r, 200)
    assert_eq("status after reopen", r.json()["status"], "in_progress")

    # History
    r = requests.get(f"{BASE}/complaints/{cid}/history", headers=H(t_cust))
    assert_status("GET /complaints/{id}/history", r, 200)
    if len(r.json()) < 3:
        R.bad("history has multiple events", f"got {len(r.json())} events")
    else:
        R.ok(f"history has {len(r.json())} events")

    hdr("Attachments")
    files = {"file": ("smoke.txt", io.BytesIO(b"hello smoke"), "text/plain")}
    r = requests.post(f"{BASE}/complaints/{cid}/attachments", headers=H(t_cust), files=files)
    assert_status("POST /complaints/{id}/attachments", r, 201)
    aid = r.json()["id"]

    r = requests.get(f"{BASE}/complaints/{cid}/attachments", headers=H(t_cust))
    assert_status("GET /complaints/{id}/attachments", r, 200)

    r = requests.get(f"{BASE}/complaints/{cid}/attachments/{aid}/download", headers=H(t_cust))
    assert_status("GET /complaints/{id}/attachments/{aid}/download", r, 200)
    if r.content != b"hello smoke":
        R.bad("attachment content", f"got {r.content!r}")
    else:
        R.ok("attachment content roundtrip")

    hdr("Search & list")
    r = requests.get(f"{BASE}/complaints?limit=5", headers=H(t_admin))
    assert_status("GET /complaints (admin)", r, 200)

    r = requests.get(f"{BASE}/search/complaints?q=smoke", headers=H(t_admin))
    assert_status("GET /search/complaints?q=smoke", r, 200)
    hits = r.json()
    if not any(c["id"] == cid for c in hits):
        R.bad("search hit", f"new complaint not returned (hits={len(hits)})")
    else:
        R.ok("search returns the new complaint")

    hdr("Notifications")
    r = requests.get(f"{BASE}/notifications/unread-count", headers=H(t_cust))
    assert_status("GET /notifications/unread-count", r, 200)
    r = requests.get(f"{BASE}/notifications?limit=5", headers=H(t_cust))
    assert_status("GET /notifications", r, 200)
    r = requests.post(f"{BASE}/notifications/mark-read", headers=H(t_cust), json={"ids": None})
    assert_status("POST /notifications/mark-read", r, 200)

    hdr("Dashboard")
    r = requests.get(f"{BASE}/dashboard/stats", headers=H(t_admin))
    assert_status("GET /dashboard/stats", r, 200)
    s = r.json()
    if s["total_complaints"] < 1:
        R.bad("dashboard total > 0", str(s["total_complaints"]))
    else:
        R.ok(f"dashboard total={s['total_complaints']}")

    r = requests.get(f"{BASE}/dashboard/agents", headers=H(t_super))
    assert_status("GET /dashboard/agents", r, 200)

    hdr("SLA check")
    r = requests.post(f"{BASE}/complaints/check-sla", headers=H(t_admin))
    assert_status("POST /complaints/check-sla", r, 200)

    hdr("Logout")
    r = requests.post(f"{BASE}/auth/logout", headers=H(t_cust))
    assert_status("POST /auth/logout", r, 204)
    # Old token should be invalid now
    r = requests.get(f"{BASE}/auth/me", headers=H(t_cust))
    assert_status("GET /auth/me after logout -> 401", r, 401)

    # ---------------------------------------------------------------
    print("\n" + "=" * 60)
    print(f"  PASSED: {R.passed}")
    print(f"  FAILED: {R.failed}")
    if R.failures:
        print("\n  Failures:")
        for f in R.failures:
            print(f"    - {f}")
    print("=" * 60)
    return 0 if R.failed == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except requests.ConnectionError:
        print(f"\nCould not connect to {BASE}. Is the backend running?")
        print("  py -m uvicorn backend.main:app --reload")
        sys.exit(2)
