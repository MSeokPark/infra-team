from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_doc_style as style


def messages(text):
    return [message for _, message in style.violations(text)]


class DocStyleRuleTests(unittest.TestCase):
    def test_one_sentence_per_line(self):
        self.assertEqual(messages("First sentence.\nSecond sentence.\n"), [])
        self.assertIn("more than one sentence on a line", messages("First sentence. Second sentence.\n"))
        self.assertIn("more than one sentence on a line", messages("첫 문장이다. 둘째 문장이다.\n"))

    def test_abbreviations_code_and_links_are_not_sentence_ends(self):
        self.assertEqual(messages("Use a tool, e.g. Codex, for this.\n"), [])
        self.assertEqual(messages("Run `a.py. B` and see [the guide](docs/guide.md).\n"), [])

    def test_paragraph_lines_end_with_a_sentence_end(self):
        self.assertIn("a paragraph line must end with a sentence end", messages("A wrapped sentence that\ncontinues.\n"))
        self.assertEqual(messages("Choose one:\n- a fragment item\n- another item\n"), [])

    def test_korean_uses_the_plain_form(self):
        self.assertEqual(messages("설치는 한 번이면 된다.\n- 스크립트로 설치한다.\n"), [])
        self.assertIn("Korean polite ending; use the plain ~다. form", messages("설치합니다.\n"))
        self.assertIn("Korean polite ending; use the plain ~다. form", messages("새 세션을 시작하세요.\n"))
        self.assertIn("a Korean sentence must end with 다.", messages("설치 확인.\n"))
        self.assertEqual(messages("정책 검사는 Python 3.9 이상이 필요하다(Codex 실행기는 3.11).\n"), [])

    def test_code_tables_headings_and_front_matter_are_skipped(self):
        text = ("---\nname: x\n---\n# 제목입니다\n\n| 표 | 입니다 |\n```\n여러 줄입니다. 그렇습니다.\n```\n"
                "[한국어](README.ko.md) · [Guide](docs/guide.md)\n")
        self.assertEqual(messages(text), [])


class RepositoryDocStyleTests(unittest.TestCase):
    def test_repository_documents_follow_the_style(self):
        problems = [f"{path.relative_to(ROOT)}:{number}: {message}"
                    for path in style.documents()
                    for number, message in style.violations(path.read_text(encoding="utf-8"))]
        self.assertEqual(problems, [], "\n".join(problems[:40]))


if __name__ == "__main__":
    unittest.main()
