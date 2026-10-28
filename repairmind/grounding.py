"""LLM tasks grounded in retrieved evidence.

Error-code lookup, the report explanation, model-specific steps and "Ask the manual"
all follow the same contract: the LLM only sees retrieved passages, must cite them,
must say when they do not cover the question, and never changes the Bayesian verdict
or any probability. Generated steps pass through a safety filter that removes
anything outside the safe-user class (see knowledge/docs/safety_guidelines.md).
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

from . import llm
from .retrieval import HybridIndex

UNSAFE_PATTERNS = [
    r"carbon brush", r"\bbrushes\b", r"motor (housing|cover|terminal)",
    r"(remove|open|take off|unscrew) the (back|rear|top|side) (panel|cover|lid)",
    r"\bwiring\b", r"heater element", r"control (board|module|pcb)", r"\bpcb\b",
    r"capacitor", r"multimeter", r"live (wire|terminal)", r"\bsolder", r"split(ting)? the (outer )?drum",
]
_UNSAFE_RE = re.compile("|".join(UNSAFE_PATTERNS), re.IGNORECASE)


def is_unsafe(text: str) -> bool:
    return bool(_UNSAFE_RE.search(text or ""))


def _cite(passage: dict) -> str:
    if passage.get("origin") == "manual" and passage.get("page"):
        return f"p. {passage['page']}"
    return f"KB: {passage.get('title', 'knowledge base')}"


def format_passages(passages: Sequence[dict], max_chars: int = 1100) -> str:
    blocks = []
    for p in passages:
        text = re.sub(r"\s+", " ", p.get("text") or p.get("snippet") or "").strip()[:max_chars]
        blocks.append(f"[{_cite(p)}] {text}")
    return "\n\n".join(blocks)


# --------------------------------------------------------------------------- #
# Error codes
# --------------------------------------------------------------------------- #

def interpret_error_code(code: str, index: HybridIndex, symptom_names: Dict[str, str]) -> dict:
    """Look a display code up in the manual and map its meaning onto symptom tags."""
    passages = index.search(f"error code {code} {code} troubleshooting display", k=5)
    result = {"code": code, "found": False, "meaning": "", "page": None, "tags": []}
    if not passages:
        result["meaning"] = "Not found in the manual."
        return result
    if not llm.available():
        result["meaning"] = "LLM not configured - see the manual's troubleshooting table."
        return result

    vocabulary = "\n".join(f"- {tag}: {name}" for tag, name in symptom_names.items())
    system = (
        "You read excerpts from a washing machine's user manual. Find what the display error code "
        "means, using ONLY the excerpts. If the excerpts do not define this exact code, set found=false. "
        "Then pick the symptom tags (from the vocabulary only) that the code's meaning directly implies; "
        "pick none if unsure.\n"
        'Return JSON: {"found": bool, "meaning": "short meaning", "page": int|null, "tags": ["..."]}')
    user = (f"Error code: {code}\n\nSymptom vocabulary:\n{vocabulary}\n\n"
            f"Manual excerpts:\n{format_passages(passages)}")
    try:
        data = llm.chat_json(system, user, max_tokens=400)
    except Exception as exc:
        result["meaning"] = f"Lookup failed: {exc}"
        return result

    pages = {p.get("page") for p in passages}
    page = data.get("page")
    result.update({
        "found": bool(data.get("found")),
        "meaning": str(data.get("meaning") or "").strip(),
        "page": page if page in pages else None,
        "tags": [t for t in (data.get("tags") or []) if t in symptom_names] if data.get("found") else [],
    })
    return result


# --------------------------------------------------------------------------- #
# Report explanation + model-specific steps
# --------------------------------------------------------------------------- #

def template_explanation(ctx: dict) -> str:
    evidence = [s["name"].lower() for s in ctx["symptoms"]]
    answers = [f"{q['text'].rstrip('?')} - {q['answer']}" for q in ctx["qa"]]
    parts = []
    if ctx["confident"]:
        parts.append(f"The evidence points to {ctx['top_name'].lower()} "
                     f"with probability {ctx['top_p']:.2f}.")
    else:
        parts.append(f"The evidence is not strong enough to separate {ctx['top_name'].lower()} "
                     f"({ctx['top_p']:.2f}) from {ctx['runner_name'].lower()} ({ctx['runner_p']:.2f}).")
    if evidence:
        parts.append("Reported symptoms: " + ", ".join(evidence) + ".")
    if answers:
        parts.append("Answers: " + "; ".join(answers) + ".")
    parts.append(f"Recommended next step: {ctx['next_step']}")
    return " ".join(parts)


def write_report(ctx: dict, kb_passages: List[dict], manual_passages: List[dict]) -> dict:
    """Return {explanation, explanation_source, manual_steps, removed_unsafe}."""
    fallback = {"explanation": template_explanation(ctx), "explanation_source": "template",
                "manual_steps": [], "removed_unsafe": []}
    if not llm.available():
        return fallback

    verdict = (f"CONFIDENT: most likely {ctx['top_name']} (p={ctx['top_p']:.3f})" if ctx["confident"]
               else f"INSUFFICIENT EVIDENCE: cannot separate {ctx['top_name']} (p={ctx['top_p']:.3f}) "
                    f"and {ctx['runner_name']} (p={ctx['runner_p']:.3f})")
    symptoms = "; ".join(f"{s['name']} (from \"{s['phrase']}\")" for s in ctx["symptoms"]) or "none recognised"
    qa = "; ".join(f"{q['text']} -> {q['answer']}" for q in ctx["qa"]) or "no questions asked"

    system = (
        "You are the explanation layer of RepairMind, a washing-machine diagnostic assistant. "
        "A Bayesian engine has ALREADY decided the verdict; you must not change it, add new "
        "candidate faults, or state different probabilities.\n"
        "Write for a non-technical owner. Rules:\n"
        "1. explanation: 3-5 sentences. Say why the evidence supports the verdict (or why it is "
        "insufficient). Cite passages inline as [p. N] for the manual or [KB: title] for the knowledge base. "
        "If the verdict is insufficient evidence, say so plainly and recommend a technician.\n"
        "2. steps: up to 5 practical, safe steps for THIS machine taken ONLY from the MANUAL excerpts "
        "that relate to the user's symptoms or the verdict - e.g. the manual's troubleshooting actions "
        "for this kind of noise, vibration or drainage problem, checks that help confirm or rule out the "
        "leading fault before a technician visit, where the filter is and how to clean it, levelling the "
        "feet, or what an error code means. Each step needs the page it came from. Only return an empty "
        "list if no manual excerpts are given or none of them relate to the symptoms. Never tell the "
        "user to open panels, touch the motor, brushes, wiring, heater or control board - those are "
        "technician-only.\n"
        'Return JSON: {"explanation": "...", "steps": [{"text": "...", "page": int}]}')
    user = (f"Device: {ctx['device']}\nVerdict: {verdict}\nSeverity: {ctx['severity']}\n"
            f"Fault-model next step: {ctx['next_step']}\nSymptoms: {symptoms}\nAnswers: {qa}\n"
            f"Stop reason: {ctx['stop_reason']}\n\n"
            f"KNOWLEDGE BASE excerpts:\n{format_passages(kb_passages, 700) or '(none)'}\n\n"
            f"MANUAL excerpts ({ctx.get('manual_label') or 'no manual in use'}):\n"
            f"{format_passages(manual_passages) or '(none)'}")
    try:
        data = llm.chat_json(system, user, max_tokens=1100, temperature=0.2)
    except Exception:
        return fallback

    explanation = str(data.get("explanation") or "").strip()
    if not explanation:
        return fallback

    manual_pages = {p.get("page") for p in manual_passages if p.get("page")}
    steps, removed = [], []
    for step in data.get("steps") or []:
        text = str(step.get("text") if isinstance(step, dict) else step).strip()
        if not text:
            continue
        if is_unsafe(text):
            removed.append(text)
            continue
        page = step.get("page") if isinstance(step, dict) else None
        steps.append({"text": text, "page": page if page in manual_pages else None})
    if not manual_passages:
        steps = []
    return {"explanation": explanation, "explanation_source": "llm",
            "manual_steps": steps[:5], "removed_unsafe": removed}


# --------------------------------------------------------------------------- #
# Problems outside the fault model: guided troubleshooting from the manual
# --------------------------------------------------------------------------- #

def extract_manual_issues(description: str, area_label: str, passages: List[dict]) -> List[dict]:
    """Troubleshooting entries in the manual that match a complaint the fault model can't diagnose.

    Returns up to 3 issues: [{issue, page, checks: [{question, if_yes, if_no}]}]. Everything must
    come from the manual excerpts (the LLM only restructures the manual's own troubleshooting
    table into yes/no checks); unsafe checks are dropped, and issues without checks are skipped.
    """
    if not passages or not llm.available():
        return []
    pages = {p.get("page") for p in passages if p.get("page")}
    system = (
        "You read excerpts from a washing machine's user manual. Find the manual's troubleshooting "
        "entries that genuinely match the user's problem (at most 3; none if nothing matches).\n"
        "For each entry return:\n"
        "- issue: the problem as the manual describes it, rewritten as one short sentence a user "
        "can recognise (e.g. 'The door won't close, or the display says the door is open').\n"
        "- page: the page number it is on.\n"
        "- checks: 1-4 yes/no questions a user can safely answer, built ONLY from the causes and "
        "actions the manual lists for that entry. For each, 'if_yes' and 'if_no' give the manual's "
        "instruction for that answer (empty string when nothing needs doing).\n"
        "Never invent causes or actions that are not in the excerpts. Never ask the user to open "
        "panels or touch the motor, wiring, door-lock internals, heater or control board.\n"
        'Return JSON: {"issues": [{"issue": "...", "page": int, "checks": '
        '[{"question": "...", "if_yes": "...", "if_no": "..."}]}]}')
    user = (f"User's problem: {description}\nProblem area: {area_label}\n\n"
            f"MANUAL excerpts:\n{format_passages(passages)}")
    try:
        data = llm.chat_json(system, user, max_tokens=1200, temperature=0.1)
    except Exception:
        return []

    issues = []
    for item in (data.get("issues") or [])[:3]:
        if not isinstance(item, dict) or not str(item.get("issue", "")).strip():
            continue
        checks = []
        for chk in item.get("checks") or []:
            if not isinstance(chk, dict):
                continue
            question = str(chk.get("question", "")).strip()
            if_yes = str(chk.get("if_yes", "") or "").strip()
            if_no = str(chk.get("if_no", "") or "").strip()
            if not question or any(is_unsafe(t) for t in (question, if_yes, if_no)):
                continue
            checks.append({"question": question, "if_yes": if_yes, "if_no": if_no})
        if not checks:
            continue
        page = item.get("page")
        issues.append({"issue": str(item["issue"]).strip(), "page": page if page in pages else None,
                       "checks": checks[:4]})
    return issues


# --------------------------------------------------------------------------- #
# Ask the manual
# --------------------------------------------------------------------------- #

def answer_question(question: str, index: HybridIndex, grounded_in: str,
                    device_label: str, history: Optional[List[dict]] = None) -> dict:
    passages = index.search(question, k=5)
    sources = [{"title": p["title"], "page": p.get("page"), "ref": p["ref"],
                "snippet": p["snippet"]} for p in passages]
    if not passages:
        return {"text": "I couldn't find anything relevant to that question.",
                "sources": [], "grounded_in": "none"}

    if not llm.available():
        best = passages[0]
        where = f" (p. {best['page']})" if best.get("page") else ""
        return {"text": f"Most relevant passage{where}: {best['snippet']}",
                "sources": sources, "grounded_in": grounded_in}

    what = "the user manual for this machine" if grounded_in == "manual" else \
        "RepairMind's generic washing-machine knowledge base (no model manual is in use)"
    system = (
        f"You answer questions about a washing machine ({device_label}) using ONLY excerpts from {what}. "
        "Cite every fact inline as [p. N] (manual) or [KB: title] (knowledge base). If the excerpts do "
        "not answer the question, say clearly that the manual does not cover it and suggest contacting "
        "the manufacturer or a technician. Keep answers short (2-6 sentences or a short list). "
        "Safety: never instruct the user to open panels, touch the motor, brushes, wiring, heater or "
        "control board; always say to unplug the machine before any physical check.")
    messages = [{"role": "system", "content": system}]
    for turn in (history or [])[-4:]:
        messages.append({"role": "user" if turn["role"] == "user" else "assistant",
                         "content": turn["text"]})
    messages.append({"role": "user", "content":
                     f"Excerpts:\n{format_passages(passages)}\n\nQuestion: {question}"})
    try:
        text = llm.chat(messages, max_tokens=600, temperature=0.2).strip()
    except Exception as exc:
        text = f"The language model could not be reached ({exc}). Most relevant passage: {passages[0]['snippet']}"
    return {"text": text, "sources": sources, "grounded_in": grounded_in}
