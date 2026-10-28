"""Next-Best-Question agent.

For every candidate question the agent computes the expected information gain

    EIG(q) = H(b) - [ P(yes) * H(b | yes) + P(no) * H(b | no) ]

over the current belief state b, and asks the safe question that maximises it.
Questions marked technician_only are removed from the candidate set before
selection and are shown as BLOCKED so the safety filter is visible in the output.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from rich.box import ROUNDED
from rich.table import Table
from rich.text import Text

from . import ui
from .beliefs import entropy, update

SAFE = "safe_user"
TECHNICIAN_ONLY = "technician_only"

# Below this, a question is treated as carrying no useful information.
MIN_USEFUL_GAIN = 0.05


def probability_of_yes(beliefs: Dict[str, float], question: dict) -> float:
    p_yes = question["p_yes_given_fault"]
    return sum(beliefs[fid] * p_yes[fid] for fid in beliefs)


def expected_information_gain(beliefs: Dict[str, float], question: dict) -> float:
    """Expected entropy reduction in bits from asking this question."""
    current = entropy(beliefs)
    p_yes = probability_of_yes(beliefs, question)
    p_no = 1.0 - p_yes

    expected = 0.0
    if p_yes > 1e-9:
        expected += p_yes * entropy(update(beliefs, question, True))
    if p_no > 1e-9:
        expected += p_no * entropy(update(beliefs, question, False))
    return max(0.0, current - expected)


def score_questions(beliefs: Dict[str, float], questions: Sequence[dict],
                    asked_ids: Sequence[str]) -> List[dict]:
    """Score every unasked question; returns rows sorted by gain (safe first)."""
    rows = []
    for question in questions:
        if question["id"] in asked_ids:
            continue
        gain = expected_information_gain(beliefs, question)
        rows.append({
            "id": question["id"],
            "text": question["text"],
            "safety": question["safety"],
            "blocked": question["safety"] == TECHNICIAN_ONLY,
            "is_control": bool(question.get("control", False)),
            "p_yes": probability_of_yes(beliefs, question),
            "gain": gain,
            "question": question,
        })
    rows.sort(key=lambda r: (r["blocked"], -r["gain"]))
    return rows


def select_question(beliefs: Dict[str, float], questions: Sequence[dict],
                    asked_ids: Sequence[str]) -> Optional[dict]:
    """Highest expected-information-gain question that is safe for the user to answer."""
    rows = score_questions(beliefs, questions, asked_ids)
    safe_rows = [r for r in rows if not r["blocked"]]
    if not safe_rows:
        return None
    return max(safe_rows, key=lambda r: r["gain"])


def best_safe_gain(beliefs: Dict[str, float], questions: Sequence[dict],
                   asked_ids: Sequence[str]) -> float:
    chosen = select_question(beliefs, questions, asked_ids)
    return chosen["gain"] if chosen else 0.0


def _shorten(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"


def render_question_table(rows: List[dict], chosen_id: Optional[str]) -> None:
    table = Table(box=ROUNDED, border_style="blue",
                  title="Candidate questions ranked by expected information gain",
                  title_style="bold white", expand=False)
    table.add_column("Question", style="white", width=62)
    table.add_column("Safety", width=16)
    table.add_column("P(yes)", justify="right", width=7)
    table.add_column("Gain (bits)", justify="right", width=11)

    for row in rows:
        if row["blocked"]:
            safety = Text("BLOCKED - tech", style="bold red")
            gain_cell = Text("  --   ", style="dim")
            p_yes_cell = Text("  --  ", style="dim")
            question_cell = Text(_shorten(row["text"], 62), style="dim")
        else:
            safety = Text("safe_user", style="green")
            p_yes_cell = Text(f"{row['p_yes']:.3f}")
            style = "bold bright_green" if row["id"] == chosen_id else "white"
            gain_cell = Text(f"{row['gain']:.3f}", style=style)
            marker = "> " if row["id"] == chosen_id else "  "
            question_cell = Text(marker + _shorten(row["text"], 60), style=style)
            if row["is_control"]:
                question_cell.append("  [control]", style="dim italic")
        table.add_row(question_cell, safety, p_yes_cell, gain_cell)

    ui.console.print(table)
    blocked = [r for r in rows if r["blocked"]]
    if blocked:
        ui.note(f"  Safety filter removed {len(blocked)} technician-only question(s) from selection.")
    control = [r for r in rows if r["is_control"] and not r["blocked"]]
    if control:
        ui.note(f"  Control question gain = {control[0]['gain']:.3f} bits "
                f"(identical P(yes) under every hypothesis, so it is never selected).")
