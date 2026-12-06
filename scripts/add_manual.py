"""Add a user-manual PDF to the RepairMind manual library (or list the library).

    python scripts/add_manual.py --brand Samsung --model WW80T554DAN --url https://.../manual.pdf
    python scripts/add_manual.py --brand LG --model FHM1207ZDL --file C:/Downloads/manual.pdf
    python scripts/add_manual.py --list
    python scripts/add_manual.py --restore      # after cloning: re-download the listed manuals
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from repairmind import manuals  # noqa: E402


def _log(message: str, level: str = "info") -> None:
    print(f"  [{level}] {message}")


def restore() -> int:
    """Re-download and index library entries whose PDF and index are missing.

    PDFs and indexes are git-ignored, so a fresh clone has only knowledge/manuals/library.json.
    """
    missing = manuals.missing_manuals()
    if not missing:
        print("Every manual in the library is ready.")
        return 0
    failed = 0
    for old in missing:
        print(f"Restoring {old.title} from {old.source_domain or 'its source'}...")
        fetched = manuals.fetch_pdf(old.source_url, _log) if old.source_url else None
        if fetched is None:
            print("  Could not download it. Add it again with --file.")
            failed += 1
            continue
        model = next((m for m in old.models if "*" not in m), old.models[0] if old.models else "")
        try:
            # ocr=True only takes effect for scanned PDFs and needs a Groq key.
            record, _, _ = manuals.add_manual_pdf(
                fetched[0], old.brand, model, title=old.title, source_url=old.source_url,
                origin=old.origin, ocr=True, log=_log)
        except ValueError as exc:
            if str(exc) == manuals.SCANNED_PDF_MESSAGE and not manuals.llm.available():
                print("  This manual is scanned: set GROQ_API_KEY in .env and run --restore again "
                      "to read it with the vision model.")
            else:
                print(f"  Rejected: {exc}")
            failed += 1
            continue
        if record.id != old.id:
            manuals.remove_manual(old.id)
        print(f"  Ready: {record.id} ({record.pages} pages, {record.chunks} passages)")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Add a manual PDF to the RepairMind library")
    parser.add_argument("--brand", default="")
    parser.add_argument("--model", default="")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--url", help="direct PDF link (or a page that links to the PDF)")
    source.add_argument("--file", help="local PDF path")
    parser.add_argument("--title", default="")
    parser.add_argument("--source-url", default="", help="original URL when adding with --file")
    parser.add_argument("--origin", default="seed", choices=["seed", "upload", "web"])
    parser.add_argument("--ocr", action="store_true",
                        help="read image-only (scanned) manuals with the Groq vision model")
    parser.add_argument("--remove", metavar="MANUAL_ID", help="delete a manual from the library")
    parser.add_argument("--list", action="store_true", help="print the manual library")
    parser.add_argument("--restore", action="store_true",
                        help="re-download listed manuals whose files are missing (e.g. after cloning)")
    args = parser.parse_args()

    if args.restore:
        return restore()

    if args.list:
        records, missing = manuals.library(), manuals.missing_manuals()
        if not records and not missing:
            print("Manual library is empty.")
        for r in records:
            print(f"- {r.id}: {r.title} | models={', '.join(r.models)} | {r.pages} pages, "
                  f"{r.chunks} chunks | {r.origin} | {r.source_domain or r.source_url or 'local'}")
        for r in missing:
            print(f"- {r.id}: {r.title} | not downloaded yet - run with --restore")
        return 0

    if args.remove:
        print("Removed." if manuals.remove_manual(args.remove) else "No such manual.")
        return 0

    if not args.model or not (args.url or args.file):
        parser.error("--model and one of --url / --file are required (or use --list)")

    if args.file:
        pdf_bytes = Path(args.file).read_bytes()
        source_url = args.source_url
    else:
        fetched = manuals.fetch_pdf(args.url, _log)
        if fetched is None:
            print("Could not download a PDF from that URL.")
            return 1
        pdf_bytes, source_url = fetched

    try:
        record, level, matched = manuals.add_manual_pdf(
            pdf_bytes, args.brand, args.model, title=args.title,
            source_url=source_url, origin=args.origin, ocr=args.ocr, log=_log)
    except ValueError as exc:
        print(f"Rejected: {exc}")
        return 1

    print(json.dumps(record.to_public(), indent=2))
    print(f"Match for {args.model}: {level or 'none'}" + (f" ({matched})" if matched else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
