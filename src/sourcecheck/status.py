"""Run status for SourceCheck: error map + last-run (overwritten) + history (appended).

Lesson 20: one small `last-run.md` shows the latest result; `history/` keeps every run.
Lesson 25: a failure must be shown as a failure, never as a pass or a hanging "processing".
The error map only classifies fake status codes and local file errors. It never makes a network call.
"""
import os
from datetime import datetime, timezone


def classify_status(code):
    """HTTP-style status code -> (kind, plain message). Used for fixtures and later network work."""
    if code in (401, 403):
        return "permission_or_key", "Permission or key problem (HTTP %d): check the key or access." % code
    if code == 404:
        return "wrong_address_or_missing_id", "Not found (HTTP 404): wrong address or the id does not exist."
    if 500 <= code <= 599:
        return "server_error", "The server had a problem (HTTP %d): try again later." % code
    return "other", "Unclassified status code %d." % code


def classify_exception(exc):
    """Local file problem -> (kind, plain message). A missing local file is NOT a permission/403 problem."""
    if isinstance(exc, FileNotFoundError):
        return "missing_local_file", "The file does not exist on this computer. Check the file name and folder."
    if isinstance(exc, PermissionError):
        return "local_file_permission", "This computer would not let the program read the file."
    if isinstance(exc, UnicodeDecodeError):
        return "bad_encoding", "The file is not valid UTF-8 text."
    return "other", "Unclassified file problem."


def _stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")


# B2 / T2 decision 4 (v5): shown directly under the result line, whatever the result is.
UNQUOTED_NOTE = "note: only quoted text is checked; sentences without quotation marks (unquoted claims) are not checked."


def record_run(runs_dir, ok, mode, counts=None, error=None, result=None):
    """Overwrite <runs_dir>/last-run.md and add a NEW file under <runs_dir>/history/. Returns both paths.

    "run: OK" / "run: FAILED" means the process itself worked or stopped (a missing file, a decode error).
    It does NOT mean the quotes were found. "result:" is the matcher status when a check ran:
    NOTHING_CHECKED, MISSING, FOUND_WITH_SKIPS, or ALL_FOUND.
    """
    when = datetime.now(timezone.utc).isoformat()
    lines = ["# SourceCheck last run", "",
             "- when (UTC): " + when,
             "- mode: " + mode,
             "- run: " + ("OK" if ok else "FAILED")]
    if result:
        lines.append("- result: " + result)
        lines.append("- " + UNQUOTED_NOTE)
    if counts:
        lines.append("- claims: written %(written)d, retried %(retried)d, untouched %(untouched)d" % counts)
    if error:
        lines.append("- error: " + error)
    text = "\n".join(lines) + "\n"
    os.makedirs(os.path.join(runs_dir, "history"), exist_ok=True)
    last = os.path.join(runs_dir, "last-run.md")
    with open(last, "w", encoding="utf-8") as f:       # overwrite: the latest result only
        f.write(text)
    # Name by whether the run worked AND the matcher result, so a MISSING run never ends in -ok.md.
    if not ok:
        tag = "failed"
    elif result:
        tag = "ok-" + result.lower()
    else:
        tag = "ok"
    hist = os.path.join(runs_dir, "history", "%s-%s.md" % (_stamp(), tag))
    with open(hist, "x", encoding="utf-8") as f:       # "x": never overwrite an old history file
        f.write(text)
    return last, hist
