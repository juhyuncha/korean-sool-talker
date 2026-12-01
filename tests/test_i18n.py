"""site/i18n.json(화면 문구 사전)이 세 언어에서 같은 키를 갖는지 확인한다.

문구를 더하고 영어·일본어 번역을 빠뜨리면 이 테스트가 실패해 배포가 멈춘다.
실행: python -m unittest discover -s tests
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ["ko", "en", "ja"]


class I18nTest(unittest.TestCase):
    def setUp(self):
        self.dic = json.loads((ROOT / "site" / "i18n.json").read_text(encoding="utf-8"))

    def test_same_keys_and_no_blank(self):
        self.assertEqual(sorted(self.dic), sorted(LANGS))
        base = set(self.dic["ko"])
        for lang in LANGS:
            with self.subTest(lang=lang):
                self.assertEqual(set(self.dic[lang]) ^ base, set(), "키가 다름")
                blank = [k for k, v in self.dic[lang].items() if not str(v).strip()]
                self.assertEqual(blank, [], "빈 번역")

    def test_placeholders_match(self):
        # {n} 같은 자리표시자는 세 언어가 같아야 한다
        for key, ko in self.dic["ko"].items():
            want = sorted(re.findall(r"\{\w+\}", ko))
            for lang in LANGS[1:]:
                with self.subTest(key=key, lang=lang):
                    self.assertEqual(sorted(re.findall(r"\{\w+\}", self.dic[lang][key])), want)

    def test_html_keys_exist(self):
        # index.html의 data-i18n 키가 사전에 있어야 한다
        html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        keys = set(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', html))
        self.assertTrue(keys)
        self.assertEqual(keys - set(self.dic["ko"]), set())

    def test_sido_complete(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import validate
        for lang in LANGS:
            for sido in validate.SIDO:
                with self.subTest(lang=lang, sido=sido):
                    self.assertIn("sido." + sido, self.dic[lang])


if __name__ == "__main__":
    unittest.main()
