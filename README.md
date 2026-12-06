<div align="center">

<img src="assets/logo.svg" width="84" alt="RepairMind logo" />

# RepairMind

### Agentic AI that diagnoses appliance faults the way a technician does

It reasons over competing hypotheses, asks only the most informative *safe* question,<br/>
grounds every step in the machine's own user manual, and says **"not sure"** instead of guessing.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React_18-Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036)](https://console.groq.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-256abf)](#)

[Demo](#-see-it-in-action) ·
[How it works](#-how-it-works) ·
[Evaluation](#-evaluation) ·
[Quick start](#-quick-start) ·
[Try it yourself](#-try-it-yourself) ·
[Project structure](#-project-structure)

<br/>

<img src="assets/screenshots/landing.png" alt="RepairMind landing page" width="100%" />

</div>

---

## 💡 The idea

Ask a chatbot why your washing machine is grinding and you get a confident one-shot
answer, with no idea how sure it really is. A good technician works differently: they keep
**several possible faults in mind**, ask **the one check that best separates them**,
update their belief, and only commit when the evidence is strong.

RepairMind turns that process into software. A **Bayesian engine** holds explicit
probabilities over six washing-machine faults and chooses every question by **expected
information gain**. A **large language model** (via Groq) does what LLMs are good at:
reading messy complaints in any language, finding and reading the user manual, and
explaining the result in plain words. The LLM never sets a probability and never decides
the verdict.

```text
OBSERVE → HYPOTHESIZE → RETRIEVE → ASK → VERIFY → UPDATE → DIAGNOSE
```

> **Design principle: the LLM reads, the Bayesian engine decides.**

## 🎬 See it in action

A real session, recorded from the app: Samsung **WW80T554DAN**, complaint *"Loud grinding
noise during spin and the whole machine shakes"*. RepairMind finds the exact manual, asks
two questions and reaches **worn drum bearing, p = 0.908**, with steps cited from page 59
of the official manual.

<div align="center">
<img src="assets/demo.gif" alt="RepairMind diagnosing a washing machine in two questions" width="100%" />
</div>

## ✨ Features

| Feature | What it does |
|---|---|
| 🧠 **Probabilistic reasoning** | Six competing fault hypotheses with live probabilities, updated by Bayes' rule after every symptom and answer. |
| 🎯 **Next-best question** | Every candidate question is scored by expected information gain; the most informative *safe* one is asked. In simulation it needs only **1.83 questions on average**. |
| 🛑 **Honest stopping** | A verifier only allows a confident verdict at p ≥ 0.75 *and* a 0.30 margin over the runner-up. Otherwise the result is "insufficient evidence". |
| 📘 **Manual agent** | Finds the user manual for the exact model (local library, then web search), **verifies the PDF really names the model**, and indexes it page by page. |
| 🔎 **Grounded answers** | Hybrid retrieval (BM25 + sentence embeddings, fused with RRF). Every step and chat answer cites its manual page. |
| 🌐 **Any language, any input** | Type, **speak** (Whisper) or **photograph the rating plate** (vision model). Handles English, Hindi, Hinglish and typos. |
| 🦺 **Safety first** | Technician-only checks (motor, brushes, wiring, panels) are never asked, and an output filter strips them from LLM text. |
| 🧭 **Beyond the model** | Problems outside the fault model (door, power, filling, leaks) get a guided walk through the manual's own troubleshooting table. |
| 📄 **Reports & history** | Accounts with salted PBKDF2 passwords, per-user history, and a readable **PDF report** for every diagnosis. |
| 🔌 **Works offline too** | Without an API key it falls back to transparent keyword rules and template explanations; cached manuals stay searchable. |

## 🖼️ Screenshots

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/screenshots/diagnosis-loop.png" alt="Question, information-gain ranking and belief state" />
      <p align="center"><b>The diagnostic loop.</b> Candidate questions ranked by information gain, with live belief bars and the remaining uncertainty.</p>
    </td>
    <td width="50%" valign="top">
      <img src="assets/screenshots/manual-popup.png" alt="Similar model manual pop-up" />
      <p align="center"><b>Manual agent.</b> There is no exact manual for WW80T554DAES3, so it offers the same-series manual and lets the user decide.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/screenshots/agent-working.png" alt="Agent trace while reading the complaint" />
      <p align="center"><b>Transparent agent trace.</b> Each step is logged: device check, manual lookup, LLM symptom extraction.</p>
    </td>
    <td width="50%" valign="top">
      <img src="assets/screenshots/new-diagnosis.png" alt="New diagnosis form" />
      <p align="center"><b>Multimodal input.</b> Type or speak the problem, or scan the rating plate for the model number.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top" align="center">
      <img src="assets/screenshots/ask-the-manual.png" alt="Ask the manual chat with page citations" width="78%" />
      <p align="center"><b>Ask the manual.</b> Answers come from the model's own PDF, and every sentence cites its page.</p>
    </td>
    <td width="50%" valign="top" align="center">
      <img src="assets/screenshots/pdf-report.png" alt="Downloadable PDF report" width="78%" />
      <p align="center"><b>PDF report.</b> A plain-language report an owner can keep or hand to a technician.</p>
    </td>
  </tr>
</table>

<details>
<summary><b>Full diagnosis report</b> (click to expand)</summary>
<br/>
<img src="assets/screenshots/report.png" alt="Full diagnosis report" width="100%" />
</details>

## 🔬 How it works

<img src="assets/screenshots/how-it-works.png" alt="How RepairMind works in four steps" width="100%" />

### The agentic loop

```mermaid
flowchart LR
    U([Complaint]) --> O[<b>OBSERVE</b><br/>symptom tags]
    O --> M[<b>RETRIEVE</b><br/>the manual]
    M --> H[<b>HYPOTHESIZE</b><br/>Bayesian prior]
    H --> V{<b>VERIFY</b><br/>confident?}
    V -- no --> A[<b>ASK</b><br/>max info gain]
    A --> UP[<b>UPDATE</b><br/>Bayes' rule]
    UP --> V
    V -- yes --> D([<b>DIAGNOSE</b><br/>cited steps])
    V -. out of questions .-> I([“Not sure”])
```

### Who does what

| The LLM (Groq) **reads** | The Bayesian engine **decides** |
|---|---|
| Extracts symptom tags from free text (English, Hindi, Hinglish, typos) | Holds the belief state over the 6 faults |
| Searches the web for the model's manual | Chooses every question by expected information gain |
| Reads display error codes in the manual and maps them to symptoms | Applies the safety filter (technician-only checks are never asked) |
| Reads the model number from a rating-plate photo | Decides when the evidence is sufficient (verifier) |
| Transcribes a spoken complaint (Whisper) | Produces the verdict and every probability |
| Explains the verdict and gives model-specific steps, citing pages | |

LLM output is constrained to the fault model's tag vocabulary, grounded in retrieved
passages, and passed through a safety filter. It cannot invent a question, because it would
have no likelihoods for it, and it cannot override the verifier.

### The math

Each fault $f$ starts with a prior $b(f)$. Every observed symptom or answer $e$ updates the
belief with Bayes' rule:

```math
b'(f) \;=\; \frac{b(f)\,P(e \mid f)}{\sum_{g} b(g)\,P(e \mid g)}
```

Uncertainty is the Shannon entropy of the belief state, in bits:

```math
H(b) \;=\; -\sum_{f} b(f)\,\log_2 b(f)
```

The next question $q$ is the safe one that maximises the **expected information gain**:

```math
\mathrm{EIG}(q) \;=\; H(b) \;-\; \Big[\,P(\text{yes})\,H(b \mid \text{yes}) \;+\; P(\text{no})\,H(b \mid \text{no})\,\Big],
\qquad P(\text{yes}) = \sum_{f} b(f)\,P(\text{yes} \mid f)
```

### Stopping rules

| Rule | Condition | Verdict |
|---|---|---|
| Confidence | top p ≥ 0.75 **and** margin over the 2nd ≥ 0.30 | ✅ sufficient evidence |
| Exhaustion | no safe question offers > 0.05 bits | ⚠️ no further useful questions |
| Budget | 4 questions asked | ⚠️ question budget reached |

Only the confidence rule allows a confident diagnosis. Stopping any other way is reported
as **insufficient evidence**. A "Not sure" answer leaves the beliefs unchanged but still
counts towards the budget.

<img src="assets/screenshots/safety.png" alt="Honest by design: says not sure, cites the manual, never asks you to open the machine" width="100%" />

### The manual agent

```mermaid
flowchart LR
    A[Brand + model] --> B{In local<br/>library?}
    B -- exact --> U[Use it]
    B -- similar series --> P[Ask the user:<br/>use it · upload · continue]
    B -- no --> W[Web search for<br/>the official PDF]
    W --> C{PDF names the<br/>model and brand?}
    C -- yes --> X[Split into page-numbered passages<br/>BM25 + embeddings index] --> U
    C -- no --> R[Reject: a wrong manual<br/>is never used] --> P
```

The chosen manual powers error-code lookup, the model-specific steps in the report (with
page numbers) and the **Ask the manual** chat.

### Architecture

```mermaid
flowchart TB
    subgraph Browser
      UI[React 18 + Vite SPA<br/>landing · diagnose · history · account]
    end
    subgraph Server["FastAPI server (app.py)"]
      API[JSON API + static files]
      ENG[Diagnostic engine<br/>engine · beliefs · questioner · verifier]
      SYM[Symptom extraction<br/>keyword rules + LLM]
      MAN[Manual agent<br/>search · verify · index]
      RET[Hybrid retrieval<br/>BM25 + MiniLM embeddings, RRF]
      GRD[Grounded generation<br/>explanations · steps · chat]
      AUTH[Accounts<br/>PBKDF2 + bearer tokens]
      PDF[PDF reports]
    end
    subgraph Data
      FM[(fault_model.json<br/>6 faults · 10 symptoms · 9 questions)]
      KB[(Knowledge base<br/>9 documents)]
      ML[(Manual library<br/>PDFs + indexes)]
      DB[(SQLite users)]
    end
    GROQ[[Groq API<br/>chat · web search · vision · Whisper]]
    UI <--> API
    API --> ENG & AUTH & PDF
    ENG --> SYM & MAN & RET & GRD
    ENG --- FM
    RET --- KB & ML
    MAN --- ML
    AUTH --- DB
    SYM & MAN & GRD -.-> GROQ
```

## 📊 Evaluation

<img src="assets/screenshots/proof.png" alt="Evaluation results shown on the landing page" width="100%" />

### 1. Questioning logic: simulated, `evaluate.py`

1000 cases sampled from the fault model with 10% answer noise (seed 20240501):

| Strategy | Questions | Top-1 accuracy | Mean entropy (bits) |
|---|:-:|:-:|:-:|
| One-shot (symptoms only) | 0 | 65.1% | 1.430 |
| Random safe questions | 3 | 66.9% | 1.082 |
| Information gain | 1 | 68.4% | 1.096 |
| Information gain | 3 | 71.4% | 0.847 |
| **RepairMind loop (verifier decides)** | **1.83 avg** | **71.9%** | 0.891 |

When the verifier says it is confident (80.6% of cases), it is right **77.7%** of the
time. Smarter questions beat more questions: RepairMind beats three random questions while
asking fewer than two.

> The simulated users come from the same likelihood model RepairMind reasons with, so this
> validates the *questioning logic*, not real-world accuracy.

### 2. Language understanding: written scenarios, `evaluate_scenarios.py`

40 author-written complaints in six categories (clear, paraphrase, typos, Hinglish/Hindi,
vague, negation), each with a known fault and expected symptom tags:

| Extractor | Symptom precision | Symptom recall | Accuracy from the complaint alone | Avg questions |
|---|:-:|:-:|:-:|:-:|
| Keyword rules | 88.1% | 45.7% | 40.0% | 2.45 |
| **Rules + LLM** (`qwen/qwen3.8-27b`) | **93.9%** | **95.1%** | **77.5%** | **1.57** |

Symptom recall by category, rules → LLM: **paraphrase 0% → 82%**, **typos 23% → 100%**,
**Hinglish 11% → 94%**. Accuracy *after* the follow-up questions is 82.5% for both,
because the questions carry most cases to the right fault either way. The LLM's value
shows up as fewer questions and a better starting point. These are test cases written by
the author, not field data.

Both result files live in [`outputs/`](outputs/) and are served to the landing page by
`GET /api/evaluation`.

## 🚀 Quick start

### Prerequisites

- **Python 3.10+**
- **Node.js 18+** (only to build the web UI)
- A free **Groq API key** from [console.groq.com/keys](https://console.groq.com/keys). Optional: without it the app runs on keyword rules.

### 1. Clone and install

```bash
git clone https://github.com/aryanraj71/RepairMind-Agentic-Appliance-Diagnosis.git
cd RepairMind-Agentic-Appliance-Diagnosis

pip install -r requirements.txt

cd web && npm install && npm run build && cd ..
```

### 2. Add your API key

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

Then open `.env` and set `GROQ_API_KEY=...`. The `.env` file is git-ignored, so your key
never leaves your machine.

### 3. Restore the sample manuals (optional, recommended)

Manual PDFs aren't stored in the repository. This command downloads the two sample
manuals listed in [`knowledge/manuals/library.json`](knowledge/manuals/library.json)
from the manufacturers' servers and indexes them:

```bash
python scripts/add_manual.py --restore
```

The Samsung manual works without a key. The LG manual is a scanned PDF, so it is read with
the vision model and needs `GROQ_API_KEY`.

### 4. Run

```bash
python app.py               # http://127.0.0.1:8765, opens your browser
```

On **Windows** you can double-click **`start.bat`** instead: it builds the UI the first
time and starts the server.

Sign in with the demo account **`demo@repairmind.app`** / **`repairmind123`** (the
*Try the demo account* button fills it in), or create your own. Accounts live only in
your local SQLite database. The demo account comes with a few sample sessions in
**History**.

## 🧪 Try it yourself

These inputs were run end to end on the live app. Verdicts and probabilities come from
the Bayesian engine and are stable; LLM wording can vary slightly between runs.

| Brand / model | Problem (type exactly) | Answers | Result |
|---|---|---|---|
| Samsung `WW80T554DAN` | `My washing machine makes a loud grinding noise during the spin cycle and vibrates a lot` | No · Yes | **Worn drum bearing**, p = 0.908, manual steps on p. 59 |
| Samsung `WW80T554DAN` | `The machine shows LC error and the water is not draining` | usually none | LC code read from the manual (p. 63) → **drain pump blockage**, filter steps p. 55 |
| Samsung `WW80T554DAN` | `Washing machine door is not getting closed` | pick the door problem, then follow the checks | Outside the fault model → **guided troubleshooting** from the manual |
| LG `FHM1207SDW` | `machine me paani drain nahi ho raha aur end me humming sound aata hai` | pop-up: *Use this manual* | Hinglish understood → **drain pump blockage**, p = 0.909 |
| LG `FHM1207ZDL` | `There is a rattling sound like coins in the drum when it spins` | Yes | **Foreign object**, p = 0.902 |
| *(leave empty)* | `it makes a strange noise sometimes` | No · No · Yes · Yes | **Insufficient evidence.** It refuses to guess (0.744 vs 0.235) |

The LG rows need the LG manual (step 3 with a key). Any other model triggers a live web
search for its manual.

## ⚙️ Configuration

All settings are environment variables, read from `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | *(empty)* | Enables the LLM features. Without it the app uses keyword rules and templates. |
| `GROQ_CHAT_MODEL` | auto | Model for extraction, explanations and chat (first available of `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, …) |
| `GROQ_SEARCH_MODEL` | auto | Model for web manual search (`groq/compound`, or `gpt-oss` browser search) |
| `GROQ_VISION_MODEL` | auto | Model for reading rating-plate photos and scanned manuals |
| `REPAIRMIND_OFFLINE` | `0` | `1` disables the live web manual search; cached and uploaded manuals still work |
| `REPAIRMIND_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-transformers model for dense retrieval |

Each Groq model has its own daily token budget on the free tier. On a rate limit the client
falls back to the next model automatically.

<details>
<summary><b>Other commands</b></summary>

```bash
python app.py --port 9000 --no-browser          # another port, no browser
python evaluate.py                              # simulated evaluation (no API key needed)
python evaluate_scenarios.py                    # 40 written complaints: rules vs rules + LLM
python scripts/add_manual.py --list             # show the manual library
python scripts/add_manual.py --brand Samsung --model WW80T554DAN --url <pdf-url>
python scripts/add_manual.py --brand LG --model FHM1207ZDL --file manual.pdf --ocr
```
</details>

<details>
<summary><b>REST API</b></summary>

All endpoints except auth, status and evaluation need `Authorization: Bearer <token>`.
Interactive docs are served at `/docs` while the app runs.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` · `/api/auth/login` | Create an account / sign in; returns a token |
| `GET` | `/api/auth/me` | Current user and usage stats |
| `GET` | `/api/status` | LLM, embeddings and manual-library status |
| `POST` | `/api/sessions` | Start a diagnosis `{brand, model, description}` |
| `GET` | `/api/sessions/{id}` | Session state: stage, beliefs, question, report |
| `POST` | `/api/sessions/{id}/answer` | Answer the current question: `yes`, `no` or `unsure` |
| `POST` | `/api/sessions/{id}/manual-decision` | Accept or decline a similar-model manual |
| `POST` | `/api/sessions/{id}/manual-upload` | Upload a manual PDF for the session |
| `POST` | `/api/sessions/{id}/chat` | Ask the manual a question |
| `POST` | `/api/identify-image` · `/api/transcribe` | Rating-plate photo → model · voice → text |
| `GET` | `/api/history` · `/api/history/{id}/pdf` | Past sessions · PDF report |
| `GET` | `/api/evaluation` | Evaluation results shown on the landing page |
</details>

## 📁 Project structure

```text
app.py                     FastAPI server: JSON API + built React app
start.bat                  one-click start for Windows
evaluate.py                simulated evaluation of the questioning logic
evaluate_scenarios.py      written-scenario evaluation (rules vs rules + LLM)
repairmind/
  engine.py                step-based diagnostic session used by the web app
  beliefs.py               priors, Bayesian updates, entropy
  questioner.py            expected information gain, safety filter, selection
  verifier.py              stopping / sufficiency rules
  symptoms.py              keyword rules (+ negation), LLM extraction, error codes
  manuals.py               manual agent: search, download, verify, index, cache
  retrieval.py             BM25 and hybrid BM25 + embeddings with reciprocal rank fusion
  grounding.py             grounded LLM tasks: error codes, report, Ask the manual
  llm.py                   Groq client: chat, JSON, web search, vision, fallbacks
  device.py                device validation + rating-plate photo reading
  auth.py                  accounts: PBKDF2 password hashes, bearer tokens (SQLite)
  pdf_report.py            downloadable PDF report
  embeddings.py            sentence-transformers (all-MiniLM-L6-v2), optional
web/                       React 18 + Vite frontend
knowledge/
  fault_model.json         6 faults, 10 symptoms, 8 safe + 1 technician-only question
  docs/*.md                9 generic knowledge-base documents
  manuals/library.json     manual library (PDFs and indexes are downloaded, not committed)
evaluation/scenarios.json  40 author-written complaints with ground truth
outputs/                   evaluation results and the demo account's sample sessions
scripts/add_manual.py      add, list, remove or restore manuals
assets/                    README images
```

## 🛠️ Tech stack

| Layer | Technology |
|---|---|
| Reasoning | Naive-Bayes belief updates, Shannon entropy, expected information gain (NumPy) |
| LLM | Groq: `qwen/qwen3.8-27b` (extraction, explanations, chat, vision), `gpt-oss-120b` / Compound (web search), `whisper-large-v3-turbo` (voice) |
| Retrieval | `rank_bm25` + `sentence-transformers/all-MiniLM-L6-v2`, reciprocal rank fusion |
| Documents | `pypdf`, `pdfplumber`, `beautifulsoup4` |
| Backend | FastAPI, Uvicorn, SQLite, PBKDF2-SHA256 |
| Frontend | React 18, Vite 5, hand-written CSS and SVG charts (no UI framework) |

## 🧭 Limitations and future work

- **Calibration.** Priors and likelihoods are hand-specified expert estimates, not yet
  calibrated on real service data. Calibrating them on curated real repair cases is the
  next step.
- **One appliance so far.** Only washing machines are modelled. The engine is
  domain-agnostic: a new appliance needs a new `fault_model.json` plus documents.
- **Manual availability.** Many manuals aren't freely downloadable as PDFs. The agent then
  offers a similar-model manual or an upload instead of guessing. Live manual search takes
  about 30–60 s on Groq's free tier.
- **Scanned manuals.** For image-only PDFs, only the pages the vision model can read are
  indexed (11 of 32 for the LG sample).
- **Planned:** audio classification of machine noises (phone recording → acoustic symptom
  tags) and cross-encoder reranking on top of the hybrid retrieval.

## ⚠️ Disclaimer

RepairMind is a **diagnostic aid, not a replacement for a certified technician**.
Probabilities come from a hand-specified likelihood model. Always unplug an appliance
before any check, and leave anything behind a panel to a professional.

## 📜 License

Released under the [MIT License](LICENSE). You are free to use, modify and distribute it.
Manufacturer manuals are not included in this repository; they are downloaded from their
official sources and remain the property of their owners.

---

<div align="center">

Built by **[Aryan Raj](https://github.com/aryanraj71)** as a final-year project.<br/>
If you find it useful, consider giving it a ⭐

</div>
