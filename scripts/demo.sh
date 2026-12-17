#!/usr/bin/env bash
# SourceCheck demo (local only, no network, writes nothing into the project).
# usage: bash scripts/demo.sh          -> the planted-problem demo (examples/demo/)
#        bash scripts/demo.sh --good   -> inputs where everything matches
#        bash scripts/demo.sh --errors -> the error branches (missing file, bad fixture, bad argument)
set -u
cd "$(dirname "$0")/.." || exit 2
SC="python3 -B src/sourcecheck/sourcecheck.py"
D=examples/demo
case "${1:-}" in
  --good)
    printf 'The source says "the cat sat on the mat".\n' > "${TMPDIR:-/tmp}/sourcecheck-demo-good-report.txt"
    echo "$ python3 -B src/sourcecheck/sourcecheck.py --report <good report> --source $D/source.txt --citations tests/fixtures/citations_all.txt --bibliography $D/bibliography.json"
    $SC --report "${TMPDIR:-/tmp}/sourcecheck-demo-good-report.txt" --source $D/source.txt \
        --citations tests/fixtures/citations_all.txt --bibliography $D/bibliography.json 2>&1
    rc=$?; rm -f "${TMPDIR:-/tmp}/sourcecheck-demo-good-report.txt"; exit $rc ;;
  --errors)
    echo "--- 1. missing report file"
    $SC --report $D/does-not-exist.txt --source $D/source.txt --citations $D/citations.txt --bibliography $D/bibliography.json 2>&1
    echo "exit code: $?"
    echo "--- 2. bibliography is not a valid fixture"
    printf '{"doi": "10.1234/example.1"}\n' > "${TMPDIR:-/tmp}/sourcecheck-demo-bad-bib.json"
    $SC --report $D/report.txt --source $D/source.txt --citations $D/citations.txt --bibliography "${TMPDIR:-/tmp}/sourcecheck-demo-bad-bib.json" 2>&1
    echo "exit code: $?"
    rm -f "${TMPDIR:-/tmp}/sourcecheck-demo-bad-bib.json"
    echo "--- 3. missing --bibliography argument"
    $SC --report $D/report.txt --source $D/source.txt --citations $D/citations.txt 2>&1
    echo "exit code: $?"
    exit 0 ;;
  "")
    echo "$ python3 -B src/sourcecheck/sourcecheck.py --report $D/report.txt --source $D/source.txt --citations $D/citations.txt --bibliography $D/bibliography.json"
    $SC --report $D/report.txt --source $D/source.txt --citations $D/citations.txt --bibliography $D/bibliography.json 2>&1
    exit $? ;;
  *) echo "usage: bash scripts/demo.sh [--good|--errors]" >&2; exit 2 ;;
esac
