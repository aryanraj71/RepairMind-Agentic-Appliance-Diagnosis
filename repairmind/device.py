"""Device identification with human-in-the-loop confirmation.

The prototype accepts manual entry only. Vision-based identification (reading the
rating plate from a photo) is a documented stub for future work.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Optional

from rich.prompt import Confirm, Prompt

from . import ui

DEFAULT_DEVICE_TYPE = "washing machine"

# A model number is alphanumeric with optional separators, e.g. WW80T554DAN, F4V5VYP2T.
MODEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/ .]{1,29}$")

UNKNOWN_MODEL_NOTICE = (
    "Exact model unknown - using generic washing-machine knowledge. "
    "Model-specific documentation not available."
)


@dataclass
class Device:
    device_type: str = DEFAULT_DEVICE_TYPE
    brand: str = "unknown"
    model: str = "unknown"

    @property
    def model_known(self) -> bool:
        return self.model.strip().lower() not in ("", "unknown", "n/a", "none")

    @property
    def brand_known(self) -> bool:
        return self.brand.strip().lower() not in ("", "unknown", "n/a", "none")

    def label(self) -> str:
        if not self.brand_known and not self.model_known:
            return f"{self.device_type.capitalize()} (brand and model unknown)"
        brand = self.brand if self.brand_known else "Unknown brand"
        model = self.model if self.model_known else "model unknown"
        return f"{brand} {self.device_type} ({model})"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["model_known"] = self.model_known
        return data


def normalise_model(raw: str) -> str:
    """Validate a model string. Anything unparseable is recorded as 'unknown'.

    The system never invents or auto-completes a model number: an unrecognised
    entry is reported back to the user rather than guessed at.
    """
    value = (raw or "").strip()
    if not value or value.lower() in ("unknown", "n/a", "none", "?"):
        return "unknown"
    if MODEL_PATTERN.match(value):
        return value.upper()
    return "unknown"


def _device_panel(device: Device):
    rows = [
        ("Device type", device.device_type),
        ("Brand", device.brand if device.brand_known else "[yellow]unknown[/yellow]"),
        ("Model", device.model if device.model_known else "[yellow]unknown[/yellow]"),
        ("Knowledge scope",
         "model-specific lookup not available (prototype)" if device.model_known
         else "generic washing-machine knowledge"),
    ]
    return ui.key_value_panel("Identified device", rows, border="cyan")


def identify_device(scripted: Optional[dict] = None) -> Device:
    """Collect device details and confirm them with the user.

    `scripted` supplies {'brand':..., 'model':..., 'device_type':...} for demo runs.
    """
    if scripted is not None:
        device = Device(
            device_type=scripted.get("device_type", DEFAULT_DEVICE_TYPE),
            brand=scripted.get("brand", "unknown"),
            model=normalise_model(scripted.get("model", "unknown")),
        )
        ui.info(f"Device type: [white]{device.device_type}[/white]")
        ui.info(f"Brand: [white]{device.brand}[/white]")
        ui.info(f"Model number: [white]{scripted.get('model', 'unknown')}[/white]")
        ui.console.print(_device_panel(device))
        ui.note("Confirmation: yes (scripted demo input)")
        if not device.model_known:
            ui.warn(UNKNOWN_MODEL_NOTICE)
        return device

    while True:
        device_type = Prompt.ask("  Device type", default=DEFAULT_DEVICE_TYPE)
        brand = Prompt.ask("  Brand (or 'unknown')", default="unknown").strip() or "unknown"
        raw_model = Prompt.ask("  Model number (or 'unknown')", default="unknown")
        model = normalise_model(raw_model)
        if raw_model.strip() and model == "unknown" and raw_model.strip().lower() != "unknown":
            ui.warn(f"Model '{raw_model.strip()}' is not a recognisable model number - recorded as unknown.")

        device = Device(device_type=device_type.strip() or DEFAULT_DEVICE_TYPE,
                        brand=brand, model=model)
        ui.console.print(_device_panel(device))

        if Confirm.ask("  Is this correct?", default=True):
            break
        ui.note("  Re-entering device details...")

    if not device.model_known:
        ui.warn(UNKNOWN_MODEL_NOTICE)
    return device


VISION_PROMPT = """This is a photo of a household appliance's rating plate, label or front panel.
Read it and return JSON only:
{"device_type": "washing machine | dishwasher | refrigerator | other",
 "brand": "brand name or unknown",
 "model": "the model number exactly as printed, or unknown",
 "raw_text": "the text you can read on the label",
 "confidence": 0.0}
Never guess or complete a model number you cannot read clearly - use "unknown" instead."""


def identify_from_image(image_bytes: bytes, mime: str = "image/jpeg") -> dict:
    """Read brand and model from a rating-plate photo with a vision-language model.

    The result is a proposal only: the web client shows it to the user, who must
    confirm or correct it before the diagnosis starts (human in the loop). Model
    strings go through the same validation as manual entry, so an unreadable or
    malformed model is reported as unknown rather than invented.
    """
    from . import llm

    if not llm.available():
        return {"ok": False, "message": "Photo reading needs the Groq API key in .env."}
    try:
        data = llm.vision_json(VISION_PROMPT, image_bytes, mime)
    except Exception as exc:
        return {"ok": False, "message": f"Could not read the photo: {exc}"}

    model = normalise_model(str(data.get("model", "unknown")))
    brand = str(data.get("brand") or "unknown").strip() or "unknown"
    try:
        confidence = float(data.get("confidence", 0))
    except (TypeError, ValueError):
        confidence = 0.0
    found = model != "unknown"
    return {
        "ok": found or brand.lower() != "unknown",
        "device_type": str(data.get("device_type") or DEFAULT_DEVICE_TYPE),
        "brand": brand,
        "model": model,
        "confidence": round(max(0.0, min(1.0, confidence)), 2),
        "raw_text": str(data.get("raw_text") or ""),
        "message": ("Read from photo - please confirm the details." if found
                    else "The model number could not be read clearly - please type it in."),
    }
