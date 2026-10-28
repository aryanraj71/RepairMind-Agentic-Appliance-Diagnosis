"""Readable PDF version of a saved diagnostic session.

Built from the same JSON the engine saves (engine.DiagnosticSession.save), so any past
session in a user's history can be exported. Written for the machine owner first:
verdict, what to do, steps from the manual with page numbers, and what the diagnosis
was based on; the technical figures are kept to one small table at the end.
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import DISCLAIMER, __version__

ACCENT = "#2563B8"
INK = colors.HexColor("#111827")
INK_2 = colors.HexColor("#374151")
MUTED = colors.HexColor("#6B7280")
LINE = colors.HexColor("#E5E7EB")
SURFACE = colors.HexColor("#F9FAFB")
OK, OK_BG = colors.HexColor("#067647"), colors.HexColor("#ECFDF3")
WARN, WARN_BG = colors.HexColor("#B54708"), colors.HexColor("#FFFAEB")
SEVERITY = {"low": "#067647", "medium": "#B54708", "high": "#B42318"}

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
# SimpleDocTemplate's frame pads 6pt on each side; full-width tables must fit inside it
# or they overflow and no longer line up with the headings.
CONTENT_W = PAGE_W - 2 * MARGIN - 12

CITE_RE = re.compile(r"\[(p\. ?\d+|KB: [^\]]+)\]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
SOURCE_LABEL = {"rule": "keyword match", "llm": "language model", "error_code": "error code"}
ANSWER_LABEL = {"yes": "Yes", "no": "No", "unsure": "Not sure", True: "Yes", False: "No"}

_fonts: Optional[Tuple[str, str, str]] = None


def _register_fonts() -> Tuple[str, str, str]:
    """(regular, bold, indic). Arial covers ≥, →, curly quotes; Nirmala UI covers Hindi."""
    global _fonts
    if _fonts is not None:
        return _fonts
    win = Path("C:/Windows/Fonts")
    regular, bold, indic = "Helvetica", "Helvetica-Bold", "Helvetica"
    try:
        if (win / "arial.ttf").exists() and (win / "arialbd.ttf").exists():
            pdfmetrics.registerFont(TTFont("RM-Regular", str(win / "arial.ttf")))
            pdfmetrics.registerFont(TTFont("RM-Bold", str(win / "arialbd.ttf")))
            regular, bold, indic = "RM-Regular", "RM-Bold", "RM-Regular"
        if (win / "Nirmala.ttf").exists():
            pdfmetrics.registerFont(TTFont("RM-Indic", str(win / "Nirmala.ttf")))
            indic = "RM-Indic"
    except Exception:
        pass
    _fonts = (regular, bold, indic)
    return _fonts


def _rich(text) -> str:
    """Escape for reportlab markup and colour [p. N] / [KB: ...] citations."""
    safe = escape(str(text or "")).replace("\n", "<br/>")
    return CITE_RE.sub(lambda m: f'<font color="{ACCENT}">[{m.group(1)}]</font>', safe)


def _pct(p: float) -> str:
    p = float(p or 0)
    return "<1%" if 0 < p < 0.005 else f"{p * 100:.0f}%"


def _when(timestamp: str) -> str:
    try:
        return datetime.fromisoformat(timestamp).strftime("%d %b %Y, %H:%M")
    except (TypeError, ValueError):
        return timestamp or ""


def _bar(p: float, width: float, colour: str) -> Drawing:
    d = Drawing(width, 7)
    d.add(Rect(0, 0, width, 7, rx=3.5, ry=3.5, fillColor=LINE, strokeColor=None))
    if p > 0:
        d.add(Rect(0, 0, max(3, width * min(1.0, p)), 7, rx=3.5, ry=3.5,
                   fillColor=colors.HexColor(colour), strokeColor=None))
    return d


def build_pdf(data: dict) -> bytes:
    regular, bold, indic = _register_fonts()

    def style(name, size=10, leading=None, font=regular, color=INK, **kw):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading or size * 1.4,
                              textColor=color, **kw)

    body = style("body", 10, 15, color=INK_2)
    small = style("small", 8.5, 12, color=MUTED)
    label = style("label", 8.5, 12, color=MUTED)
    h2 = style("h2", 12, 16, font=bold, spaceBefore=4, spaceAfter=6, keepWithNext=1)
    cell = style("cell", 9.5, 13.5, color=INK_2)
    cell_b = style("cell_b", 9.5, 13.5, font=bold)

    report = data.get("report") or {}
    device = data.get("device") or {}
    manual = data.get("manual") or {}
    fault_names = data.get("fault_names") or {}
    final = data.get("final_beliefs") or {}
    out_of_scope = bool(report.get("out_of_scope"))
    # The fault model's hypotheses say nothing about an out-of-scope problem, so none are listed.
    ranked = [] if out_of_scope else report.get("ranked") or [
        {"id": f, "name": fault_names.get(f, f), "probability": p}
        for f, p in sorted(final.items(), key=lambda kv: kv[1], reverse=True)]
    top = report.get("top_fault") or (ranked[0] if ranked else {})
    confident = bool(report.get("confident", (data.get("verification") or {}).get("confident")))

    story: List = []

    # ---- header ---------------------------------------------------------------
    brand = Paragraph(f'<font color="{ACCENT}">■</font> <b>RepairMind</b>',
                      style("brand", 15, 18, font=bold))
    meta = Paragraph(f"<b>Diagnostic report</b><br/>{escape(_when(data.get('timestamp', '')))}"
                     f"<br/><font color='#6B7280'>Session {escape(str(data.get('session_id', '')))}</font>",
                     style("meta", 9, 13, color=INK_2, alignment=2))
    header = Table([[brand, meta]], colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LINEBELOW", (0, 0), (-1, 0), 0.8, LINE),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [header, Spacer(1, 12)]

    # ---- machine and complaint --------------------------------------------------
    if manual.get("in_use") and manual.get("candidate"):
        cand = manual["candidate"]
        kind = {"exact": "exact match", "similar": "similar model, check it matches your machine",
                "uploaded": "uploaded by you"}.get(cand.get("match", ""), "")
        manual_text = f"{cand.get('title', 'Manual')} ({kind}, {cand.get('pages', '?')} pages)"
    else:
        manual_text = "None. General washing-machine knowledge was used."
    complaint = str(data.get("description", ""))
    complaint_style = style("complaint", 10, 15, font=indic if DEVANAGARI_RE.search(complaint) else regular,
                            color=INK_2)
    model = device.get("model") if device.get("model_known") else "unknown"
    rows = [
        [Paragraph("Appliance", label), Paragraph(escape(str(device.get("device_type", "washing machine")).capitalize()), cell)],
        [Paragraph("Brand / model", label), Paragraph(escape(f"{device.get('brand', 'unknown')} / {model}"), cell)],
        [Paragraph("Manual used", label), Paragraph(escape(manual_text), cell)],
        [Paragraph("Your description", label), Paragraph(f"“{escape(complaint)}”", complaint_style)],
    ]
    info = Table(rows, colWidths=[34 * mm, CONTENT_W - 34 * mm])
    info.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story += [info, Spacer(1, 12)]

    # ---- verdict ------------------------------------------------------------------
    if report.get("out_of_scope"):
        # Guided troubleshooting from the manual: fixed, or hand over to customer care.
        solved = report.get("guide_outcome") == "resolved"
        tone = OK if solved else WARN
        verdict = [Paragraph("FIXED WITH YOUR MANUAL" if solved else "NEEDS CUSTOMER CARE",
                             style("vk", 8.5, 12, font=bold, color=tone)),
                   Paragraph(escape(report.get("headline", "")), style("vt", 13, 18, font=bold)),
                   Paragraph(escape(report.get("explanation", "")), style("vr", 9.5, 14, color=INK_2))]
        fill, edge = (OK_BG, OK) if solved else (WARN_BG, WARN)
    elif confident:
        verdict = [Paragraph("MOST LIKELY ISSUE", style("vk", 8.5, 12, font=bold, color=OK)),
                   Paragraph(f"{escape(top.get('name', ''))} "
                             f"<font color='#067647'>{_pct(top.get('probability', 0))} likely</font>",
                             style("vt", 16, 21, font=bold))]
        fill, edge = OK_BG, OK
    else:
        runner = report.get("runner_up") or (ranked[1] if len(ranked) > 1 else {})
        verdict = [Paragraph("NOT ENOUGH EVIDENCE TO BE SURE", style("vk", 8.5, 12, font=bold, color=WARN)),
                   Paragraph(f"{escape(top.get('name', ''))} ({_pct(top.get('probability', 0))}) or "
                             f"{escape(runner.get('name', ''))} ({_pct(runner.get('probability', 0))})",
                             style("vt", 13, 18, font=bold)),
                   Paragraph("Have a qualified technician inspect the machine before any part is replaced.",
                             style("vr", 9.5, 14, color=WARN))]
        fill, edge = WARN_BG, WARN
    box = Table([[verdict]], colWidths=[CONTENT_W])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), fill),
                             ("LINEBEFORE", (0, 0), (0, -1), 3, edge),
                             ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                             ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    story += [box, Spacer(1, 14)]

    # ---- what to do ---------------------------------------------------------------
    if top.get("next_step"):
        severity = str(top.get("severity", "")).lower()
        sev = f'<font color="{SEVERITY.get(severity, "#374151")}"><b>{escape(severity.capitalize())}</b></font>'
        todo = Table([
            [Paragraph("Severity", label), Paragraph(sev, cell)],
            [Paragraph("Can it be fixed?", label), Paragraph(escape(str(top.get("repairability", "")).capitalize()), cell)],
            [Paragraph("What to do now", label), Paragraph(_rich(top.get("next_step")), cell_b)],
        ], colWidths=[34 * mm, CONTENT_W - 34 * mm])
        todo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [KeepTogether([Paragraph("What to do", h2), todo]), Spacer(1, 8)]

    # ---- explanation ----------------------------------------------------------------
    if report.get("explanation") and not report.get("out_of_scope"):   # out-of-scope text is in the box
        heading = "Why we think so"
        story += [KeepTogether([Paragraph(heading, h2), Paragraph(_rich(report["explanation"]), body)]),
                  Spacer(1, 10)]

    # ---- steps from the manual ---------------------------------------------------------
    steps = report.get("manual_steps") or []
    if steps:
        step_rows = []
        for i, s in enumerate(steps, 1):
            page = f'<font color="{ACCENT}">p. {s["page"]}</font>' if s.get("page") else ""
            step_rows.append([Paragraph(f"<b>{i}</b>", cell), Paragraph(_rich(s.get("text", "")), cell),
                              Paragraph(page, style("pg", 9, 13, alignment=2))])
        tbl = Table(step_rows, colWidths=[7 * mm, CONTENT_W - 25 * mm, 18 * mm])
        tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        block = [Paragraph("What you checked" if report.get("out_of_scope")
                           else "Steps from your manual", h2), tbl]
        if report.get("manual_steps_note") and not out_of_scope:
            block.append(Paragraph(escape(report["manual_steps_note"]), small))
        story += [KeepTogether(block), Spacer(1, 10)]

    # ---- evidence -----------------------------------------------------------------------
    ev_rows = [[Paragraph("<b>What we used</b>", label), Paragraph("<b>Detail</b>", label),
                Paragraph("<b>Result</b>", label)]]
    for s in data.get("symptoms") or []:
        phrase = f' <font color="#6B7280">(“{escape(str(s.get("phrase", "")))}”, '\
                 f'{SOURCE_LABEL.get(s.get("source"), s.get("source", ""))})</font>'
        ev_rows.append([Paragraph("Symptom", cell), Paragraph(escape(s.get("name", s.get("tag", ""))) + phrase, cell),
                        Paragraph("Present", style("ok", 9.5, 13.5, font=bold, color=OK))])
    for e in data.get("error_codes") or []:
        meaning = e.get("meaning") or "not found in the manual"
        page = f" [p. {e['page']}]" if e.get("page") else ""
        ev_rows.append([Paragraph("Error code", cell), Paragraph(_rich(f"{e.get('code')}: {meaning}{page}"), cell),
                        Paragraph("Read" if e.get("found") else "Unknown", cell)])
    for q in data.get("qa_history") or []:
        ans = ANSWER_LABEL.get(q.get("answer"), str(q.get("answer", "")))
        colour = OK if ans == "Yes" else (WARN if ans == "Not sure" else INK)
        ev_rows.append([Paragraph("Your answer", cell), Paragraph(escape(q.get("text", "")), cell),
                        Paragraph(ans, style("ans", 9.5, 13.5, font=bold, color=colour))])
    if len(ev_rows) > 1:
        ev = Table(ev_rows, colWidths=[26 * mm, CONTENT_W - 50 * mm, 24 * mm], repeatRows=1)
        ev.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story += [Paragraph("What the diagnosis is based on", h2), ev, Spacer(1, 12)]

    # ---- all possibilities -------------------------------------------------------------------
    bar_w = 62 * mm
    poss = []
    for i, r in enumerate(ranked):
        p = float(r.get("probability", 0))
        poss.append([Paragraph(escape(r.get("name", "")), cell_b if i == 0 else cell),
                     _bar(p, bar_w, ACCENT if i == 0 else "#93B4E0"),
                     Paragraph(_pct(p), style("pp", 9.5, 13.5, font=bold if i == 0 else regular, alignment=2))])
    if poss:
        pt = Table(poss, colWidths=[CONTENT_W - bar_w - 22 * mm, bar_w + 6 * mm, 16 * mm])
        pt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story += [KeepTogether([Paragraph("All possibilities considered", h2), pt]), Spacer(1, 12)]

    # ---- sources ---------------------------------------------------------------------------------
    sources = report.get("sources") or data.get("final_retrieval") or {}
    manual_pages = sorted({s.get("page") for s in sources.get("manual") or [] if s.get("page")})
    kb_titles = list(dict.fromkeys(s.get("title", "") for s in sources.get("kb") or []))
    src_lines = []
    if manual_pages and manual.get("candidate"):
        src_lines.append(f"{escape(manual['candidate'].get('title', 'Manual'))}: pages "
                         + ", ".join(str(p) for p in manual_pages))
    if kb_titles:
        src_lines.append("RepairMind knowledge base: " + escape(", ".join(kb_titles)))
    if src_lines:
        story += [KeepTogether([Paragraph("Sources", h2)] + [Paragraph(l, body) for l in src_lines]),
                  Spacer(1, 12)]

    # ---- technical details (one compact table) ---------------------------------------------------------
    unc = report.get("uncertainty") or {}
    before = unc.get("before", data.get("entropy_initial", 0)) or 0
    after = unc.get("after", data.get("entropy_final", 0)) or 0
    stop = str(report.get("stop_reason") or (data.get("verification") or {}).get("reason") or "").replace("_", " ")
    if out_of_scope:
        # Guided troubleshooting has no probabilities; describe what actually happened instead.
        problem = str(report.get("problem_label") or "this problem")
        rows = [
            [Paragraph("Problem area", label), Paragraph(escape(problem[0].upper() + problem[1:]), cell),
             Paragraph("Checks answered", label), Paragraph(str(len(report.get("manual_steps") or [])), cell)],
            [Paragraph("Handled by", label), Paragraph("Your manual's troubleshooting table", cell),
             Paragraph("Why", label), Paragraph("Outside the diagnostic model (noise, vibration, drainage)", cell)],
        ]
    else:
        rows = [
            [Paragraph("Uncertainty", label), Paragraph(f"{before:.2f} → {after:.2f} bits "
                                                        f"({unc.get('percent', 0):.0f}% removed)", cell),
             Paragraph("Questions asked", label), Paragraph(str(len(data.get("qa_history") or [])), cell)],
            [Paragraph("Why it stopped", label), Paragraph(escape(stop.capitalize()), cell),
             Paragraph("Explanation by", label),
             Paragraph("Language model, from the evidence" if report.get("explanation_source") == "llm"
                       else "Template", cell)],
        ]
    tech = Table(rows, colWidths=[28 * mm, CONTENT_W / 2 - 28 * mm, 30 * mm, CONTENT_W / 2 - 30 * mm])
    tech.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SURFACE),
                              ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [KeepTogether([Paragraph("Technical details", h2), tech]), Spacer(1, 14),
              Paragraph(escape(report.get("disclaimer") or DISCLAIMER), small)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(regular, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 10 * mm,
                          f"RepairMind v{__version__} · Diagnostic aid, not a substitute for a certified technician.")
        canvas.drawRightString(PAGE_W - MARGIN, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN, bottomMargin=18 * mm,
                            title="RepairMind diagnostic report", author="RepairMind")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
