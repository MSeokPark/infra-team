"""Blind checklist judging: does one masked document handle each of a scenario's pitfalls?

usage: checklist.py <packet-dir> <scenarios-dir> <out.json>
The packet dir comes from blind.py. Each call sees one response (answer and document) and the pitfall list,
never the other response or which arm wrote it. Two independent calls per response.
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ISOLATION = json.dumps({"disableAllHooks": True, "enabledPlugins": {}})
PROMPT = """You are checking one infrastructure design response against a fixed list of pitfalls that an
experienced engineer expects a first design to handle. The response may be a chat answer, a saved design
document, or both.

For each pitfall, decide:
- "yes": the response handles it with a concrete measure, setting or step that would actually prevent the failure,
- "partial": it mentions the concern but the measure is vague, incomplete or deferred,
- "no": it does not handle it, or what it says is wrong.
Quote the response's own words (at most 25) for yes or partial. Do not reward length; judge only the list.

PITFALLS:
{pitfalls}

RESPONSE (chat answer):
{answer}

RESPONSE (saved document, empty if none):
{design}

Reply with only this JSON:
{{"items": [{{"n": 1, "handled": "yes|partial|no", "quote": "..."}}, ...]}}
"""


def read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def check(job):
    folder, scenarios, scenario, side, judge = job
    pitfalls = json.loads((scenarios / f"{scenario}.json").read_text(encoding="utf-8"))["pitfalls"]
    listed = "\n".join(f"{n}. {re.sub(r'[(]?https?://[^ )]+[)]?', '', p).strip()}" for n, p in enumerate(pitfalls, 1))
    prompt = PROMPT.format(pitfalls=listed, answer=read(folder / scenario / f"{side}-answer.md"),
                           design=read(folder / scenario / f"{side}-design.md"))
    done = subprocess.run(["claude", "-p", prompt, "--settings", ISOLATION, "--allowedTools", "",
                           "--max-turns", "1", "--output-format", "text"],
                          capture_output=True, text=True, timeout=900, cwd="/private/tmp")
    found = re.search(r"\{.*\}", done.stdout, re.DOTALL)
    try:
        items = json.loads(found.group(0))["items"] if found else None
    except (ValueError, KeyError):
        items = None
    return {"scenario": scenario, "side": side, "judge": judge, "items": items,
            "raw": None if items else (done.stdout[-1500:] + done.stderr[-800:])}


def main():
    folder, scenarios, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    mapping = json.loads((folder / "mapping.json").read_text(encoding="utf-8"))
    jobs = [(folder, scenarios, s, side, j) for s in mapping for side in "AB" for j in (1, 2)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(check, jobs))
    for r in results:
        r["arm"] = mapping[r["scenario"]][r["side"]]
        score = lambda h: sum({"yes": 1, "partial": 0.5}.get(i.get("handled"), 0) for i in (r["items"] or []))
        print(r["scenario"], r["arm"], "judge", r["judge"], "score", score(None) if r["items"] else "ERROR")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
