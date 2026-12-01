"""data/*.csv와 vocab/*.csv로 화면용 site/data.json을 만든다.

먼저 scripts/validate.py로 검사하고, 오류가 0건일 때만 쓴다(경고는 그대로 둔다).
같은 입력이면 같은 바이트를 낸다(생성 시각을 넣지 않는다). 그래서 커밋한
site/data.json이 최신인지 테스트로 확인할 수 있다. 오늘 날짜에 따라 달라지는
값(확인일 12개월 넘음 등)은 화면이 계산한다.

빼는 것: 합쳐서 지운 공간(merged_into), 들여오기 추적용 칸(source_ref,
coord_source), 빈 칸. signature(대표 술)·smartstore는 기획 슬라이드 6장에 따라
spaces.csv에 생길 칸이라 미리 받는다(없으면 빠진다). name_en(업장이 쓰는 영문
이름)도 영어·일본어판을 위해 미리 받는다.

사용법: python scripts/build.py [--root 경로] [--out 파일] [--today YYYY-MM-DD]
표준 라이브러리만 쓴다.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

ROOT = validate.ROOT

SPACE_FIELDS = ["id", "name", "name_en", "kinds", "sool_types", "sido", "address", "lat", "lng",
                "desc", "signature", "homepage", "instagram", "smartstore", "naver_url",
                "kakao_url",
                "visit_walkin", "visit_reservation", "designated_until", "status",
                "last_verified", "kinds_unverified", "source", "source_url"]
SOOL_FIELDS = ["id", "name", "category", "category_note", "legal_type", "maker_space_id",
               "brand", "style", "abv", "status", "source"]
EVENT_FIELDS = ["id", "name", "kind", "start_date", "end_date", "space_id", "venue",
                "sido", "sool_types", "url", "source"]
LOG_FIELDS = ["month", "space_id", "sool_id", "event_id", "comment", "blog_url"]
MULTI = {"kinds", "sool_types", "signature"}
NUMBER = {"lat", "lng", "abv"}


def read_rows(root, table):
    _, rows = validate.read_csv(root / "data" / f"{table}.csv", validate.Report())
    return [r for _, r in rows]


def read_vocab(root, key):
    _, rows = validate.read_csv(root / "vocab" / f"{key}.csv", validate.Report())
    items = sorted((r for _, r in rows), key=lambda r: int(r["order"]))
    return [{"code": r["code"], "label": r["label"], "label_en": r["label_en"],
             "label_ja": r["label_ja"]} for r in items]


def pick(row, fields):
    out = {}
    for f in fields:
        v = row.get(f, "").strip()
        if v == "":
            continue
        if f in MULTI:
            out[f] = validate.split_multi(v)
        elif f in NUMBER:
            num = float(v)
            out[f] = int(num) if f == "abv" and num.is_integer() else num
        elif f == "kinds_unverified":
            out[f] = True
        else:
            out[f] = v
    return out


def build(root):
    """검사를 통과한 데이터로 data.json에 넣을 dict를 만든다."""
    spaces = [pick(r, SPACE_FIELDS) for r in read_rows(root, "spaces")
              if not r.get("merged_into")]
    sools = [pick(r, SOOL_FIELDS) for r in read_rows(root, "sools")]
    events = [pick(r, EVENT_FIELDS) for r in read_rows(root, "events")]
    logs = [pick(r, LOG_FIELDS) for r in read_rows(root, "logs")]
    logs.sort(key=lambda r: r["month"], reverse=True)

    # 화면의 '최신순'과 검색 연결(양조장 ↔ 그 술)을 위해 미리 묶는다
    by_space = {s["id"]: s for s in spaces}
    by_sool = {s["id"]: s for s in sools}
    by_event = {e["id"]: e for e in events}
    for s in sools:
        maker = by_space.get(s["maker_space_id"])
        if maker is not None:
            maker.setdefault("sools", []).append(s["id"])
    for log in logs:
        for key, table in (("space_id", by_space), ("sool_id", by_sool),
                           ("event_id", by_event)):
            item = table.get(log.get(key, ""))
            if item is not None and log["month"] > item.get("last_log", ""):
                item["last_log"] = log["month"]

    return {
        "vocab": {key: read_vocab(root, key)
                  for key in ("space_kinds", "sool_types", "event_kinds", "legal_types")},
        "spaces": spaces,
        "sools": sools,
        "events": events,
        "logs": logs,
    }


def dumps(data):
    """항목 하나를 한 줄로 쓴다(diff를 읽기 쉽게)."""
    def one(v):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    parts = []
    for key, value in data.items():
        if isinstance(value, list):
            body = ",\n".join("  " + one(v) for v in value)
            parts.append(f'"{key}":[\n{body}\n]' if value else f'"{key}":[]')
        else:
            parts.append(f'"{key}":{one(value)}')
    return "{\n" + ",\n".join(parts) + "\n}\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="site/data.json 생성")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="data/와 vocab/가 있는 폴더(기본: 저장소 루트)")
    parser.add_argument("--out", type=Path, default=None,
                        help="출력 파일(기본: <root>/site/data.json)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None,
                        help="검사 기준일(YYYY-MM-DD, 기본: 오늘)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out = args.out or root / "site" / "data.json"
    report, _ = validate.validate(root, args.today or dt.date.today())
    if report.errors:
        for line in report.errors:
            print(line)
        print(f"오류 {len(report.errors)}건: {out.name}을 만들지 않았다")
        return 1
    data = build(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(dumps(data).encode("utf-8"))
    print(f"{out.as_posix()}: 공간 {len(data['spaces'])}곳, 술 {len(data['sools'])}개, "
          f"행사 {len(data['events'])}개, 기록 {len(data['logs'])}줄 "
          f"(검사 경고 {len(report.warnings)}건)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
