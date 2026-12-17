"""Per-claim runner for SourceCheck. It schedules and records; matching stays in matching.py.

One result file per quoted span: <out>/<claim_id>.json with id, span, status, reason, checked_at.
Status: found, missing, skipped, or error. A normal run only writes files that do not exist yet.
--retry-failed re-checks ONLY files whose status is "missing" or "error"; all other files are never
opened for writing, so a claim that passed is never redone.

First draft: Claude Code (free model), 2026-12-08. Rewritten by hand (HF-10): the draft did not
rewrite an unchanged missing claim, named the wrong file in errors, and hid other errors.
Usage: python3 -B src/sourcecheck/run_claims.py --report R --source S [--out runs/claims] [--retry-failed]
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sourcecheck.matching import find_missing_quotes  # noqa: E402
from sourcecheck.status import UNQUOTED_NOTE, classify_exception, record_run  # noqa: E402

RETRY_STATUSES = ("missing", "error")


class ReadError(Exception):
    """A file could not be read as UTF-8 text. Carries the path so the message names the right file."""

    def __init__(self, path, reason):
        super().__init__("cannot read %s: %s" % (path, reason))
        self.path = path
        self.reason = reason


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:   # strict decoding: a bad file is an error, never a pass
            return f.read()
    except UnicodeDecodeError as e:
        raise ReadError(path, "not valid UTF-8 (%s at byte %d)" % (e.reason, e.start))
    except OSError as e:
        kind, message = classify_exception(e)          # a missing file is never reported as a 403
        raise ReadError(path, "%s (%s)" % (message, e.strerror or str(e)))


def claim_id(span):
    return "c-" + hashlib.sha256(span.encode("utf-8")).hexdigest()[:12]


def now():
    return datetime.now(timezone.utc).isoformat()


def write_claim(path, span, status, reason):
    data = {"id": claim_id(span), "span": span, "status": status, "reason": reason, "checked_at": now()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True, ensure_ascii=False)



def status_from_claim_dir(out_dir):
    """Overall matcher status from already-written claim files (used after --retry-failed)."""
    found = missing = skipped = 0
    if not os.path.isdir(out_dir):
        return "NOTHING_CHECKED"
    for name in sorted(os.listdir(out_dir)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(out_dir, name), encoding="utf-8") as f:
            st = json.load(f).get("status")
        if st == "found":
            found += 1
        elif st in ("missing", "error"):
            missing += 1
        else:
            skipped += 1
    if missing:
        return "MISSING"
    if found and skipped:
        return "FOUND_WITH_SKIPS"
    if found:
        return "ALL_FOUND"
    return "NOTHING_CHECKED"


def run(report_path, source_path, out_dir, retry_failed=False, include_result=False):
    """Returns {"written": n, "retried": n, "untouched": n}. Raises ReadError for unreadable input.
    If include_result is True, also sets "result" to the matcher status (NOTHING_CHECKED, MISSING,
    FOUND_WITH_SKIPS, ALL_FOUND). Tests that compare the counts dict leave include_result off."""
    counts = {"written": 0, "retried": 0, "untouched": 0}
    if retry_failed:
        source = read_text(source_path)
        if not os.path.isdir(out_dir):
            if include_result:
                counts["result"] = "NOTHING_CHECKED"
            return counts
        for name in sorted(os.listdir(out_dir)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(out_dir, name)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("status") not in RETRY_STATUSES:
                counts["untouched"] += 1          # a passed (or skipped) claim: not even opened for writing
                continue
            span = data["span"]
            if "\u201d" in span:                   # cannot be wrapped in curly marks to re-check it
                write_claim(path, span, "error", "cannot re-check: span contains a closing curly quote mark")
            else:
                result = find_missing_quotes("\u201c" + span + "\u201d", source, min_len=1)
                if span in result["checked"]:
                    write_claim(path, span, "found", "")
                else:
                    write_claim(path, span, "missing", "")
            counts["retried"] += 1
        if include_result:
            counts["result"] = status_from_claim_dir(out_dir)
        return counts

    if report_path is None:
        raise ReadError("(no --report given)", "normal mode needs --report")
    report = read_text(report_path)
    source = read_text(source_path)
    result = find_missing_quotes(report, source)
    os.makedirs(out_dir, exist_ok=True)
    seen = set()
    todo = ([(s, "found", "") for s in result["checked"]]
            + [(s, "missing", "") for s in result["missing"]]
            + [(s, "skipped", r) for s, r in result["skipped"]])
    for span, status, reason in todo:
        cid = claim_id(span)
        if cid in seen:
            continue
        seen.add(cid)
        path = os.path.join(out_dir, cid + ".json")
        if os.path.exists(path):
            counts["untouched"] += 1
            continue
        write_claim(path, span, status, reason)
        counts["written"] += 1
    if include_result:
        counts["result"] = result["status"]
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description="SourceCheck per-claim runner")
    ap.add_argument("--report", help="report text file (not needed with --retry-failed)")
    ap.add_argument("--source", required=True, help="source text file")
    ap.add_argument("--out", default="runs/claims")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--runs-dir", help="where last-run.md and history/ go (default: the folder that holds --out)")
    args = ap.parse_args(argv)
    runs_dir = args.runs_dir or os.path.dirname(os.path.abspath(args.out))
    mode = "retry-failed" if args.retry_failed else "normal"
    if not args.retry_failed and not args.report:
        msg = "normal mode needs --report (use --retry-failed to re-check saved claims)"
        print("ERROR: " + msg, file=sys.stderr)
        record_run(runs_dir, False, mode, error=msg)
        return 2
    try:
        counts = run(args.report, args.source, args.out, args.retry_failed, include_result=True)
    except ReadError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        record_run(runs_dir, False, mode, error=str(e))
        return 2
    result = counts.pop("result", None)
    record_run(runs_dir, True, mode, counts=counts, result=result)
    print("written: %(written)d, retried: %(retried)d, untouched: %(untouched)d" % counts)
    if result:
        print("result: %s" % result)
        print(UNQUOTED_NOTE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
