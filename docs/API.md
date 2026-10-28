# RepairMind v1.0 — HTTP API contract

Backend: FastAPI (`python app.py`, port 8765). All JSON. The React app in `web/` is
served from `/` (built into `web/dist`); during development Vite proxies `/api` to
`http://localhost:8765`.

## Authentication (accounts)

Every endpoint except `GET /api/status`, `POST /api/auth/register` and
`POST /api/auth/login` requires `Authorization: Bearer <token>`. A missing, expired or
invalid token returns **401** — the frontend then shows the sign-in screen. Store the
token in `localStorage` (wrapped in try/catch). Diagnosis sessions and history belong to
the signed-in user; other users' sessions return 404.

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/auth/register` | `{name, email, password}` (password ≥ 8 chars) | `{token, user}` (409 if email exists, 422 on validation) |
| POST | `/api/auth/login` | `{email, password}` | `{token, user}` (401 on wrong credentials) |
| GET | `/api/auth/me` | – | `{user, stats}` |
| POST | `/api/auth/logout` | – | `{ok: true}` |
| POST | `/api/auth/password` | `{current_password, new_password}` | `{ok: true}` (400 if current is wrong) |

```json
"user":  {"id": 1, "name": "Sangeet", "email": "you@example.com", "initials": "S",
          "created_at": "2026-10-28T22:15:00"},
"stats": {"sessions": 12, "confident": 8, "last_session": "2026-10-28T22:40:11"}
```

A demo account is seeded on first start: **demo@repairmind.app / repairmind123**.

## Session lifecycle

```
POST /api/sessions                       stage = "finding_manual"   (manual agent runs in background)
   poll GET /api/sessions/{id} until stage != "finding_manual"
stage = "manual_decision"                -> pop-up (similar manual found, or none found)
   POST /api/sessions/{id}/manual-decision {"use": true|false}
   POST /api/sessions/{id}/manual-upload   (multipart "file")
stage = "asking"                         -> show session.question, Yes / No / Not sure
   POST /api/sessions/{id}/answer {"answer": "yes"|"no"|"unsure"}
stage = "done"                           -> show session.report
any stage after finding_manual:
   POST /api/sessions/{id}/chat {"question": "..."}   ("Ask the manual")
stage = "error"                          -> show session.error
```

An exact manual match skips `manual_decision` and goes straight to `asking` (or
`done` if the complaint alone is already sufficient evidence). An unknown model skips
the manual search entirely (`manual.status = "skipped"`).

## Endpoints

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/status` | – | Status object |
| POST | `/api/identify-image` | multipart `file` (photo of rating plate) | Identify result |
| POST | `/api/transcribe` | multipart `file` (audio, e.g. `complaint.webm` from MediaRecorder) | `{text, language, model}` (503 if no key) |
| POST | `/api/sessions` | `{device_type, brand, model, description}` | Session |
| GET | `/api/sessions/{id}` | – | Session |
| POST | `/api/sessions/{id}/manual-decision` | `{use: bool}` | Session |
| POST | `/api/sessions/{id}/manual-upload` | multipart `file` (PDF) | Session |
| POST | `/api/sessions/{id}/answer` | `{answer: "yes"\|"no"\|"unsure"}` | Session |
| POST | `/api/sessions/{id}/chat` | `{question: str}` | Session (with `chat` appended) |
| GET | `/api/history` | – | History object |
| GET | `/api/history/{session_id}` | – | Raw saved session JSON |
| GET | `/api/evaluation` | – | `{simulated: {...}\|null, scenarios: {...}\|null}` |

Errors: HTTP 4xx/5xx with `{"detail": "message"}`.

## Status object

```json
{
  "version": "1.0.0",
  "llm": {"available": true, "chat_model": "llama-3.3-70b-versatile",
          "search_model": "groq/compound", "vision_model": "meta-llama/llama-4-scout-17b-16e-instruct",
          "message": "Groq connected"},
  "embeddings": true,
  "manual_library": [{"id": "samsung_ww80t554daes3", "title": "...", "brand": "Samsung",
                      "models": ["WW80T554DAES3"], "pages": 76, "source_domain": "manuall.co.uk"}],
  "fault_count": 6,
  "question_count": 9
}
```

## Identify result

```json
{"ok": true, "device_type": "washing machine", "brand": "Samsung", "model": "WW80T554DAN",
 "confidence": 0.8, "raw_text": "text read from the plate", "message": "Please confirm the details"}
```

## Session object

```json
{
  "id": "20261028_221500_ab12",
  "stage": "finding_manual | manual_decision | asking | done | error",
  "error": null,
  "device": {"device_type": "washing machine", "brand": "Samsung", "model": "WW80T554DAN",
             "model_known": true, "label": "Samsung washing machine (WW80T554DAN)"},
  "description": "loud grinding noise during spin",

  "events": [{"time": "22:15:01", "stage": "OBSERVE", "level": "info|ok|warn", "message": "..."}],

  "manual": {
    "status": "skipped | searching | exact | similar | not_found | uploaded | declined",
    "in_use": false,
    "requested_model": "WW80T554DAN",
    "message": "Exact manual not found. Found a manual for a similar model: WW80T554DAES3 (same WW80T554 series).",
    "candidate": {
      "id": "samsung_ww80t554daes3", "title": "Samsung WW80T554DAES3 user manual",
      "brand": "Samsung", "models": ["WW80T554DAES3"], "matched_model": "WW80T554DAES3",
      "match": "exact | similar | uploaded", "source_url": "https://...", "source_domain": "manuall.co.uk",
      "pages": 76, "chunks": 210
    }
  },

  "llm": {"available": true, "model": "llama-3.3-70b-versatile"},

  "symptoms": [{"tag": "grinding_noise", "name": "Grinding or rough metallic noise",
                "phrase": "grinding", "source": "rule | llm | error_code", "confidence": 1.0,
                "note": ""}],
  "error_codes": [{"code": "4C", "found": true, "meaning": "Water supply problem", "page": 54,
                   "tags": ["water_not_draining"]}],

  "fault_names": {"drum_bearing": "Worn drum bearing", "...": "..."},
  "beliefs": {"drum_bearing": 0.57, "...": 0.1},
  "belief_history": [{"step": "prior", "detail": "fault-model priors", "beliefs": {}, "entropy": 2.54}],
  "entropy": 1.62,
  "entropy_initial": 2.54,
  "max_entropy": 2.585,

  "question": {"id": "q_drum_rotate", "text": "...", "gain": 0.31, "p_yes": 0.48, "round": 1},
  "candidates": [{"id": "q_drum_rotate", "text": "...", "safety": "safe_user | technician_only",
                  "blocked": false, "is_control": false, "p_yes": 0.48, "gain": 0.31, "chosen": true}],
  "qa_history": [{"round": 1, "id": "q_object_visible", "text": "...", "answer": "yes | no | unsure",
                  "expected_gain_bits": 0.376, "entropy_before": 1.62, "entropy_after": 1.1}],

  "verification": {"should_stop": false, "reason": null, "message": "...", "confident": false,
                   "top_fault": "drum_bearing", "top_probability": 0.57,
                   "runner_up_fault": "foreign_object", "runner_up_probability": 0.2,
                   "margin": 0.37, "best_remaining_gain": 0.38, "questions_asked": 0,
                   "thresholds": {"confidence": 0.75, "margin": 0.3, "min_useful_gain": 0.05,
                                  "question_budget": 4}},

  "retrieval": {"query": "...",
                "kb": [{"ref": "bearing_symptoms#1", "title": "Drum Bearing Wear", "page": null,
                        "score": 0.032, "bm25": 17.6, "dense": 0.61, "snippet": "...",
                        "origin": "kb", "source": "RepairMind knowledge base"}],
                "manual": [{"ref": "samsung_ww80t554daes3#p54-1", "title": "Samsung ... manual",
                            "page": 54, "score": 0.03, "bm25": 9.1, "dense": 0.55, "snippet": "...",
                            "origin": "manual", "source": "manuall.co.uk"}]},

  "report": null,

  "chat": [{"role": "user", "text": "Where is the drain filter?"},
           {"role": "assistant", "text": "... [p. 61]", "grounded_in": "manual | knowledge_base | none",
            "sources": [{"title": "...", "page": 61, "ref": "...", "snippet": "..."}]}]
}
```

`question` is `null` unless `stage == "asking"`. `candidates` is the ranked table for the
current question (blocked rows last, `gain` 0 for blocked rows).

## Report object (`session.report`, set when `stage == "done"`)

```json
{
  "confident": true,
  "headline": "Most likely issue: Worn drum bearing",
  "top_fault": {"id": "drum_bearing", "name": "Worn drum bearing", "probability": 0.909,
                "severity": "low | medium | high", "repairability": "...", "next_step": "..."},
  "runner_up": {"id": "foreign_object", "name": "...", "probability": 0.057},
  "ranked": [{"id": "drum_bearing", "name": "...", "probability": 0.909}],
  "explanation": "Plain-language explanation ... [p. 54]",
  "explanation_source": "llm | template",
  "manual_steps": [{"text": "Open the filter cover at the bottom right ...", "page": 61}],
  "manual_steps_note": "Steps taken from the similar-model manual WW80T554DAES3 - check they match your machine.",
  "removed_unsafe": ["..."],
  "sources": {"kb": ["retrieval items"], "manual": ["retrieval items"]},
  "uncertainty": {"before": 2.54, "after": 0.575, "reduced": 1.964, "percent": 77.3},
  "stop_reason": "sufficient_evidence | no_useful_questions | budget_reached | no_safe_questions",
  "questions_asked": 2,
  "saved_to": "outputs/report_20261028_221500.json",
  "disclaimer": "..."
}
```

## History object

```json
{
  "summary": {"count": 12, "confident_rate": 0.66, "avg_questions": 1.9, "avg_entropy_reduced": 1.6},
  "sessions": [{"session_id": "20261028_221500", "timestamp": "2026-10-28T22:15:00",
                "device_label": "Samsung washing machine (WW80T554DAN)", "description": "...",
                "top_fault": "Worn drum bearing", "top_probability": 0.909, "confident": true,
                "questions": 2, "entropy_reduced": 1.96, "manual_status": "similar | none | ...",
                "tool": "RepairMind AI v1.0 (web)"}]
}
```

## Evaluation object

`simulated` is `outputs/eval_results.json` exactly as written by `evaluate.py` (see that
file: `conditions[]` with `condition, strategy, n_questions, accuracy, mean_entropy`, plus
`mean_questions_until_stop, stop_reasons, confident_case_fraction, accuracy_when_confident`).

`scenarios` is `outputs/scenario_results.json` written by `evaluate_scenarios.py`:

```json
{
  "label": "SCENARIO EVALUATION", "n_cases": 40,
  "conditions": [{"condition": "Rules only", "extractor": "rules", "accuracy": 0.6,
                  "symptom_recall": 0.5, "confident_rate": 0.5, "avg_questions": 2.1}],
  "by_category": [{"category": "typos", "n": 6, "rules": 0.3, "llm": 0.8}],
  "note": "..."
}
```
