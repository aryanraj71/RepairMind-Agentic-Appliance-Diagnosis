"""End-to-end smoke test of the RepairMind API (no browser needed).

    python scripts/smoke_test.py

Signs in with the demo account, runs a full diagnosis for an unknown model and for a
model with a manual in the library, answers every question, and checks the report,
chat and history endpoints. Works with or without a Groq key.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app as server  # noqa: E402
from repairmind import auth  # noqa: E402


def wait(client, headers, session):
    for _ in range(240):
        if session["stage"] != "finding_manual":
            return session
        time.sleep(0.5)
        session = client.get(f"/api/sessions/{session['id']}", headers=headers).json()
    raise SystemExit("manual search did not finish in time")


def run(client, headers, brand, model, description, use_manual=True):
    print(f"\n=== {brand} {model}: {description!r}")
    s = client.post("/api/sessions", headers=headers,
                    json={"brand": brand, "model": model, "description": description}).json()
    s = wait(client, headers, s)
    print("  manual:", s["manual"]["status"], "-", s["manual"].get("message", ""))
    if s["stage"] == "manual_decision":
        s = client.post(f"/api/sessions/{s['id']}/manual-decision", headers=headers,
                        json={"use": use_manual}).json()
        print("  decision use =", use_manual, "-> manual status", s["manual"]["status"])
    print("  symptoms:", [(x["tag"], x["source"]) for x in s["symptoms"]])
    while s["stage"] == "asking":
        q = s["question"]
        blocked = [c["id"] for c in s["candidates"] if c["blocked"]]
        print(f"  Q{q['round']}: {q['text'][:70]}  gain={q['gain']}  blocked={blocked}")
        s = client.post(f"/api/sessions/{s['id']}/answer", headers=headers,
                        json={"answer": "yes" if q["round"] % 2 else "no"}).json()
    assert s["stage"] == "done", s.get("error")
    r = s["report"]
    print("  verdict:", r["headline"], "| p =", r["top_fault"]["probability"],
          "| stop:", r["stop_reason"], "| saved:", r["saved_to"])
    print("  explanation source:", r["explanation_source"], "| manual steps:", len(r["manual_steps"]))
    s = client.post(f"/api/sessions/{s['id']}/chat", headers=headers,
                    json={"question": "How do I clean the drain pump filter?"}).json()
    print("  chat grounded in:", s["chat"][-1]["grounded_in"], "|", s["chat"][-1]["text"][:90])
    return s


def main() -> None:
    with TestClient(server.app) as client:
        status = client.get("/api/status").json()
        print("status:", status["llm"]["message"], "| embeddings:", status["embeddings"],
              "| manuals:", [m["id"] for m in status["manual_library"]])

        assert client.get("/api/history").status_code == 401, "history must require sign-in"
        demo = client.post("/api/auth/login", json={"email": auth.DEMO_EMAIL,
                                                    "password": auth.DEMO_PASSWORD})
        assert demo.status_code == 200, demo.text
        # Use a throwaway account so test sessions never appear in the demo dashboard.
        email = f"smoke-{int(time.time())}@repairmind.test"
        login = client.post("/api/auth/register", json={"name": "Smoke Test", "email": email,
                                                        "password": "smoke-test-pass"})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['token']}"}
        print("signed in as", client.get("/api/auth/me", headers=headers).json()["user"]["email"])

        run(client, headers, "unknown", "unknown", "it makes a strange noise sometimes")
        run(client, headers, "Samsung", "WW80T554DAN",
            "My washing machine makes a loud grinding noise during the spin cycle and vibrates a lot")
        run(client, headers, "LG", "FHM1207ZDL",
            "water is not draining and there is a humming noise at the end of the wash",
            use_manual=False)

        hist = client.get("/api/history", headers=headers).json()
        print("\nhistory:", hist["summary"])
        ev = client.get("/api/evaluation").json()
        print("evaluation: simulated", ev["simulated"] is not None, "| scenarios", ev["scenarios"] is not None)
        print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
