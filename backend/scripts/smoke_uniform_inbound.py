#!/usr/bin/env python3
"""
本机自检：健康检查 → dev-login → bootstrap-me → 工衣入库一条。
用法（在 backend 目录、已激活 .venv）:
  python scripts/smoke_uniform_inbound.py

依赖：后端已监听 8001；.env 中 ENVIRONMENT=development（bootstrap-me 需要）。
"""
from __future__ import annotations

import sys

import httpx

BASE = "http://127.0.0.1:8001/api/v1"


def main() -> None:
    with httpx.Client(timeout=30.0) as c:
        r = c.get(f"{BASE}/health")
        r.raise_for_status()
        j = r.json()
        assert j.get("success"), j
        print("[1] health OK")

        r = c.post(f"{BASE}/auth/dev-login", json={"username": "smoke_uniform_inbound"})
        r.raise_for_status()
        j = r.json()
        if not j.get("success"):
            print("[2] dev-login failed:", j)
            sys.exit(1)
        token = j["data"]["token"]
        print("[2] dev-login OK")

        h = {"Authorization": f"Bearer {token}"}
        r = c.post(f"{BASE}/admin/roles/bootstrap-me", headers=h)
        r.raise_for_status()
        j = r.json()
        if not j.get("success"):
            print("[3] bootstrap-me failed (需要 ENVIRONMENT=development):", j)
            sys.exit(1)
        print("[3] bootstrap-me OK")

        payload = {
            "inbound_date": "2026-03-30T12:00:00",
            "lines": [{"gender": "male", "size": 42, "style": "short", "quantity": 1}],
        }
        r = c.post(f"{BASE}/uniform/inbound", headers=h, json=payload)
        print("[4] POST /uniform/inbound ->", r.status_code)
        if r.status_code != 200:
            print(r.text[:800])
            sys.exit(1)
        j = r.json()
        if not j.get("success"):
            print("[4] business fail:", j)
            sys.exit(1)
        print("[4] uniform inbound OK, lines:", len(j.get("data") or []))


if __name__ == "__main__":
    main()
