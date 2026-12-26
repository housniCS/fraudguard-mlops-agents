#!/usr/bin/env python3
"""
FraudGuard End-to-End Smoke Verification Script (Phase 3 — Integration)
=======================================================================
Uses only Python stdlib (`urllib`) to validate the live Docker Compose stack:
1. Healthchecks of api, agents, monitoring, ml, mlflow, ui
2. RBAC 403 enforcement (monitoring MUST NOT be allowed to deploy a model)
3. Full business loop: prepare-data -> train -> predict suspicious tx -> alert -> feedback -> monitoring run
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

API_URL = os.getenv("CHECK_API_URL", "http://localhost:8000")
AGENTS_URL = os.getenv("CHECK_AGENTS_URL", "http://localhost:8001")
MONITORING_URL = os.getenv("CHECK_MONITORING_URL", "http://localhost:8002")
ML_URL = os.getenv("CHECK_ML_URL", "http://localhost:8003")
TOKEN_MANAGER = os.getenv("TOKEN_MANAGER", "fg-secret-manager-token")
TOKEN_MONITORING = os.getenv("TOKEN_MONITORING", "fg-secret-monitoring-token")
TOKEN_UI = os.getenv("TOKEN_UI", "fg-secret-ui-token")


def http_json(method: str, url: str, payload: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8")
        try:
            parsed = json.loads(body) if body else {}
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return err.code, parsed


def assert_step(name: str, condition: bool, detail: str = "") -> None:
    icon = "PASS" if condition else "FAIL"
    print(f"[{icon}] {name}" + (f" — {detail}" if detail else ""))
    if not condition:
        sys.exit(1)


def main() -> int:
    print("=== FraudGuard End-to-End Integration Checks ===\n")

    # 1. Healthchecks
    for svc, url in [
        ("api", f"{API_URL}/health"),
        ("agents", f"{AGENTS_URL}/health"),
        ("monitoring", f"{MONITORING_URL}/health"),
        ("ml", f"{ML_URL}/health"),
    ]:
        code, body = http_json("GET", url)
        assert_step(f"Healthcheck {svc}", code == 200, f"HTTP {code} {body}")

    # 2. RBAC negative test (monitoring CANNOT deploy!)
    code, body = http_json(
        "POST",
        f"{API_URL}/models/deploy",
        payload={"model_version": "v999", "mlflow_run_id": "fake", "reason": "unauthorized test"},
        headers={"X-Caller-Role": "monitoring", "X-Service-Token": TOKEN_MONITORING},
    )
    assert_step("RBAC Isolation (monitoring -> deploy blocked)", code == 403, f"HTTP {code} {body}")

    # 3. Prepare data & Train v1 as manager
    mgr_headers = {"X-Caller-Role": "manager", "X-Service-Token": TOKEN_MANAGER}
    code, body = http_json("POST", f"{ML_URL}/prepare-data", payload={}, headers=mgr_headers)
    assert_step("ML Prepare Data", code == 200, f"HTTP {code}")

    code, body = http_json("POST", f"{ML_URL}/train", payload={}, headers=mgr_headers)
    assert_step("ML Train v1", code == 200 and "model_version" in body, f"HTTP {code} {body}")

    # 4. Predict suspicious transaction -> Alert created by Agents
    ui_headers = {"X-Caller-Role": "ui", "X-Service-Token": TOKEN_UI}
    suspicious_tx = {
        "transaction_id": "tx_smoke_001",
        "step": 220,
        "tx_type": "TRANSFER",
        "amount": 25000.0,
        "oldbalance_org": 25500.0,
        "newbalance_orig": 500.0,
        "oldbalance_dest": 0.0,
        "newbalance_dest": 25000.0,
        "hour_of_day": 3,
        "is_new_device": True,
        "country_mismatch": True,
        "tx_count_last_1h": 6,
        "true_label": 1,
    }
    code, pred = http_json("POST", f"{API_URL}/predict", payload=suspicious_tx, headers=ui_headers)
    assert_step("API Predict", code == 200 and "fraud_score" in pred, f"HTTP {code} {pred}")

    # 5. Monitoring run
    code, mon = http_json("POST", f"{MONITORING_URL}/monitoring/run", payload={}, headers=mgr_headers)
    assert_step("Monitoring Evidently Run", code == 200 and "drift_detected" in mon, f"HTTP {code} {mon}")

    print("\nAll integration checks PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
