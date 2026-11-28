"""awesome-beer beer.json을 data/spaces.csv로 한 번 옮기는 일회성 스크립트.

대응 규칙은 docs/overview.md 'awesome-beer에서 들여오기' 절, 기준 커밋과
구현 결정은 docs/log.md 2026-11-19를 따른다. 들여온 뒤에는 data/spaces.csv가
원본이므로 다시 돌리지 않는다(spaces.csv에 행이 있으면 멈춘다).

사용법:
  git -C <awesome-beer> show <SHA>:beer.json > beer.json
  python scripts/import_awesome_beer.py beer.json --sha <전체 SHA>
표준 라이브러리만 쓴다.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPACES = ROOT / "data" / "spaces.csv"
REPO_URL = "https://github.com/juhyuncha/awesome-beer"

SIDO = {"서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기",
        "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"}

KINDS = {"탭룸": "bar", "바틀샵": "bottleshop", "기타": "other", "브루펍": "bar"}

# awesome-beer status → 이 저장소 status. 폐업은 원본에 적힌 사실이라 옮긴다
STATUS = {"미확인": "unknown", "폐업": "closed", "영업": "open"}

LAT_RANGE = (33.0, 39.0)
LNG_RANGE = (124.0, 132.0)


def convert(rows, sha):
    out, problems = [], []
    for i, r in enumerate(rows, 1):
        name = r["name"]
        addr = (r.get("address") or "").strip()
        first = addr.split()[0] if addr else ""
        if first not in SIDO:
            problems.append(f"{name}: 시도를 정할 수 없음(주소 '{addr}')")
            continue
        try:
            lat, lng = float(r["y"]), float(r["x"])
        except (TypeError, ValueError):
            problems.append(f"{name}: 좌표 없음 또는 숫자 아님({r.get('y')}, {r.get('x')})")
            continue
        if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
            problems.append(f"{name}: 좌표가 한국 범위 밖({lat}, {lng})")
            continue
        if r["beerType"] not in KINDS:
            problems.append(f"{name}: 알 수 없는 유형 '{r['beerType']}'")
            continue
        if r["status"] not in STATUS:
            problems.append(f"{name}: 알 수 없는 상태 '{r['status']}'")
            continue
        homepage = (r.get("homepage") or "").strip()
        instagram = ""
        if re.match(r"^https?://(www\.)?instagram\.com/", homepage):
            homepage, instagram = "", homepage
        out.append({
            "name": name,
            "kinds": KINDS[r["beerType"]],
            "sool_types": "craft_beer",
            "sido": first,
            "address": addr,
            "lat": r["y"],
            "lng": r["x"],
            "coord_source": "awesome-beer",
            # desc(원본 기여자의 설명)는 '직접 쓴 한 줄'이 아니라 넣지 않는다.
            # googleMapsUrl·kakaoMapsUrl은 좌표로 만든 생성 링크라 넣지 않는다
            "homepage": homepage,
            "instagram": instagram,
            "naver_url": (r.get("naverUrl") or "").strip(),
            "status": STATUS[r["status"]],
            "last_verified": r.get("lastVerified") or "",
            "kinds_unverified": "1",
            "source": "awesome-beer",
            "source_url": f"{REPO_URL}/blob/{sha}/beer.json",
            "source_ref": f"{sha}:{name}",
        })
    return out, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("beer_json")
    ap.add_argument("--sha", required=True, help="기준 커밋 전체 SHA")
    args = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.sha):
        sys.exit("--sha는 40자리 전체 SHA여야 한다")

    with SPACES.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        if any(True for _ in reader):
            sys.exit("data/spaces.csv에 이미 행이 있다. 일회성 스크립트라 멈춘다")

    rows = json.loads(Path(args.beer_json).read_text(encoding="utf-8"))
    out, problems = convert(rows, args.sha)
    if problems:
        print(f"들여오지 않은 행 {len(problems)}개:")
        for p in problems:
            print("  " + p)
        sys.exit(1)

    with SPACES.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        for n, row in enumerate(out, 1):
            w.writerow({"id": f"sp-{n:04d}", **row})
    print(f"{len(out)}곳을 data/spaces.csv에 썼다(sp-0001~sp-{len(out):04d})")


if __name__ == "__main__":
    main()
