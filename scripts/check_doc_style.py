#!/usr/bin/env python3
"""Check the documentation style: one sentence per line, and Korean sentences in the plain ~다. form.

Rules for prose (code blocks, tables, headings, HTML and front matter are skipped):
  1. A line holds at most one sentence: no sentence end followed by more text on the same line.
  2. A paragraph line ends with ".", ":" or "?"; a list item may be a fragment without a period.
  3. A Korean sentence ends with 다. and never uses polite endings such as ~습니다, ~니다 or ~세요.
  4. Sentences are separated by a blank line, so each one renders on its own line on GitHub.
     A list item may follow a line directly; a sentence continuing a list item becomes its own
     indented paragraph after a blank line. Run with --fix to insert the blank lines.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANGUL = re.compile(r"[가-힣]")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
INLINE_CODE = re.compile(r"`[^`]*`")
LINK_TARGET = re.compile(r"\]\([^)]*\)")
# English abbreviations that end in a period without ending the sentence.
ABBREVIATIONS = re.compile(r"\b(?:e\.g|i\.e|vs|etc|cf|approx|no|fig)\.", re.IGNORECASE)
SENTENCE_BREAK = re.compile(r"(?<=[.!?])[)\"'*_]*\s+(?=[\"'(*_]*[A-Z가-힣\[`])")
POLITE = re.compile(r"(?:습니다|니다|세요|에요|예요|해요|까요|나요|군요|네요|죠)(?:[.?!)\s]|$)")
TRAILING = ")]}\"'`*_"


def documents():
    """Every Markdown document the style applies to.

    Report templates are forms, and examples/*.md and the benchmark's review input are frozen candidates.
    """
    paths = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md"), *(ROOT / "evals").glob("*.md"),
             ROOT / "evals" / "benchmark" / "README.md",
             ROOT / "skills" / "infra-team" / "SKILL.md",
             *(ROOT / "skills" / "infra-team" / "references").rglob("*.md")]
    return sorted(path for path in paths if path.is_file())


def prose_lines(text):
    """Yield (line number, line) for lines that hold prose."""
    fenced = False
    front_matter = text.startswith("---\n")
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if front_matter:
            if number > 1 and stripped == "---":
                front_matter = False
            continue
        if stripped.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or not stripped or stripped.startswith(("#", "|", "<", ">", "[!")):
            continue
        if re.fullmatch(r"(?:[-*+]\s+)?\[[^\]]+\]\([^)]+\)(?:\s*[·|]\s*\[[^\]]+\]\([^)]+\))*", stripped):
            continue  # a navigation line made only of links
        if re.fullmatch(r"`[^`]+`", stripped):
            continue  # a usage line made only of inline code
        yield number, line


def joined_lines(text):
    """Line numbers of prose lines that GitHub would join to the prose line right above them."""
    previous = None
    joined = []
    for number, line in prose_lines(text):
        if previous == number - 1 and not LIST_ITEM.match(line):
            joined.append(number)
        previous = number
    return joined


def fix(text):
    """Insert a blank line before every joined sentence line, keeping its indentation."""
    lines = text.split("\n")
    for number in reversed(joined_lines(text)):
        lines.insert(number - 1, "")
    return "\n".join(lines)


def violations(text):
    """Return (line number, message) pairs for every style violation in a document."""
    found = [(number, "sentences need a blank line between them to render on separate lines")
             for number in joined_lines(text)]
    for number, line in prose_lines(text):
        is_item = bool(LIST_ITEM.match(line))
        body = LIST_ITEM.sub("", line).strip()
        plain = ABBREVIATIONS.sub("abbr", LINK_TARGET.sub("]", INLINE_CODE.sub("code", body)))
        if SENTENCE_BREAK.search(plain):
            found.append((number, "more than one sentence on a line"))
        ending = plain.rstrip(TRAILING)
        if not is_item and not ending.endswith((".", ":", "?")):
            found.append((number, "a paragraph line must end with a sentence end"))
        if HANGUL.search(plain):
            last = ending[:-1].rstrip(TRAILING)[-1:] if ending.endswith(".") else ""
            if POLITE.search(plain):
                found.append((number, "Korean polite ending; use the plain ~다. form"))
            elif HANGUL.fullmatch(last or "a") and last != "다":
                found.append((number, "a Korean sentence must end with 다."))
    return sorted(found)


def main(argv=None):
    argv = list(argv or [])
    repair = "--fix" in argv
    paths = [Path(arg).resolve() for arg in argv if arg != "--fix"] or documents()
    if repair:
        for path in paths:
            text = path.read_text(encoding="utf-8")
            if fix(text) != text:
                path.write_text(fix(text), encoding="utf-8", newline="\n")
    failures = 0
    for path in paths:
        for number, message in violations(path.read_text(encoding="utf-8")):
            failures += 1
            print(f"{path.relative_to(ROOT)}:{number}: {message}")
    if failures:
        print(f"{failures} documentation style violation(s).", file=sys.stderr)
        return 1
    print(f"Documentation style verified: {len(paths)} documents.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
