# Matching rules (detail for skill.md)

Source of truth is `src/sourcecheck/matching.py` and its tests. If this page and the code disagree, the code wins: fix this page.

## What counts as a quote
- Text inside straight double quotes: "like this".
- Text inside curly double quotes: “like this”.
- Single quotes are not quotes for SourceCheck.
- The quote marks are not part of the span. Only the text inside is checked. Results show the span as the writer typed it.

## How a span is checked
- First the quote and the source are normalised the same way: HTML entities that end in a semicolon are unescaped once (`PM&nbsp;Eastern` becomes `PM` + a no-break space + `Eastern`; named `&name;`, decimal `&#123;`, hex `&#x1F;`). A legacy form with no semicolon stays literal: `&para=2` in a URL query does not become `¶=2`. Loose unescaping can turn a non-match into a false FOUND; a strict checker prefers a false MISSING over a false FOUND. Then curly quotes and apostrophes become straight; en dash, em dash and minus sign become "-"; any run of whitespace or line breaks becomes one space (a no-break space and other Unicode spaces count as whitespace). HTML tags are not removed, so a quote split by a tag can be `missing`.
- Then a span is checked with a plain substring test: is the span inside the source text?
- No case folding. No fuzzy match. A missing or extra comma means "missing".
- Spans shorter than `min_len` (default 4 characters) are not checked when they have no digit. They go to `skipped` with the reason "too short".
- A span that contains a digit is always checked, whatever its length. A changed number ("37%" vs "27%") is `missing`.
- For a span that has a digit, the match must not have a digit directly before or after it in the source. So `"3"` is not found inside `"37%"`, and `"27"` is not found inside `"127"`. `"37%"` in `"rose 37% in"` is found.
- An empty quote (nothing, or only blanks, between the marks) goes to `skipped` with the reason "empty quote".
- A quote mark with no partner goes to `skipped` with the reason "unclosed quote mark".

## Result
`find_missing_quotes` returns a dictionary (not a tuple or a string; existing callers that read keys stay valid):
- `checked`: spans that were found in the source.
- `missing`: spans that were not found.
- `skipped`: pairs of (span, reason).
- `status`: `NOTHING_CHECKED`, `MISSING`, `FOUND_WITH_SKIPS` or `ALL_FOUND`.
- `note`: always present, including when status is `ALL_FOUND`. The value is the `UNQUOTED_NOTE` constant: unquoted claims are not checked.

`ALL_FOUND` needs at least one checked span, zero missing and zero skipped; any skip with nothing missing is `FOUND_WITH_SKIPS`. Zero quotes is `NOTHING_CHECKED`.

## Say it this way
- "in the source you gave me" / "not in the source you gave me".
- Not "the quote is fake" and not "the AI is lying".

## Not covered
- Single quotes and nested quotes.
- Sentences without quotation marks. Only quoted text is checked, and every `result:` line is followed by a note saying so.
- Meaning. A paraphrase is "missing" because the words differ. That is correct for a literal check.
