"""Üç demo senaryosunu Airflow REST API ile tetikler (sadece standart kütüphane).

    python scripts/run_scenarios.py            # üç senaryoyu tetikle
    python scripts/run_scenarios.py --status   # durumları göster

Senaryolar:
  1_pii_ham_veri   -> veri kapısında durur (TCKN, IBAN, e-posta, telefon, ad soyad)
  2_yas_ozellikli  -> model kapısında durur (yaş grupları arası parity gap eşiği aşıyor)
  3_temiz_veri     -> iki kapıdan geçer, insan onayı bekler (Airflow'da "Gerekli işlem")
"""
import json
import sys
import urllib.request

BASE = "http://localhost:8080"
USER, PASSWORD = "admin", "admin"
SCENARIOS = {"1_pii_ham_veri": "with_pii", "2_yas_ozellikli": "clean_with_age", "3_temiz_veri": "clean"}


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"{}")


def main():
    token = call("POST", "/auth/token", {"username": USER, "password": PASSWORD})["access_token"]
    if "--status" in sys.argv:
        for run_id in SCENARIOS:
            tis = call("GET", f"/api/v2/dags/governance_gate/dagRuns/{run_id}/taskInstances", token=token)
            states = {t["task_id"]: t["state"] for t in tis["task_instances"]}
            print(run_id, states)
        return
    call("PATCH", "/api/v2/dags/governance_gate", {"is_paused": False}, token)
    for run_id, dataset in SCENARIOS.items():
        call("POST", "/api/v2/dags/governance_gate/dagRuns",
             {"dag_run_id": run_id, "logical_date": None, "conf": {"dataset": dataset}}, token)
        print("tetiklendi:", run_id, "->", dataset)
    print("Airflow: http://localhost:8080  ·  MLflow: http://localhost:5000")


if __name__ == "__main__":
    main()
