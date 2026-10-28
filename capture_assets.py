"""Capture RepairMind terminal output as report-ready image assets.

This script does NOT touch the prototype's logic. It runs the existing entry
points as subprocesses with colour forced on, re-renders the captured ANSI into
terminal-window SVGs, converts those to PNGs, and collects logs, JSON reports,
captions and a summary into report_assets/ (then zips it).

    python capture_assets.py
    python capture_assets.py --renderer cairosvg   # force the fallback renderer

Renderer note: on this Windows machine cairosvg imports fine but renders
box-drawing characters as missing-glyph boxes, so playwright + Chromium is the
default. Use --renderer cairosvg to override.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from rich.console import Console
from rich.syntax import Syntax
from rich.text import Text
from rich.tree import Tree

PROJECT_ROOT = Path(__file__).resolve().parent
ASSETS_DIR = PROJECT_ROOT / "report_assets"
SVG_DIR = ASSETS_DIR / "svg"
LOGS_DIR = ASSETS_DIR / "logs"
DATA_DIR = ASSETS_DIR / "data"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

CAPTURE_WIDTH = 120          # width of the console the SVG is rendered into
MAX_LINES = 60               # preferred maximum lines per image
HARD_MAX_LINES = 90          # never let a single un-splittable block exceed this
MIN_CHUNK_LINES = 8          # fold chunks smaller than this into their neighbour

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
STAGE_RE = re.compile(r"^\s*\[(\d+)\s+([A-Z]+)\]")

STAGE_SLUGS = {
    "OBSERVE": "observe",
    "HYPOTHESIZE": "hypothesize",
    "RETRIEVE": "retrieve",
    "ASK": "infogain_table",
    "UPDATE": "update",
    "VERIFY": "verify",
    "DIAGNOSE": "diagnose",
}

TREE_SKIP_DIRS = {".git", "__pycache__", "node_modules", "venv", ".venv", "env",
                  ".idea", ".vscode", "report_assets", ".pytest_cache"}
TREE_COLLAPSE_DIRS = {"outputs"}


# --------------------------------------------------------------------------- #
# Subprocess capture
# --------------------------------------------------------------------------- #

def capture_env() -> Dict[str, str]:
    env = dict(os.environ)
    env.update({
        "FORCE_COLOR": "1",
        "COLUMNS": "120",
        "TERM": "xterm-256color",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUNBUFFERED": "1",
    })
    # Make sure nothing downstream suppresses colour.
    env.pop("NO_COLOR", None)
    return env


def run_capture(argv: Sequence[str], stdin_text: Optional[str] = None) -> str:
    """Run a project command and return its combined stdout+stderr WITH ANSI codes."""
    proc = subprocess.run(
        [sys.executable, *argv],
        cwd=str(PROJECT_ROOT),
        env=capture_env(),
        input=stdin_text,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        print(f"  ! command exited with code {proc.returncode}: {' '.join(argv)}")
    return proc.stdout.replace("\r\n", "\n").replace("\r", "")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


# --------------------------------------------------------------------------- #
# Run D: derive the scripted stdin for an interactive drain-pump case
# --------------------------------------------------------------------------- #

def predict_answers(description: str, rule_fault: str) -> List[bool]:
    """Replay the diagnostic loop offline to learn which questions will be asked.

    The prototype's loop is deterministic, so replaying it with the same inputs
    gives the exact question order, which is what we need to pipe answers in the
    right sequence. Each answer follows the caller's rule: yes when
    P(yes | rule_fault) >= 0.5. Nothing in the prototype is modified.
    """
    from repairmind import beliefs as bel, questioner, symptoms, verifier

    model = bel.load_fault_model()
    tags = [tag for tag, _ in symptoms.extract_symptoms(description)]
    current = bel.update_with_symptoms(bel.priors(model), model, tags)

    asked: List[str] = []
    answers: List[bool] = []
    while True:
        result = verifier.verify(current, model["questions"], asked)
        if result.should_stop:
            break
        row = questioner.select_question(current, model["questions"], asked)
        if row is None:
            break
        answer = row["question"]["p_yes_given_fault"][rule_fault] >= 0.5
        answers.append(answer)
        current = bel.update(current, row["question"], answer)
        asked.append(row["id"])
    return answers


def drain_pump_stdin() -> Tuple[str, List[bool]]:
    description = "water is not draining and there is a humming noise at the end of the wash"
    answers = predict_answers(description, "drain_pump_blockage")
    lines = [
        "washing machine",     # device type
        "LG",                  # brand
        "FHM1207ZDL",          # model number
        "y",                   # confirm the identified device
        description,           # free-text complaint
    ]
    lines += ["y" if a else "n" for a in answers]
    lines += ["n"] * 4         # padding in case the live run asks one more
    return "\n".join(lines) + "\n", answers


# --------------------------------------------------------------------------- #
# Splitting captured output into image-sized chunks
# --------------------------------------------------------------------------- #

@dataclass
class Chunk:
    slug: str
    title: str
    lines: List[str] = field(default_factory=list)


def _trim(lines: List[str]) -> List[str]:
    while lines and not strip_ansi(lines[0]).strip():
        lines.pop(0)
    while lines and not strip_ansi(lines[-1]).strip():
        lines.pop()
    return lines


def split_by_stage(ansi_text: str) -> List[Tuple[str, str, List[str]]]:
    """Split a run into (slug, stage_title, lines) segments at [N STAGE] labels."""
    lines = ansi_text.split("\n")
    segments: List[Tuple[str, str, List[str]]] = []
    current_slug, current_title, buffer = "intro", "Session start", []
    seen: Dict[str, int] = {}

    for line in lines:
        match = STAGE_RE.match(strip_ansi(line))
        if match:
            if _trim(list(buffer)):
                segments.append((current_slug, current_title, _trim(buffer)))
            number, name = match.group(1), match.group(2)
            base = STAGE_SLUGS.get(name, name.lower())
            seen[base] = seen.get(base, 0) + 1
            # Stages 4/5/6 repeat once per question round - disambiguate them.
            current_slug = base if seen[base] == 1 else f"{base}_r{seen[base]}"
            suffix = "" if seen[base] == 1 else f" (round {seen[base]})"
            current_title = f"[{number} {name}]{suffix}"
            buffer = [line]
        else:
            buffer.append(line)
    if _trim(list(buffer)):
        segments.append((current_slug, current_title, _trim(buffer)))

    # The banner belongs with the first real stage rather than on its own image.
    if len(segments) > 1 and segments[0][0] == "intro":
        intro = segments.pop(0)
        slug, title, body = segments[0]
        segments[0] = (slug, title, intro[2] + [""] + body)
    return segments


def split_blocks(lines: List[str]) -> List[List[str]]:
    """Pack blank-line-separated blocks into chunks, never cutting through a panel."""
    blocks: List[List[str]] = []
    current: List[str] = []
    for line in lines:
        if strip_ansi(line).strip():
            current.append(line)
        else:
            if current:
                blocks.append(current)
                current = []
            blocks.append([line])
    if current:
        blocks.append(current)

    chunks: List[List[str]] = []
    buffer: List[str] = []
    for block in blocks:
        if len(block) > MAX_LINES:
            # A single indivisible block (usually a tall panel or table).
            if buffer:
                chunks.append(_trim(buffer))
                buffer = []
            if len(block) > HARD_MAX_LINES:
                for i in range(0, len(block), HARD_MAX_LINES):
                    chunks.append(block[i:i + HARD_MAX_LINES])
            else:
                chunks.append(block)
            continue
        if len(buffer) + len(block) > MAX_LINES and buffer:
            chunks.append(_trim(buffer))
            buffer = []
        buffer.extend(block)
    if _trim(list(buffer)):
        chunks.append(_trim(buffer))
    chunks = [c for c in chunks if _trim(list(c))]

    # Fold away slivers (e.g. a lone "saved to ..." line after a tall panel)
    # rather than emitting a near-empty image for them.
    merged: List[List[str]] = []
    for chunk in chunks:
        if (merged and len(chunk) < MIN_CHUNK_LINES
                and len(merged[-1]) + len(chunk) + 1 <= HARD_MAX_LINES):
            merged[-1] = merged[-1] + [""] + chunk
        else:
            merged.append(chunk)
    if (len(merged) > 1 and len(merged[0]) < MIN_CHUNK_LINES
            and len(merged[0]) + len(merged[1]) + 1 <= HARD_MAX_LINES):
        merged[1] = merged[0] + [""] + merged[1]
        merged.pop(0)
    return merged


def chunk_run(ansi_text: str, run_slug: str, run_title: str) -> List[Chunk]:
    chunks: List[Chunk] = []
    for slug, stage_title, lines in split_by_stage(ansi_text):
        pieces = split_blocks(lines)
        for i, piece in enumerate(pieces, start=1):
            part = "" if len(pieces) == 1 else f"_part{i}"
            part_title = "" if len(pieces) == 1 else f" - part {i}/{len(pieces)}"
            chunks.append(Chunk(
                slug=f"{run_slug}_{slug}{part}",
                title=f"{run_title} - {stage_title}{part_title}",
                lines=piece,
            ))
    return chunks


# --------------------------------------------------------------------------- #
# Rendering: ANSI -> SVG -> PNG
# --------------------------------------------------------------------------- #

def svg_from_ansi(lines: Sequence[str], title: str) -> str:
    console = Console(record=True, width=CAPTURE_WIDTH, file=io.StringIO(),
                      force_terminal=True, color_system="truecolor", legacy_windows=False)
    console.print(Text.from_ansi("\n".join(lines)))
    return console.export_svg(title=title)


def svg_from_renderable(renderable, title: str, width: int = CAPTURE_WIDTH) -> str:
    console = Console(record=True, width=width, file=io.StringIO(),
                      force_terminal=True, color_system="truecolor", legacy_windows=False)
    console.print(renderable)
    return console.export_svg(title=title)


VIEWBOX_RE = re.compile(r'<svg\b[^>]*viewBox="0 0 ([\d.]+) ([\d.]+)"')


def add_intrinsic_size(svg: str) -> Tuple[str, int, int]:
    """Give the SVG explicit width/height.

    rich exports a viewBox only, so a browser stretches the drawing to fill the
    viewport and clips anything taller. Writing the natural size onto the root
    element makes the SVG render 1:1 (and makes the file usable directly in
    LaTeX or Word).
    """
    match = VIEWBOX_RE.search(svg)
    if not match:
        return svg, CAPTURE_WIDTH * 10, 1000
    width, height = float(match.group(1)), float(match.group(2))
    sized = svg.replace('<svg class="rich-terminal"',
                        f'<svg class="rich-terminal" width="{width}" height="{height}"', 1)
    return sized, int(width) + 2, int(height) + 2


class PngRenderer:
    """SVG -> PNG. Prefers Chromium (faithful glyphs); cairosvg is the fallback."""

    def __init__(self, backend: str = "auto"):
        self.backend = backend
        self._pw = None
        self._browser = None
        self._page = None
        if backend in ("auto", "playwright"):
            try:
                from playwright.sync_api import sync_playwright
                self._pw = sync_playwright().start()
                self._browser = self._pw.chromium.launch()
                self._page = self._browser.new_page(device_scale_factor=2)
                self.backend = "playwright"
            except Exception as exc:                         # pragma: no cover
                print(f"  ! playwright unavailable ({exc}); falling back to cairosvg")
                self.backend = "cairosvg"
        if self.backend == "cairosvg":
            import cairosvg  # noqa: F401  (import check only)

    def render(self, svg_path: Path, png_path: Path,
               size: Optional[Tuple[int, int]] = None) -> None:
        if self.backend == "playwright":
            if size is not None:
                # Size the viewport to the drawing so nothing is scaled or clipped.
                self._page.set_viewport_size({"width": min(size[0], 4000),
                                              "height": min(size[1], 8000)})
            self._page.goto(svg_path.resolve().as_uri())
            self._page.evaluate("document.fonts.ready")
            element = self._page.query_selector("svg")
            if element is None:
                raise RuntimeError(f"no <svg> element found in {svg_path}")
            element.screenshot(path=str(png_path))
        else:
            import cairosvg
            cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), scale=2.0)

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
        if self._pw is not None:
            self._pw.stop()


# --------------------------------------------------------------------------- #
# Extra renderables: project tree and source code
# --------------------------------------------------------------------------- #

def build_tree() -> Tree:
    tree = Tree(f"[bold bright_cyan]{PROJECT_ROOT.name}/[/bold bright_cyan]",
                guide_style="dim blue")

    def add(node: Tree, path: Path) -> None:
        entries = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        for entry in entries:
            if entry.name in TREE_SKIP_DIRS or entry.name.startswith("."):
                continue
            if entry.is_dir():
                branch = node.add(f"[bold cyan]{entry.name}/[/bold cyan]")
                if entry.name in TREE_COLLAPSE_DIRS:
                    branch.add("[dim]<generated session reports>[/dim]")
                else:
                    add(branch, entry)
            else:
                if entry.suffix == ".zip":
                    continue
                style = {".py": "white", ".json": "yellow", ".md": "green"}.get(entry.suffix, "dim")
                size = entry.stat().st_size
                node.add(f"[{style}]{entry.name}[/{style}] [dim]({size:,} B)[/dim]")

    add(tree, PROJECT_ROOT)
    return tree


def function_span(path: Path, first: str, last: str) -> Tuple[str, int]:
    """Return the source text from `def first` up to the end of `def last`."""
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = {}
    for i, line in enumerate(lines):
        match = re.match(r"^def (\w+)", line)
        if match:
            starts.setdefault(match.group(1), i)
    if first not in starts or last not in starts:
        raise KeyError(f"{first!r} or {last!r} not found in {path.name}")

    begin = starts[first]
    after = [i for name, i in starts.items() if i > starts[last]]
    end = min(after) if after else len(lines)
    while end > begin and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[begin:end]), begin + 1


def code_syntax(path: Path, first: str, last: str) -> Syntax:
    code, start = function_span(path, first, last)
    return Syntax(code, "python", theme="monokai", line_numbers=True,
                  start_line=start, word_wrap=False, indent_guides=True)


# --------------------------------------------------------------------------- #
# Report / log collection
# --------------------------------------------------------------------------- #

def snapshot_reports() -> set:
    return {p.name for p in OUTPUTS_DIR.glob("report_*.json")}


def newest_report(before: set) -> Optional[Path]:
    after = {p.name for p in OUTPUTS_DIR.glob("report_*.json")}
    new = sorted(after - before)
    if new:
        return OUTPUTS_DIR / new[-1]
    existing = sorted(OUTPUTS_DIR.glob("report_*.json"), key=lambda p: p.stat().st_mtime)
    return existing[-1] if existing else None


def summarise_run(report_path: Optional[Path]) -> dict:
    if report_path is None or not report_path.exists():
        return {}
    data = json.loads(report_path.read_text(encoding="utf-8"))
    order = sorted(data["final_beliefs"].items(), key=lambda kv: kv[1], reverse=True)
    names = data["fault_names"]
    return {
        "file": report_path.name,
        "device": data["device"],
        "description": data["description"],
        "symptoms": [m[0] for m in data["symptom_matches"]],
        "leading": names[order[0][0]],
        "leading_p": order[0][1],
        "alternatives": [(names[fid], p) for fid, p in order[1:]],
        "n_questions": len(data["qa_history"]),
        "questions": [(q["text"], q["answer"], q["expected_gain_bits"]) for q in data["qa_history"]],
        "entropy_before": data["entropy_initial"],
        "entropy_after": data["entropy_final"],
        "stop_reason": data["verification"]["reason"],
        "confident": data["verification"]["confident"],
        "sources": [r["title"] for r in data["final_retrieval"]["results"]],
    }


def readme_section(heading: str) -> List[str]:
    """Pull the bullet list under a README heading, re-joining wrapped lines."""
    text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    body = text.split(heading, 1)
    if len(body) < 2:
        return []
    section = body[1].split("\n## ", 1)[0]

    items: List[str] = []
    for raw in section.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            items.append(line)
        elif line and items and not line.startswith(("#", ">", "|")):
            items[-1] = f"{items[-1]} {line}"
    return items


# --------------------------------------------------------------------------- #
# Verification of the produced PNGs
# --------------------------------------------------------------------------- #

def verify_png(path: Path) -> Tuple[bool, str]:
    try:
        from PIL import Image
    except ImportError:                                       # pragma: no cover
        size = path.stat().st_size
        return size > 4000, f"{size:,} B (PIL unavailable, size check only)"

    with Image.open(path) as img:
        width, height = img.size
        rgb = img.convert("RGB")
        colours = rgb.getcolors(maxcolors=100000)
    if colours is None:
        distinct = 100000
    else:
        distinct = len(colours)
    ok = width > 400 and height > 60 and distinct > 8
    return ok, f"{width}x{height}px, {distinct} distinct colours"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

CAPTIONS = {
    "structure": ("Project structure tree (modules, knowledge base, outputs).", "Prototype"),
    "observe": ("Stage 1 OBSERVE: device identification and rule-based symptom extraction "
                "with the matched phrase for every tag.", "Input-Output"),
    "hypothesize": ("Stage 2 HYPOTHESIZE: prior distribution over the six faults and the "
                    "naive-Bayes posterior after the reported symptoms.", "System"),
    "retrieve": ("Stage 3 RETRIEVE: BM25 retrieval over the local knowledge base using a "
                 "belief-aware query.", "System"),
    "infogain_table": ("Stage 4 ASK: candidate questions ranked by expected information gain, "
                       "showing the control question at ~0.000 bits and the technician-only "
                       "question BLOCKED by the safety filter.", "System"),
    "update": ("Stage 5 UPDATE: Bayesian belief update showing the per-fault change and the "
               "entropy drop in bits.", "System"),
    "verify": ("Stage 6 VERIFY: stopping-rule evaluation (confidence, margin, remaining "
               "information, budget).", "System"),
    "diagnose": ("Stage 7 DIAGNOSE: final evidence retrieval and the DIAGNOSTIC ASSESSMENT "
                 "report panel.", "Input-Output"),
    "evaluation": ("SIMULATED evaluation: one-shot vs random vs information-gain questioning "
                   "over 1000 seeded cases.", "Evaluation"),
    "code_information_gain": ("Core code: expected information gain and next-best-question "
                              "selection with the technician-only safety filter.", "Prototype"),
    "code_bayes_update": ("Core code: normalisation, Shannon entropy and the Bayesian belief "
                          "updates for symptoms and yes/no answers.", "Prototype"),
}

RUN_CONTEXT = {
    "demo": "Run A (Samsung WW80T554DAN, grinding noise, drum-bearing case)",
    "unknown": "Run B (unknown model, vague complaint, insufficient-evidence path)",
    "drain": "Run C (LG FHM1207ZDL, drainage failure, drain-pump case)",
}


def caption_for(slug: str) -> Tuple[str, str]:
    run_prefix = slug.split("_", 1)[0]
    context = RUN_CONTEXT.get(run_prefix, "")
    rest = slug.split("_", 1)[1] if "_" in slug else slug
    for key, (text, section) in CAPTIONS.items():
        if rest.startswith(key):
            prefix = f"{context} - " if context else ""
            return prefix + text, section
    if slug in CAPTIONS:
        return CAPTIONS[slug]
    return (f"{context} output." if context else "Prototype output."), "Prototype"


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture RepairMind output as report assets")
    parser.add_argument("--renderer", choices=["auto", "playwright", "cairosvg"], default="auto")
    args = parser.parse_args()

    if ASSETS_DIR.exists():
        shutil.rmtree(ASSETS_DIR)
    for directory in (ASSETS_DIR, SVG_DIR, LOGS_DIR, DATA_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    started = time.time()
    assets: List[Tuple[str, str]] = []      # (slug, svg string)
    summaries: Dict[str, dict] = {}

    # ---- E. Project structure -------------------------------------------- #
    print("[1/7] rendering project structure tree")
    assets.append(("structure", svg_from_renderable(build_tree(),
                                                    "RepairMind - project structure")))

    # ---- A. Demo run ------------------------------------------------------ #
    print("[2/7] running: main.py --demo")
    before = snapshot_reports()
    demo_ansi = run_capture(["main.py", "--demo", "--no-pause"])
    (LOGS_DIR / "demo.txt").write_text(strip_ansi(demo_ansi), encoding="utf-8")
    summaries["demo"] = summarise_run(newest_report(before))
    for chunk in chunk_run(demo_ansi, "demo", "RepairMind --demo"):
        assets.append((chunk.slug, svg_from_ansi(chunk.lines, chunk.title)))

    # ---- B. Unknown-model run --------------------------------------------- #
    print("[3/7] running: main.py --demo-unknown")
    before = snapshot_reports()
    unknown_ansi = run_capture(["main.py", "--demo-unknown", "--no-pause"])
    (LOGS_DIR / "demo_unknown.txt").write_text(strip_ansi(unknown_ansi), encoding="utf-8")
    summaries["unknown"] = summarise_run(newest_report(before))
    for chunk in chunk_run(unknown_ansi, "unknown", "RepairMind --demo-unknown"):
        assets.append((chunk.slug, svg_from_ansi(chunk.lines, chunk.title)))

    # ---- D. Drain-pump case via scripted stdin ---------------------------- #
    print("[4/7] running: main.py (interactive, scripted drain-pump stdin)")
    stdin_text, predicted = drain_pump_stdin()
    print(f"      predicted answer sequence: "
          f"{['yes' if a else 'no' for a in predicted]}")
    before = snapshot_reports()
    drain_ansi = run_capture(["main.py"], stdin_text=stdin_text)
    (LOGS_DIR / "drain_pump.txt").write_text(strip_ansi(drain_ansi), encoding="utf-8")
    (LOGS_DIR / "drain_pump_stdin.txt").write_text(stdin_text, encoding="utf-8")
    summaries["drain"] = summarise_run(newest_report(before))
    for chunk in chunk_run(drain_ansi, "drain", "RepairMind interactive - drain pump case"):
        assets.append((chunk.slug, svg_from_ansi(chunk.lines, chunk.title)))

    # ---- C. Evaluation ---------------------------------------------------- #
    print("[5/7] running: evaluate.py")
    eval_ansi = run_capture(["evaluate.py"])
    (LOGS_DIR / "evaluate.txt").write_text(strip_ansi(eval_ansi), encoding="utf-8")
    eval_chunks = split_blocks(_trim(eval_ansi.split("\n")))
    for i, piece in enumerate(eval_chunks, start=1):
        part = "" if len(eval_chunks) == 1 else f"_part{i}"
        title = "RepairMind - SIMULATED evaluation"
        if len(eval_chunks) > 1:
            title += f" (part {i}/{len(eval_chunks)})"
        assets.append((f"evaluation{part}", svg_from_ansi(piece, title)))

    # ---- F. Core code ----------------------------------------------------- #
    print("[6/7] rendering core source code")
    assets.append((
        "code_information_gain",
        svg_from_renderable(
            code_syntax(PROJECT_ROOT / "repairmind" / "questioner.py",
                        "probability_of_yes", "select_question"),
            "repairmind/questioner.py - expected information gain"),
    ))
    assets.append((
        "code_bayes_update",
        svg_from_renderable(
            code_syntax(PROJECT_ROOT / "repairmind" / "beliefs.py", "normalise", "update"),
            "repairmind/beliefs.py - Bayesian belief update"),
    ))

    # ---- Write SVG + PNG -------------------------------------------------- #
    print(f"[7/7] converting {len(assets)} SVGs to PNG")
    renderer = PngRenderer(args.renderer)
    print(f"      renderer: {renderer.backend}")
    written: List[Tuple[str, Path, Path]] = []
    try:
        for index, (slug, svg) in enumerate(assets, start=1):
            name = f"{index:02d}_{slug}"
            svg_path = SVG_DIR / f"{name}.svg"
            png_path = ASSETS_DIR / f"{name}.png"
            sized, width, height = add_intrinsic_size(svg)
            svg_path.write_text(sized, encoding="utf-8")
            renderer.render(svg_path, png_path, size=(width, height))
            written.append((slug, png_path, svg_path))
    finally:
        renderer.close()

    # ---- Copy JSON artefacts --------------------------------------------- #
    eval_json = OUTPUTS_DIR / "eval_results.json"
    if eval_json.exists():
        shutil.copy2(eval_json, DATA_DIR / "eval_results.json")
    for key, label in (("demo", "report_demo.json"),
                       ("unknown", "report_demo_unknown.json"),
                       ("drain", "report_drain_pump.json")):
        info = summaries.get(key) or {}
        if info.get("file"):
            shutil.copy2(OUTPUTS_DIR / info["file"], DATA_DIR / label)

    # ---- captions.md ------------------------------------------------------ #
    caption_lines = [
        "# Figure captions",
        "",
        "One line per image: filename - what it shows - supporting report section.",
        "",
    ]
    for slug, png_path, _ in written:
        text, section = caption_for(slug)
        caption_lines.append(f"- `{png_path.name}` - {text} **[{section}]**")
    (ASSETS_DIR / "captions.md").write_text("\n".join(caption_lines) + "\n", encoding="utf-8")

    # ---- summary.md ------------------------------------------------------- #
    write_summary(summaries, written, renderer_name=renderer.backend)

    # ---- Verify ----------------------------------------------------------- #
    print("\nVerifying PNGs:")
    problems = []
    for slug, png_path, _ in written:
        ok, detail = verify_png(png_path)
        flag = "ok " if ok else "BAD"
        print(f"  [{flag}] {png_path.name:<44} {detail}")
        if not ok:
            problems.append(png_path.name)

    # ---- Zip -------------------------------------------------------------- #
    zip_base = PROJECT_ROOT / "report_assets"
    archive = shutil.make_archive(str(zip_base), "zip", root_dir=str(ASSETS_DIR))

    print(f"\nGenerated {len(written)} PNGs in {ASSETS_DIR}")
    print(f"Archive: {archive}")
    print(f"Elapsed: {time.time() - started:.1f}s")
    if problems:
        print(f"\n!! {len(problems)} image(s) failed verification: {', '.join(problems)}")
        sys.exit(1)


def write_summary(summaries: Dict[str, dict], written, renderer_name: str) -> None:
    eval_path = OUTPUTS_DIR / "eval_results.json"
    evaluation = json.loads(eval_path.read_text(encoding="utf-8")) if eval_path.exists() else {}

    lines: List[str] = ["# RepairMind AI - captured run summary", ""]
    lines.append(f"Generated by `capture_assets.py` (renderer: {renderer_name}, "
                 f"console width {CAPTURE_WIDTH}).")
    lines.append("")
    lines.append("All numbers below are read back from the saved session JSON in "
                 "`data/`, not retyped by hand.")
    lines.append("")
    lines.append("## Key outcomes at a glance")
    lines.append("")
    lines.append("| Run | Leading fault | p | Questions | Stop reason |")
    lines.append("|---|---|---|---|---|")
    for key, label in (("demo", "A - demo"), ("unknown", "B - demo-unknown"),
                       ("drain", "C - drain pump")):
        info = summaries.get(key)
        if not info:
            lines.append(f"| {label} | _no report produced_ | - | - | - |")
            continue
        verdict = "" if info["confident"] else " (insufficient evidence)"
        lines.append(f"| {label} | {info['leading']}{verdict} | {info['leading_p']:.3f} | "
                     f"{info['n_questions']} | {info['stop_reason'].replace('_', ' ')} |")
    lines.append("")
    distinct = {s["leading"] for s in summaries.values() if s}
    lines.append(f"The three diagnoses reached **{len(distinct)} different leading faults**, "
                 "which is the point of Run C: the system is not hard-wired to drum bearings.")
    lines.append("")

    titles = {
        "demo": "Run A - `python main.py --demo` (Samsung WW80T554DAN, grinding noise)",
        "unknown": "Run B - `python main.py --demo-unknown` (unknown model, vague complaint)",
        "drain": "Run C - `python main.py` interactive (LG FHM1207ZDL, drainage failure)",
    }
    for key in ("demo", "unknown", "drain"):
        info = summaries.get(key)
        lines.append(f"## {titles[key]}")
        lines.append("")
        if not info:
            lines.append("_No session report was produced for this run._")
            lines.append("")
            continue
        device = info["device"]
        model = device["model"] if device["model_known"] else "unknown (generic knowledge used)"
        verdict = "confident diagnosis" if info["confident"] else "INSUFFICIENT EVIDENCE"
        lines += [
            f"- **Device:** {device['brand']} {device['device_type']}, model {model}",
            f"- **Complaint:** \"{info['description']}\"",
            f"- **Symptoms extracted:** "
            f"{', '.join(info['symptoms']) if info['symptoms'] else 'none'}",
            f"- **Leading fault:** {info['leading']} (p = {info['leading_p']:.3f})",
            f"- **Verdict:** {verdict}",
            f"- **Questions asked:** {info['n_questions']}",
            f"- **Entropy:** {info['entropy_before']:.3f} -> {info['entropy_after']:.3f} bits "
            f"(reduced by {info['entropy_before'] - info['entropy_after']:.3f})",
            f"- **Stop reason:** {info['stop_reason'].replace('_', ' ')}",
            f"- **Retrieved sources:** {'; '.join(info['sources'])}",
            f"- **Session file:** `data/{('report_demo.json' if key == 'demo' else 'report_demo_unknown.json' if key == 'unknown' else 'report_drain_pump.json')}`",
            "",
            "Alternatives considered:",
            "",
            "| Fault hypothesis | Probability |",
            "|---|---|",
            f"| **{info['leading']}** | **{info['leading_p']:.3f}** |",
        ]
        for name, prob in info["alternatives"]:
            lines.append(f"| {name} | {prob:.3f} |")
        lines.append("")
        if info["n_questions"] == 0:
            lines.append(
                "> **Note on this run:** the free-text symptoms alone already satisfied the "
                "confidence rule (p >= 0.75 with a margin >= 0.30), so the verifier stopped "
                "before asking anything. That is the intended behaviour - questions are asked "
                "only when they would change the answer - but it means the images for this run "
                "cover stages 1-3, 6 and 7 only. The ASK/UPDATE question loop is illustrated by "
                "Runs A and B."
            )
            lines.append("")
        if info["questions"]:
            lines.append("Questions asked, in order:")
            lines.append("")
            lines.append("| # | Question | Answer | Expected gain (bits) |")
            lines.append("|---|---|---|---|")
            for i, (text, answer, gain) in enumerate(info["questions"], start=1):
                lines.append(f"| {i} | {text} | {'YES' if answer else 'NO'} | {gain:.3f} |")
            lines.append("")

    # Evaluation table
    lines.append("## SIMULATED evaluation (`python evaluate.py`)")
    lines.append("")
    if evaluation:
        lines.append(f"Seed {evaluation['seed']}, {evaluation['n_cases']} simulated cases, "
                     f"{int(evaluation['answer_noise'] * 100)}% answer noise, "
                     f"prior entropy {evaluation['prior_entropy']:.3f} bits.")
        lines.append("")
        lines.append("| Condition | Questions | Top-1 accuracy | Mean entropy (bits) |")
        lines.append("|---|---|---|---|")
        for condition in evaluation["conditions"]:
            n_q = condition["n_questions"]
            n_q_text = f"{n_q:.2f}" if isinstance(n_q, float) and n_q != int(n_q) else f"{int(n_q)}"
            lines.append(f"| {condition['condition']} | {n_q_text} | "
                         f"{condition['accuracy'] * 100:.1f}% | {condition['mean_entropy']:.3f} |")
        lines.append("")
        lines.append(f"- Mean questions until the verifier stops: "
                     f"**{evaluation['mean_questions_until_stop']:.2f}**")
        lines.append(f"- Cases stopped with sufficient evidence: "
                     f"**{evaluation['confident_case_fraction'] * 100:.1f}%** "
                     f"(top-1 accuracy on those: "
                     f"{evaluation['accuracy_when_confident'] * 100:.1f}%)")
        for reason, count in sorted(evaluation["stop_reasons"].items(), key=lambda kv: -kv[1]):
            lines.append(f"- Stopping reason `{reason}`: {count} cases "
                         f"({count / evaluation['n_cases'] * 100:.1f}%)")
        lines.append("")
        lines.append(f"> {evaluation['note']}")
        lines.append("")
    else:
        lines.append("_eval_results.json not found._")
        lines.append("")

    # Dependencies
    lines.append("## Dependencies (`requirements.txt`)")
    lines.append("")
    for dep in (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if dep.strip():
            lines.append(f"- `{dep.strip()}`")
    lines.append("")
    lines.append("Capture-only extras (not required to run the prototype): "
                 "`playwright` (+ Chromium) for SVG to PNG conversion, `cairosvg` as fallback, "
                 "`pillow` for image verification.")
    lines.append("")

    # Implemented vs planned
    lines.append("## Implemented in v0.1")
    lines.append("")
    lines.extend(readme_section("## Implemented in v0.1") or ["- see README.md"])
    lines.append("")
    lines.append("## Planned (stubs in place, not implemented)")
    lines.append("")
    lines.extend(readme_section("## Planned (stubs in place, not implemented)") or ["- see README.md"])
    lines.append("")

    lines.append("## Files in this folder")
    lines.append("")
    lines.append(f"- {len(written)} PNG images (see `captions.md`)")
    lines.append("- `svg/` - the source SVGs for every PNG (vector, scalable for print)")
    lines.append("- `logs/` - full plain-text output of every run, ANSI stripped")
    lines.append("- `data/` - the session JSON for each diagnosis plus `eval_results.json`")
    lines.append("")

    (ASSETS_DIR / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
