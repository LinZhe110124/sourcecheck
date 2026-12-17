"""CiteExist (local fixture only): check citations (DOI | title) against a local bibliography file.

It says, for each citation, one of three things about the LOCAL bibliography fixture:
  DOI_TITLE_MATCH     DOI found in the fixture and the title matches
  DOI_TITLE_MISMATCH  DOI found in the fixture, but the title does not match (both titles are shown)
  DOI_NOT_IN_FIXTURE  DOI not found in the fixture (this never means "the DOI does not exist anywhere")
A line that cannot be read is listed under "skipped" with its line number and a reason.
Overall status: NOTHING_CHECKED, PROBLEMS_FOUND, CHECKED_WITH_SKIPS, or ALL_MATCH.
NOTHING_CHECKED (no citations, or no line could be read) is never a pass.

No network, no keys, standard library only. New code; nothing copied from the earlier check-quotes project.
Written for the GenHacks SourceCheck restart.

Usage: python3 -B src/sourcecheck/citeexist.py --citations C --bibliography B [--runs-dir DIR] [--json]
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sourcecheck.run_claims import ReadError, read_text  # noqa: E402

DOI_TITLE_MATCH = "DOI_TITLE_MATCH"
DOI_TITLE_MISMATCH = "DOI_TITLE_MISMATCH"
DOI_NOT_IN_FIXTURE = "DOI_NOT_IN_FIXTURE"

WORDS = {
    DOI_TITLE_MATCH: "DOI found in the fixture and the title matches",
    DOI_TITLE_MISMATCH: "DOI found in the fixture, but the title does not match",
    DOI_NOT_IN_FIXTURE: "DOI not found in the fixture",
}

CITE_NOTE = ("note: CiteExist only compares citations with the local bibliography fixture you gave it; "
             "\"DOI not found in the fixture\" does not mean the DOI does not exist anywhere, and nothing "
             "here says a claim is true or false.")

# Q4 (plans/citeexist-QUESTIONS.md): strip spaces and a leading https://doi.org/ (or http://, dx.doi.org)
# or "doi:", then lower-case, because DOI names are case-insensitive. Q4 is still marked OPEN in the
# questions file; this is the proposed rule, implemented and tested, pending review.
_DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_DOI_SHAPE = re.compile(r"^10\.\d{4,9}/\S+$")
_SPACES = re.compile(r"\s+")


class FixtureError(Exception):
    """The bibliography fixture could not be read or is not a valid fixture. Carries the path."""

    def __init__(self, path, reason, kind="invalid_fixture"):
        label = "cannot read" if kind == "unreadable_file" else "cannot use bibliography"
        super().__init__("%s %s: %s" % (label, path, reason))
        self.path = path
        self.reason = reason
        self.kind = kind


def clean_doi(raw):
    """Clean a DOI for comparison: remove all whitespace, strip one leading doi.org/ or doi: prefix,
    lower-case. Returns "" if nothing is left."""
    doi = _SPACES.sub("", raw or "")
    doi = _DOI_PREFIX.sub("", doi)
    return doi.lower()


def load_bibliography(path):
    """Read the fixture: a JSON list of {"doi", "title"} records. Returns {cleaned_doi: title}.
    Raises FixtureError (never returns a silent empty fixture) for bad JSON, wrong shape, a DOI that
    is not shaped like a DOI, or the same DOI twice with different titles."""
    try:
        text = read_text(path)
    except ReadError as e:
        raise FixtureError(path, e.reason, kind="unreadable_file")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise FixtureError(path, "not valid JSON (%s at line %d column %d)" % (e.msg, e.lineno, e.colno))
    if not isinstance(data, list):
        raise FixtureError(path, "top level must be a JSON list of {\"doi\", \"title\"} records")
    table = {}
    for i, rec in enumerate(data, 1):
        if not isinstance(rec, dict) or not isinstance(rec.get("doi"), str) or not isinstance(rec.get("title"), str):
            raise FixtureError(path, "record %d must be an object with string \"doi\" and \"title\"" % i)
        doi = clean_doi(rec["doi"])
        if not _DOI_SHAPE.match(doi):
            raise FixtureError(path, "record %d has a DOI that is not shaped like 10.<registrant>/<suffix>: %r"
                               % (i, rec["doi"]))
        if doi in table and table[doi] != rec["title"]:
            raise FixtureError(path, "DOI %s appears twice with different titles (records disagree)" % doi)
        table[doi] = rec["title"]
    return table


def parse_citations(text):
    """Split citations text into lines. Returns (items, skipped).
    items: list of {"line", "doi", "title"} (doi cleaned, title outer spaces trimmed).
    skipped: list of {"line", "text", "reason"}. Blank lines are ignored (they are not citations)."""
    items, skipped = [], []
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.strip() == "":
            continue
        if "|" not in raw:
            skipped.append({"line": n, "text": raw.strip(),
                            "reason": "no \"|\" separator: expected DOI | title"})
            continue
        doi_part, title = raw.split("|", 1)
        doi = clean_doi(doi_part)
        title = title.strip()
        if doi == "":
            skipped.append({"line": n, "text": raw.strip(), "reason": "empty DOI"})
            continue
        if not _DOI_SHAPE.match(doi):
            skipped.append({"line": n, "text": raw.strip(),
                            "reason": "DOI is not shaped like 10.<registrant>/<suffix>"})
            continue
        if title == "":
            skipped.append({"line": n, "text": raw.strip(), "reason": "empty title"})
            continue
        items.append({"line": n, "doi": doi, "title": title})
    return items, skipped


def check_citations(citations_text, bibliography):
    """Compare each citation with the bibliography dict {cleaned_doi: title}. Strict title match:
    exact equality after trimming outer spaces; no case folding, no punctuation or space ignoring."""
    items, skipped = parse_citations(citations_text)
    results = []
    for it in items:
        row = dict(it)
        if it["doi"] not in bibliography:
            row["result"] = DOI_NOT_IN_FIXTURE
            row["fixture_title"] = None
        else:
            row["fixture_title"] = bibliography[it["doi"]]
            row["result"] = DOI_TITLE_MATCH if it["title"] == row["fixture_title"] else DOI_TITLE_MISMATCH
        results.append(row)
    problems = [r for r in results if r["result"] != DOI_TITLE_MATCH]
    if not results:
        status = "NOTHING_CHECKED"
    elif problems:
        status = "PROBLEMS_FOUND"
    elif skipped:
        status = "CHECKED_WITH_SKIPS"
    else:
        status = "ALL_MATCH"
    return {"results": results, "skipped": skipped, "status": status,
            "counts": {"checked": len(results), "problems": len(problems), "skipped": len(skipped)},
            "note": CITE_NOTE}


def format_report(res):
    """Human-readable lines for one CiteExist result."""
    lines = ["CiteExist (local bibliography fixture only)"]
    rows = []
    for r in res["results"]:
        block = ["  line %d: %s | %s" % (r["line"], r["doi"], r["title"]),
                 "           -> %s: %s" % (r["result"], WORDS[r["result"]])]
        if r["result"] == DOI_TITLE_MISMATCH:
            block.append("           citation title: %s" % r["title"])
            block.append("           fixture title:  %s" % r["fixture_title"])
        rows.append((r["line"], block))
    for s in res["skipped"]:
        rows.append((s["line"], ["  line %d: SKIPPED: %s  [%s]" % (s["line"], s["reason"], s["text"])]))
    for _, block in sorted(rows, key=lambda x: x[0]):
        lines.extend(block)
    c = res["counts"]
    lines.append("citations: checked %d, problems %d, skipped %d" % (c["checked"], c["problems"], c["skipped"]))
    lines.append("citeexist result: %s" % res["status"])
    lines.append(CITE_NOTE)
    return lines


def record_cite_run(runs_dir, ok, mode, status=None, error=None, counts=None):
    """Overwrite <runs_dir>/last-run.md and add <runs_dir>/history/<UTC stamp>-<tag>.md."""
    lines = ["# SourceCheck last run", "",
             "- when (UTC): " + datetime.now(timezone.utc).isoformat(),
             "- mode: " + mode,
             "- run: " + ("OK" if ok else "FAILED")]
    if status:
        lines += ["- result: " + status, "- " + CITE_NOTE]
    if counts:
        lines.append("- citations: checked %(checked)d, problems %(problems)d, skipped %(skipped)d" % counts)
    if error:
        lines.append("- error: " + error)
    text = "\n".join(lines) + "\n"
    hist_dir = os.path.join(runs_dir, "history")
    os.makedirs(hist_dir, exist_ok=True)
    with open(os.path.join(runs_dir, "last-run.md"), "w", encoding="utf-8") as f:
        f.write(text)
    tag = "failed" if not ok else "ok-" + (status or "ok").lower()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    with open(os.path.join(hist_dir, "%s-%s.md" % (stamp, tag)), "x", encoding="utf-8") as f:
        f.write(text)


def hint_for(kind):
    if kind == "unreadable_file":
        return "check first: the file path and folder, and that the file is saved as UTF-8."
    if kind == "runs_dir_not_writable":
        return ("check first: --runs-dir must be a folder (or a new folder path) that this computer lets "
                "the program write to, not an existing file.")
    return "check first: the fixture must be a JSON list of {\"doi\", \"title\"} records (see tests/fixtures/bibliography.json)."


def runs_dir_error(runs_dir, exc):
    """Clean message for a --runs-dir that cannot be written (it is an existing file, not writable, ...)."""
    return ("ERROR [runs_dir_not_writable]: cannot write run files to --runs-dir %s: %s (%s)\n  %s"
            % (runs_dir, type(exc).__name__, exc.strerror or str(exc), hint_for("runs_dir_not_writable")))


def main(argv=None):
    ap = argparse.ArgumentParser(description="CiteExist: check DOI | title citations against a local bibliography fixture")
    ap.add_argument("--citations", required=True, help="citations file, one 'DOI | title' per line")
    ap.add_argument("--bibliography", required=True, help="bibliography fixture (JSON list)")
    ap.add_argument("--runs-dir", help="where last-run.md and history/ go (default: no run files are written)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        try:
            citations = read_text(args.citations)
        except ReadError as e:
            raise FixtureError(e.path, e.reason, kind="unreadable_file")
        bibliography = load_bibliography(args.bibliography)
    except FixtureError as e:
        msg = "ERROR [%s]: %s\n  %s" % (e.kind, e, hint_for(e.kind))
        print(msg, file=sys.stderr)
        if args.runs_dir:
            try:
                record_cite_run(args.runs_dir, False, "citeexist", error=str(e))
            except OSError as oe:   # the input error is already printed; also report the bad runs folder
                print(runs_dir_error(args.runs_dir, oe), file=sys.stderr)
        return 2
    res = check_citations(citations, bibliography)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print("\n".join(format_report(res)))
    if args.runs_dir:
        try:
            record_cite_run(args.runs_dir, True, "citeexist", status=res["status"], counts=res["counts"])
        except OSError as oe:
            print(runs_dir_error(args.runs_dir, oe), file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
