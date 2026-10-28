# RepairMind AI — v1.0

**A Multimodal Agentic Diagnostic System for Household Appliances** (washing machines).

RepairMind diagnoses washing-machine faults the way a technician does: it does not
give a one-shot answer. It holds six competing fault hypotheses with explicit
probabilities and runs an evidence-driven loop —

```
OBSERVE → HYPOTHESIZE → RETRIEVE → ASK → VERIFY → UPDATE → DIAGNOSE
```

v1.0 turns the v0.1 terminal prototype into a working web application: user
accounts, a Groq-powered LLM layer that reads complaints in any language, a **manual
agent** that finds the user manual for the exact model on the web and grounds the
diagnosis in it, rating-plate photo reading, hybrid retrieval, and a landing page that
explains the method and shows the evaluation results.

## Design principle: the LLM reads, the Bayesian engine decides

| The LLM (Groq) does | The Bayesian engine does |
|---|---|
| Extract symptom tags from free text — English, Hindi, Hinglish, typos | Hold the belief state over 6 faults |
| Search the web for the model's manual (Groq Compound web search) | Choose every question by expected information gain |
| Read display error codes in the manual and map them to symptoms | Apply the safety filter (technician-only checks are never asked) |
| Read the model number from a rating-plate photo | Decide when the evidence is sufficient (verifier) |
| Transcribe a spoken complaint (Whisper, any language) | Produce the verdict and every probability |
| Explain the verdict and give model-specific steps, citing manual pages | |
| Answer "Ask the manual" questions, citing pages | |

**Groq models used** (picked automatically from what the key can access):
`qwen/qwen3.8-27b` for extraction, explanations, chat and rating-plate vision;
`openai/gpt-oss-120b` with its built-in browser search for finding manuals; and
`whisper-large-v3-turbo` for voice input. Each Groq model has its own daily token
budget, so on a rate limit the client falls back to the next model automatically.

The LLM never sets a probability, never invents a question (it would have no
likelihoods) and never overrides the verifier. Its outputs are constrained to the
fault model's tag vocabulary, grounded in retrieved passages, and passed through a
safety filter that removes technician-only steps (motor, brushes, wiring, panels).

## Running it

```bash
pip install -r requirements.txt
# put your Groq key in .env  (GROQ_API_KEY=...)  - see .env.example
npm --prefix web install && npm --prefix web run build     # once
python app.py                  # web app on http://127.0.0.1:8765 (opens the browser)
```

On Windows, `start.bat` does the build (first time) and starts the server.
Demo account: **demo@repairmind.app / repairmind123** (or create an account).

Without a Groq key everything still runs: symptom extraction falls back to the
transparent keyword rules, explanations use a template, and cached/uploaded manuals
are still searchable.

Other entry points:

```bash
python main.py --demo            # v0.1 terminal mode, scripted drum-bearing case
python main.py --demo-unknown    # terminal mode, vague complaint, insufficient evidence
python evaluate.py               # SIMULATED evaluation of the questioning logic
python evaluate_scenarios.py     # 40 author-written complaints: rules vs rules+LLM
python scripts/add_manual.py --brand Samsung --model WW80T554DAN --url <pdf-url>
python scripts/smoke_test.py     # end-to-end API check (uses a throwaway account)
```

## The manual agent

When the user enters a brand and model, the manual agent:

1. checks the local manual library (cached downloads and uploads);
2. otherwise asks Groq Compound to search the web for the official manual PDF;
3. downloads candidates and **verifies the PDF actually names the model** (or its
   series) and the brand — a wrong manual is rejected, never used;
4. splits it into page-numbered passages and indexes them (BM25 + embeddings).

What happens next depends on the match:

| Match | Behaviour |
|---|---|
| Exact model | Used automatically; the UI shows which manual and where it came from |
| Similar model (same series, e.g. WW80T554DAES3 for WW80T554DAN) | Pop-up asks the user whether to use it. **Yes** → used, and labelled "similar model" everywhere. **No** → continue with the generic knowledge base |
| Not found | Pop-up offers **Upload PDF** or **Continue without manual** |
| Model unknown | Search skipped; generic knowledge base (same as v0.1) |

The manual then powers error-code lookup, the model-specific steps in the report
(with page numbers) and the "Ask the manual" chat.

Manual library at the time of writing (official manuals from the manufacturers'
download servers):

| Manual | Pages | Covers | Try |
|---|---|---|---|
| Samsung WW80T554DAN user manual | 76 | WW80T554DAN, WW8*T series | `WW80T554DAN` (exact), `WW80T554DAES3` (similar → pop-up) |
| LG FHM1207ZDL owner's manual | 32 (scanned; text read with the vision model) | FHM1207ZDL | `FHM1207ZDL` (exact), `FHM1207SDW` (similar → pop-up) |

Add more with `python scripts/add_manual.py`. Scanned PDFs without a text layer can be
added with `--ocr` (uses the vision model).

## Problems outside the diagnostic model

The fault model covers noise, vibration and drainage faults. When a complaint is only
about something else (door, power, water filling, leaks, heating), RepairMind does not
ask unrelated questions or guess. It searches the manual's troubleshooting table, asks
the user to confirm which matching problem they have, walks through the manual's own
checks as yes/no questions (with page numbers), and ends with "Solved with your manual"
or "Contact customer care or an authorised service centre".

## Stopping rules (unchanged from v0.1)

| Rule | Condition | Verdict |
|---|---|---|
| Confidence | top p ≥ 0.75 **and** margin over 2nd ≥ 0.30 | sufficient evidence |
| Exhaustion | no safe question offers > 0.05 bits | no further useful questions |
| Budget | 4 questions asked | question budget reached |

Only the confidence rule licenses a confident diagnosis. Stopping any other way is
reported as insufficient evidence. A "Not sure" answer leaves the beliefs unchanged
but still counts towards the budget.

## Layout

```
app.py                     FastAPI server: JSON API + built React app
main.py                    v0.1 terminal mode (--demo / --demo-unknown / interactive)
evaluate.py                SIMULATED evaluation of the questioning logic
evaluate_scenarios.py      author-written scenario evaluation (rules vs rules+LLM)
repairmind/
  engine.py                step-based diagnostic session used by the web app
  beliefs.py               priors, naive-Bayes and yes/no updates, entropy
  questioner.py            expected information gain, safety filter, selection
  verifier.py              stopping / sufficiency checks
  symptoms.py              keyword rules (+negation), LLM extraction, error codes
  manuals.py               manual agent: search, download, verify, index, cache
  retrieval.py             BM25 (v0.1) and hybrid BM25 + embeddings with RRF
  grounding.py             grounded LLM tasks: error codes, report, Ask the manual
  llm.py                   Groq client: chat, JSON, Compound web search, vision
  device.py                device validation + rating-plate photo reading
  auth.py                  accounts: PBKDF2 password hashes, bearer tokens (SQLite)
  embeddings.py            sentence-transformers (all-MiniLM-L6-v2), optional
  report.py, ui.py         terminal rendering + JSON export (v0.1)
web/                       React (Vite) frontend
knowledge/
  fault_model.json         6 faults, 10 symptoms, 8 safe + 1 technician question
  docs/*.md                9 generic knowledge-base documents
  manuals/                 manual library (PDFs and indexes are git-ignored)
evaluation/scenarios.json  40 author-written complaints with ground truth
docs/API.md                HTTP API contract
outputs/                   saved session JSON, eval_results.json, scenario_results.json
```

## Evaluation

**Simulated (`evaluate.py`).** 1000 cases sampled from the fault model with 10%
answer noise:

| Condition | Questions | Top-1 accuracy | Mean entropy |
|---|---|---|---|
| One-shot (symptoms only) | 0 | 65.1% | 1.430 |
| Random safe questions | 3 | 66.9% | 1.082 |
| Info-gain (RepairMind) | 3 | 71.4% | 0.847 |
| RepairMind loop (verifier decides) | 1.83 avg | **71.9%** | 0.891 |

> The simulated users come from the same likelihood model RepairMind reasons with,
> so this validates the *questioning logic*, not real-world accuracy.

**Scenarios (`evaluate_scenarios.py`).** 40 author-written complaints across six
categories (clear, paraphrase, typos, Hinglish/Hindi, vague, negation), each with a
known fault and expected symptom tags. It measures how well the *extractor*
understands real language — rules only vs rules + LLM — through symptom
precision/recall and one-shot accuracy:

| Extractor | Symptom precision | Symptom recall | Accuracy from complaint alone | Avg questions |
|---|---|---|---|---|
| Keyword rules | 88.1% | 45.7% | 40.0% | 2.45 |
| Rules + LLM (`qwen/qwen3.8-27b`) | 93.9% | **95.1%** | **77.5%** | **1.57** |

Recall by category, rules → LLM: paraphrase 0% → 82%, typos 23% → 100%, Hinglish/Hindi
11% → 94%. Accuracy *after* the follow-up questions is 82.5% for both, because the
scripted answers come from the same likelihood model and carry most cases to the right
fault either way; the extractor's value shows up as fewer questions and a better
starting point. Results are written to `outputs/scenario_results.json` and shown on the
landing page's Proof section. These are test cases written by the author, not field data.

## Limitations and future work

- Priors and likelihoods are hand-specified expert estimates, not calibrated on real
  service data; calibration on curated real repair cases is the next step.
- Only washing machines are modelled; the engine is domain-agnostic (a new appliance
  is a new `fault_model.json` plus documents).
- Many manuals are not freely downloadable as PDFs; the agent then offers a
  similar-model manual or an upload instead of guessing. Live manual search uses
  Groq browser search, which takes ~30–60 s and is token-heavy on the free tier
  (`REPAIRMIND_OFFLINE=1` disables it; cached and uploaded manuals still work).
- The LG manual is a scanned PDF; only the pages the vision model could read (11 of
  32, including troubleshooting) are indexed.
- Audio classification of machine noises (phone recording → acoustic symptom tags)
  remains planned (`symptoms.classify_audio`); cross-encoder reranking is planned
  on top of the hybrid retrieval.

## Disclaimer

Probabilities come from a hand-specified likelihood model and are not yet calibrated
on real data. RepairMind is a diagnostic aid, not a replacement for a certified
technician.
