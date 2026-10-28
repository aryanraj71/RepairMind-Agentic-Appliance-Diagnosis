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
        brand = self.brand if self.brand_known else "unknown brand"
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


def identify_from_image(path: str) -> Device:
    """PLANNED: identify the appliance from a photo of its rating plate.

    The full RepairMind design uses a vision-language model plus OCR to read the
    brand, model and serial number from a photograph of the door-frame rating
    plate, then reconciles the result with the user before it is trusted.
    Not implemented in the v0.1 terminal prototype.
    """
    raise NotImplementedError(
        "Vision + OCR device identification is planned future work; "
        "use identify_device() for manual entry in v0.1."
    )
