"""scripts/build.py가 검사 오류 0건일 때만 site/data.json을 만드는지 확인한다.

실행: python -m unittest discover -s tests
"""

import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import build  # noqa: E402
from test_validate import TODAY, good_data, write_root  # noqa: E402


def run_build(tmp):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = build.main(["--root", str(tmp), "--today", TODAY.isoformat()])
    return code, buf.getvalue()


class BuildTest(unittest.TestCase):
    def build_on(self, data):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            write_root(tmp, data)
            code, out = run_build(tmp)
            path = tmp / "site" / "data.json"
            text = path.read_text(encoding="utf-8") if path.exists() else None
        return code, out, text

    def test_writes_json_when_clean(self):
        code, _, text = self.build_on(good_data())
        self.assertEqual(code, 0)
        data = json.loads(text)
        self.assertEqual(set(data), {"vocab", "spaces", "sools", "events", "logs"})
        self.assertEqual([v["code"] for v in data["vocab"]["space_kinds"]],
                         ["brewery", "bar", "bottleshop", "other"])
        self.assertEqual(data["vocab"]["space_kinds"][0],
                         {"code": "brewery", "label": "양조장", "label_en": "Brewery",
                          "label_ja": "醸造所"})
        self.assertIn("legal_types", data["vocab"])
        space = data["spaces"][0]
        self.assertEqual(space["kinds"], ["brewery", "bar"])
        self.assertEqual(space["lat"], 37.5)
        self.assertNotIn("source_ref", space)
        self.assertNotIn("desc", space)  # 빈 칸은 뺀다
        self.assertEqual(data["sools"][0]["abv"], 6)

    def test_no_output_on_error(self):
        d = good_data()
        d["spaces"][0]["sido"] = "서울특별시"
        code, out, text = self.build_on(d)
        self.assertEqual(code, 1)
        self.assertIsNone(text)
        self.assertIn("[시도]", out)

    def test_warnings_do_not_block(self):
        d = good_data()
        d["spaces"][0]["kinds_unverified"] = "1"
        code, _, text = self.build_on(d)
        self.assertEqual(code, 0)
        self.assertIs(json.loads(text)["spaces"][0]["kinds_unverified"], True)

    def test_links_sools_and_last_log(self):
        d = good_data()
        d["logs"].append(dict(d["logs"][0], month="2026-09", space_id="sp-0001", sool_id=""))
        _, _, text = self.build_on(d)
        data = json.loads(text)
        spaces = {s["id"]: s for s in data["spaces"]}
        self.assertEqual(spaces["sp-0001"]["sools"], ["sl-00001"])
        self.assertEqual(spaces["sp-0001"]["last_log"], "2026-09")
        self.assertEqual(spaces["sp-0002"]["last_log"], "2026-11")
        self.assertEqual(data["sools"][0]["last_log"], "2026-11")
        self.assertEqual([l["month"] for l in data["logs"]], ["2026-11", "2026-09"])

    def test_merged_space_is_dropped(self):
        d = good_data()
        gone = {c: "" for c in build.validate.SCHEMA["spaces"][0]}
        gone.update(id="sp-0003", merged_into="sp-0002")
        d["spaces"].append(gone)
        _, _, text = self.build_on(d)
        self.assertEqual([s["id"] for s in json.loads(text)["spaces"]],
                         ["sp-0001", "sp-0002"])

    def test_deterministic(self):
        _, _, a = self.build_on(good_data())
        _, _, b = self.build_on(good_data())
        self.assertEqual(a, b)

    def test_committed_json_is_current(self):
        # 커밋한 site/data.json이 지금 data/·vocab/로 만든 결과와 같아야 한다
        path = ROOT / "site" / "data.json"
        report, _ = build.validate.validate(ROOT, dt.date.today())
        self.assertEqual(report.errors, [])
        self.assertTrue(path.exists(), "site/data.json이 없음: python scripts/build.py")
        self.assertEqual(path.read_bytes().decode("utf-8"), build.dumps(build.build(ROOT)),
                         "site/data.json이 낡음: python scripts/build.py")


if __name__ == "__main__":
    unittest.main()
