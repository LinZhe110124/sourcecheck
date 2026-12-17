"""SourceCheck = QuoteCheck + CiteExist, wired as one command (local only, no network, no keys).

QuoteCheck: are the quoted spans in --report found in --source? (matching.find_missing_quotes)
CiteExist:  is each 'DOI | title' in --citations found in the local --bibliography fixture, and does
            the title match? (citeexist.check_citations)
The two results are shown separately and never mixed into a claim about truth.

Exit 0: the run worked (files could be read). It does NOT mean everything matched; read the result lines.
Exit 2: the run failed (missing file, not UTF-8, bad fixture, or a missing argument). The message names
        the error type and what to check first. No result line is printed for a failed run.
Run files (last-run.md + history/) are written only when --runs-dir is given, so a demo leaves no
files in the project.

Usage:
  python3 -B src/sourcecheck/sourcecheck.py --report R --source S --citations C --bibliography B [--runs-dir D] [--json]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sourcecheck.matching import find_missing_quotes  # noqa: E402
from sourcecheck.run_claims import ReadError, read_text  # noqa: E402
from sourcecheck.status import UNQUOTED_NOTE  # noqa: E402
from sourcecheck import citeexist as ce  # noqa: E402


def combined_status(quote_status, cite_status):
    """One summary line. NOTHING_CHECKED on either side can never become a pass."""
    if quote_status == "MISSING" or cite_status == "PROBLEMS_FOUND":
        return "PROBLEMS_FOUND"
    if quote_status == "NOTHING_CHECKED" or cite_status == "NOTHING_CHECKED":
        return "NOTHING_CHECKED"
    if quote_status == "FOUND_WITH_SKIPS" or cite_status == "CHECKED_WITH_SKIPS":
        return "CHECKED_WITH_SKIPS"
    return "ALL_CLEAR"


def run_sourcecheck(report_path, source_path, citations_path, bibliography_path):
    """Returns {"quotes": ..., "citations": ..., "combined": ...}. Raises ReadError / FixtureError."""
    try:
        report = read_text(report_path)
    except ReadError as e:
        raise ce.FixtureError(e.path, e.reason, kind="unreadable_file")
    try:
        source = read_text(source_path)
    except ReadError as e:
        raise ce.FixtureError(e.path, e.reason, kind="unreadable_file")
    try:
        citations = read_text(citations_path)
    except ReadError as e:
        raise ce.FixtureError(e.path, e.reason, kind="unreadable_file")
    bibliography = ce.load_bibliography(bibliography_path)
    quotes = find_missing_quotes(report, source)
    cites = ce.check_citations(citations, bibliography)
    return {"quotes": quotes, "citations": cites,
            "combined": combined_status(quotes["status"], cites["status"])}


def format_quotes(q):
    lines = ["QuoteCheck (quoted text in the report vs the source)"]
    for s in q["checked"]:
        lines.append('  FOUND:   "%s"' % s)
    for s in q["missing"]:
        lines.append('  MISSING: "%s"  (not in the source you gave me)' % s)
    for s, why in q["skipped"]:
        lines.append('  SKIPPED: "%s"  (%s)' % (s, why))
    lines.append("quotecheck result: %s" % q["status"])
    lines.append(UNQUOTED_NOTE)
    return lines


def format_all(res):
    lines = ["=== SourceCheck ===", ""]
    lines += format_quotes(res["quotes"])
    lines.append("")
    lines += ce.format_report(res["citations"])
    lines += ["", "SourceCheck combined result: %s" % res["combined"]]
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="SourceCheck = QuoteCheck + CiteExist (local files only)")
    ap.add_argument("--report", required=True, help="report text with quoted spans")
    ap.add_argument("--source", required=True, help="source text (plain text or saved HTML)")
    ap.add_argument("--citations", required=True, help="citations file, one 'DOI | title' per line")
    ap.add_argument("--bibliography", required=True, help="local bibliography fixture (JSON list)")
    ap.add_argument("--runs-dir", help="write last-run.md and history/ here (default: write nothing)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        res = run_sourcecheck(args.report, args.source, args.citations, args.bibliography)
    except ce.FixtureError as e:
        print("ERROR [%s]: %s\n  %s" % (e.kind, e, ce.hint_for(e.kind)), file=sys.stderr)
        if args.runs_dir:
            try:
                ce.record_cite_run(args.runs_dir, False, "sourcecheck", error=str(e))
            except OSError as oe:
                print(ce.runs_dir_error(args.runs_dir, oe), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print("\n".join(format_all(res)))
    if args.runs_dir:
        try:
            ce.record_cite_run(args.runs_dir, True, "sourcecheck", status=res["combined"])
        except OSError as oe:
            print(ce.runs_dir_error(args.runs_dir, oe), file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
