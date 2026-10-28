"""Shared rich rendering helpers for the RepairMind terminal console.

Everything the user sees goes through this module so that the whole session has a
single consistent visual language (widths, colours, stage labels, probability bars).
"""

from __future__ import annotations

import sys
import time
from typing import Dict, Iterable, Optional

from rich.align import Align
from rich.box import HEAVY, ROUNDED, SIMPLE_HEAVY
from rich.console import Console, Group
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

# Keep output comfortably inside a standard ~120 column terminal.
CONSOLE_WIDTH = 112


def _prepare_stdout() -> None:
    """Windows consoles still default to cp1252, which cannot render box drawing."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


_prepare_stdout()

console = Console(width=CONSOLE_WIDTH, highlight=False, legacy_windows=False)

STAGE_STYLE = "bold white on dark_blue"

# Colour ramp used for probability bars, strongest hypothesis first.
RANK_COLOURS = ["bright_green", "cyan", "yellow", "magenta", "bright_black", "bright_black"]


def pause(seconds: float = 0.4, enabled: bool = True) -> None:
    """Small dramatic pause so scripted demo runs are readable on screen."""
    if enabled and seconds > 0:
        time.sleep(seconds)


def banner(title: str, subtitle: str) -> None:
    body = Group(
        Align.center(Text(title, style="bold bright_cyan")),
        Align.center(Text(subtitle, style="white")),
        Align.center(
            Text(
                "OBSERVE -> HYPOTHESIZE -> RETRIEVE -> ASK -> VERIFY -> UPDATE -> DIAGNOSE",
                style="dim",
            )
        ),
    )
    console.print(Panel(body, box=HEAVY, border_style="bright_cyan", padding=(1, 2)))


def stage(number: int, name: str, note: str = "") -> None:
    """Print the loop-stage banner, e.g. [1 OBSERVE]."""
    label = Text(f" [{number} {name}] ", style=STAGE_STYLE)
    if note:
        label.append(f" {note}", style="dim")
    console.print()
    console.print(label)
    console.print(Rule(style="dim blue"))


def info(message: str) -> None:
    console.print(f"[cyan]>[/cyan] {message}")


def warn(message: str) -> None:
    console.print(f"[yellow]![/yellow] {message}")


def note(message: str) -> None:
    console.print(f"[dim]{message}[/dim]")


def bar(probability: float, width: int = 26, colour: str = "bright_green") -> Text:
    """Render a probability as a text progress bar (screenshot friendly)."""
    filled = int(round(probability * width))
    filled = max(0, min(width, filled))
    text = Text()
    text.append("#" * filled, style=colour)
    text.append("." * (width - filled), style="bright_black")
    return text


def belief_table(
    beliefs: Dict[str, float],
    fault_names: Dict[str, str],
    title: str = "Belief state",
    previous: Optional[Dict[str, float]] = None,
) -> Table:
    """Ranked hypothesis table with probability bars and optional before/after delta."""
    table = Table(box=ROUNDED, border_style="blue", title=title, title_style="bold white",
                  expand=False)
    table.add_column("#", justify="right", style="dim", width=2)
    table.add_column("Hypothesis", style="white", width=34)
    if previous is not None:
        table.add_column("Before", justify="right", width=7)
        table.add_column("After", justify="right", width=7)
        table.add_column("Change", justify="right", width=8)
    else:
        table.add_column("P(fault)", justify="right", width=8)
    table.add_column("", width=28)

    ranked = sorted(beliefs.items(), key=lambda kv: kv[1], reverse=True)
    for idx, (fault_id, prob) in enumerate(ranked):
        colour = RANK_COLOURS[min(idx, len(RANK_COLOURS) - 1)]
        name = Text(fault_names.get(fault_id, fault_id), style=colour if idx == 0 else "white")
        if previous is not None:
            before = previous.get(fault_id, 0.0)
            delta = prob - before
            if delta > 0.0005:
                change = Text(f"+{delta:.3f}", style="bright_green")
            elif delta < -0.0005:
                change = Text(f"{delta:.3f}", style="red")
            else:
                change = Text(" 0.000", style="dim")
            table.add_row(str(idx + 1), name, f"{before:.3f}", f"{prob:.3f}", change,
                          bar(prob, 26, colour))
        else:
            table.add_row(str(idx + 1), name, f"{prob:.3f}", bar(prob, 26, colour))
    return table


def key_value_panel(title: str, rows: Iterable[tuple], border: str = "blue") -> Panel:
    table = Table(box=SIMPLE_HEAVY, show_header=False, expand=False)
    table.add_column("k", style="dim", width=22)
    table.add_column("v", style="white")
    for key, value in rows:
        table.add_row(key, str(value))
    return Panel(table, title=title, title_align="left", border_style=border, padding=(0, 1))
