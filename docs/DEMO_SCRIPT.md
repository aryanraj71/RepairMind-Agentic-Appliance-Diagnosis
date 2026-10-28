# RepairMind AI — live demo script

About 8–10 minutes. Cases A, B and C below were rehearsed end to end on this machine
(voice and photo reading were tested with sample inputs, not a live microphone).

## Before you present

1. **Start the app:** double-click `start.bat` (or `python app.py`). The browser opens
   at http://127.0.0.1:8765. Check the header shows a green **Groq** dot and **2 manuals**.
2. **Make the manual pop-up instant:** in `.env` set `REPAIRMIND_OFFLINE=1` and restart.
   Without it, Case B searched the web for the exact manual first and took ~2 minutes to
   show the pop-up. It only switches off the *live web search* for manuals; the two downloaded manuals, the LLM, voice and photo reading all still work.
3. **Save tokens:** Groq's free tier gives each model a daily token budget. Don't run
   dozens of test diagnoses before the talk. If a model is rate-limited the app switches
   to another one automatically; if all are, it still works with the keyword rules.
4. Sign-in details: **demo@repairmind.app / repairmind123** (the *Try the demo account*
   button fills them in), or create your own account live — registration works.
5. Have a photo of a washing machine's rating label on the laptop (for the photo demo).

## Verified demo inputs (re-run on 29 Oct 2026)

Only two manuals are in the library: **Samsung WW80T554DAN** and **LG FHM1207ZDL**. Other
models trigger a slow web search and often end in "No manual found", so stick to these.

| # | Brand | Model | Problem (type exactly) | Answers to give | Result |
|---|---|---|---|---|---|
| A | Samsung | WW80T554DAN | `My washing machine makes a loud grinding noise during the spin cycle and vibrates a lot` | Object at door seal? **No** · Grinding when rotating by hand? **Yes** | Worn drum bearing, p = 0.908, manual steps p. 59 |
| B | LG | FHM1207SDW | `machine me paani drain nahi ho raha aur end me humming sound aata hai` | Pop-up: **Use this manual** · no questions | Drain pump blockage, p = 0.909, steps p. 21 (OE code) and p. 26 |
| C | *(empty)* | *(empty)* | `it makes a strange noise sometimes` | **No, No, Yes, Yes** | Insufficient evidence: unbalanced load 0.744 vs worn suspension 0.235 |
| D | Samsung | WW80T554DAN | `Washing machine door is not getting closed` | Pick the door problem · checks **No** · Fixed? **Yes** (or **No**) | Solved with your manual (or: contact Samsung customer care) |
| E | Samsung | WW80T554DAN | `The machine shows LC error and the water is not draining` | usually no questions | LC read from manual p. 63; drain pump blockage, p = 0.751, filter steps p. 55 |
| F | LG | FHM1207ZDL | `There is a rattling sound like coins in the drum when it spins` | Object at door seal? **Yes** | Foreign object, p = 0.902, step p. 26 |

Wording from the language model (the manual problems offered in D, step text) can vary
slightly between runs; verdicts and probabilities come from the Bayesian engine and are
stable. Case E sits just above the 0.75 threshold, so it may occasionally ask one question.

## The demo

### 1. Landing page — the idea, how it works, the proof (2 min, before signing in)
Start on the landing page and scroll down; don't sign in yet.

- **Hero:** the appliance ring (washing machines today, more appliances "soon") and the
  live preview of the bars converging on one fault. "RepairMind diagnoses faults like a
  technician: it keeps several possible faults with probabilities, asks only the most
  informative safe question, and refuses to guess when the evidence isn't enough."
- **How it works:** the 4 steps. Read the plain line for everyone; point at the small
  "under the hood" captions for the technical examiners.
- **Proof:**
  - The 4 numbers: 1.83 questions on average · 77.7% right when it says it's sure ·
    95% of symptoms caught in everyday language · 3 in 4 diagnosed from the words alone.
  - "Smarter questions beat more questions": no questions 65.1%, three random questions
    66.9%, RepairMind 71.9% with under two questions. Say it's *simulated*.
  - "Understands how people really talk": keywords vs LLM on paraphrases, typos and
    Hinglish (Hinglish 11% → 94% of symptoms caught).
  - Open **Full results** only if an examiner asks for the detail.
- **Safety:** the 3 promises (says "not sure", cites the manual page, never asks you to
  open the machine).
- Click **Sign in** in the top bar → **Try the demo account** → **Sign in**.

### 2. Case A — exact manual, confident diagnosis (3 min)
Type Brand **Samsung**, Model **WW80T554DAN**, Problem
`My washing machine makes a loud grinding noise during the spin cycle and vibrates a lot`
→ **Start diagnosis**.

- Green banner: *Manual in use: Samsung WW80T554DAN user manual (exact match), 76 pages,
  org.downloadcenter.samsung.com* — "the agent found the official manual for this model."
- **Why this question?** table: "every question is scored by expected information gain.
  *Is the machine white?* scores 0 bits, it's a control. The carbon-brush check is
  **Technician only** — the safety filter never asks a user to do it."
- Belief panel: the bars move after each answer; entropy falls.
- Answer **No** (no object in the door seal), then **Yes** (grinding when rotating by hand).
- Report: **Worn drum bearing, p = 0.908**, uncertainty 2.54 → 0.58 bits (77% removed).
  - *Explanation* is written by the LLM from the evidence, with citations.
  - *Steps from your manual* cite **p. 59** (level the feet, check the transit/shipping
    bolts, rebalance the load).
- **Ask the manual:** type *How do I clean the debris filter?* → answer cites **p. 55**.
- **Download PDF report:** a 2-page report an owner can read or hand to a technician
  (verdict, what to do, manual steps with page numbers, what it was based on).

### 3. Case B — Hinglish complaint + similar-model pop-up (2 min)
Brand **LG**, model **FHM1207SDW**, complaint:
`machine me paani drain nahi ho raha aur end me humming sound aata hai`

- Pop-up: *Similar model manual found — FHM1207ZDL*. Say: "it never silently uses the
  wrong manual; the user decides." Click **Use this manual** (or **Continue without
  manual** to show the generic path).
- Symptom chips marked **language model**: the LLM understood Hinglish
  ("paani drain nahi ho raha" → water not draining, "humming sound" → humming noise).
- Expect a confident **Drain pump blockage (p = 0.909)** with no questions — "when the
  complaint is already strong evidence, it doesn't ask unnecessary questions."
- Steps come from the LG manual: **p. 21** (the *OE* drainage code) and **p. 26** (check
  the drain filter and hose), labelled as coming from a similar-model manual.

### 4. Case C — honest "insufficient evidence" (1.5 min)
Leave Brand and Model empty (or type `unknown`), Problem
`it makes a strange noise sometimes` → **Start diagnosis**. Answer exactly:

| Question | Answer |
|---|---|
| Rotating the drum by hand gives a grinding sound? | **No** |
| Noise only during draining? | **No** |
| Noise goes away when run empty? | **Yes** |
| Machine walks across the floor? | **Yes** |

Result: **Insufficient evidence** between *Unbalanced load* and *Worn suspension*, with
a recommendation to call a technician. "This is the most important behaviour: it says
'not sure' instead of guessing."

### 5. Case D — a problem the model doesn't cover (1.5 min)
Brand **Samsung**, Model **WW80T554DAN**, Problem `Washing machine door is not getting closed`.

- RepairMind notices this is outside its diagnostic model (noise, vibration, drainage), so
  it does **not** ask noise questions. It searches the manual's troubleshooting table
  instead and asks **"Which of these is your problem?"** with the manual's matching
  entries and page numbers.
- Pick the door entry → answer the manual's checks (e.g. *Is laundry caught in the door?*)
  → **Did that fix the problem?**
  - **Yes** → "Solved with your manual".
  - **No** (or **None of these**) → "Contact Samsung customer care or an authorised
    Samsung service centre", with a list of what to have ready and what was checked.
- Say: "the Bayesian engine only reasons about faults it has a model for; for anything
  else it hands over to the manual and then to a human, instead of guessing."
- A mistyped model like **WW80T554XAN** shows the similar-manual pop-up with three choices:
  use it, upload the right manual, or continue without.

### 6. Multimodal inputs (1 min)
- **Speak:** click *Speak*, say the complaint in Hindi or English, *Stop* — Whisper
  transcribes it into the box.
- **Scan rating plate:** upload the label photo → brand and model are filled in, marked
  *please confirm* (human in the loop, a model number is never guessed).

### 7. History (30 s)
The **History** tab shows the diagnoses you just ran: how many were confident, average
questions, uncertainty removed, and each session (downloadable as a PDF report).

## Likely questions

**Why not just ask ChatGPT?** A chatbot gives a one-shot answer with no calibrated
uncertainty and can't say how sure it is. RepairMind keeps explicit probabilities,
chooses questions mathematically, stops only on a stated rule, and the LLM is restricted
to reading and explaining — it can't change a probability or the verdict.

**Where do the probabilities come from?** A hand-specified expert likelihood model
(`knowledge/fault_model.json`): priors and P(symptom | fault). Not yet calibrated on
real repair data — that is the main future-work item, and the app says so.

**How do you stop hallucination?** The LLM's symptom output is constrained to a fixed
tag vocabulary; manual answers must cite retrieved pages and say "not covered" otherwise
(e.g. error code 5C isn't in the Samsung manual and the system says so); a safety filter
removes technician-only steps.

**What is RAG here?** The manual PDF is split into page-numbered passages, indexed with
BM25 and sentence embeddings, fused with reciprocal rank fusion; the top passages are
the only context the LLM sees.

**What if the manual is for the wrong model?** The agent checks the PDF text for the
model number and brand. Exact match → used; same series → the user is asked; otherwise
rejected.

**Is it accurate?** Simulated results validate the questioning logic; the scenario set
tests language understanding. Neither is field accuracy — a real evaluation on curated
repair cases is planned.

**Why naive Bayes?** Transparent and auditable: every update can be shown and checked,
which matters for a safety-relevant diagnostic aid.

## If something goes wrong

| Problem | Fix |
|---|---|
| Header shows LLM grey / rate-limit messages | Keep going — rules-only mode still diagnoses; mention the fallback |
| Manual search spins for a long time | Set `REPAIRMIND_OFFLINE=1` in `.env` and restart |
| Page blank or server closed | Re-run `start.bat`, refresh the browser |
| Microphone blocked | Allow mic for 127.0.0.1 in the browser's site settings, or type instead |
