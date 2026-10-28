"""Sufficiency / stopping checks for the diagnostic loop.

The loop stops when ANY of the following holds:
  1. top probability >= 0.75 AND margin over the runner-up >= 0.30  -> sufficient evidence
  2. no remaining safe question offers > 0.05 bits of expected gain -> no further useful questions
  3. the question budget (4) has been spent                         -> question budget reached

Only rule 1 licenses a confident diagnosis. Stopping under rule 2 or 3, or with a
belief state that fails rule 1, is reported explicitly as insufficient evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Sequence

from rich.panel import Panel

from . import ui
from .beliefs import top_two
from .questioner import MIN_USEFUL_GAIN, best_safe_gain

CONFIDENCE_THRESHOLD = 0.75
MARGIN_THRESHOLD = 0.30
QUESTION_BUDGET = 4


@dataclass
class VerificationResult:
    should_stop: bool
    reason: Optional[str]            # machine-readable reason id
    message: str                     # human-readable explanation
    confident: bool                  # True only when the confidence rule is satisfied
    top_fault: str = ""
    top_probability: float = 0.0
    runner_up_fault: str = ""
    runner_up_probability: float = 0.0
    margin: float = 0.0
    best_remaining_gain: float = 0.0
    questions_asked: int = 0

    def to_dict(self) -> dict:
        return {
            "should_stop": self.should_stop,
            "reason": self.reason,
            "message": self.message,
            "confident": self.confident,
            "top_fault": self.top_fault,
            "top_probability": round(self.top_probability, 4),
            "runner_up_fault": self.runner_up_fault,
            "runner_up_probability": round(self.runner_up_probability, 4),
            "margin": round(self.margin, 4),
            "best_remaining_gain": round(self.best_remaining_gain, 4),
            "questions_asked": self.questions_asked,
            "thresholds": {
                "confidence": CONFIDENCE_THRESHOLD,
                "margin": MARGIN_THRESHOLD,
                "min_useful_gain": MIN_USEFUL_GAIN,
                "question_budget": QUESTION_BUDGET,
            },
        }


def is_confident(beliefs: Dict[str, float]) -> bool:
    (_, p_top), (_, p_second) = top_two(beliefs)
    return p_top >= CONFIDENCE_THRESHOLD and (p_top - p_second) >= MARGIN_THRESHOLD


def verify(beliefs: Dict[str, float], questions: Sequence[dict], asked_ids: Sequence[str]) -> VerificationResult:
    (top_id, p_top), (second_id, p_second) = top_two(beliefs)
    margin = p_top - p_second
    gain = best_safe_gain(beliefs, questions, asked_ids)
    n_asked = len(asked_ids)
    confident = p_top >= CONFIDENCE_THRESHOLD and margin >= MARGIN_THRESHOLD

    common = dict(top_fault=top_id, top_probability=p_top, runner_up_fault=second_id,
                  runner_up_probability=p_second, margin=margin,
                  best_remaining_gain=gain, questions_asked=n_asked, confident=confident)

    if confident:
        return VerificationResult(
            should_stop=True, reason="sufficient_evidence",
            message=(f"Sufficient evidence: top probability {p_top:.3f} >= {CONFIDENCE_THRESHOLD:.2f} "
                     f"and margin {margin:.3f} >= {MARGIN_THRESHOLD:.2f}."),
            **common)

    if gain <= MIN_USEFUL_GAIN:
        return VerificationResult(
            should_stop=True, reason="no_useful_questions",
            message=(f"No further useful questions: best remaining safe question offers "
                     f"{gain:.3f} bits (<= {MIN_USEFUL_GAIN:.2f})."),
            **common)

    if n_asked >= QUESTION_BUDGET:
        return VerificationResult(
            should_stop=True, reason="budget_reached",
            message=f"Question budget reached: {n_asked} of {QUESTION_BUDGET} questions asked.",
            **common)

    return VerificationResult(
        should_stop=False, reason=None,
        message=(f"Continue: top probability {p_top:.3f} (margin {margin:.3f}); best remaining "
                 f"safe question offers {gain:.3f} bits."),
        **common)


def render(result: VerificationResult, fault_names: Dict[str, str]) -> None:
    if result.should_stop and result.confident:
        border, headline = "green", "STOP - sufficient evidence"
    elif result.should_stop:
        border, headline = "yellow", "STOP - evidence incomplete"
    else:
        border, headline = "cyan", "CONTINUE - more evidence needed"

    lines = [f"[bold]{headline}[/bold]", result.message]
    lines.append(
        f"Leading: [white]{fault_names.get(result.top_fault, result.top_fault)}[/white] "
        f"{result.top_probability:.3f}   |   runner-up: "
        f"[white]{fault_names.get(result.runner_up_fault, result.runner_up_fault)}[/white] "
        f"{result.runner_up_probability:.3f}"
    )
    if result.should_stop and not result.confident:
        lines.append(
            "[yellow]Confidence rule not satisfied - the report will state that the evidence "
            "is insufficient.[/yellow]"
        )
    ui.console.print(Panel("\n".join(lines), border_style=border,
                           title="Verifier", title_align="left", padding=(0, 1)))
