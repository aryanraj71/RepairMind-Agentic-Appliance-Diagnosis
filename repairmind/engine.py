"""Step-based diagnostic engine used by the web app.

The same OBSERVE -> HYPOTHESIZE -> RETRIEVE -> ASK -> VERIFY -> UPDATE -> DIAGNOSE loop
as the terminal prototype (main.py), built on the same belief, information-gain and
verifier modules - but driven one step at a time so a web client can show every stage,
and so the manual agent can pause for the user's decision about a similar-model manual.

Division of labour: the LLM reads (complaints, manuals, error codes) and explains;
the Bayesian engine owns every probability, every question choice and the verdict.
"""

from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime
from typing import Dict, List, Optional

from . import DISCLAIMER, __version__
from . import beliefs as bel
from . import config, grounding, llm, manuals, questioner, retrieval, symptoms, verifier
from .device import Device

ANSWERS = ("yes", "no", "unsure")


class SessionError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class _Abandoned(BaseException):
    """Raised inside the manual agent's log callback to stop a cancelled search.

    A BaseException (not Exception) so the agent's own error handling cannot swallow it.
    """


class DiagnosticSession:
    def __init__(self, device: Device, description: str, user_id: int):
        self.id = datetime.now().strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(2)
        self.user_id = user_id
        self.created = datetime.now().isoformat(timespec="seconds")
        self.device = device
        self.description = description.strip()
        self.lock = threading.RLock()

        self.model = bel.load_fault_model()
        self.fault_names = bel.fault_names(self.model)
        self.symptom_names = bel.symptom_names(self.model)
        self.questions = self.model["questions"]

        self.stage = "finding_manual"
        self.error: Optional[str] = None
        self.events: List[dict] = []

        self.manual = {"status": "searching", "in_use": False, "requested_model": device.model,
                       "message": "", "candidate": None}
        self._manual_id: Optional[str] = None
        # Set when the user cancels during the (slow) web manual search; the background
        # lookup then stops at its next step and its result is ignored.
        self._abandoned = False
        self._started = False

        self.symptoms: List[dict] = []
        self.error_codes: List[dict] = []
        self.language = ""

        prior = bel.priors(self.model)
        self.beliefs: Dict[str, float] = prior
        self.belief_history: List[dict] = [{"step": "prior", "detail": "fault-model priors",
                                            "beliefs": prior, "entropy": bel.entropy(prior)}]
        self.asked_ids: List[str] = []
        self.qa_history: List[dict] = []
        self.question: Optional[dict] = None
        self.candidates: List[dict] = []
        self.verification: Optional[dict] = None
        self.retrieval = {"query": "", "kb": [], "manual": []}
        self.retrieval_initial: Optional[dict] = None
        self.report: Optional[dict] = None
        self.chat: List[dict] = []

    # ------------------------------------------------------------------ utils

    def log(self, stage: str, message: str, level: str = "info") -> None:
        self.events.append({"time": datetime.now().strftime("%H:%M:%S"), "stage": stage,
                            "level": level, "message": message})

    def _manual_index(self):
        return manuals.get_index(self._manual_id) if self._manual_id else None

    def _manual_label(self) -> str:
        cand = self.manual.get("candidate") or {}
        if not self.manual["in_use"]:
            return ""
        kind = {"exact": "exact-match manual", "similar": "similar-model manual",
                "uploaded": "uploaded manual"}.get(cand.get("match", ""), "manual")
        return f"{cand.get('title', 'manual')} ({kind})"

    def _attach(self, record, match: str, matched_model: str) -> None:
        public = record.to_public()
        public.update({"matched_model": matched_model or (record.models[0] if record.models else ""),
                       "match": match})
        self.manual["candidate"] = public
        self._manual_id = record.id

    def _fail(self, exc: Exception) -> None:
        self.stage = "error"
        self.error = f"{type(exc).__name__}: {exc}"
        self.log("ERROR", self.error, "warn")

    # ----------------------------------------------------------- manual phase

    def run_manual_lookup(self) -> None:
        """Runs in a background thread right after the session is created."""
        try:
            self.log("OBSERVE", f"Device: {self.device.label()}", "info")
            if not self.device.model_known:
                self.manual.update(status="skipped",
                                   message="Model unknown - using generic washing-machine knowledge.")
                self.log("OBSERVE", "Exact model unknown - manual search skipped, generic knowledge "
                                    "base will be used.", "warn")
                self.start_diagnosis()
                return

            self.log("OBSERVE", "Manual agent started.", "info")
            lookup = manuals.find_manual(self.device.brand, self.device.model, log=self._lookup_log)
            with self.lock:
                if self._abandoned:
                    return
                self.manual["message"] = lookup.message
                if lookup.status == "exact" and lookup.record:
                    self._attach(lookup.record, "exact", lookup.matched_model)
                    self.manual.update(status="exact", in_use=True)
                    self.log("OBSERVE", f"Using exact manual: {lookup.record.title}", "ok")
                    self.start_diagnosis()
                elif lookup.status == "similar" and lookup.record:
                    self._attach(lookup.record, "similar", lookup.matched_model)
                    self.manual.update(status="similar", in_use=False)
                    self.stage = "manual_decision"
                    self.log("OBSERVE", "Similar-model manual found - waiting for your decision.", "warn")
                else:
                    self.manual.update(status="not_found",
                                       message=lookup.message or "No manual found for this model.")
                    self.stage = "manual_decision"
                    self.log("OBSERVE", "No manual found - upload one or continue without.", "warn")
        except _Abandoned:
            return
        except Exception as exc:
            self._fail(exc)

    def _lookup_log(self, message: str, level: str = "info") -> None:
        if self._abandoned:
            raise _Abandoned()
        self.log("OBSERVE", message, level)

    def cancel(self) -> None:
        """Stop the session while the manual search runs (e.g. a mistyped model number)."""
        with self.lock:
            if self.stage not in ("finding_manual", "manual_decision"):
                raise SessionError(409, "This session can no longer be cancelled.")
            self._abandoned = True
            self.stage = "cancelled"
            self.log("OBSERVE", "Cancelled by you.", "warn")

    def decide_manual(self, use: bool) -> None:
        with self.lock:
            if self.stage != "manual_decision":
                raise SessionError(409, "No manual decision is pending for this session.")
            if use and self.manual.get("candidate") and self.manual["status"] == "similar":
                self.manual["in_use"] = True
                self.log("OBSERVE", f"You accepted the similar-model manual "
                                    f"({self.manual['candidate']['matched_model']}).", "ok")
            else:
                if self.manual["status"] == "similar":
                    self.manual["status"] = "declined"
                self.manual["in_use"] = False
                self._manual_id = None
                self.log("OBSERVE", "Continuing without a manual - generic knowledge base only.", "info")
            self._run_guarded(self.start_diagnosis)

    def upload_manual(self, pdf_bytes: bytes, filename: str) -> None:
        with self.lock:
            if self.stage in ("finding_manual", "error"):
                raise SessionError(409, "The manual search is still running.")
            try:
                record, level, matched = manuals.add_manual_pdf(
                    pdf_bytes, self.device.brand, self.device.model,
                    title=f"{self.device.brand} {self.device.model} manual (uploaded)".strip(),
                    source_url=filename, origin="upload")
            except ValueError as exc:
                raise SessionError(422, str(exc))
            self._attach(record, "uploaded", matched)
            self.manual.update(status="uploaded", in_use=True,
                               message=f"Using your uploaded manual ({record.pages} pages).")
            self.log("OBSERVE", f"Uploaded manual indexed: {record.pages} pages, "
                                f"{record.chunks} passages.", "ok")
            if self.stage == "manual_decision":
                self._run_guarded(self.start_diagnosis)

    def _run_guarded(self, fn) -> None:
        try:
            fn()
        except Exception as exc:
            self._fail(exc)

    # -------------------------------------------------------------- diagnosis

    def start_diagnosis(self) -> None:
        with self.lock:
            if self._started or self.stage == "cancelled":
                return
            self._started = True
            # ---- OBSERVE: symptoms (rules + LLM) and error codes ----
            extracted = symptoms.extract_hybrid(self.description, self.symptom_names)
            self.symptoms = extracted["symptoms"]
            self.language = extracted["language"]
            if extracted["llm_used"]:
                self.log("OBSERVE", f"LLM symptom extraction ({llm.models()['chat']}) "
                                    f"- language: {self.language or 'unknown'}.", "info")
            elif extracted["llm_error"]:
                self.log("OBSERVE", f"LLM extraction failed, rules only: {extracted['llm_error']}", "warn")
            else:
                self.log("OBSERVE", "LLM not configured - rule-based extraction only.", "warn")
            for s in self.symptoms:
                self.log("OBSERVE", f"Symptom [{s['source']}]: {s['name']} - \"{s['phrase']}\"", "ok")
            if not self.symptoms:
                self.log("OBSERVE", "No symptoms recognised - starting from the prior.", "warn")

            index = self._manual_index() if self.manual["in_use"] else None
            known = {s["tag"] for s in self.symptoms}
            for code in extracted["error_codes"]:
                if index is None:
                    entry = {"code": code, "found": False, "page": None, "tags": [],
                             "meaning": "No manual in use - code not interpreted."}
                else:
                    entry = grounding.interpret_error_code(code, index, self.symptom_names)
                self.error_codes.append(entry)
                level = "ok" if entry["found"] else "warn"
                where = f" (manual p. {entry['page']})" if entry.get("page") else ""
                self.log("OBSERVE", f"Error code {code}: {entry['meaning'] or 'not found'}{where}", level)
                for tag in entry["tags"]:
                    if tag not in known:
                        known.add(tag)
                        self.symptoms.append({
                            "tag": tag, "name": self.symptom_names[tag], "phrase": f"error {code}",
                            "source": "error_code", "confidence": 1.0,
                            "note": f"from manual p. {entry['page']}" if entry.get("page") else "from manual"})

            # ---- HYPOTHESIZE ----
            tags = [s["tag"] for s in self.symptoms]
            if tags:
                self.beliefs = bel.update_with_symptoms(self.beliefs, self.model, tags)
                self.belief_history.append({"step": "symptoms", "detail": "applied symptoms: " + ", ".join(tags),
                                            "beliefs": self.beliefs, "entropy": bel.entropy(self.beliefs)})
            top = bel.ranked(self.beliefs)[0]
            self.log("HYPOTHESIZE", f"Naive-Bayes update: leading hypothesis {self.fault_names[top[0]]} "
                                    f"({top[1]:.3f}); entropy {bel.entropy(self.beliefs):.3f} bits.", "info")

            # ---- RETRIEVE ----
            self._retrieve()
            self.retrieval_initial = dict(self.retrieval)
            self._advance()

    def _retrieve(self, focus_top: bool = False) -> None:
        tags = [s["tag"] for s in self.symptoms]
        query = retrieval.belief_query(tags, self.beliefs, self.fault_names, self.symptom_names)
        kb = retrieval.kb_index().search(query, k=3)
        manual_hits: List[dict] = []
        index = self._manual_index() if self.manual["in_use"] else None
        if index is not None:
            manual_query = query
            if focus_top:
                top_id = bel.ranked(self.beliefs)[0][0]
                fault = self.model["faults"][top_id]
                # Symptoms + fault name land on the manual's troubleshooting table
                # ("Problem / Action"), which is where model-specific steps live.
                manual_query = f"{query} {fault['name']} problem action troubleshooting"
                manual_query += " " + " ".join(e["code"] for e in self.error_codes)
            manual_hits = index.search(manual_query, k=4)
        self.retrieval = {"query": query, "kb": kb, "manual": manual_hits}
        dense = "BM25 + embeddings (RRF)" if retrieval.kb_index().dense else "BM25"
        self.log("RETRIEVE", f"{dense}: {len(kb)} knowledge-base passages"
                             + (f", {len(manual_hits)} manual passages" if index is not None else ""), "info")

    def _advance(self) -> None:
        result = verifier.verify(self.beliefs, self.questions, self.asked_ids)
        self.verification = result.to_dict()
        if result.should_stop:
            self.log("VERIFY", result.message, "ok" if result.confident else "warn")
            self._finish(result)
            return
        self.log("VERIFY", result.message, "info")

        rows = questioner.score_questions(self.beliefs, self.questions, self.asked_ids)
        chosen = questioner.select_question(self.beliefs, self.questions, self.asked_ids)
        self.candidates = [{
            "id": r["id"], "text": r["text"], "safety": r["safety"], "blocked": r["blocked"],
            "is_control": r["is_control"], "p_yes": round(r["p_yes"], 4),
            "gain": 0.0 if r["blocked"] else round(r["gain"], 4),
            "chosen": bool(chosen and r["id"] == chosen["id"]),
        } for r in rows]
        self.question = {"id": chosen["id"], "text": chosen["text"], "gain": round(chosen["gain"], 4),
                         "p_yes": round(chosen["p_yes"], 4), "round": len(self.asked_ids) + 1}
        self.stage = "asking"
        self.log("ASK", f"Q{self.question['round']}: {chosen['text']} "
                        f"(expected gain {chosen['gain']:.3f} bits)", "info")

    def answer(self, answer: str) -> None:
        with self.lock:
            if self.stage != "asking" or not self.question:
                raise SessionError(409, "No question is waiting for an answer.")
            answer = (answer or "").strip().lower()
            if answer not in ANSWERS:
                raise SessionError(422, "Answer must be yes, no or unsure.")
            question = next(q for q in self.questions if q["id"] == self.question["id"])
            before = self.beliefs
            if answer != "unsure":
                self.beliefs = bel.update(before, question, answer == "yes")
            h_before, h_after = bel.entropy(before), bel.entropy(self.beliefs)
            self.asked_ids.append(question["id"])
            self.qa_history.append({
                "round": self.question["round"], "id": question["id"], "text": question["text"],
                "safety": question["safety"], "answer": answer,
                "expected_gain_bits": self.question["gain"], "p_yes_expected": self.question["p_yes"],
                "entropy_before": round(h_before, 4), "entropy_after": round(h_after, 4)})
            self.belief_history.append({"step": f"question_{self.question['round']}",
                                        "detail": f"{question['id']} = {answer}",
                                        "beliefs": self.beliefs, "entropy": h_after})
            if answer == "unsure":
                self.log("UPDATE", "Answer: not sure - beliefs unchanged (question still counts "
                                   "towards the budget).", "warn")
            else:
                self.log("UPDATE", f"Answer: {answer.upper()} - entropy {h_before:.3f} -> {h_after:.3f} bits.",
                         "info")
            self.question = None
            self._run_guarded(self._advance)

    def _finish(self, result) -> None:
        self.question = None
        self.candidates = []
        self._retrieve(focus_top=True)

        ranked = bel.ranked(self.beliefs)
        (top_id, top_p), (second_id, second_p) = ranked[0], ranked[1]
        top = self.model["faults"][top_id]
        confident = result.confident
        manual_in_use = self.manual["in_use"]
        cand = self.manual.get("candidate") or {}

        ctx = {
            "device": self.device.label(), "confident": confident,
            "top_name": top["name"], "top_p": top_p,
            "runner_name": self.fault_names[second_id], "runner_p": second_p,
            "severity": top["severity"], "next_step": top["next_step"],
            "symptoms": self.symptoms,
            "qa": [{"text": q["text"], "answer": q["answer"]} for q in self.qa_history],
            "stop_reason": result.reason, "manual_label": self._manual_label(),
        }
        written = grounding.write_report(ctx, self.retrieval["kb"], self.retrieval["manual"])
        if written["removed_unsafe"]:
            self.log("DIAGNOSE", f"Safety filter removed {len(written['removed_unsafe'])} "
                                 f"technician-only step(s) from the LLM output.", "warn")

        if not manual_in_use:
            steps_note = "No model manual in use - steps come from the generic fault model."
        elif cand.get("match") == "similar":
            steps_note = (f"Steps taken from the similar-model manual {cand.get('matched_model')} - "
                          f"check they match your machine before following them.")
        elif cand.get("match") == "uploaded":
            steps_note = "Steps taken from the manual you uploaded."
        else:
            steps_note = f"Steps taken from the official manual for {cand.get('matched_model')}."

        h0 = self.belief_history[0]["entropy"]
        h1 = bel.entropy(self.beliefs)
        if confident:
            headline = f"Most likely issue: {top['name']}"
        else:
            headline = (f"Insufficient evidence to distinguish between {top['name']} and "
                        f"{self.fault_names[second_id]}")
        self.report = {
            "confident": confident,
            "headline": headline,
            "top_fault": {"id": top_id, "name": top["name"], "probability": round(top_p, 4),
                          "severity": top["severity"], "repairability": top["repairability"],
                          "next_step": top["next_step"]},
            "runner_up": {"id": second_id, "name": self.fault_names[second_id],
                          "probability": round(second_p, 4)},
            "ranked": [{"id": f, "name": self.fault_names[f], "probability": round(p, 4)} for f, p in ranked],
            "explanation": written["explanation"],
            "explanation_source": written["explanation_source"],
            "manual_steps": written["manual_steps"],
            "manual_steps_note": steps_note,
            "removed_unsafe": written["removed_unsafe"],
            "sources": {"kb": self.retrieval["kb"], "manual": self.retrieval["manual"]},
            "uncertainty": {"before": round(h0, 4), "after": round(h1, 4), "reduced": round(h0 - h1, 4),
                            "percent": round(100.0 * (h0 - h1) / h0, 1) if h0 > 0 else 0.0},
            "stop_reason": result.reason,
            "questions_asked": len(self.qa_history),
            "saved_to": "",
            "disclaimer": DISCLAIMER,
        }
        self.stage = "done"
        self.log("DIAGNOSE", headline + (f" (p = {top_p:.3f})" if confident else ""),
                 "ok" if confident else "warn")
        try:
            self.report["saved_to"] = self.save()
        except OSError as exc:
            self.log("DIAGNOSE", f"Could not save the session: {exc}", "warn")

    # ------------------------------------------------------------------- chat

    def ask(self, question: str) -> None:
        question = (question or "").strip()
        if not question:
            raise SessionError(422, "Please type a question.")
        if self.stage == "finding_manual":
            raise SessionError(409, "The manual agent is still searching - try again in a moment.")
        index = self._manual_index() if self.manual["in_use"] else None
        grounded_in = "manual" if index is not None else "knowledge_base"
        reply = grounding.answer_question(question, index or retrieval.kb_index(), grounded_in,
                                          self.device.label(), self.chat)
        with self.lock:
            self.chat.append({"role": "user", "text": question})
            self.chat.append({"role": "assistant", **reply})

    # -------------------------------------------------------- serialisation

    def to_dict(self) -> dict:
        # Deliberately lock-free: polling must not wait for a long LLM call that holds the
        # session lock, so the UI keeps streaming agent events. Every field is replaced
        # (never mutated in place) except the append-only lists, which are copied.
        return {
            "id": self.id,
            "stage": self.stage,
            "error": self.error,
            "device": {**self.device.to_dict(), "label": self.device.label()},
            "description": self.description,
            "events": list(self.events),
            "manual": dict(self.manual),
            "llm": {"available": llm.available(),
                    "model": llm.models()["chat"] if llm.available() else None},
            "symptoms": self.symptoms,
            "error_codes": self.error_codes,
            "language": self.language,
            "fault_names": self.fault_names,
            "beliefs": self.beliefs,
            "belief_history": self.belief_history,
            "entropy": bel.entropy(self.beliefs),
            "entropy_initial": self.belief_history[0]["entropy"],
            "max_entropy": bel.max_entropy(self.beliefs),
            "question": self.question,
            "candidates": self.candidates,
            "qa_history": self.qa_history,
            "verification": self.verification,
            "retrieval": self.retrieval,
            "report": self.report,
            "chat": self.chat,
        }

    def save(self) -> str:
        """Write the session JSON in a superset of the v0.1 report schema."""
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        path = config.OUTPUT_DIR / f"report_{self.id}.json"
        state = self.to_dict()
        record = {
            "session_id": self.id,
            "timestamp": self.created,
            "tool": f"RepairMind AI v{__version__} (web)",
            "user_id": self.user_id,
            "device": state["device"],
            "description": self.description,
            "language": self.language,
            "symptom_matches": [[s["tag"], s["phrase"]] for s in self.symptoms],
            "symptoms": self.symptoms,
            "error_codes": self.error_codes,
            "symptom_names": self.symptom_names,
            "fault_names": self.fault_names,
            "fault_catalogue": self.model["faults"],
            "belief_history": self.belief_history,
            "initial_beliefs": self.belief_history[0]["beliefs"],
            "final_beliefs": self.beliefs,
            "entropy_initial": state["entropy_initial"],
            "entropy_final": state["entropy"],
            "qa_history": self.qa_history,
            "initial_retrieval": self.retrieval_initial,
            "final_retrieval": self.retrieval,
            "verification": self.verification,
            "manual": self.manual,
            "report": self.report,
            "events": self.events,
            "model_note": self.model["note"],
            "disclaimer": DISCLAIMER,
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2, ensure_ascii=False)
        return f"outputs/{path.name}"
