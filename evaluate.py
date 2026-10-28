"""SIMULATED evaluation experiment for the RepairMind questioning agent.

*** SIMULATED ***  Every "user" in this experiment is generated from the same
hand-specified likelihood model that RepairMind reasons with. The experiment
therefore validates the questioning and belief-update LOGIC - that information-gain
question selection beats random safe questions and a one-shot answer - and says
nothing about real-world diagnostic accuracy. A real evaluation on curated fault
cases is planned future work.

    python evaluate.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from rich.box import HEAVY, ROUNDED
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from repairmind import beliefs as bel, questioner, ui, verifier
from repairmind.report import OUTPUT_DIR

SEED = 20240501
N_CASES = 1000
ANSWER_NOISE = 0.10       # probability that a simulated user answers incorrectly
MAX_QUESTIONS = 3         # question counts compared in the main table


# --------------------------------------------------------------------------- #
# Simulated case generation
# --------------------------------------------------------------------------- #

def sample_cases(model: dict, rng: np.random.Generator, n: int) -> List[dict]:
    """Sample (true fault, present symptoms, truthful yes/no answers) triples."""
    fault_ids = list(model["faults"].keys())
    priors = np.array([model["faults"][f]["prior"] for f in fault_ids], dtype=float)
    priors = priors / priors.sum()

    symptom_tags = list(model["symptoms"].keys())
    questions = model["questions"]

    cases = []
    for _ in range(n):
        true_fault = fault_ids[int(rng.choice(len(fault_ids), p=priors))]

        present = [tag for tag in symptom_tags
                   if rng.random() < model["symptoms"][tag]["p_present_given_fault"][true_fault]]

        # Truthful answer sampled from P(yes | true fault), then corrupted with
        # ANSWER_NOISE to model a user who misreports what they observed.
        answers = {}
        for question in questions:
            truthful = rng.random() < question["p_yes_given_fault"][true_fault]
            if rng.random() < ANSWER_NOISE:
                truthful = not truthful
            answers[question["id"]] = bool(truthful)

        cases.append({"true_fault": true_fault, "symptoms": present, "answers": answers})
    return cases


# --------------------------------------------------------------------------- #
# Strategies
# --------------------------------------------------------------------------- #

def _safe_questions(model: dict) -> List[dict]:
    return [q for q in model["questions"] if q["safety"] == questioner.SAFE]


def run_strategy(model: dict, case: dict, n_questions: int, strategy: str,
                 rng: random.Random) -> Tuple[Dict[str, float], int]:
    """Run one simulated case. Returns (final beliefs, questions actually asked)."""
    current = bel.update_with_symptoms(bel.priors(model), model, case["symptoms"])
    if n_questions <= 0:
        return current, 0

    safe = _safe_questions(model)
    asked: List[str] = []

    for _ in range(n_questions):
        remaining = [q for q in safe if q["id"] not in asked]
        if not remaining:
            break
        if strategy == "random":
            chosen = rng.choice(remaining)
        else:
            row = questioner.select_question(current, model["questions"], asked)
            if row is None:
                break
            chosen = row["question"]
        current = bel.update(current, chosen, case["answers"][chosen["id"]])
        asked.append(chosen["id"])
    return current, len(asked)


def run_with_verifier(model: dict, case: dict) -> Tuple[Dict[str, float], int, str]:
    """Full RepairMind loop: info-gain questions until the verifier stops it."""
    current = bel.update_with_symptoms(bel.priors(model), model, case["symptoms"])
    asked: List[str] = []
    while True:
        result = verifier.verify(current, model["questions"], asked)
        if result.should_stop:
            return current, len(asked), result.reason
        row = questioner.select_question(current, model["questions"], asked)
        if row is None:
            return current, len(asked), "no_safe_questions"
        current = bel.update(current, row["question"], case["answers"][row["id"]])
        asked.append(row["id"])


def top1(beliefs: Dict[str, float]) -> str:
    return max(beliefs.items(), key=lambda kv: kv[1])[0]


# --------------------------------------------------------------------------- #
# Experiment
# --------------------------------------------------------------------------- #

def evaluate() -> dict:
    model = bel.load_fault_model()
    rng_np = np.random.default_rng(SEED)
    rng_py = random.Random(SEED)

    cases = sample_cases(model, rng_np, N_CASES)

    conditions: List[dict] = []

    # (a) One-shot: symptoms only, no questions.
    beliefs_list = [run_strategy(model, c, 0, "infogain", rng_py)[0] for c in cases]
    conditions.append({
        "condition": "One-shot (symptoms only)", "strategy": "one_shot", "n_questions": 0,
        "accuracy": float(np.mean([top1(b) == c["true_fault"] for b, c in zip(beliefs_list, cases)])),
        "mean_entropy": float(np.mean([bel.entropy(b) for b in beliefs_list])),
    })

    # (b) Random safe questions, and (c) information-gain questions.
    for strategy, label in (("random", "Random safe questions"),
                            ("infogain", "Info-gain (RepairMind)")):
        for k in range(1, MAX_QUESTIONS + 1):
            rng_py.seed(SEED + k)
            results = [run_strategy(model, c, k, strategy, rng_py) for c in cases]
            conditions.append({
                "condition": f"{label}, {k} question{'s' if k > 1 else ''}",
                "strategy": strategy, "n_questions": k,
                "accuracy": float(np.mean([top1(b) == c["true_fault"]
                                           for (b, _), c in zip(results, cases)])),
                "mean_entropy": float(np.mean([bel.entropy(b) for b, _ in results])),
            })

    # (d) Full loop with the verifier deciding when to stop.
    loop = [run_with_verifier(model, c) for c in cases]
    loop_accuracy = float(np.mean([top1(b) == c["true_fault"] for (b, _, _), c in zip(loop, cases)]))
    stop_reasons: Dict[str, int] = {}
    for _, _, reason in loop:
        stop_reasons[reason] = stop_reasons.get(reason, 0) + 1
    conditions.append({
        "condition": "RepairMind loop (verifier decides)", "strategy": "loop",
        "n_questions": float(np.mean([n for _, n, _ in loop])),
        "accuracy": loop_accuracy,
        "mean_entropy": float(np.mean([bel.entropy(b) for b, _, _ in loop])),
    })

    confident_hits = [top1(b) == c["true_fault"]
                      for (b, _, reason), c in zip(loop, cases) if reason == "sufficient_evidence"]
    confident_accuracy = float(np.mean(confident_hits)) if confident_hits else 0.0

    return {
        "label": "SIMULATED EVALUATION",
        "seed": SEED,
        "n_cases": N_CASES,
        "answer_noise": ANSWER_NOISE,
        "conditions": conditions,
        "mean_questions_until_stop": float(np.mean([n for _, n, _ in loop])),
        "stop_reasons": stop_reasons,
        "confident_case_fraction": len(confident_hits) / len(loop),
        "accuracy_when_confident": confident_accuracy,
        "prior_entropy": bel.entropy(bel.priors(model)),
        "note": ("Simulated users generated from the same likelihood model - results validate "
                 "the questioning logic, not real-world accuracy. Real evaluation planned with "
                 "curated fault cases."),
    }


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

def render(results: dict) -> None:
    ui.console.print(Panel(
        Text.assemble(
            ("SIMULATED EVALUATION", "bold bright_yellow"),
            ("  -  RepairMind next-best-question agent\n", "bold white"),
            (f"{results['n_cases']} simulated cases | seed {results['seed']} | "
             f"{int(results['answer_noise'] * 100)}% answer noise | 6 fault hypotheses",
             "white"),
        ),
        box=HEAVY, border_style="bright_yellow", padding=(1, 2)))

    table = Table(box=ROUNDED, border_style="blue", title="Top-1 accuracy by questioning strategy",
                  title_style="bold white", expand=False)
    table.add_column("Condition", style="white", width=36)
    table.add_column("Questions", justify="right", width=10)
    table.add_column("Top-1 acc.", justify="right", width=13)
    table.add_column("", width=20)
    table.add_column("Mean entropy", justify="right", width=12)

    best = max(c["accuracy"] for c in results["conditions"])
    for condition in results["conditions"]:
        is_best = abs(condition["accuracy"] - best) < 1e-9
        style = "bold bright_green" if condition["strategy"] in ("infogain", "loop") else "white"
        n_q = condition["n_questions"]
        n_q_text = f"{n_q:.2f}" if isinstance(n_q, float) and n_q != int(n_q) else f"{int(n_q)}"
        table.add_row(
            Text(condition["condition"], style=style),
            n_q_text,
            Text(f"{condition['accuracy'] * 100:5.1f}%" + ("  *" if is_best else "   "), style=style),
            ui.bar(condition["accuracy"], 20, "bright_green" if is_best else "cyan"),
            f"{condition['mean_entropy']:.3f}",
        )
    ui.console.print(table)
    ui.note(f"  Entropy of the prior before any evidence: {results['prior_entropy']:.3f} bits. "
            f"* = best condition.")

    summary = Table(box=ROUNDED, border_style="blue", title="RepairMind loop behaviour",
                    title_style="bold white", expand=False)
    summary.add_column("Measure", style="dim", width=46)
    summary.add_column("Value", style="white", width=40)
    summary.add_row("Mean questions asked until the verifier stops",
                    f"{results['mean_questions_until_stop']:.2f}")
    summary.add_row("Cases stopped with sufficient evidence",
                    f"{results['confident_case_fraction'] * 100:.1f}%")
    summary.add_row("Top-1 accuracy on those confident cases",
                    f"{results['accuracy_when_confident'] * 100:.1f}%")
    for reason, count in sorted(results["stop_reasons"].items(), key=lambda kv: -kv[1]):
        summary.add_row(f"  stopping reason: {reason.replace('_', ' ')}",
                        f"{count} cases ({count / results['n_cases'] * 100:.1f}%)")
    ui.console.print(summary)

    ui.console.print(Panel(Text(results["note"], style="italic yellow"),
                           border_style="yellow", title="Validity", title_align="left",
                           padding=(0, 1)))


def save(results: dict, output_dir: Path = OUTPUT_DIR) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "eval_results.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2)
    return path


def main() -> None:
    results = evaluate()
    render(results)
    path = save(results)
    ui.console.print()
    ui.info(f"Results saved to [bold cyan]{path}[/bold cyan]")


if __name__ == "__main__":
    main()
