"""Rule-based symptom extraction from a free-text complaint.

v0.1 uses transparent keyword/phrase rules so that every extracted tag can be
traced back to the exact words the user typed - useful for the evaluation write-up.
An LLM-based extractor and an audio classifier are stubbed for future work.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from rich.box import ROUNDED
from rich.table import Table

from . import ui

# symptom tag -> trigger phrases (matched case-insensitively as substrings)
RULES: Dict[str, List[str]] = {
    "grinding_noise": ["grinding", "grind", "grating", "grate", "scraping", "scrape",
                       "metallic", "rough sound", "screech"],
    "noise_during_spin": ["spin cycle", "spinning", "during spin", "on spin", "high speed",
                          "spin"],
    "noise_during_drain": ["during drain", "while drain", "when draining", "when it drains",
                           "drain phase", "drain cycle", "draining", "emptying the water",
                           "pumping out"],
    "high_vibration": ["vibrates", "vibrating", "vibration", "vibrat", "shakes", "shaking",
                       "shudder", "judder", "bouncing", "wobbl"],
    "machine_walks": ["walks", "walking", "moves across", "moving across", "across the floor",
                      "slides", "travels across"],
    "water_not_draining": ["not draining", "not drain", "does not drain", "doesn't drain", "wont drain",
                           "won't drain", "water left", "standing water", "full of water",
                           "water remains", "water stays"],
    "burning_smell": ["burning", "burnt", "smells hot", "smell of burning", "electrical smell",
                      "smoke"],
    "rattling_noise": ["rattling", "rattle", "clattering", "clatter", "clunking", "clunk",
                       "banging", "bang", "knocking", "thudding"],
    "humming_noise": ["humming", "hums", "hum ", "buzzing", "buzz", "whining", "whine"],
    "noise_when_empty": ["when empty", "even when empty", "empty drum", "runs empty",
                         "nothing in it", "no clothes", "without any clothes"],
}

# Rules that should be suppressed when the surrounding text is a negation, so that
# "it will not drain" is a drainage failure and not a drain-phase noise, and "no
# burning smell" is not a burning smell. water_not_draining is exempt because its
# own trigger phrases are negations.
NEGATION_SENSITIVE = set(RULES) - {"water_not_draining"}
NEGATION_CUES = ["not ", "n't ", "no ", "never ", "cannot ", "unable to "]


CLAUSE_BREAKS = [",", ".", ";", " but ", " and ", " however ", " though "]


def _is_negated(text: str, index: int, window: int = 22) -> bool:
    prefix = text[max(0, index - window):index]
    # A negation only applies within its own clause: "not vibrating but rattles".
    for brk in CLAUSE_BREAKS:
        if brk in prefix:
            prefix = prefix.rsplit(brk, 1)[-1]
    prefix = " " + prefix
    # Whole-word cues ("no " must not match "piano "), except the "n't" suffix.
    return any((cue in prefix) if cue.startswith("n't") else (" " + cue in prefix)
               for cue in NEGATION_CUES)


def extract_symptoms(description: str) -> List[Tuple[str, str]]:
    """Return a list of (symptom_tag, matched_phrase), in fault-model order."""
    text = " " + re.sub(r"\s+", " ", (description or "").lower().strip()) + " "
    found: List[Tuple[str, str]] = []
    for tag, phrases in RULES.items():
        for phrase in phrases:
            idx = text.find(phrase)
            if idx == -1:
                continue
            if tag in NEGATION_SENSITIVE and _is_negated(text, idx):
                continue
            found.append((tag, phrase.strip()))
            break
    return found


def render_symptom_table(matches: List[Tuple[str, str]], symptom_names: Dict[str, str]) -> None:
    if not matches:
        ui.warn("No recognised symptom keywords found in the description.")
        ui.note("      The diagnosis will start from the prior distribution and rely on questions.")
        return

    table = Table(box=ROUNDED, border_style="blue", title="Extracted symptoms",
                  title_style="bold white", expand=False)
    table.add_column("Symptom tag", style="bright_green", width=22)
    table.add_column("Description", style="white", width=38)
    table.add_column("Matched phrase", style="cyan", width=24)
    for tag, phrase in matches:
        table.add_row(tag, symptom_names.get(tag, tag), f'"{phrase}"')
    ui.console.print(table)


# ---------------------------------------------------------------------------
# Stubs for planned multimodal / LLM extraction
# ---------------------------------------------------------------------------

LLM_MIN_CONFIDENCE = 0.6

# "error 4C", "code: OE", "shows E21", "dE1 error" - short alphanumeric display codes.
ERROR_CODE_RE = re.compile(
    r"(?:\b(?:error|err|code|showing|shows|display(?:s|ing)?)\s*(?:code)?\s*[:#-]?\s*"
    r"([A-Za-z]{0,2}\d{1,3}[A-Za-z]{0,2}|[A-Za-z]{1,2}[A-Za-z0-9]?)\b)"
    r"|(?:\b([A-Za-z]{0,2}\d{1,3}[A-Za-z]{0,2})\s+(?:error|code)\b)",
    re.IGNORECASE)
_NOT_CODES = {"A", "AN", "THE", "IS", "IT", "ON", "IN", "MY", "NO", "OF", "TO", "AND", "OR"}
# Common letter-only display codes (drain, unbalance, leak, inlet, door, pump, fill, temp).
_LETTER_CODES = {"OE", "UE", "LE", "IE", "DE", "PE", "FE", "TE", "UB", "UR"}

LLM_SYSTEM_PROMPT = """You convert a user's washing-machine complaint into symptom tags for a diagnostic engine.
The complaint may be in any language (English, Hindi, Hinglish, etc.), informal, or misspelled.

Rules:
- Use ONLY tags from the provided vocabulary. Never invent tags.
- Include a tag only if the user says the symptom IS present. Negated symptoms ("no burning smell") are excluded.
- Do not infer causes or add symptoms the user did not describe. Vague complaints may have zero tags.
- "evidence" must quote the user's own words that support the tag.
- "confidence" is 0.0-1.0: how clearly the words state that symptom.
- Also list any appliance display error codes the user mentions (e.g. "4C", "OE", "E21"), exactly as written.

- "problem_area" is the MAIN problem the user describes, one of:
  noise_vibration, drainage, burning_smell, door, power, water_supply, leak, heating, display_error, other.
  (door = door won't close/open/lock; power = won't switch on or start; water_supply = won't fill;
  leak = water on the floor; heating = water not heating. Use "other" for vague complaints.)

Return JSON only:
{"symptoms": [{"tag": "...", "evidence": "...", "confidence": 0.0}],
 "error_codes": ["..."],
 "problem_area": "...",
 "language": "english | hindi | hinglish | other",
 "normalized_complaint": "the complaint restated in plain English"}"""

# Problem areas the fault model covers, and ones it does not (yet). Vague complaints
# ("other") stay in scope so the questions can narrow them down.
IN_SCOPE_AREAS = {"noise_vibration", "drainage", "burning_smell", "other", "display_error", ""}
OUT_OF_SCOPE_AREAS = {
    "door": "the door not closing, opening or locking",
    "power": "the machine not switching on or starting",
    "water_supply": "the machine not filling with water",
    "leak": "water leaking from the machine",
    "heating": "the water not heating",
}
# Keyword fallback when the LLM is unavailable (English + common Hinglish).
AREA_RULES = {
    "door": ["door", "latch", "hinge", "darwaza", "darwaja", "दरवाज"],
    "power": ["won't turn on", "wont turn on", "not turning on", "doesn't turn on", "no power",
              "won't start", "wont start", "not starting", "doesn't start", "chalu nahi"],
    "water_supply": ["not filling", "won't fill", "wont fill", "doesn't fill", "no water coming",
                     "water not coming", "not taking water", "paani nahi aa"],
    "leak": ["leak", "leaking", "water on the floor", "puddle"],
    "heating": ["not heating", "doesn't heat", "won't heat", "wont heat", "water is cold"],
}


def detect_problem_area(description: str) -> str:
    text = " " + (description or "").lower() + " "
    for area, phrases in AREA_RULES.items():
        if any(phrase in text for phrase in phrases):
            return area
    return ""


def detect_error_codes(description: str) -> List[str]:
    codes = []
    for match in ERROR_CODE_RE.finditer(description or ""):
        code = (match.group(1) or match.group(2) or "").upper()
        if not code or code in _NOT_CODES or code in codes:
            continue
        if any(ch.isdigit() for ch in code) or code in _LETTER_CODES:
            codes.append(code)
    return codes


def extract_symptoms_llm(description: str, symptom_names: Dict[str, str]) -> dict:
    """LLM-based symptom extraction constrained to the fault model's tag vocabulary.

    Returns {"symptoms": [{tag, phrase, confidence}], "error_codes": [...],
    "language": str, "normalized_complaint": str}. Unknown tags are discarded, so
    the LLM can never add a symptom the Bayesian model has no likelihoods for.
    """
    from . import llm

    vocabulary = "\n".join(f"- {tag}: {name}" for tag, name in symptom_names.items())
    data = llm.chat_json(LLM_SYSTEM_PROMPT,
                         f"Tag vocabulary:\n{vocabulary}\n\nComplaint:\n{description}")
    symptoms = []
    for item in data.get("symptoms") or []:
        tag = str(item.get("tag", "")).strip()
        if tag not in symptom_names:
            continue
        try:
            confidence = float(item.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = 0.0
        symptoms.append({"tag": tag, "phrase": str(item.get("evidence", "")).strip(),
                         "confidence": round(max(0.0, min(1.0, confidence)), 2)})
    codes = [str(c).strip().upper() for c in (data.get("error_codes") or []) if str(c).strip()]
    area = str(data.get("problem_area", "") or "").strip().lower()
    return {"symptoms": symptoms, "error_codes": codes,
            "problem_area": area if area in IN_SCOPE_AREAS or area in OUT_OF_SCOPE_AREAS else "other",
            "language": str(data.get("language", "")),
            "normalized_complaint": str(data.get("normalized_complaint", ""))}


def extract_hybrid(description: str, symptom_names: Dict[str, str], use_llm: bool = True) -> dict:
    """Rules first (fully auditable), then the LLM adds what the rules missed.

    Returns {"symptoms": [{tag, name, phrase, source, confidence, note}],
             "error_codes": [...], "problem_area": str, "language": str,
             "llm_used": bool, "llm_error": str}.
    """
    from . import llm

    entries: List[dict] = []
    for tag, phrase in extract_symptoms(description):
        entries.append({"tag": tag, "name": symptom_names.get(tag, tag), "phrase": phrase,
                        "source": "rule", "confidence": 1.0, "note": ""})

    codes = detect_error_codes(description)
    result = {"symptoms": entries, "error_codes": codes, "language": "",
              "problem_area": detect_problem_area(description),
              "llm_used": False, "llm_error": ""}

    if not (use_llm and llm.available()):
        return result
    try:
        extracted = extract_symptoms_llm(description, symptom_names)
    except Exception as exc:
        result["llm_error"] = str(exc)
        return result

    result["llm_used"] = True
    result["language"] = extracted["language"]
    result["problem_area"] = extracted["problem_area"] or result["problem_area"]
    known = {e["tag"] for e in entries}
    for item in extracted["symptoms"]:
        if item["tag"] in known:
            continue
        if item["confidence"] < LLM_MIN_CONFIDENCE:
            continue
        known.add(item["tag"])
        entries.append({"tag": item["tag"], "name": symptom_names.get(item["tag"], item["tag"]),
                        "phrase": item["phrase"], "source": "llm",
                        "confidence": item["confidence"], "note": ""})
    for code in extracted["error_codes"]:
        if code not in codes:
            codes.append(code)
    return result


def classify_audio(path: str) -> List[Tuple[str, float]]:
    """PLANNED: classify a recording of the appliance into acoustic symptom tags.

    The intended pipeline converts a short phone recording into log-mel
    spectrograms and runs a small fine-tuned audio classifier that distinguishes
    grinding, rattling, humming and knocking, returning tags with confidences
    that feed the same Bayesian update as text symptoms.
    """
    raise NotImplementedError("Audio symptom classification is planned future work.")
