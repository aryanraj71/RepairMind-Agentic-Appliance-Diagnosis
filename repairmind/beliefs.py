"""Belief state over fault hypotheses: priors, Bayesian updates and entropy.

The belief state is a plain dict {fault_id: probability} that always sums to 1.
Every update returns a new dict, so the caller can keep a full history for the
report (before/after tables, uncertainty reduction).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent
FAULT_MODEL_PATH = PROJECT_ROOT / "knowledge" / "fault_model.json"

EPSILON = 1e-12


def load_fault_model(path: Path = FAULT_MODEL_PATH) -> dict:
    """Load and sanity-check the hand-specified fault model."""
    with open(path, "r", encoding="utf-8") as handle:
        model = json.load(handle)

    fault_ids = list(model["faults"].keys())
    total = sum(f["prior"] for f in model["faults"].values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Fault priors must sum to 1.0, got {total:.6f}")

    for tag, symptom in model["symptoms"].items():
        missing = set(fault_ids) - set(symptom["p_present_given_fault"])
        if missing:
            raise ValueError(f"Symptom '{tag}' is missing likelihoods for {sorted(missing)}")
    for question in model["questions"]:
        missing = set(fault_ids) - set(question["p_yes_given_fault"])
        if missing:
            raise ValueError(f"Question '{question['id']}' is missing likelihoods for {sorted(missing)}")
    return model


def fault_names(model: dict) -> Dict[str, str]:
    return {fid: f["name"] for fid, f in model["faults"].items()}


def symptom_names(model: dict) -> Dict[str, str]:
    return {tag: s["name"] for tag, s in model["symptoms"].items()}


def priors(model: dict) -> Dict[str, float]:
    return normalise({fid: f["prior"] for fid, f in model["faults"].items()})


def normalise(scores: Dict[str, float]) -> Dict[str, float]:
    total = sum(scores.values())
    if total <= EPSILON:
        # Degenerate evidence - fall back to a uniform distribution rather than crash.
        uniform = 1.0 / len(scores)
        return {k: uniform for k in scores}
    return {k: v / total for k, v in scores.items()}


def entropy(beliefs: Dict[str, float]) -> float:
    """Shannon entropy of the belief state, in bits."""
    return -sum(p * math.log2(p) for p in beliefs.values() if p > EPSILON)


def max_entropy(beliefs: Dict[str, float]) -> float:
    return math.log2(len(beliefs)) if beliefs else 0.0


def update_with_symptom(beliefs: Dict[str, float], model: dict, tag: str) -> Dict[str, float]:
    """Naive-Bayes update for one OBSERVED-PRESENT symptom tag.

    Only present symptoms are applied: free text tells us what the user noticed,
    not reliably what they ruled out, so absence is treated as uninformative.
    """
    likelihoods = model["symptoms"][tag]["p_present_given_fault"]
    return normalise({fid: p * likelihoods[fid] for fid, p in beliefs.items()})


def update_with_symptoms(beliefs: Dict[str, float], model: dict,
                         tags: List[str]) -> Dict[str, float]:
    current = dict(beliefs)
    for tag in tags:
        current = update_with_symptom(current, model, tag)
    return current


def update(beliefs: Dict[str, float], question: dict, answer: bool) -> Dict[str, float]:
    """Bayesian update from a yes/no answer using P(yes|fault) or 1 - P(yes|fault)."""
    p_yes = question["p_yes_given_fault"]
    scores = {}
    for fid, prior in beliefs.items():
        likelihood = p_yes[fid] if answer else (1.0 - p_yes[fid])
        scores[fid] = prior * likelihood
    return normalise(scores)


def ranked(beliefs: Dict[str, float]) -> List[Tuple[str, float]]:
    return sorted(beliefs.items(), key=lambda kv: kv[1], reverse=True)


def top_two(beliefs: Dict[str, float]) -> Tuple[Tuple[str, float], Tuple[str, float]]:
    order = ranked(beliefs)
    second = order[1] if len(order) > 1 else (order[0][0], 0.0)
    return order[0], second
