# Error map (what an error means)

Used by `src/sourcecheck/status.py`. Tested with fake codes and fake errors only. There is no live network call.

## Status codes (for later network work, e.g. CiteExist)
| Code | Kind | Plain meaning |
|---|---|---|
| 401, 403 | permission_or_key | Wrong or missing key, or no access. |
| 404 | wrong_address_or_missing_id | Wrong address, or the id does not exist. |
| 500-599 | server_error | The other side has a problem. Try again later. |
| anything else | other | Not mapped. Look at it by hand. |

## Local file problems (what SourceCheck does today)
| Problem | Kind | Plain meaning |
|---|---|---|
| file not found | missing_local_file | The file name or folder is wrong. **This is not a 403.** |
| not allowed to read | local_file_permission | The computer would not let the program read it. Not an HTTP code either. |
| not UTF-8 | bad_encoding | The file is not valid UTF-8 text. The run stops. |
| anything else | other | Look at it by hand. |

## Exit codes
- Exit 0 means the run itself worked (the files could be read). It does **not** mean every quote was found. A missing quote still exits 0; look at `result:` in `last-run.md`.
- Exit 2 means the run failed (a missing file, a file that is not UTF-8, or a missing `--report`).
- The terminal prints `result: <status>` for a run that worked, and the line directly under it is `note: only quoted text is checked; sentences without quotation marks (unquoted claims) are not checked.`. `runs/last-run.md` and the history file carry the same two lines (each starting with `- `). A failed run prints neither, because no check ran. Unquoted claims are never checked, whatever the result.

## What a failed run looks like
- The program prints `ERROR: cannot read <file>: <reason>` and exits with code 2.
- `runs/last-run.md` says `run: FAILED` and shows the same error. There is no `result:` line and no `note:` line, because no check ran.
- `runs/history/` gets one more file ending in `-failed.md`.
- No result files are written, and nothing says "ALL_FOUND".

## Last-run and history
- `runs/last-run.md` is overwritten every run: the latest result only.
- A successful run writes `run: OK` and `result: NOTHING_CHECKED`, `MISSING`, `FOUND_WITH_SKIPS`, or `ALL_FOUND`.
- `runs/history/<UTC time>-ok-<result>.md` (for example `-ok-missing.md`) or `-failed.md` is added every run and never overwritten. A MISSING run never gets a name ending in `-ok.md`.
