"""data/*.csv와 vocab/*.csv를 검사한다.

검사 항목은 docs/overview.md '검사' 절을 따른다. 오류가 하나라도 있으면
종료 코드 1을 돌려준다(생성 스크립트는 오류 0건일 때만 돈다).
마지막 줄에는 재확인 진행 상황을 출력한다.

사용법: python scripts/validate.py [--root 경로] [--today YYYY-MM-DD]
표준 라이브러리만 쓴다.
"""

import argparse
import csv
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SIDO = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기",
        "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]

# 한국 범위(제주 남단~함경북도 북단, 서해 도서~독도)
LAT_RANGE = (33.0, 39.0)
LNG_RANGE = (124.0, 132.0)

# 표 이름 → (열 목록, 필수 열)
SCHEMA = {
    "spaces": (
        ["id", "name", "kinds", "sool_types", "sido", "address", "lat", "lng",
         "coord_source", "desc", "signature", "homepage", "instagram", "smartstore",
         "naver_url", "kakao_url",
         "visit_walkin", "visit_reservation", "designated_until", "status",
         "last_verified", "kinds_unverified", "merged_into", "source", "source_url",
         "source_ref"],
        ["id", "name", "kinds", "sool_types", "sido", "address", "status",
         "source"],
    ),
    "sools": (
        ["id", "name", "category", "category_note", "legal_type", "maker_space_id",
         "brand", "style", "abv", "status", "source"],
        ["id", "name", "category", "maker_space_id", "status", "source"],
    ),
    "events": (
        ["id", "name", "kind", "start_date", "end_date", "space_id", "venue", "sido",
         "sool_types", "url", "source"],
        ["id", "name", "kind", "source"],
    ),
    "logs": (
        ["month", "space_id", "sool_id", "event_id", "comment", "blog_url"],
        ["month"],
    ),
}

VOCAB_FILES = ["space_kinds", "sool_types", "event_kinds", "legal_types"]
# 화면 이름 열. 한국어(label)와 영어·일본어판 이름. 하나라도 비면 오류다(번역 누락이 배포되지 않게)
LABEL_COLS = ["label", "label_en", "label_ja"]

ID_PATTERN = {
    "spaces": re.compile(r"^sp-\d{4}$"),
    "sools": re.compile(r"^sl-\d{5}$"),
    "events": re.compile(r"^ev-\d{4}$"),
}

STATUS = {
    "spaces": {"open", "closed", "unknown"},
    "sools": {"current", "discontinued", "unknown"},
}

# 넣지 않기로 한 정보(평점, 남이 찍은 사진 등)를 담을 만한 열 이름.
# 열 이름을 '_'·'-'로 나눈 낱말 단위로 비교한다(start_date의 'star' 같은 오탐 방지)
FORBIDDEN_WORDS = {"rating", "ratings", "score", "scores", "star", "stars",
                   "photo", "photos", "image", "images", "img", "picture",
                   "pictures", "thumbnail", "thumbnails", "review", "reviews"}


def is_forbidden_column(col):
    return any(w in FORBIDDEN_WORDS for w in re.split(r"[_\-\s]+", col.lower()))

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, where, tag, msg):
        self.errors.append(f"오류 {where} [{tag}] {msg}")

    def warn(self, where, tag, msg):
        self.warnings.append(f"경고 {where} [{tag}] {msg}")


def split_multi(value):
    """'|'로 나눈 값. 빈 조각은 남겨 두어 검사에서 잡는다."""
    if value == "":
        return []
    return [v.strip() for v in value.split("|")]


def parse_date(value):
    if not DATE_RE.match(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def parse_month(value):
    if not MONTH_RE.match(value):
        return None
    year, month = int(value[:4]), int(value[5:])
    if not 1 <= month <= 12:
        return None
    return (year, month)


def read_csv(path, report, expected=None):
    """CSV를 읽어 (머리줄, 행 목록)을 돌려준다. 행은 (줄 번호, dict)."""
    name = path.relative_to(path.parent.parent).as_posix()
    if not path.exists():
        report.error(name, "파일", "파일이 없음")
        return None, []
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        report.error(name, "파일 형식", "BOM이 있음(UTF-8, BOM 없음이어야 함)")
        raw = raw[3:]
    if b"\r" in raw:
        report.error(name, "파일 형식", "줄바꿈에 CR이 있음(LF만 써야 함)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        report.error(name, "파일 형식", f"UTF-8이 아님: {e}")
        return None, []
    reader = csv.reader(text.splitlines())
    try:
        header = next(reader)
    except StopIteration:
        report.error(name, "파일 형식", "머리줄이 없음")
        return None, []
    if len(set(header)) != len(header):
        report.error(name, "머리줄", f"열 이름이 겹침: {header}")
    for col in header:
        if is_forbidden_column(col):
            report.warn(name, "금지 필드", f"'{col}' 열이 있음(평점·사진 등은 넣지 않음)")
    if expected is not None:
        missing = [c for c in expected if c not in header]
        extra = [c for c in header
                 if c not in expected and not is_forbidden_column(c)]
        if missing:
            report.error(name, "머리줄", f"없는 열: {', '.join(missing)}")
        if extra:
            report.warn(name, "머리줄", f"정의되지 않은 열: {', '.join(extra)}")
    rows = []
    for lineno, values in enumerate(reader, start=2):
        if not values or all(v == "" for v in values):
            continue
        if len(values) != len(header):
            report.error(f"{name}:{lineno}", "열 수",
                         f"머리줄 {len(header)}칸, 이 줄 {len(values)}칸")
        row = {h: (values[i] if i < len(values) else "") for i, h in enumerate(header)}
        rows.append((lineno, row))
    return header, rows


def load_vocab(root, report):
    vocab = {}
    for key in VOCAB_FILES:
        path = root / "vocab" / f"{key}.csv"
        cols = ["code"] + LABEL_COLS + ["order"] + (["legal_types"] if key == "sool_types" else [])
        header, rows = read_csv(path, report, cols)
        codes = {}
        where_file = f"vocab/{key}.csv"
        for lineno, row in rows:
            where = f"{where_file}:{lineno}"
            code = row.get("code", "")
            if code == "" or row.get("label", "") == "":
                report.error(where, "필수", "code·label이 비어 있음")
                continue
            missing = [c for c in LABEL_COLS[1:] if row.get(c, "").strip() == ""]
            if missing:
                report.error(where, "번역", f"'{code}'의 {'·'.join(missing)}이 비어 있음")
            if code in codes:
                report.error(where, "ID 중복", f"코드 '{code}'가 겹침")
            if not re.fullmatch(r"\d+", row.get("order", "")):
                report.error(where, "형식", f"order가 정수가 아님: '{row.get('order', '')}'")
            codes[code] = row
        vocab[key] = codes
    # 술 유형별 허용 법정 주종은 법정 주종 어휘에 있어야 한다
    for code, row in vocab["sool_types"].items():
        for lt in split_multi(row.get("legal_types", "")):
            if lt not in vocab["legal_types"]:
                report.error("vocab/sool_types.csv", "어휘",
                             f"{code}의 허용 법정 주종 '{lt}'가 legal_types에 없음")
    return vocab


def check_required(table, lineno, row, report):
    for col in SCHEMA[table][1]:
        if row.get(col, "").strip() == "":
            report.error(f"data/{table}.csv:{lineno}", "필수", f"{col} 비어 있음")


def check_ids(table, rows, report):
    seen = {}
    for lineno, row in rows:
        rid = row.get("id", "")
        if rid == "":
            continue
        where = f"data/{table}.csv:{lineno}"
        if not ID_PATTERN[table].match(rid):
            report.error(where, "ID 형식", f"'{rid}'")
        if rid in seen:
            report.error(where, "ID 중복", f"'{rid}'가 {seen[rid]}줄에도 있음")
        else:
            seen[rid] = lineno


def check_codes(where, col, value, allowed, report, at_least_one=False):
    items = split_multi(value)
    if at_least_one and not [i for i in items if i]:
        report.error(where, "1개 이상", f"{col}에 값이 없음")
    for item in items:
        if item == "":
            report.error(where, "어휘", f"{col}에 빈 값이 있음('|' 앞뒤 확인)")
        elif item not in allowed:
            report.error(where, "어휘", f"{col}의 '{item}'가 어휘에 없음")
    return items


def normalize_name(name):
    return re.sub(r"\s+", "", name).lower()


def validate(root, today):
    report = Report()
    vocab = load_vocab(root, report)
    tables = {}
    for table, (cols, _) in SCHEMA.items():
        _, rows = read_csv(root / "data" / f"{table}.csv", report, cols)
        tables[table] = rows

    for table in ("spaces", "sools", "events"):
        check_ids(table, tables[table], report)

    spaces = {r["id"]: r for _, r in tables["spaces"] if r.get("id")}
    sools = {r["id"]: r for _, r in tables["sools"] if r.get("id")}
    events = {r["id"]: r for _, r in tables["events"] if r.get("id")}

    def ref(where, col, value, target, target_name):
        if value == "":
            return None
        if value not in target:
            report.error(where, "참조", f"{col} '{value}'가 {target_name}에 없음")
            return None
        if target_name == "spaces" and target[value].get("merged_into"):
            report.warn(where, "병합된 공간",
                        f"{col} '{value}'는 {target[value]['merged_into']}에 합쳐졌음")
        return target[value]

    # ---- spaces ----
    stale_cutoff = today.replace(year=today.year - 1) if not (
        today.month == 2 and today.day == 29) else today.replace(year=today.year - 1, day=28)
    total = verified = unverified_kinds = 0
    name_seen = {}
    for lineno, r in tables["spaces"]:
        where = f"data/spaces.csv:{lineno}"
        merged = r.get("merged_into", "")
        if merged:
            # 합쳐서 지운 공간: ID만 남는다. 합친 대상만 검사한다
            if merged == r.get("id"):
                report.error(where, "참조", "merged_into가 자기 자신")
            elif merged not in spaces:
                report.error(where, "참조", f"merged_into '{merged}'가 spaces에 없음")
            continue
        total += 1
        check_required("spaces", lineno, r, report)
        check_codes(where, "kinds", r.get("kinds", ""), vocab["space_kinds"], report, True)
        check_codes(where, "sool_types", r.get("sool_types", ""), vocab["sool_types"],
                    report, True)
        if r.get("sido") and r["sido"] not in SIDO:
            report.error(where, "시도", f"'{r['sido']}'는 17개 광역시도 표기가 아님")
        if r.get("status") and r["status"] not in STATUS["spaces"]:
            report.error(where, "어휘", f"status '{r['status']}'")
        if r.get("kinds_unverified", "") not in ("", "1"):
            report.error(where, "어휘", f"kinds_unverified는 비우거나 1: '{r['kinds_unverified']}'")
        if r.get("kinds_unverified") == "1":
            unverified_kinds += 1
        lat, lng = r.get("lat", ""), r.get("lng", "")
        if (lat == "") != (lng == ""):
            report.error(where, "좌표", "lat·lng 중 하나만 있음")
        elif lat:
            try:
                flat, flng = float(lat), float(lng)
                if not (LAT_RANGE[0] <= flat <= LAT_RANGE[1]
                        and LNG_RANGE[0] <= flng <= LNG_RANGE[1]):
                    report.error(where, "좌표", f"한국 범위 밖: {lat}, {lng}")
            except ValueError:
                report.error(where, "좌표", f"숫자가 아님: {lat}, {lng}")
        lv = r.get("last_verified", "")
        if lv:
            d = parse_date(lv)
            if d is None:
                report.error(where, "날짜 형식", f"last_verified '{lv}'(YYYY-MM-DD)")
            elif d > today:
                report.error(where, "날짜 형식", f"last_verified '{lv}'가 미래")
            elif d < stale_cutoff:
                report.warn(where, "재확인", f"last_verified {lv}가 12개월 넘음")
            else:
                verified += 1
        key = (normalize_name(r.get("name", "")), r.get("sido", ""))
        if key[0]:
            if key in name_seen:
                report.warn(where, "중복 의심",
                            f"'{r['name']}'({r.get('sido')})가 {name_seen[key]}줄과 이름·시도가 같음")
            else:
                name_seen[key] = lineno

    # ---- sools ----
    for lineno, r in tables["sools"]:
        where = f"data/sools.csv:{lineno}"
        check_required("sools", lineno, r, report)
        cat = r.get("category", "")
        if cat:
            check_codes(where, "category", cat, vocab["sool_types"], report)
            if "|" in cat:
                report.error(where, "어휘", "category는 하나만 적음")
        if r.get("status") and r["status"] not in STATUS["sools"]:
            report.error(where, "어휘", f"status '{r['status']}'")
        lt = r.get("legal_type", "")
        if lt:
            if lt not in vocab["legal_types"]:
                report.error(where, "어휘", f"legal_type '{lt}'가 어휘에 없음")
            elif cat in vocab["sool_types"]:
                allowed = split_multi(vocab["sool_types"][cat].get("legal_types", ""))
                if lt not in allowed:
                    shown = "·".join(allowed) if allowed else "없음(비워 둠)"
                    report.error(where, "법정 주종",
                                 f"{cat}에 허용된 법정 주종은 {shown}인데 '{lt}'")
        abv = r.get("abv", "")
        if abv:
            try:
                if not 0 <= float(abv) <= 100:
                    report.error(where, "도수", f"abv {abv}가 0~100 밖")
            except ValueError:
                report.error(where, "도수", f"abv '{abv}'가 숫자가 아님")
        maker = ref(where, "maker_space_id", r.get("maker_space_id", ""), spaces, "spaces")
        if maker is not None:
            if "brewery" not in split_multi(maker.get("kinds", "")):
                report.error(where, "제조원",
                             f"maker_space_id {r['maker_space_id']}의 유형에 brewery가 없음")
            if cat and cat not in split_multi(maker.get("sool_types", "")):
                report.warn(where, "술 유형",
                            f"{cat}가 제조원 {r['maker_space_id']}의 sool_types에 없음")

    # ---- events ----
    for lineno, r in tables["events"]:
        where = f"data/events.csv:{lineno}"
        check_required("events", lineno, r, report)
        if r.get("kind"):
            check_codes(where, "kind", r["kind"], vocab["event_kinds"], report)
        if r.get("sool_types"):
            check_codes(where, "sool_types", r["sool_types"], vocab["sool_types"], report)
        if r.get("sido") and r["sido"] not in SIDO:
            report.error(where, "시도", f"'{r['sido']}'는 17개 광역시도 표기가 아님")
        dates = {}
        for col in ("start_date", "end_date"):
            if r.get(col):
                dates[col] = parse_date(r[col])
                if dates[col] is None:
                    report.error(where, "날짜 형식", f"{col} '{r[col]}'(YYYY-MM-DD)")
        if dates.get("start_date") and dates.get("end_date") and \
                dates["end_date"] < dates["start_date"]:
            report.error(where, "날짜 형식", "end_date가 start_date보다 앞섬")
        ref(where, "space_id", r.get("space_id", ""), spaces, "spaces")

    # ---- logs ----
    this_month = (today.year, today.month)
    logged_spaces = set()
    for lineno, r in tables["logs"]:
        where = f"data/logs.csv:{lineno}"
        check_required("logs", lineno, r, report)
        m = r.get("month", "")
        if m:
            ym = parse_month(m)
            if ym is None:
                report.error(where, "날짜 형식", f"month '{m}'(YYYY-MM)")
            elif ym > this_month:
                report.error(where, "미래 기록", f"month {m}가 이번 달 이후")
        if not any(r.get(c) for c in ("space_id", "sool_id", "event_id")):
            report.error(where, "대상", "space_id·sool_id·event_id가 모두 비어 있음")
        if ref(where, "space_id", r.get("space_id", ""), spaces, "spaces"):
            logged_spaces.add(r["space_id"])
        ref(where, "sool_id", r.get("sool_id", ""), sools, "sools")
        ref(where, "event_id", r.get("event_id", ""), events, "events")

    if unverified_kinds:
        report.warn("data/spaces.csv", "유형 확인 대기",
                    f"kinds_unverified=1인 공간 {unverified_kinds}곳")

    return report, {"total": total, "verified": verified,
                    "unverified_kinds": unverified_kinds}


def main(argv=None):
    parser = argparse.ArgumentParser(description="data·vocab CSV 검사")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="data/와 vocab/가 있는 폴더(기본: 저장소 루트)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None,
                        help="기준일(YYYY-MM-DD, 기본: 오늘). 검사 재현용")
    args = parser.parse_args(argv)
    today = args.today or dt.date.today()
    report, stats = validate(args.root.resolve(), today)
    for line in report.errors + report.warnings:
        print(line)
    print(f"오류 {len(report.errors)}건, 경고 {len(report.warnings)}건")
    print(f"진행: 재확인 {stats['verified']}/{stats['total']}곳(12개월 이내), "
          f"유형 확인 대기 {stats['unverified_kinds']}곳")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
