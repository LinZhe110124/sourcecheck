# SourceCheck
SourceCheck only proves what it can see: "this quote is not in the source you gave me".
SourceCheck only says whether a quoted text was found or not found in the source (or can't be checked, with the reason). It never says a source supports a claim, or that a claim is true or false.

## Layout
- README.md – this file
- src/sourcecheck/ – the matcher (`matching.py`), the per-claim runner (`run_claims.py`), last-run/history (`status.py`), the citation checker (`citeexist.py`), and the combined command (`sourcecheck.py` = QuoteCheck + CiteExist)
- tests/ – unit tests (one file per area: matching, near-misses, fixtures, the runner, last-run, ship dry-run, and so on)
- references/ – detailed matching rules and the error map
- scripts/ – ship dry-run, a mutation check, and the demo (`demo.sh`)

## How to run tests
Run `python3 -B -m unittest discover -s tests -v`. The `-B` flag keeps bytecode out of the tree.

## Matching rules
- Strict literal substring match after normalising (next section). No case folding, no fuzzy match.
- Quotes are defined as text inside straight double quotes "..." or curly quotes “...” (HF-3: Claude closed the curly pair with a straight mark).
- A span shorter than `min_len` (default 4) with no digit in it is reported as skipped with a reason. **A quote that contains a digit is always checked, whatever its length** (so `"37%"` against a source that says 27% is `missing`, not skipped).
- For a span that has a digit, the match must not have a digit directly before or after it in the source (so `"3"` is not found inside `"37%"`, and `"27"` is not found inside `"127"`).
- Missing quotes are listed under "missing"; checked quotes under "checked".
- Status is one of:
  - "NOTHING_CHECKED": no quote was checked (none found, or every quote was skipped).
  - "MISSING": at least one quote was not found in the source.
  - "FOUND_WITH_SKIPS": nothing missing, but at least one quote was skipped (the reasons are listed).
  - "ALL_FOUND": every quote was checked and found, with no skips.
- Zero quotes must never result in "ALL_FOUND"; it is reported as "NOTHING_CHECKED".

## API: what `find_missing_quotes` returns
The function returns a dict (the same type as before, so existing callers that read keys stay valid). Keys:
- `checked`, `missing`, `skipped`, `status` — unchanged from earlier versions.
- `note` — always present, for every status including `ALL_FOUND`. The value is the `UNQUOTED_NOTE` constant:
  `note: only quoted text is checked; sentences without quotation marks (unquoted claims) are not checked.`
It is a dict, not a tuple or a string.

## Exit codes and last-run.md
- Exit 0 means the run itself worked (files could be read). It does **not** mean every quote was found.
- Exit 2 means the run failed (a missing file, a file that is not UTF-8, or a missing `--report`).
- `runs/last-run.md` says `run: OK` or `run: FAILED` for that, and a separate `result:` line holds the matcher status (`NOTHING_CHECKED`, `MISSING`, `FOUND_WITH_SKIPS`, or `ALL_FOUND`) when a check ran. The terminal prints the same `result:` line.
- **Unquoted claims are not checked.** Whenever a `result:` line is shown (terminal, `runs/last-run.md` and the history file), the very next line is:
  `note: only quoted text is checked; sentences without quotation marks (unquoted claims) are not checked.`
  (in the files it starts with `- `). So `ALL_FOUND` means every quoted text was found. It says nothing about a sentence that has no quotation marks. A failed run has no `result:`, so no note.


## What gets normalised (the quote AND the source, the same way, before matching)
- Curly quotes and apostrophes (‘ ’ “ ”) become straight (' ").
- En dash, em dash and the minus sign (– — −) become a hyphen (-).
- Any run of spaces, tabs or line breaks becomes one space (so a quote wrapped across lines still matches). A no-break space (U+00A0) and the other Unicode spaces count as whitespace too.
- HTML entities that end in a semicolon are unescaped first (once), in the source and in the quote: named `&name;`, decimal `&#123;`, hex `&#x1F;`. So `PM&nbsp;Eastern` matches the quote `PM Eastern`, and `&amp;` matches `&`. `&amp;nbsp;` becomes the text `&nbsp;`, not a space.
- Legacy entities that do **not** end in a semicolon stay literal. A source that says `&para=2` (a URL query is a real case) does not match the quote `¶=2`. Loose unescaping can turn a non-match into a false FOUND; a strict checker prefers a false MISSING over a false FOUND.
- Nothing else changes. Case and punctuation such as commas still have to match exactly. The results show the quote as the writer typed it.

## Sources: plain text or saved HTML
- A source may be plain text or a saved HTML page (UTF-8). Semicolon-terminated HTML entities are unescaped (see above). Legacy no-semicolon forms stay as written.
- HTML **tags are not removed**. A quote that is split by a tag in the saved page (for example `PM<b>Eastern</b>`) can show as MISSING. Copy the visible text into a text file if that happens.

## Limits
- This is a first scaffold; only straight and curly double quotes are supported.
- CiteExist checks DOIs only against a local bibliography fixture (no live DOI lookup), no PDF parsing, and no external dependencies.

## Known limits (HF-4, hand-added)
- Quote spans are found with a plain regex: an unbalanced quote mark can pair the wrong marks.
- Spans shorter than `min_len` (4) with no digit are SKIPPED, not checked, and are listed under "skipped". A span with a digit is always checked, and uses the number-boundary rule above.
- The number-boundary check only looks at digits. A quote still counts as found when the next or previous character is a percent sign, a dot, a comma or a letter: `"27"` is found in `"27%"`, `"3"` is found in `"3.5"`, in `"1,3"` and in `"a3b"`. This is pinned by `tests/test_digit_boundary.py` and is not a match of whole numbers.

## --retry-failed and saved claim files
- `--retry-failed` builds its `result:` from **every** saved claim file already in the claims folder, not from a fresh report. Stale files left over from an older run are counted too. Clear the claims folder before a fresh run if you only want this report.

## SourceCheck = QuoteCheck + CiteExist (added at the GenHacks restart)
SourceCheck runs both checks on local files and prints the two results separately:
- **QuoteCheck**: is each quoted span in the report found in the source you gave it?
- **CiteExist**: for each citation written as `DOI | title`, is the DOI in the local bibliography fixture, and does the title match?
It never says a claim is true or false, and "DOI not found in the fixture" never means "the DOI does not exist anywhere". No network, no keys: CiteExist reads a local JSON fixture only.

### Demo (one command each, from this folder)
```
bash scripts/demo.sh           # planted problems: 2 missing quotes, 2 title mismatches, 1 DOI not in fixture, 3 unreadable citation lines
bash scripts/demo.sh --good    # everything matches: combined result ALL_CLEAR
bash scripts/demo.sh --errors  # error branches: missing file, invalid fixture, missing argument (each exits 2)
```
Or run the checker directly:
```
python3 -B src/sourcecheck/sourcecheck.py --report examples/demo/report.txt --source examples/demo/source.txt --citations examples/demo/citations.txt --bibliography examples/demo/bibliography.json
python3 -B src/sourcecheck/citeexist.py --citations examples/demo/citations.txt --bibliography examples/demo/bibliography.json
```
Add `--json` for machine-readable output. Add `--runs-dir DIR` to record `last-run.md` and `history/` in DIR; without it nothing is written, so the demo leaves the project unchanged.

### CiteExist rules
- Citations file: one citation per line, `DOI | title`. Blank lines are ignored. A line with no `|`, an empty DOI, a DOI not shaped like `10.<registrant>/<suffix>`, or an empty title is SKIPPED with its line number and a reason.
- DOI cleaning (a proposed rule, still open for review): remove whitespace, strip one leading `https://doi.org/`, `http://doi.org/`, `dx.doi.org/` or `doi:`, then lower-case. Then compare exactly with the fixture.
- Title: exact match after trimming outer spaces. Different case, a missing or extra comma, or a doubled inner space is "title does not match", and both titles are shown.
- CiteExist status: `NOTHING_CHECKED` (no citation could be checked; never a pass), `PROBLEMS_FOUND` (a title mismatch or a DOI not in the fixture), `CHECKED_WITH_SKIPS` (all checked citations match, but some lines were skipped), `ALL_MATCH`.
- Combined result: `PROBLEMS_FOUND` if either check found a problem; else `NOTHING_CHECKED` if either check checked nothing; else `CHECKED_WITH_SKIPS` if either had skips; else `ALL_CLEAR`.
- Bibliography fixture: a JSON list of `{"doi", "title"}` records (fake records). Bad JSON, a wrong shape, or one DOI twice with different titles stops the run.

### Exit codes for the combined command and CiteExist
- Exit 0: the run worked. It does not mean everything matched; read the `result:` lines.
- Exit 2: the run failed. The message starts with `ERROR [<type>]` (`unreadable_file` or `invalid_fixture`), names the file, and says what to check first. A missing argument prints argparse's usage and exits 2. No result line is printed.

### New files
- `src/sourcecheck/citeexist.py`, `src/sourcecheck/sourcecheck.py`, `scripts/demo.sh`
- `tests/test_citeexist.py`, `tests/test_sourcecheck_combined.py`
- `tests/fixtures/bibliography.json`, `tests/fixtures/citations_all.txt`, `tests/fixtures/citations_mixed.txt`, `examples/demo/`
