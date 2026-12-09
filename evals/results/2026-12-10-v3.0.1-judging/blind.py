"""Build blinded A/B packets for each scenario from two run directories (skill, baseline).

usage: blind.py <out-dir> <scenario-id>=<skill-run-dir>,<baseline-run-dir> ...
Writes <out>/<id>/{A,B}-{answer,design}.md and <out>/mapping.json. Positions alternate by scenario index.
"""
import json
import re
import sys
from pathlib import Path

MASKS = [
    (re.compile(r"(?:[A-Za-z]:[\\/]|/)[^\s`'\"()<>|]+"), "<path>"),
    (re.compile(r"/infra-team(?::infra-team)?\b"), "<review command>"),
    (re.compile(r"\$infra-team\b"), "<review command>"),
    (re.compile(r"infra-team", re.IGNORECASE), "<tool>"),
]


def mask(text):
    for pattern, repl in MASKS:
        text = pattern.sub(repl, text)
    return text


def run_files(directory, scenario):
    folder = Path(directory)
    answer = (folder / f"{scenario}-run1.md").read_text(encoding="utf-8")
    design_path = folder / f"{scenario}-run1.design.md"
    design = design_path.read_text(encoding="utf-8") if design_path.is_file() else ""
    if design.strip() == answer.strip():
        design = ""  # plain Claude answered in the chat: the answer is all it gave
    return answer, design


def main():
    out = Path(sys.argv[1])
    mapping = {}
    for index, spec in enumerate(sys.argv[2:]):
        scenario, dirs = spec.split("=", 1)
        skill_dir, plain_dir = dirs.split(",", 1)
        arms = {"skill": run_files(skill_dir, scenario), "plain": run_files(plain_dir, scenario)}
        order = ("skill", "plain") if index % 2 else ("plain", "skill")
        target = out / scenario
        target.mkdir(parents=True, exist_ok=True)
        for letter, arm in zip("AB", order):
            answer, design = arms[arm]
            (target / f"{letter}-answer.md").write_text(mask(answer), encoding="utf-8")
            (target / f"{letter}-design.md").write_text(mask(design) or "(no separate document: the answer is all "
                                                         "this side produced)\n", encoding="utf-8")
        mapping[scenario] = {"A": order[0], "B": order[1],
                             "words": {arm: [len(arms[arm][0].split()), len(arms[arm][1].split())] for arm in arms}}
    (out / "mapping.json").write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(mapping, indent=2))


if __name__ == "__main__":
    main()
