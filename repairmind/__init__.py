"""RepairMind AI - Multimodal Agentic Diagnostic System for Household Appliances.

v1.0: web app (app.py) + terminal mode (main.py). Implements the evidence-driven loop:
OBSERVE -> HYPOTHESIZE -> RETRIEVE -> ASK -> VERIFY -> UPDATE -> DIAGNOSE
"""

__version__ = "1.0.0"

APP_TITLE = "REPAIRMIND AI"
APP_SUBTITLE = "v1.0 - Agentic Diagnostic Loop (terminal mode)"

DISCLAIMER = (
    "Probabilities come from a hand-specified likelihood model and are not yet "
    "calibrated on real data. RepairMind is a diagnostic aid, not a replacement for a "
    "certified technician."
)
