"""RepairMind AI v1.0 - web server (FastAPI).

    python app.py                 start on http://127.0.0.1:8765 and open the browser
    python app.py --no-browser    start without opening a browser
    python app.py --port 9000

Serves the JSON API (see docs/API.md) and the built React app from web/dist.
"""

from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from typing import Dict, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from repairmind import __version__, auth, config, device as dev, embeddings, llm, manuals, pdf_report, retrieval
from repairmind import beliefs as bel
from repairmind.engine import DiagnosticSession, SessionError

app = FastAPI(title="RepairMind AI", version=__version__)

SESSIONS: Dict[str, DiagnosticSession] = {}
MAX_UPLOAD_BYTES = 60 * 1024 * 1024
MAX_IMAGE_BYTES = 8 * 1024 * 1024


@app.on_event("startup")
def _startup() -> None:
    auth.init_db()

    def warm():
        # Load the embedding model and the knowledge-base index before the first request.
        try:
            embeddings.available()
            retrieval.kb_index()
            llm.models()
        except Exception:
            pass

    threading.Thread(target=warm, daemon=True).start()


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #

def _token(authorization: Optional[str]) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ""


def current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    user = auth.user_for_token(_token(authorization))
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


@app.exception_handler(auth.AuthError)
def _auth_error(_, exc: auth.AuthError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


@app.exception_handler(SessionError)
def _session_error(_, exc: SessionError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


class RegisterBody(BaseModel):
    name: str = ""
    email: str = ""
    password: str = ""


class LoginBody(BaseModel):
    email: str = ""
    password: str = ""


class PasswordBody(BaseModel):
    current_password: str = ""
    new_password: str = ""


@app.post("/api/auth/register")
def register(body: RegisterBody):
    token, user = auth.register(body.name, body.email, body.password)
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def login(body: LoginBody):
    token, user = auth.login(body.email, body.password)
    return {"token": token, "user": user}


@app.get("/api/auth/me")
def me(user: dict = Depends(current_user)):
    sessions = [s for s in _saved_sessions() if s.get("user_id") == user["id"]]
    confident = sum(1 for s in sessions if (s.get("verification") or {}).get("confident"))
    last = max((s.get("timestamp", "") for s in sessions), default=None)
    return {"user": user, "stats": {"sessions": len(sessions), "confident": confident,
                                    "last_session": last}}


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    auth.logout(_token(authorization))
    return {"ok": True}


@app.post("/api/auth/password")
def change_password(body: PasswordBody, user: dict = Depends(current_user)):
    auth.change_password(user["id"], body.current_password, body.new_password)
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Status and device identification
# --------------------------------------------------------------------------- #

@app.get("/api/status")
def status():
    model = bel.load_fault_model()
    return {
        "version": __version__,
        "llm": llm.status(),
        "embeddings": embeddings.available(),
        "manual_library": [r.to_public() for r in manuals.library()],
        "fault_count": len(model["faults"]),
        "question_count": len(model["questions"]),
        "offline": config.OFFLINE,
    }


@app.post("/api/identify-image")
async def identify_image(file: UploadFile = File(...), user: dict = Depends(current_user)):
    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large (max 8 MB).")
    return dev.identify_from_image(data, file.content_type or "image/jpeg")


@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...), user: dict = Depends(current_user)):
    if not llm.available():
        raise HTTPException(status_code=503, detail="Voice input needs the Groq API key in .env.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Recording is too long.")
    try:
        return llm.transcribe(data, file.filename or "complaint.webm")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}")


# --------------------------------------------------------------------------- #
# Diagnostic sessions
# --------------------------------------------------------------------------- #

class SessionBody(BaseModel):
    device_type: str = dev.DEFAULT_DEVICE_TYPE
    brand: str = "unknown"
    model: str = "unknown"
    description: str = ""


class DecisionBody(BaseModel):
    use: bool


class AnswerBody(BaseModel):
    answer: str


class ChatBody(BaseModel):
    question: str


def _session(session_id: str, user: dict) -> DiagnosticSession:
    session = SESSIONS.get(session_id)
    if session is None or session.user_id != user["id"]:
        raise HTTPException(status_code=404, detail="Diagnosis session not found.")
    return session


@app.post("/api/sessions")
def create_session(body: SessionBody, user: dict = Depends(current_user)):
    if not body.description.strip():
        raise HTTPException(status_code=422, detail="Please describe the problem.")
    device = dev.Device(device_type=body.device_type.strip() or dev.DEFAULT_DEVICE_TYPE,
                        brand=body.brand.strip() or "unknown",
                        model=dev.normalise_model(body.model))
    session = DiagnosticSession(device, body.description, user["id"])
    SESSIONS[session.id] = session
    threading.Thread(target=session.run_manual_lookup, daemon=True).start()
    return session.to_dict()


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str, user: dict = Depends(current_user)):
    return _session(session_id, user).to_dict()


@app.post("/api/sessions/{session_id}/manual-decision")
def manual_decision(session_id: str, body: DecisionBody, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.decide_manual(body.use)
    return session.to_dict()


class GuideConfirmBody(BaseModel):
    issue: Optional[int] = None      # index of the manual problem, or null for "none of these"


@app.post("/api/sessions/{session_id}/guide/confirm")
def guide_confirm(session_id: str, body: GuideConfirmBody, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.guide_confirm(body.issue)
    return session.to_dict()


@app.post("/api/sessions/{session_id}/guide/answer")
def guide_answer(session_id: str, body: AnswerBody, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.guide_answer(body.answer)
    return session.to_dict()


@app.post("/api/sessions/{session_id}/cancel")
def cancel_session(session_id: str, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.cancel()
    return session.to_dict()


@app.post("/api/sessions/{session_id}/manual-upload")
async def manual_upload(session_id: str, file: UploadFile = File(...),
                        user: dict = Depends(current_user)):
    session = _session(session_id, user)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF is too large (max 60 MB).")
    session.upload_manual(data, file.filename or "uploaded.pdf")
    return session.to_dict()


@app.post("/api/sessions/{session_id}/answer")
def answer(session_id: str, body: AnswerBody, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.answer(body.answer)
    return session.to_dict()


@app.post("/api/sessions/{session_id}/chat")
def chat(session_id: str, body: ChatBody, user: dict = Depends(current_user)):
    session = _session(session_id, user)
    session.ask(body.question)
    return session.to_dict()


# --------------------------------------------------------------------------- #
# History, dashboard and evaluation
# --------------------------------------------------------------------------- #

def _saved_sessions() -> list:
    sessions = []
    for path in sorted(config.OUTPUT_DIR.glob("report_*.json"), reverse=True):
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        data["_file"] = path.name
        sessions.append(data)
    return sessions


def _summary_row(data: dict) -> dict:
    final = data.get("final_beliefs") or {}
    names = data.get("fault_names") or {}
    top_id, top_p = max(final.items(), key=lambda kv: kv[1]) if final else ("", 0.0)
    device = data.get("device") or {}
    label = device.get("label") or (f"{device.get('brand', 'unknown')} "
                                    f"{device.get('device_type', 'washing machine')} "
                                    f"({device.get('model', 'unknown')})")
    manual = data.get("manual") or {}
    manual_status = manual.get("status", "none")
    if manual_status in ("similar", "exact", "uploaded") and not manual.get("in_use"):
        manual_status = "declined"
    report = data.get("report") or {}
    out_of_scope = bool(report.get("out_of_scope"))
    return {
        "session_id": data.get("session_id"),
        "timestamp": data.get("timestamp"),
        "device_label": label,
        "description": data.get("description", ""),
        "top_fault": "Outside the diagnostic model" if out_of_scope else names.get(top_id, top_id),
        "top_probability": None if out_of_scope else round(top_p, 4),
        "out_of_scope": out_of_scope,
        "confident": bool((data.get("verification") or {}).get("confident")),
        "questions": len(data.get("qa_history") or []),
        "entropy_reduced": round((data.get("entropy_initial") or 0) - (data.get("entropy_final") or 0), 4),
        "manual_status": manual_status,
        "tool": data.get("tool", ""),
    }


@app.get("/api/history")
def history(user: dict = Depends(current_user)):
    rows = [_summary_row(s) for s in _saved_sessions() if s.get("user_id") == user["id"]]
    n = len(rows)
    summary = {
        "count": n,
        "confident_rate": round(sum(r["confident"] for r in rows) / n, 4) if n else 0.0,
        "avg_questions": round(sum(r["questions"] for r in rows) / n, 2) if n else 0.0,
        "avg_entropy_reduced": round(sum(r["entropy_reduced"] for r in rows) / n, 3) if n else 0.0,
    }
    return {"summary": summary, "sessions": rows}


@app.get("/api/history/{session_id}")
def history_item(session_id: str, user: dict = Depends(current_user)):
    for data in _saved_sessions():
        if data.get("session_id") == session_id and data.get("user_id") == user["id"]:
            data.pop("_file", None)
            return data
    raise HTTPException(status_code=404, detail="Saved session not found.")


@app.get("/api/history/{session_id}/pdf")
def history_pdf(session_id: str, user: dict = Depends(current_user)):
    for data in _saved_sessions():
        if data.get("session_id") == session_id and data.get("user_id") == user["id"]:
            pdf = pdf_report.build_pdf(data)
            return Response(pdf, media_type="application/pdf", headers={
                "Content-Disposition": f'attachment; filename="RepairMind_report_{session_id}.pdf"'})
    raise HTTPException(status_code=404, detail="Saved session not found.")


def _read_json(name: str):
    path = config.OUTPUT_DIR / name
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None


@app.get("/api/evaluation")
def evaluation():
    return {"simulated": _read_json("eval_results.json"),
            "scenarios": _read_json("scenario_results.json")}


# --------------------------------------------------------------------------- #
# Frontend (built React app)
# --------------------------------------------------------------------------- #

if (config.WEB_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=config.WEB_DIST_DIR / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")
    dist = config.WEB_DIST_DIR.resolve()
    candidate = (dist / full_path).resolve()
    # Only serve files inside web/dist (no ../ traversal).
    if full_path and candidate.is_file() and dist in candidate.parents:
        return FileResponse(candidate)
    index = config.WEB_DIST_DIR / "index.html"
    if index.exists():
        # Always revalidate the page so a rebuild shows up on a normal refresh; the scripts it
        # points to have content hashes in their names, so they can still be cached.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return JSONResponse({"detail": "Frontend not built yet - run: npm --prefix web install && "
                                   "npm --prefix web run build"}, status_code=503)


def _port_in_use(port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="RepairMind AI web server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if _port_in_use(args.port):
        # Windows lets another program bind 0.0.0.0 on the same port, and the browser
        # may then reach that program and hang - so refuse to start instead.
        print(f"Port {args.port} is already used by another program. "
              f"Start RepairMind on a free port, e.g.:  python app.py --port {args.port + 1}")
        raise SystemExit(1)
    print(f"RepairMind AI v{__version__} - {url}")
    print("Groq LLM:", llm.status()["message"])
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
