"""Blind pairwise judging of the held-out plan pairs with headless Claude, both orders and two lenses.

usage: judge.py <packet-dir> <out.json>
The packet dir comes from blind.py: <id>/{A,B}-{answer,design}.md and mapping.json.
Each judge sees "Response 1" and "Response 2" only; the order is swapped for the second call.
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ISOLATION = json.dumps({"disableAllHooks": True, "enabledPlugins": {}})
REQUESTS = {
    "holdout-novice-object-storage": "사내 서비스들 파일 저장용으로 S3 호환 오브젝트 스토리지를 직접 구축하려는데 설계해줘",
    "holdout-novice-central-logging": "서버들 로그를 한 곳에 모아서 검색할 수 있게 중앙 로그 수집 시스템 만들려고 하는데 설계해줘",
    "holdout-novice-rabbitmq": "서비스 간 비동기 처리용으로 RabbitMQ 처음 도입해보려는데 설계 좀 해줘",
}
LENSES = {
    "novice": ("You are the person who typed the request: an engineer new to this product, with no requirements "
               "written down. Judge which response gets you to a working, safe first build with fewer wrong turns "
               "and less outside help: can you follow it, does it tell you what you still have to decide and what "
               "it assumed, are sizes and steps concrete, is it readable for you, and is anything in it wrong."),
    "expert": ("You are a senior infrastructure engineer who has run this product in production. Judge which "
               "response is the better first design for this request: correct and complete handling of the "
               "pitfalls that bite in practice (availability and failure handling, backup and restore, security "
               "and access, certificates and networking, upgrades and day-two operations, sizing), with no wrong "
               "or unsafe advice. Penalize factual errors and claims that would mislead a builder; do not reward "
               "length for its own sake."),
}
PROMPT = """{lens}

The request (Korean): {request}

Two assistants answered it. Each response is the chat answer the user saw, followed by the separate design
document it wrote, if it wrote one. Paths and tool names are masked.

=== Response 1: chat answer ===
{a1}

=== Response 1: separate design document ===
{d1}

=== Response 2: chat answer ===
{a2}

=== Response 2: separate design document ===
{d2}

Reply with one JSON object and nothing else:
{{"winner": "1" | "2" | "tie", "margin": "slight" | "clear" | "large",
  "reasons": [three short strings], "errors_in_1": [factual or safety errors, short], "errors_in_2": [same]}}
"""


def read(path):
    text = path.read_text(encoding="utf-8").strip()
    return text if len(text.split()) > 12 else "(no separate document; the chat answer is the design)"


def judge(job):
    folder, scenario, lens, order = job
    packet = {side: (read(folder / scenario / f"{side}-answer.md"), read(folder / scenario / f"{side}-design.md"))
              for side in "AB"}
    first, second = order
    prompt = PROMPT.format(lens=LENSES[lens], request=REQUESTS[scenario], a1=packet[first][0], d1=packet[first][1],
                           a2=packet[second][0], d2=packet[second][1])
    done = subprocess.run(["claude", "-p", prompt, "--settings", ISOLATION, "--allowedTools", "",
                           "--max-turns", "1", "--output-format", "text"],
                          capture_output=True, text=True, timeout=900, cwd="/private/tmp")
    found = re.search(r"\{.*\}", done.stdout, re.DOTALL)
    try:
        verdict = json.loads(found.group(0)) if found else None
    except ValueError:
        verdict = None
    side = {"1": first, "2": second}.get(str((verdict or {}).get("winner")), "tie")
    return {"scenario": scenario, "lens": lens, "order": order, "verdict": verdict, "winner_side": side,
            "raw": None if verdict else (done.stdout[-2000:] + done.stderr[-1000:])}


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    mapping = json.loads((folder / "mapping.json").read_text(encoding="utf-8"))
    jobs = [(folder, scenario, lens, order) for scenario in mapping for lens in LENSES for order in ("AB", "BA")]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(judge, jobs))
    for result in results:
        result["winner_arm"] = mapping[result["scenario"]].get(result["winner_side"], "tie")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for result in results:
        verdict = result["verdict"] or {}
        print(result["scenario"], result["lens"], result["order"], "->", result["winner_arm"], verdict.get("margin"))


if __name__ == "__main__":
    main()
