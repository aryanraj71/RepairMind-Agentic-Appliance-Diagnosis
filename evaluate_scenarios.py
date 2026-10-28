"""Scenario evaluation of RepairMind's symptom extraction + questioning pipeline.

*** AUTHOR-WRITTEN SCENARIOS ***  The 40 complaints in evaluation/scenarios.json were
written by the project author to probe realistic phrasing - paraphrases with no
trigger keywords, typos, Hinglish / Hindi, vague complaints and negations. They are
NOT field data, and the expected tags are the author's reading of each complaint.
Follow-up questions are answered by a scripted rule (yes iff P(yes | true fault)
>= 0.5, the same rule as main.py's demo), so the questioning half still reasons over
the hand-specified likelihood model. The experiment compares extractors on this test
set; it says nothing about real-world diagnostic accuracy.

    python evaluate_scenarios.py                  rules only, plus rules + LLM if GROQ_API_KEY is set
    python evaluate_scenarios.py --rules-only     skip the LLM condition
    python evaluate_scenarios.py --refresh-cache  ignore cached LLM extractions
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rich.box import HEAVY, ROUNDED
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from repairmind import beliefs as bel, llm, questioner, symptoms, ui, verifier
from repairmind.report import OUTPUT_DIR

SCENARIOS_PATH = Path(__file__).resolve().parent / "evaluation" / "scenarios.json"
CACHE_PATH = OUTPUT_DIR / "scenario_llm_cache.json"
RESULTS_PATH = OUTPUT_DIR / "scenario_results.json"

LLM_CALL_DELAY = 1.5      # seconds between uncached LLM calls (Groq rate limits)
CATEGORY_ORDER = ["clear", "paraphrase", "typos", "hinglish", "vague", "negation"]


# --------------------------------------------------------------------------- #
# Inputs and LLM cache
# --------------------------------------------------------------------------- #

def load_scenarios(path: Path = SCENARIOS_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_cache() -> Dict[str, dict]:
    if not CACHE_PATH.exists():
        return {}
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache: Dict[str, dict]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as handle:
        json.dump(cache, handle, indent=2, ensure_ascii=False)


class LLMExtractor:
    """Rules + LLM extraction with a per-complaint cache and polite pacing."""

    def __init__(self, symptom_names: Dict[str, str], refresh: bool):
        self.symptom_names = symptom_names
        self.cache = {} if refresh else load_cache()
        self.errors = 0
        self.api_calls = 0
        self._last_call = 0.0

    def extract(self, complaint: str) -> List[str]:
        cached = self.cache.get(complaint)
        if cached is not None:
            return list(cached["tags"])

        wait = LLM_CALL_DELAY - (time.monotonic() - self._last_call)
        if self.api_calls and wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()
        self.api_calls += 1

        try:
            result = symptoms.extract_hybrid(complaint, self.symptom_names, use_llm=True)
        except Exception as exc:  # extract_hybrid already guards the LLM call; belt and braces
            result = {"symptoms": [], "llm_used": False, "llm_error": str(exc)}

        tags = [s["tag"] for s in result["symptoms"]]
        if result.get("llm_used"):
            self.cache[complaint] = {"tags": tags, "language": result.get("language", "")}
            save_cache(self.cache)
        else:
            # Counted as an error and not cached, so a re-run retries the API.
            self.errors += 1
            if not tags:
                tags = rules_tags(complaint, self.symptom_names)
        return tags


def rules_tags(complaint: str, symptom_names: Dict[str, str]) -> List[str]:
    result = symptoms.extract_hybrid(complaint, symptom_names, use_llm=False)
    return [s["tag"] for s in result["symptoms"]]


# --------------------------------------------------------------------------- #
# Diagnostic loop (same as evaluate.run_with_verifier, scripted answers)
# --------------------------------------------------------------------------- #

def scripted_answer(question: dict, true_fault: str) -> bool:
    return question["p_yes_given_fault"][true_fault] >= 0.5


def run_loop(model: dict, tags: List[str], true_fault: str) -> Tuple[Dict[str, float], int, str]:
    current = bel.update_with_symptoms(bel.priors(model), model, tags)
    asked: List[str] = []
    while True:
        result = verifier.verify(current, model["questions"], asked)
        if result.should_stop:
            return current, len(asked), result.reason
        row = questioner.select_question(current, model["questions"], asked)
        if row is None:
            return current, len(asked), "no_safe_questions"
        current = bel.update(current, row["question"], scripted_answer(row["question"], true_fault))
        asked.append(row["id"])


def top1(beliefs: Dict[str, float]) -> Tuple[str, float]:
    return max(beliefs.items(), key=lambda kv: kv[1])


def run_case(model: dict, case: dict, tags: List[str]) -> dict:
    one_shot = bel.update_with_symptoms(bel.priors(model), model, tags)
    final, n_questions, reason = run_loop(model, tags, case["true_fault"])
    fault, prob = top1(final)
    expected = set(case["expected_tags"])
    extracted = set(tags)
    return {
        "tags": tags,
        "true_positives": len(extracted & expected),
        "false_positives": sorted(extracted - expected),
        "missed": sorted(expected - extracted),
        "one_shot_top1": top1(one_shot)[0],
        "one_shot_correct": top1(one_shot)[0] == case["true_fault"],
        "top1": fault,
        "top1_probability": round(prob, 4),
        "correct": fault == case["true_fault"],
        "questions": n_questions,
        "stop_reason": reason,
        "confident": reason == "sufficient_evidence",
    }


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #

def _rate(values: List[bool]) -> float:
    return float(sum(values) / len(values)) if values else 0.0


def summarise(label: str, extractor: str, cases: List[dict], runs: List[dict]) -> dict:
    tp = sum(r["true_positives"] for r in runs)
    fp = sum(len(r["false_positives"]) for r in runs)
    fn = sum(len(r["missed"]) for r in runs)
    confident = [r for r in runs if r["confident"]]
    return {
        "condition": label,
        "extractor": extractor,
        "n_cases": len(runs),
        "accuracy": _rate([r["correct"] for r in runs]),
        "one_shot_accuracy": _rate([r["one_shot_correct"] for r in runs]),
        "symptom_precision": tp / (tp + fp) if (tp + fp) else 0.0,
        "symptom_recall": tp / (tp + fn) if (tp + fn) else 0.0,
        "confident_rate": len(confident) / len(runs) if runs else 0.0,
        "accuracy_when_confident": _rate([r["correct"] for r in confident]),
        "avg_questions": float(sum(r["questions"] for r in runs) / len(runs)) if runs else 0.0,
    }


def by_category(cases: List[dict], runs: Dict[str, List[dict]]) -> List[dict]:
    categories = [c for c in CATEGORY_ORDER if any(case["category"] == c for case in cases)]
    categories += sorted({case["category"] for case in cases} - set(categories))
    rows = []
    for category in categories:
        idx = [i for i, case in enumerate(cases) if case["category"] == category]
        row = {"category": category, "n": len(idx)}
        for key in ("rules", "llm"):
            if key in runs:
                row[key] = _rate([runs[key][i]["correct"] for i in idx])
                row[f"{key}_one_shot"] = _rate([runs[key][i]["one_shot_correct"] for i in idx])
                row[f"{key}_recall"] = _category_recall([runs[key][i] for i in idx])
            else:
                row[key] = None
                row[f"{key}_one_shot"] = None
                row[f"{key}_recall"] = None
        rows.append(row)
    return rows


def _category_recall(runs: List[dict]) -> Optional[float]:
    tp = sum(r["true_positives"] for r in runs)
    fn = sum(len(r["missed"]) for r in runs)
    return tp / (tp + fn) if (tp + fn) else None


# --------------------------------------------------------------------------- #
# Experiment
# --------------------------------------------------------------------------- #

def evaluate(rules_only: bool = False, refresh_cache: bool = False) -> dict:
    model = bel.load_fault_model()
    symptom_names = bel.symptom_names(model)
    data = load_scenarios()
    cases = data["scenarios"]

    for case in cases:
        unknown = set(case["expected_tags"]) - set(symptom_names)
        if unknown or case["true_fault"] not in model["faults"]:
            raise ValueError(f"Scenario {case['id']} uses unknown tags/fault: {unknown or case['true_fault']}")

    runs: Dict[str, List[dict]] = {}
    conditions: List[dict] = []
    skipped: List[dict] = []
    llm_stats = None

    runs["rules"] = [run_case(model, c, rules_tags(c["complaint"], symptom_names)) for c in cases]
    conditions.append(summarise("Rules only", "rules", cases, runs["rules"]))

    llm_label = "Rules + LLM (Groq)"
    if rules_only:
        skipped.append({"condition": llm_label, "reason": "--rules-only flag"})
    elif not llm.available():
        skipped.append({"condition": llm_label,
                        "reason": "GROQ_API_KEY not set - add it to .env and re-run"})
    else:
        extractor = LLMExtractor(symptom_names, refresh=refresh_cache)
        runs["llm"] = []
        for i, case in enumerate(cases, start=1):
            ui.note(f"  LLM extraction {i}/{len(cases)}: {case['id']}")
            runs["llm"].append(run_case(model, case, extractor.extract(case["complaint"])))
        conditions.append(summarise(llm_label, "llm", cases, runs["llm"]))
        llm_stats = {"api_calls": extractor.api_calls, "errors": extractor.errors,
                     "model": llm.models().get("chat")}

    per_case = []
    for i, case in enumerate(cases):
        per_case.append({
            "id": case["id"], "category": case["category"], "complaint": case["complaint"],
            "true_fault": case["true_fault"], "expected_tags": case["expected_tags"],
            "rules": runs["rules"][i],
            "llm": runs["llm"][i] if "llm" in runs else None,
        })

    return {
        "label": "SCENARIO EVALUATION",
        "n_cases": len(cases),
        "conditions": conditions,
        "by_category": by_category(cases, runs),
        "skipped": skipped,
        "llm": llm_stats,
        "cases": per_case,
        "answer_rule": "yes iff P(yes | true fault) >= 0.5 (scripted, as in main.py --demo)",
        "note": ("Author-written test complaints, not field data. Expected tags are the author's "
                 "reading of each complaint and follow-up answers are scripted from the "
                 "hand-specified likelihood model, so results compare extractors on this test set "
                 "and do not measure real-world diagnostic accuracy."),
    }


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

def _pct(value: Optional[float]) -> str:
    return "  -  " if value is None else f"{value * 100:5.1f}%"


def render(results: dict) -> None:
    categories = ", ".join(f"{r['category']} {r['n']}" for r in results["by_category"])
    ui.console.print(Panel(
        Text.assemble(
            ("SCENARIO EVALUATION", "bold bright_yellow"),
            ("  -  AUTHOR-WRITTEN SCENARIOS\n", "bold white"),
            (f"{results['n_cases']} complaints | {categories}\n", "white"),
            ("Follow-up answers scripted: yes iff P(yes | true fault) >= 0.5", "dim"),
        ),
        box=HEAVY, border_style="bright_yellow", padding=(1, 2)))

    table = Table(box=ROUNDED, border_style="blue", title="Extraction and diagnosis by extractor",
                  title_style="bold white", expand=False)
    table.add_column("Condition", style="white", width=22)
    table.add_column("Precision", justify="right", width=9)
    table.add_column("Recall", justify="right", width=8)
    table.add_column("One-shot", justify="right", width=9)
    table.add_column("Loop top-1", justify="right", width=10)
    table.add_column("", width=16)
    table.add_column("Confident", justify="right", width=9)
    table.add_column("Acc. conf.", justify="right", width=10)
    table.add_column("Avg Q", justify="right", width=6)

    best = max(c["accuracy"] for c in results["conditions"])
    for c in results["conditions"]:
        is_best = abs(c["accuracy"] - best) < 1e-9 and len(results["conditions"]) > 1
        style = "bold bright_green" if c["extractor"] == "llm" else "white"
        table.add_row(
            Text(c["condition"], style=style),
            _pct(c["symptom_precision"]), _pct(c["symptom_recall"]),
            _pct(c["one_shot_accuracy"]),
            Text(_pct(c["accuracy"]) + ("  *" if is_best else ""), style=style),
            ui.bar(c["accuracy"], 16, "bright_green" if is_best else "cyan"),
            _pct(c["confident_rate"]), _pct(c["accuracy_when_confident"]),
            f"{c['avg_questions']:.2f}",
        )
    ui.console.print(table)
    for item in results["skipped"]:
        ui.warn(f"Skipped '{item['condition']}': {item['reason']}")
    if results.get("llm"):
        stats = results["llm"]
        ui.note(f"  LLM: {stats['model']} | {stats['api_calls']} API calls | {stats['errors']} errors "
                f"(cached extractions reused)")

    cat = Table(box=ROUNDED, border_style="blue", title="Loop top-1 accuracy by category",
                title_style="bold white", expand=False)
    cat.add_column("Category", style="white", width=12)
    cat.add_column("n", justify="right", width=3)
    cat.add_column("Rules", justify="right", width=8)
    cat.add_column("Rules recall", justify="right", width=12)
    cat.add_column("Rules + LLM", justify="right", width=11)
    cat.add_column("LLM recall", justify="right", width=10)
    for row in results["by_category"]:
        cat.add_row(row["category"], str(row["n"]), _pct(row["rules"]), _pct(row["rules_recall"]),
                    _pct(row["llm"]), _pct(row["llm_recall"]))
    ui.console.print(cat)

    ui.console.print(Panel(Text(results["note"], style="italic yellow"),
                           border_style="yellow", title="Validity", title_align="left",
                           padding=(0, 1)))


def save(results: dict, path: Path = RESULTS_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2, ensure_ascii=False)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="RepairMind scenario evaluation (author-written complaints)")
    parser.add_argument("--rules-only", action="store_true", dest="rules_only",
                        help="evaluate the rule-based extractor only")
    parser.add_argument("--refresh-cache", action="store_true", dest="refresh_cache",
                        help="ignore cached LLM extractions and call the API again")
    args = parser.parse_args()

    results = evaluate(rules_only=args.rules_only, refresh_cache=args.refresh_cache)
    render(results)
    path = save(results)
    ui.console.print()
    ui.info(f"Results saved to [bold cyan]{path}[/bold cyan]")


if __name__ == "__main__":
    main()
