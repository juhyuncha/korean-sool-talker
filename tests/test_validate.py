"""scripts/validate.py가 overview '검사' 절의 오류·경고를 잡는지 확인한다.

표본 데이터는 임시 폴더에 만든다(저장소 vocab/를 복사해 쓴다).
실행: python -m unittest discover -s tests
"""

import csv
import datetime as dt
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate  # noqa: E402

TODAY = dt.date(2026, 11, 19)


def good_data():
    """오류·경고가 하나도 없는 표본."""
    space = {c: "" for c in validate.SCHEMA["spaces"][0]}
    space.update(id="sp-0001", name="표본양조장", kinds="brewery|bar",
                 sool_types="takju|yakju", sido="경기", address="경기도 어딘가로 1",
                 lat="37.5", lng="127.0", status="open", last_verified="2026-06-01",
                 source="직접 확인", source_url="https://example.com", source_ref="manual")
    bar = dict(space, id="sp-0002", name="표본주점", kinds="bar", sool_types="craft_beer",
               sido="서울", lat="", lng="")
    sool = {c: "" for c in validate.SCHEMA["sools"][0]}
    sool.update(id="sl-00001", name="표본막걸리", category="takju", legal_type="탁주",
                maker_space_id="sp-0001", abv="6", status="current", source="라벨")
    event = {c: "" for c in validate.SCHEMA["events"][0]}
    event.update(id="ev-0001", name="표본 축제", kind="festival", start_date="2026-10-01",
                 end_date="2026-10-03", space_id="sp-0001", sool_types="takju", source="홈페이지")
    log = {c: "" for c in validate.SCHEMA["logs"][0]}
    log.update(month="2026-11", space_id="sp-0002", sool_id="sl-00001")
    return {"spaces": [space, bar], "sools": [sool], "events": [event], "logs": [log]}


def write_root(tmp, data, header_override=None):
    shutil.copytree(ROOT / "vocab", tmp / "vocab")
    (tmp / "data").mkdir()
    for table, rows in data.items():
        cols = (header_override or {}).get(table, validate.SCHEMA[table][0])
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        (tmp / "data" / f"{table}.csv").write_bytes(buf.getvalue().encode("utf-8"))


class ValidateTest(unittest.TestCase):
    def run_on(self, data, header_override=None, mutate=None):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            write_root(tmp, data, header_override)
            if mutate:
                mutate(tmp)
            report, stats = validate.validate(tmp, TODAY)
        return report, stats

    def assert_error(self, tag, data, **kw):
        report, _ = self.run_on(data, **kw)
        self.assertTrue(any(f"[{tag}]" in e for e in report.errors),
                        f"[{tag}] 오류가 없음: {report.errors}")

    def assert_warning(self, tag, data, **kw):
        report, _ = self.run_on(data, **kw)
        self.assertEqual(report.errors, [], "경고 표본에 오류가 섞임")
        self.assertTrue(any(f"[{tag}]" in w for w in report.warnings),
                        f"[{tag}] 경고가 없음: {report.warnings}")

    # ---- 기준 ----
    def test_good_sample_is_clean(self):
        report, stats = self.run_on(good_data())
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(stats, {"total": 2, "verified": 2, "unverified_kinds": 0})

    def test_repo_data_is_clean(self):
        # 실데이터는 실제 오늘 기준으로 본다(고정 TODAY면 그 뒤에 적은 확인일이 '미래'가 된다)
        report, _ = validate.validate(ROOT, dt.date.today())
        self.assertEqual(report.errors, [])

    # ---- 오류 ----
    def test_signature_and_smartstore_accepted(self):
        data = good_data()
        data["spaces"][0]["signature"] = "코리안민트|술아원 약주"
        data["spaces"][0]["smartstore"] = "https://smartstore.naver.com/example"
        report, _ = self.run_on(data)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])

    def test_required(self):
        for table, col in [("spaces", "address"), ("spaces", "source"),
                           ("sools", "source"), ("events", "name")]:
            d = good_data()
            d[table][0][col] = ""
            with self.subTest(table=table, col=col):
                self.assert_error("필수", d)

    def test_source_url_ref_optional(self):
        d = good_data()
        d["spaces"][0].update(source_url="", source_ref="")
        report, _ = self.run_on(d)
        self.assertEqual(report.errors, [])

    def test_id_format(self):
        for table, bad in [("spaces", "sp-1"), ("sools", "sl-0001"), ("events", "ev1")]:
            d = good_data()
            d[table][0]["id"] = bad
            with self.subTest(table=table):
                self.assert_error("ID 형식", d)

    def test_id_duplicate(self):
        d = good_data()
        d["spaces"][1]["id"] = "sp-0001"
        self.assert_error("ID 중복", d)

    def test_date_formats(self):
        cases = [("spaces", "last_verified", "2026-13-01"),
                 ("spaces", "last_verified", "2026/06/01"),
                 ("events", "start_date", "2026-10"),
                 ("logs", "month", "2026-1"),
                 ("logs", "month", "2026-13")]
        for table, col, val in cases:
            d = good_data()
            d[table][0][col] = val
            with self.subTest(col=col, val=val):
                self.assert_error("날짜 형식", d)

    def test_abv_range(self):
        for val in ("101", "-1", "도수"):
            d = good_data()
            d["sools"][0]["abv"] = val
            with self.subTest(val=val):
                self.assert_error("도수", d)

    def test_coord_range(self):
        for lat, lng in [("35.0", "140.0"), ("10.0", "127.0"), ("37.5", ""), ("x", "127")]:
            d = good_data()
            d["spaces"][0].update(lat=lat, lng=lng)
            with self.subTest(lat=lat, lng=lng):
                self.assert_error("좌표", d)

    def test_sido(self):
        d = good_data()
        d["spaces"][0]["sido"] = "경기도"
        self.assert_error("시도", d)

    def test_vocab_codes(self):
        cases = [("spaces", "kinds", "taproom"), ("spaces", "sool_types", "makgeolli"),
                 ("spaces", "status", "closed?"), ("spaces", "kinds_unverified", "Y"),
                 ("sools", "category", "beer"), ("sools", "status", "sold_out"),
                 ("sools", "legal_type", "막걸리"), ("events", "kind", "party")]
        for table, col, val in cases:
            d = good_data()
            d[table][0][col] = val
            with self.subTest(col=col, val=val):
                self.assert_error("어휘", d)

    def test_vocab_translation_required(self):
        # 영어·일본어판 이름이 빠지면 오류(배포가 멈춘다)
        def blank_ja(tmp):
            path = tmp / "vocab" / "space_kinds.csv"
            text = path.read_text(encoding="utf-8").replace(",醸造所,", ",,")
            path.write_bytes(text.encode("utf-8"))
        self.assert_error("번역", good_data(), mutate=blank_ja)

    def test_legal_type_allowed(self):
        d = good_data()
        d["sools"][0]["legal_type"] = "약주"  # takju에는 탁주만 허용
        self.assert_error("법정 주종", d)
        d = good_data()
        d["spaces"][0]["sool_types"] = "takju|other_fermented"
        d["sools"][0].update(category="other_fermented", legal_type="탁주")
        self.assert_error("법정 주종", d)

    def test_references(self):
        cases = [("sools", "maker_space_id", "sp-0099"), ("events", "space_id", "sp-0099"),
                 ("logs", "space_id", "sp-0099"), ("logs", "sool_id", "sl-00099"),
                 ("logs", "event_id", "ev-0099")]
        for table, col, val in cases:
            d = good_data()
            d[table][0][col] = val
            with self.subTest(col=col):
                self.assert_error("참조", d)
        d = good_data()
        d["spaces"][1]["merged_into"] = "sp-0099"
        self.assert_error("참조", d)

    def test_maker_must_be_brewery(self):
        d = good_data()
        d["sools"][0]["maker_space_id"] = "sp-0002"
        self.assert_error("제조원", d)

    def test_space_needs_kinds_and_sool_types(self):
        for col, val in [("kinds", "|"), ("sool_types", "|")]:
            d = good_data()
            d["spaces"][0][col] = val
            with self.subTest(col=col):
                self.assert_error("1개 이상", d)

    def test_log_needs_target(self):
        d = good_data()
        d["logs"][0].update(space_id="", sool_id="")
        self.assert_error("대상", d)

    def test_log_not_future(self):
        d = good_data()
        d["logs"][0]["month"] = "2026-12"
        self.assert_error("미래 기록", d)

    def test_file_format(self):
        def add_bom(tmp):
            p = tmp / "data" / "logs.csv"
            p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())

        def add_crlf(tmp):
            p = tmp / "data" / "logs.csv"
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        for fn in (add_bom, add_crlf):
            with self.subTest(fn=fn.__name__):
                self.assert_error("파일 형식", good_data(), mutate=fn)

    def test_missing_column(self):
        cols = [c for c in validate.SCHEMA["sools"][0] if c != "abv"]
        self.assert_error("머리줄", good_data(), header_override={"sools": cols})

    # ---- 경고 ----
    def test_sool_type_not_in_maker(self):
        d = good_data()
        d["sools"][0].update(category="cheongju", legal_type="청주")
        self.assert_warning("술 유형", d)

    def test_name_sido_duplicate(self):
        d = good_data()
        d["spaces"][1].update(name="표본 양조장", sido="경기")
        self.assert_warning("중복 의심", d)

    def test_last_verified_stale(self):
        d = good_data()
        d["spaces"][0]["last_verified"] = "2025-11-18"
        report, stats = self.run_on(d)
        self.assertTrue(any("[재확인]" in w for w in report.warnings))
        self.assertEqual(stats["verified"], 1)

    def test_kinds_unverified_count(self):
        d = good_data()
        d["spaces"][0]["kinds_unverified"] = "1"
        d["spaces"][1]["kinds_unverified"] = "1"
        report, stats = self.run_on(d)
        self.assertEqual(report.errors, [])
        self.assertTrue(any("[유형 확인 대기]" in w and "2곳" in w for w in report.warnings))
        self.assertEqual(stats["unverified_kinds"], 2)

    def test_forbidden_column(self):
        cols = validate.SCHEMA["spaces"][0] + ["rating", "photo_url"]
        report, _ = self.run_on(good_data(), header_override={"spaces": cols})
        hits = [w for w in report.warnings if "[금지 필드]" in w]
        self.assertEqual(len(hits), 2, report.warnings)
        self.assertEqual(report.errors, [])

    # ---- 출력 ----
    def test_last_line_is_progress(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            write_root(tmp, good_data())
            out = io.StringIO()
            old, sys.stdout = sys.stdout, out
            try:
                code = validate.main(["--root", str(tmp), "--today", "2026-11-19"])
            finally:
                sys.stdout = old
        self.assertEqual(code, 0)
        last = out.getvalue().strip().splitlines()[-1]
        self.assertEqual(last, "진행: 재확인 2/2곳(12개월 이내), 유형 확인 대기 0곳")


if __name__ == "__main__":
    unittest.main()
