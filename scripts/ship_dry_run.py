#!/usr/bin/env python3
"""Ship dry-run for SourceCheck (local-first, no git, no push, no network).

Reads <root>/.gitignore and the file list, then prints:
  1. files that would ship
  2. files that would be left out
Exit 0: fine.  Exit 2: a required path would be left out, or a forbidden path would ship, or an error.

The ignore matcher is a small subset of .gitignore (comments, blank lines, "!" negation, trailing "/"
for folders, leading "/" anchors, "*" and "?" wildcards, last matching rule wins). It is cross-checked
against real `git check-ignore` for this project's .gitignore in tests/test_ship_dry_run.py.
Usage: python3 -B scripts/ship_dry_run.py --root .
"""
import argparse
import fnmatch
import os
import sys

REQUIRED = ["src", "tests", "README.md", "references"]   # skill.md is internal and not shipped (QA pass 2026-12-17)   # at least one file under each must ship
ASSETS_DIR = "assets"                                                 # EVERY file under assets/ must ship
FORBIDDEN_NAMES = [".env"]                                            # exact file name anywhere
FORBIDDEN_DIRS = ["__pycache__"]
FORBIDDEN_SUFFIX = [".pyc"]


def parse_rules(root):
    path = os.path.join(root, ".gitignore")
    rules = []
    if not os.path.isfile(path):
        return rules
    with open(path, encoding="utf-8") as f:   # a decode error stops the run: it is NOT swallowed
        for raw in f:
            line = raw.rstrip("\n").rstrip()
            if not line or line.startswith("#"):
                continue
            neg = line.startswith("!")
            if neg:
                line = line[1:]
            dir_only = line.endswith("/")
            line = line.rstrip("/")
            anchored = line.startswith("/") or "/" in line
            line = line.lstrip("/")
            rules.append((neg, dir_only, anchored, line))
    return rules


def _rule_matches(rule, rel, is_dir):
    neg, dir_only, anchored, pat = rule
    if dir_only and not is_dir:
        return False
    if anchored:
        return fnmatch.fnmatchcase(rel, pat)
    return fnmatch.fnmatchcase(rel.split("/")[-1], pat)


def is_ignored(rules, rel_path):
    """True if the file (or any containing folder) is ignored. A containing folder that is ignored hides its children."""
    parts = rel_path.split("/")
    for i in range(1, len(parts)):
        folder = "/".join(parts[:i])
        state = False
        for r in rules:
            if _rule_matches(r, folder, True):
                state = not r[0]
        if state:
            return True
    state = False
    for r in rules:
        if _rule_matches(r, rel_path, False):
            state = not r[0]
    return state


def list_files(root):
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        for name in sorted(files):
            out.append(os.path.relpath(os.path.join(d, name), root).replace(os.sep, "/"))
    return sorted(out)


def is_forbidden(rel):
    parts = rel.split("/")
    name = parts[-1]
    if name in FORBIDDEN_NAMES:
        return ".env file"
    if name.startswith(".env.") and name != ".env.example":
        return ".env.* file"
    if any(p in FORBIDDEN_DIRS for p in parts[:-1]):
        return "bytecode folder"
    if any(name.endswith(s) for s in FORBIDDEN_SUFFIX):
        return "bytecode file"
    return None


def plan(root):
    rules = parse_rules(root)
    files = list_files(root)
    ship = [f for f in files if not is_ignored(rules, f)]
    left_out = [f for f in files if is_ignored(rules, f)]
    problems = []
    for f in ship:
        why = is_forbidden(f)
        if why:
            problems.append("FORBIDDEN would ship (%s): %s" % (why, f))
    for req in REQUIRED:
        if not any(f == req or f.startswith(req + "/") for f in ship):
            problems.append("REQUIRED left out or missing: %s" % req)
    for f in left_out:
        if f.startswith(ASSETS_DIR + "/"):
            problems.append("REQUIRED asset left out: %s" % f)
    return {"ship": ship, "left_out": left_out, "problems": problems}


def main(argv=None):
    ap = argparse.ArgumentParser(description="SourceCheck ship dry-run (lists only, never copies or pushes)")
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.root):
        print("ERROR: root folder not found: %s" % args.root, file=sys.stderr)
        return 2
    try:
        result = plan(args.root)
    except UnicodeDecodeError as e:
        print("ERROR: cannot read .gitignore in %s: not valid UTF-8 (%s)" % (args.root, e.reason), file=sys.stderr)
        return 2
    print("WOULD SHIP (%d files):" % len(result["ship"]))
    for f in result["ship"]:
        print("  " + f)
    print("LEFT OUT (%d files):" % len(result["left_out"]))
    for f in result["left_out"]:
        print("  " + f)
    if result["problems"]:
        print("PROBLEMS (%d):" % len(result["problems"]))
        for p in result["problems"]:
            print("  " + p)
        return 2
    print("OK: nothing forbidden would ship and nothing required is left out.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
