"""공공데이터포털 '찾아가는 양조장' CSV를 data/spaces.csv 끝에 한 번 덧붙이는 일회성 스크립트.

대응 규칙은 docs/overview.md 데이터 구조 절, 주종 대응표와 구현 결정은
docs/log.md 2026-11-20(4단계)을 따른다. 덧붙인 뒤에는 data/spaces.csv가
원본이므로 다시 돌리지 않는다(이 데이터셋에서 온 행이 있으면 멈춘다).

사용법:
  python scripts/import_visiting_breweries.py "data/raw/찾아가는 양조장 정보_20260731.csv"
원본 파일은 고치지 않는다(UTF-8 BOM·CRLF 그대로 둔다). 표준 라이브러리만 쓴다.
"""

import argparse
import csv
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
SPACES = ROOT / "data" / "spaces.csv"

SOURCE = "한국농수산식품유통공사_찾아가는양조장정보"
SOURCE_URL = "https://www.data.go.kr/data/15048756/fileData.do"

# 원본 주종 → 술 유형 코드(사용자 확인 2026-11-20). 애매한 주종은 해당 코드를 모두 붙이고
# 재확인 때 사람이 뺀다
SOOL = {
    "탁주(고도)": ["takju"],
    "탁주(저도)": ["takju"],
    "약주": ["yakju"],
    "청주": ["cheongju"],
    "과실주": ["fruit_wine"],
    "증류주": ["soju", "other_spirits"],
    "리큐르/기타주류": ["liqueur", "other_liquor"],
}
SOOL_ORDER = ["takju", "yakju", "cheongju", "soju", "other_spirits", "fruit_wine",
              "whisky", "brandy", "liqueur", "other_liquor"]

# 주소 첫 단어 → 17개 시도 짧은 표기
SIDO_SHORT = {"서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기",
              "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"}
SIDO_LONG = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산",
    "세종특별자치시": "세종", "경기도": "경기", "강원도": "강원", "강원특별자치도": "강원",
    "충청북도": "충북", "충청남도": "충남", "전라북도": "전북", "전북특별자치도": "전북",
    "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주도": "제주",
    "제주특별자치도": "제주",
}

YN = {"Y", "N", ""}


def sido_of(addr):
    first = addr.split()[0] if addr else ""
    if first in SIDO_SHORT:
        return first
    return SIDO_LONG.get(first, "")


def links(raw):
    """원본 홈페이지 → (homepage, instagram). 인스타그램은 instagram 칸으로,
    scheme 없는 주소는 https://를 붙이고, 인스타그램·스마트스토어의 쿼리는 뗀다."""
    url = raw.strip()
    if not url:
        return "", ""
    if not re.match(r"^https?://", url):
        url = "https://" + url
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if host.endswith("instagram.com") or host.endswith("smartstore.naver.com"):
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    if host.endswith("instagram.com"):
        return "", url
    return url, ""


def convert(rows, file_name):
    out, problems = [], []
    for i, r in enumerate(rows, 1):
        name = r["상호명"].strip()
        addr = " ".join(r["주소"].split())
        sido = sido_of(addr)
        if not sido:
            problems.append(f"{i} {name}: 시도를 정할 수 없음(주소 '{addr}')")
        codes, unknown = set(), []
        for t in (x.strip() for x in r["주종"].split(",")):
            if t in SOOL:
                codes.update(SOOL[t])
            else:
                unknown.append(t)
        if unknown or not codes:
            problems.append(f"{i} {name}: 대응표에 없는 주종 {unknown or '(빈칸)'}")
        flags = [r["양조장상시방문가능여부"].strip(), r["양조장예약방문가능여부"].strip()]
        if any(f not in YN for f in flags):
            problems.append(f"{i} {name}: 방문 가능 여부 값이 Y/N/빈칸이 아님 {flags}")
        until = r["양조장선정유효기간년도"].strip()
        if until and not re.fullmatch(r"\d{4}", until):
            problems.append(f"{i} {name}: 선정 유효기간 연도 형식 '{until}'")
        homepage, instagram = links(r["홈페이지"])
        out.append({
            "name": name,
            "kinds": "brewery",
            "sool_types": "|".join(c for c in SOOL_ORDER if c in codes),
            "sido": sido,
            "address": addr,
            "homepage": homepage,
            "instagram": instagram,
            "visit_walkin": flags[0],
            "visit_reservation": flags[1],
            "designated_until": until,
            "status": "unknown",
            "source": SOURCE,
            "source_url": SOURCE_URL,
            "source_ref": f"{file_name}:{name}",
        })
    return out, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw_csv")
    args = ap.parse_args()
    raw = Path(args.raw_csv)

    with SPACES.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        existing = list(reader)
    if any(row["source"] == SOURCE for row in existing):
        sys.exit("data/spaces.csv에 이 데이터셋에서 온 행이 이미 있다. 일회성 스크립트라 멈춘다")
    names = {re.sub(r"\s", "", row["name"]).lower() for row in existing}
    last = max(int(row["id"][3:]) for row in existing)

    with raw.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out, problems = convert(rows, raw.name)
    for row in out:
        if re.sub(r"\s", "", row["name"]).lower() in names:
            problems.append(f"{row['name']}: 기존 공간과 이름이 같음")
    if problems:
        print(f"문제 {len(problems)}건, 쓰지 않았다:")
        for p in problems:
            print("  " + p)
        sys.exit(1)

    with SPACES.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        for n, row in enumerate(out, last + 1):
            w.writerow({"id": f"sp-{n:04d}", **row})
    print(f"{len(out)}곳을 덧붙였다(sp-{last + 1:04d}~sp-{last + len(out):04d})")


if __name__ == "__main__":
    main()
