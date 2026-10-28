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
    "water_not_draining": ["not draining", "does not drain", "doesn't drain", "wont drain",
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

# Rules that should be suppressed when the surrounding text is a negation,
# so that "it will not drain" is a drainage failure and not a drain-phase noise.
NEGATION_SENSITIVE = {"noise_during_drain"}
NEGATION_CUES = ["not ", "n't ", "no ", "never ", "cannot ", "unable to "]


def _is_negated(text: str, index: int, window: int = 18) -> bool:
    prefix = text[max(0, index - window):index]
    return any(cue in prefix for cue in NEGATION_CUES)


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

def extract_symptoms_llm(description: str, model: str = "planned") -> List[Tuple[str, str]]:
    """PLANNED: LLM-based symptom extraction with a constrained tag vocabulary.

    The production design prompts a language model to map free-form, multilingual
    or misspelled complaints onto the same symptom tag set used here, returning
    tags with confidence scores. v0.1 deliberately uses transparent rules instead
    so the mapping is fully auditable.
    """
    raise NotImplementedError("LLM-based symptom extraction is planned future work.")


def classify_audio(path: str) -> List[Tuple[str, float]]:
    """PLANNED: classify a recording of the appliance into acoustic symptom tags.

    The intended pipeline converts a short phone recording into log-mel
    spectrograms and runs a small fine-tuned audio classifier that distinguishes
    grinding, rattling, humming and knocking, returning tags with confidences
    that feed the same Bayesian update as text symptoms.
    """
    raise NotImplementedError("Audio symptom classification is planned future work.")
