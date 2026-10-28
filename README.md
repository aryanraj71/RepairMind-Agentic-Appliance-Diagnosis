# RepairMind AI — Prototype v0.1

**A Multimodal Agentic Diagnostic System for Household Appliances** (terminal prototype).

RepairMind diagnoses washing-machine faults the way a technician does: it does not
give a one-shot answer. It holds six competing fault hypotheses with explicit
probabilities and runs an evidence-driven loop —

```
OBSERVE → HYPOTHESIZE → RETRIEVE → ASK → VERIFY → UPDATE → DIAGNOSE
```

The core of the system is the **Next-Best-Question agent**. At every step it scores
each candidate question by its *expected information gain*

```
EIG(q) = H(b) − [ P(yes)·H(b | yes) + P(no)·H(b | no) ]
```

over the current belief state `b`, filters out anything unsafe for a user to check,
and asks the single highest-value question. The answer updates the beliefs by Bayes'
rule. A verifier decides when the evidence justifies a diagnosis — and when it does
not, the system says so instead of guessing.

## Running it

```bash
pip install -r requirements.txt

python main.py --demo           # scripted drum-bearing case
python main.py --demo-unknown   # vague complaint, unknown model, insufficient evidence
python main.py                  # interactive session
python evaluate.py              # SIMULATED evaluation experiment
```

Add `--no-pause` to a demo to skip the pacing delays. Every session writes a full
JSON transcript (inputs, belief history, questions, answers, retrieved evidence,
result) to `outputs/report_<timestamp>.json`.

## What the demos show

**`--demo`** — a Samsung WW80T554DAN reported as *"loud grinding noise during the
spin cycle and vibrates a lot"*. Three symptoms are extracted, the prior shifts to
drum bearing (0.57), and two questions are enough to reach 0.909 with sufficient
evidence. Uncertainty falls from 2.540 to 0.575 bits.

**`--demo-unknown`** — *"it makes a strange noise sometimes"* with no model number.
No symptoms are extracted, so beliefs start at the prior. Four questions later the
leading hypothesis is at 0.744, just short of the 0.75 confidence rule, and the
report states plainly: *"Insufficient evidence to distinguish between Unbalanced or
overloaded drum and Worn suspension or shock absorbers"* and recommends professional
inspection. This is the honesty behaviour the design is built around.

In both runs the question table shows the deliberately useless control question
*"Is the machine white?"* scoring **0.000 bits** and the technician-only carbon-brush
check marked **BLOCKED**, which is how the selection and safety logic are evidenced.

## Stopping rules

The loop stops when any of these holds:

| Rule | Condition | Verdict |
|---|---|---|
| Confidence | top p ≥ 0.75 **and** margin over 2nd ≥ 0.30 | sufficient evidence |
| Exhaustion | no safe question offers > 0.05 bits | no further useful questions |
| Budget | 4 questions asked | question budget reached |

Only the confidence rule licenses a confident diagnosis. Stopping any other way is
reported as insufficient evidence.

## Layout

```
main.py                    CLI entry: interactive + --demo / --demo-unknown
evaluate.py                SIMULATED evaluation experiment
repairmind/
  device.py                device identification, model validation, OCR stub
  symptoms.py              rule-based symptom extraction, LLM + audio stubs
  beliefs.py               priors, naive-Bayes and yes/no updates, entropy
  questioner.py            expected information gain, safety filter, selection
  retrieval.py             BM25 over the local knowledge base
  verifier.py              stopping / sufficiency checks
  report.py                final report rendering + JSON export
  ui.py                    shared rich rendering helpers
knowledge/
  fault_model.json         6 faults, 10 symptoms, 8 safe + 1 technician question
  docs/*.md                9 prototype knowledge-base documents
outputs/                   saved JSON reports and eval_results.json
```

## Evaluation (SIMULATED)

`evaluate.py` generates 1000 simulated cases from a fixed seed: the true fault is
drawn from the priors, symptoms are sampled from `P(symptom | fault)`, and yes/no
answers from `P(yes | fault)` with **10% answer noise** to model a user who
misreports what they saw. Indicative results:

| Condition | Questions | Top-1 accuracy | Mean entropy |
|---|---|---|---|
| One-shot (symptoms only) | 0 | 65.1% | 1.430 |
| Random safe questions | 3 | 66.9% | 1.082 |
| Info-gain (RepairMind) | 3 | 71.4% | 0.847 |
| RepairMind loop (verifier decides) | 1.83 avg | **71.9%** | 0.891 |

The full loop beats three random questions while asking fewer than two on average,
and it stops with sufficient evidence in 80.6% of cases (77.7% top-1 accuracy on
those).

> **Validity.** The simulated users are generated from the same hand-specified
> likelihood model that RepairMind reasons with. The experiment validates the
> *questioning logic*, not real-world diagnostic accuracy. A real evaluation on
> curated fault cases is planned.

## Implemented in v0.1

- Manual device identification with validation and human-in-the-loop confirmation;
  unknown models are stated as unknown and never invented
- Rule-based symptom extraction with the matched phrase shown for every tag
- Bayesian belief state over 6 fault hypotheses, with entropy tracking in bits
- Expected-information-gain question selection with a `technician_only` safety filter
- BM25 retrieval over 36 chunks from 9 prototype knowledge-base documents, with a
  belief-aware query re-run against the final belief state
- Verifier with explicit stopping rules and non-overclaiming reports
- Rich terminal console and full JSON session export
- Simulated evaluation comparing one-shot, random and information-gain questioning

## Planned (stubs in place, not implemented)

- **Vision + OCR** device identification from a photo of the rating plate
  (`device.identify_from_image`)
- **Audio classifier** mapping a phone recording of the appliance to acoustic
  symptom tags (`symptoms.classify_audio`)
- **LLM symptom extraction** over free-form, multilingual and misspelled complaints
  (`symptoms.extract_symptoms_llm`)
- **Hybrid RAG**: dense vector retrieval fused with BM25 plus cross-encoder
  reranking (`retrieval.rerank_with_cross_encoder`)
- **Fine-tuned fault model** and likelihoods calibrated on curated real fault cases
- **FastAPI + React web app** and a research dashboard over the saved session JSON

## Disclaimer

Probabilities come from a hand-specified prototype likelihood model and are not yet
calibrated on real data. RepairMind is a diagnostic aid, not a replacement for a
certified technician.
