"""RepairMind AI - terminal prototype (v0.1).

Runs the agentic diagnostic loop for washing-machine faults:
    OBSERVE -> HYPOTHESIZE -> RETRIEVE -> ASK -> VERIFY -> UPDATE -> DIAGNOSE

    python main.py                 interactive session
    python main.py --demo          scripted drum-bearing case
    python main.py --demo-unknown  scripted vague case with an unknown model
"""

from __future__ import annotations

import argparse
from typing import Dict, List, Optional

from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from repairmind import APP_SUBTITLE, APP_TITLE, beliefs as bel, device as dev
from repairmind import questioner, report, retrieval, symptoms, ui, verifier

# --------------------------------------------------------------------------- #
# Scripted demo inputs
# --------------------------------------------------------------------------- #

DEMO = {
    "name": "demo",
    "device": {"device_type": "washing machine", "brand": "Samsung", "model": "WW80T554DAN"},
    "description": ("My washing machine makes a loud grinding noise during the spin cycle "
                    "and vibrates a lot"),
    # Answers are generated to be consistent with a true drum-bearing fault:
    # yes whenever P(yes | drum_bearing) >= 0.5.
    "answer_rule": "drum_bearing",
}

DEMO_UNKNOWN = {
    "name": "demo-unknown",
    "device": {"device_type": "washing machine", "brand": "unknown", "model": "unknown"},
    "description": "it makes a strange noise sometimes",
    # A deliberately ambiguous answer pattern: the machine vibrates and walks,
    # and is quiet when empty, which is consistent with BOTH an unbalanced load
    # and worn suspension. The loop should exhaust its budget and refuse to pick.
    "answers": {
        "q_drum_rotate": False,
        "q_drum_play": False,
        "q_drain_only": False,
        "q_empty_quiet": True,
        "q_object_visible": False,
        "q_walks": True,
        "q_burning": False,
        "q_white": True,
    },
}


def scripted_answer(script: dict, question: dict) -> bool:
    if "answer_rule" in script:
        return question["p_yes_given_fault"][script["answer_rule"]] >= 0.5
    return bool(script["answers"].get(question["id"], False))


# --------------------------------------------------------------------------- #
# Diagnostic session
# --------------------------------------------------------------------------- #

def run_session(script: Optional[dict] = None, pauses: bool = False) -> None:
    interactive = script is None
    model = bel.load_fault_model()
    fault_names = bel.fault_names(model)
    symptom_names = bel.symptom_names(model)
    questions = model["questions"]

    ui.banner(APP_TITLE, APP_SUBTITLE)
    if script is not None:
        ui.note(f"  Running scripted '{script['name']}' mode - no user input required.")

    # ---------------- 1 OBSERVE ----------------
    ui.stage(1, "OBSERVE", "device identification and symptom extraction")
    device = dev.identify_device(scripted=script["device"] if script else None)
    ui.pause(0.5, pauses)

    if interactive:
        description = Prompt.ask("\n  Describe the problem in your own words")
    else:
        description = script["description"]
        ui.console.print()
        ui.info(f'Reported problem: [white]"{description}"[/white]')

    matches = symptoms.extract_symptoms(description)
    symptom_tags = [tag for tag, _ in matches]
    ui.console.print()
    symptoms.render_symptom_table(matches, symptom_names)
    ui.pause(0.6, pauses)

    # ---------------- 2 HYPOTHESIZE ----------------
    ui.stage(2, "HYPOTHESIZE", "prior beliefs updated with the reported symptoms")
    prior = bel.priors(model)
    ui.console.print(ui.belief_table(prior, fault_names, title="Prior distribution (before evidence)"))
    ui.note(f"  Entropy of prior: {bel.entropy(prior):.3f} bits "
            f"(maximum for {len(prior)} hypotheses: {bel.max_entropy(prior):.3f} bits)")
    ui.pause(0.4, pauses)

    current = bel.update_with_symptoms(prior, model, symptom_tags)
    belief_history: List[dict] = [
        {"step": "prior", "detail": "fault-model priors", "beliefs": prior,
         "entropy": bel.entropy(prior)}
    ]
    if symptom_tags:
        ui.console.print()
        ui.console.print(ui.belief_table(current, fault_names,
                                         title="Posterior after naive-Bayes symptom update",
                                         previous=prior))
        ui.note(f"  Entropy after symptoms: {bel.entropy(current):.3f} bits "
                f"(reduced by {bel.entropy(prior) - bel.entropy(current):.3f} bits)")
        belief_history.append({"step": "symptoms",
                               "detail": "applied symptoms: " + ", ".join(symptom_tags),
                               "beliefs": current, "entropy": bel.entropy(current)})
    else:
        ui.warn("No symptoms extracted - beliefs remain at the prior distribution.")
    ui.pause(0.6, pauses)

    # ---------------- 3 RETRIEVE ----------------
    ui.stage(3, "RETRIEVE", "BM25 over the local knowledge base")
    kb = retrieval.KnowledgeBase()
    ui.note(f"  Indexed {len(kb.chunks)} chunks from {kb.n_documents} knowledge-base documents.")
    query, results = retrieval.retrieve_for_state(kb, symptom_tags, current,
                                                  fault_names, symptom_names)
    retrieval.render_results(query, results)
    retrieval_initial = {"query": query, "results": results}
    ui.pause(0.6, pauses)

    # ------------- 4/5/6 ASK -> UPDATE -> VERIFY loop -------------
    asked_ids: List[str] = []
    qa_history: List[dict] = []
    round_no = 0

    while True:
        result = verifier.verify(current, questions, asked_ids)

        if round_no > 0 or result.should_stop:
            label = f"round {round_no}" if round_no else "initial sufficiency check"
            ui.stage(6, "VERIFY", label)
            verifier.render(result, fault_names)
            ui.pause(0.5, pauses)

        if result.should_stop:
            break

        round_no += 1

        # ---- 4 ASK ----
        ui.stage(4, "ASK", f"next-best-question selection (round {round_no})")
        rows = questioner.score_questions(current, questions, asked_ids)
        chosen = questioner.select_question(current, questions, asked_ids)
        questioner.render_question_table(rows, chosen["id"] if chosen else None)
        if chosen is None:
            ui.warn("No safe questions remain.")
            break

        ui.console.print(Panel(f"[bold white]{chosen['text']}[/bold white]",
                               title=f"Question {round_no} - selected "
                                     f"({chosen['gain']:.3f} bits expected gain)",
                               title_align="left", border_style="bright_green", padding=(0, 1)))
        ui.pause(0.4, pauses)

        if interactive:
            answer = Confirm.ask("  Your answer", default=False)
        else:
            answer = scripted_answer(script, chosen["question"])
            ui.info(f"Scripted answer: [bold]{'YES' if answer else 'NO'}[/bold]")
        ui.pause(0.4, pauses)

        # ---- 5 UPDATE ----
        ui.stage(5, "UPDATE", f"Bayesian belief update (round {round_no})")
        before = current
        current = bel.update(before, chosen["question"], answer)
        ui.console.print(ui.belief_table(
            current, fault_names,
            title=f"Belief update after Q{round_no} = {'YES' if answer else 'NO'}",
            previous=before))
        h_before, h_after = bel.entropy(before), bel.entropy(current)
        ui.note(f"  Entropy {h_before:.3f} -> {h_after:.3f} bits "
                f"(actual reduction {h_before - h_after:+.3f}, expected {chosen['gain']:.3f})")

        asked_ids.append(chosen["id"])
        qa_history.append({
            "round": round_no, "id": chosen["id"], "text": chosen["text"],
            "safety": chosen["safety"], "answer": answer,
            "expected_gain_bits": round(chosen["gain"], 4),
            "p_yes_expected": round(chosen["p_yes"], 4),
            "entropy_before": round(h_before, 4), "entropy_after": round(h_after, 4),
        })
        belief_history.append({
            "step": f"question_{round_no}", "detail": f"{chosen['id']} = {'yes' if answer else 'no'}",
            "beliefs": current, "entropy": h_after,
        })
        ui.pause(0.5, pauses)

    # ---------------- 7 DIAGNOSE ----------------
    ui.stage(7, "DIAGNOSE", "final assessment and evidence package")
    final_query, final_results = retrieval.retrieve_for_state(kb, symptom_tags, current,
                                                              fault_names, symptom_names)
    ui.note("  Re-running retrieval against the final belief state to attach evidence.")
    retrieval.render_results(final_query, final_results)
    ui.pause(0.5, pauses)

    session = report.build_session(
        device=device, description=description,
        symptom_matches=[list(m) for m in matches],
        symptom_names_map=symptom_names, fault_names_map=fault_names,
        fault_catalogue=model["faults"], belief_history=belief_history,
        qa_history=qa_history, retrieval_initial=retrieval_initial,
        retrieval_final={"query": final_query, "results": final_results},
        verification=result.to_dict(), model_note=model["note"],
    )
    ui.console.print()
    report.render_report(session)

    path = report.save_session(session)
    ui.console.print()
    ui.info(f"Full session saved to [bold cyan]{path}[/bold cyan]")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="RepairMind AI - agentic diagnostic prototype for washing machines")
    parser.add_argument("--demo", action="store_true",
                        help="scripted drum-bearing case (non-interactive)")
    parser.add_argument("--demo-unknown", action="store_true", dest="demo_unknown",
                        help="scripted vague case with an unknown model (non-interactive)")
    parser.add_argument("--no-pause", action="store_true",
                        help="disable the pauses used to pace scripted demos")
    args = parser.parse_args()

    if args.demo and args.demo_unknown:
        parser.error("choose either --demo or --demo-unknown, not both")

    if args.demo:
        run_session(DEMO, pauses=not args.no_pause)
    elif args.demo_unknown:
        run_session(DEMO_UNKNOWN, pauses=not args.no_pause)
    else:
        run_session(None, pauses=False)


if __name__ == "__main__":
    main()
