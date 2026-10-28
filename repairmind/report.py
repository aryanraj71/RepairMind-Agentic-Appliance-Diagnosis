"""Final diagnostic report: rich rendering plus JSON session export."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from rich.box import HEAVY, ROUNDED
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import DISCLAIMER, ui
from .beliefs import entropy, ranked

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"

SEVERITY_STYLE = {"low": "green", "medium": "yellow", "high": "red"}


def _alternatives_table(beliefs: Dict[str, float], fault_names: Dict[str, str]) -> Table:
    table = Table(box=ROUNDED, border_style="blue", expand=False,
                  title="Hypotheses considered", title_style="bold white")
    table.add_column("#", justify="right", style="dim", width=2)
    table.add_column("Fault hypothesis", width=34)
    table.add_column("Probability", justify="right", width=11)
    table.add_column("", width=28)
    for idx, (fid, prob) in enumerate(ranked(beliefs)):
        colour = ui.RANK_COLOURS[min(idx, len(ui.RANK_COLOURS) - 1)]
        label = Text(fault_names.get(fid, fid), style=colour if idx == 0 else "white")
        table.add_row(str(idx + 1), label, f"{prob:.3f}", ui.bar(prob, 26, colour))
    return table


def _evidence_table(symptom_matches: List[tuple], symptom_names: Dict[str, str],
                    qa_history: List[dict]) -> Table:
    table = Table(box=ROUNDED, border_style="blue", expand=False,
                  title="Supporting evidence", title_style="bold white")
    table.add_column("Type", style="dim", width=10)
    table.add_column("Evidence", style="white", width=68)
    table.add_column("Value", width=10)

    if symptom_matches:
        for tag, phrase in symptom_matches:
            table.add_row("symptom", f"{symptom_names.get(tag, tag)}  [dim](from \"{phrase}\")[/dim]",
                          Text("present", style="bright_green"))
    else:
        table.add_row("symptom", "[dim]no symptom keywords recognised in the description[/dim]", "-")

    for item in qa_history:
        answer = Text("YES", style="bright_green") if item["answer"] else Text("NO", style="red")
        table.add_row("question", item["text"], answer)
    return table


def _sources_table(results: List[dict]) -> Table:
    table = Table(box=ROUNDED, border_style="blue", expand=False,
                  title="Retrieved sources", title_style="bold white")
    table.add_column("Document", style="cyan", width=34)
    table.add_column("Chunk", style="dim", width=8)
    table.add_column("BM25", justify="right", width=6)
    table.add_column("Source", style="dim", width=46)
    for result in results:
        table.add_row(result["title"], result["ref"].split("#")[-1], f"{result['score']:.2f}",
                      result["source"].replace("Source: ", ""))
    return table


def render_report(session: dict) -> None:
    beliefs = session["final_beliefs"]
    fault_names = session["fault_names"]
    faults = session["fault_catalogue"]
    verification = session["verification"]

    order = ranked(beliefs)
    top_id, top_p = order[0]
    second_id, second_p = order[1] if len(order) > 1 else (top_id, 0.0)
    top = faults[top_id]
    confident = verification["confident"]

    header = Text()
    if confident:
        header.append("MOST LIKELY ISSUE: ", style="bold white")
        header.append(f"{top['name']}", style="bold bright_green")
        header.append(f"   (p = {top_p:.3f})", style="bright_green")
    else:
        header.append("INSUFFICIENT EVIDENCE", style="bold yellow")
        header.append(
            f"\nInsufficient evidence to distinguish between {top['name']} "
            f"(p = {top_p:.3f}) and {faults[second_id]['name']} (p = {second_p:.3f}).",
            style="yellow")
        header.append("\nRecommendation: arrange an inspection by a qualified technician "
                      "before any part is replaced.", style="yellow")

    device = session["device"]
    device_rows = [
        ("Device", f"{device['brand']} {device['device_type']}"),
        ("Model", device["model"] if device["model_known"]
         else "[yellow]unknown - generic knowledge used[/yellow]"),
        ("Session", session["session_id"]),
        ("Questions asked", f"{len(session['qa_history'])} (budget {verification['thresholds']['question_budget']})"),
        ("Stopping reason", verification["reason"].replace("_", " ")),
    ]

    h_before = session["entropy_initial"]
    h_after = session["entropy_final"]
    outcome_rows = [
        ("Severity", f"[{SEVERITY_STYLE.get(top['severity'], 'white')}]{top['severity'].upper()}[/]"),
        ("Repairability", top["repairability"]),
        ("Recommended next step", top["next_step"]),
    ]
    if not confident:
        outcome_rows.append(("Caution", "[yellow]Do not act on the leading hypothesis alone.[/yellow]"))

    uncertainty_rows = [
        ("Entropy before", f"{h_before:.3f} bits  (prior over {len(beliefs)} hypotheses)"),
        ("Entropy after", f"{h_after:.3f} bits"),
        ("Uncertainty reduced", f"{h_before - h_after:.3f} bits "
                                f"({100.0 * (h_before - h_after) / h_before:.1f}% of initial)"
         if h_before > 0 else "n/a"),
    ]

    body = Group(
        header,
        Text(),
        ui.key_value_panel("Session", device_rows, border="cyan"),
        _alternatives_table(beliefs, fault_names),
        _evidence_table(session["symptom_matches"], session["symptom_names"],
                        session["qa_history"]),
        _sources_table(session["final_retrieval"]["results"]),
        ui.key_value_panel("Assessment of the leading hypothesis", outcome_rows,
                           border="green" if confident else "yellow"),
        ui.key_value_panel("Uncertainty reduction", uncertainty_rows, border="blue"),
        Text(DISCLAIMER, style="italic yellow"),
    )
    ui.console.print(Panel(body, title="[bold white]DIAGNOSTIC ASSESSMENT[/bold white]",
                           title_align="left", border_style="bright_cyan", box=HEAVY,
                           padding=(1, 2)))


def build_session(device, description, symptom_matches, symptom_names_map, fault_names_map,
                  fault_catalogue, belief_history, qa_history, retrieval_initial,
                  retrieval_final, verification, model_note) -> dict:
    initial = belief_history[0]["beliefs"]
    final = belief_history[-1]["beliefs"]
    return {
        "session_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "tool": "RepairMind AI prototype v0.1",
        "device": device.to_dict(),
        "description": description,
        "symptom_matches": symptom_matches,
        "symptom_names": symptom_names_map,
        "fault_names": fault_names_map,
        "fault_catalogue": fault_catalogue,
        "belief_history": belief_history,
        "initial_beliefs": initial,
        "final_beliefs": final,
        "entropy_initial": entropy(initial),
        "entropy_final": entropy(final),
        "qa_history": qa_history,
        "initial_retrieval": retrieval_initial,
        "final_retrieval": retrieval_final,
        "verification": verification,
        "model_note": model_note,
        "disclaimer": DISCLAIMER,
    }


def save_session(session: dict, output_dir: Path = OUTPUT_DIR) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"report_{session['session_id']}.json"
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(session, handle, indent=2)
    return path
