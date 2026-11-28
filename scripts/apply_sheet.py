"""편집용 시트(`spaces` 탭)의 값을 data/spaces.csv에 반영한다.

절차는 docs/overview.md '편집용 시트' 절을 따른다. 시트 값은 에이전트가 Sheets
커넥터로 읽어 저장소 밖 JSON 파일로 저장한다(get_values 결과 그대로이거나 2차원 배열).
기본은 바뀐 칸만 보여 주고, --apply를 줄 때만 쓴다. 표준 라이브러리만 쓴다.

사용법:
  python scripts/apply_sheet.py <시트값.json> --base <기준 커밋>
  python scripts/apply_sheet.py <시트값.json> --base <기준 커밋> --apply
"""

import argparse
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPACES = ROOT / "data" / "spaces.csv"
PROTECTED = ["id", "source", "source_url", "source_ref"]


def load_sheet(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("content", data).get("values", [])
    return [[("" if v is None else str(v)).strip() for v in row] for row in data]


def compare(header, base_rows, sheet):
    """(바뀐 칸 목록, 새 행 목록, 오류 목록)을 돌려준다.

    바뀐 칸은 (id, 열, 이전 값, 새 값). 새 행은 id 없는 dict.
    """
    errors, changes, new_rows = [], [], []
    if not sheet or sheet[0][: len(header)] != header or any(sheet[0][len(header):]):
        return [], [], ["시트 머리줄이 spaces.csv와 다르다"]
    width = len(header)
    base = {r["id"]: r for r in base_rows}
    seen = set()
    for n, raw in enumerate(sheet[1:], 2):
        cells = (raw + [""] * width)[:width]
        if any(raw[width:]):
            errors.append(f"{n}행: 머리줄 밖 열에 값이 있다")
        row = dict(zip(header, cells))
        if not any(cells):
            continue
        rid = row["id"]
        if not rid:
            new_rows.append(row)
            continue
        if rid in seen:
            errors.append(f"{n}행: id {rid}가 두 번 나온다")
            continue
        seen.add(rid)
        old = base.get(rid)
        if old is None:
            errors.append(f"{n}행: spaces.csv에 없는 id {rid}(새 공간은 id를 비운다)")
            continue
        for col in header:
            if row[col] != old[col]:
                if col in PROTECTED:
                    errors.append(f"{rid}: 보호 열 {col}이 바뀌었다('{old[col]}' → '{row[col]}')")
                else:
                    changes.append((rid, col, old[col], row[col]))
    for rid in base:
        if rid not in seen:
            errors.append(f"{rid}: 시트에서 행이 없어졌다(행은 지우지 않는다)")
    return changes, new_rows, errors


def next_ids(base_rows, count):
    last = max((int(r["id"][3:]) for r in base_rows), default=0)
    return [f"sp-{n:04d}" for n in range(last + 1, last + 1 + count)]


def render(header, base_rows, changes, new_rows):
    by_id = {r["id"]: dict(r) for r in base_rows}
    for rid, col, _, new in changes:
        by_id[rid][col] = new
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=header, lineterminator="\n")
    w.writeheader()
    for r in base_rows:
        w.writerow(by_id[r["id"]])
    for rid, row in zip(next_ids(base_rows, len(new_rows)), new_rows):
        w.writerow({**row, "id": rid})
    return out.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet_json")
    ap.add_argument("--base", required=True, help="시트를 내보낸 기준 커밋")
    ap.add_argument("--apply", action="store_true", help="확인 뒤 spaces.csv에 쓴다")
    args = ap.parse_args()

    if not re.fullmatch(r"[0-9a-f]{7,40}", args.base):
        sys.exit("--base는 커밋 SHA여야 한다")
    base_text = subprocess.run(["git", "-C", str(ROOT), "show", f"{args.base}:data/spaces.csv"],
                               capture_output=True, check=True).stdout
    if SPACES.read_bytes() != base_text:
        sys.exit("기준 커밋 뒤에 data/spaces.csv가 바뀌었다. 시트를 다시 내보낸 뒤 고친다")

    reader = csv.DictReader(io.StringIO(base_text.decode("utf-8")))
    header, base_rows = reader.fieldnames, list(reader)
    changes, new_rows, errors = compare(header, base_rows, load_sheet(args.sheet_json))
    if errors:
        print(f"오류 {len(errors)}건, 쓰지 않았다:")
        for e in errors:
            print("  " + e)
        sys.exit(1)

    ids = next_ids(base_rows, len(new_rows))
    print(f"바뀐 칸 {len(changes)}개, 새 공간 {len(new_rows)}곳")
    for rid, col, old, new in changes:
        print(f"  {rid} {col}: '{old}' → '{new}'")
    for rid, row in zip(ids, new_rows):
        print(f"  새 {rid}: {row['name']} ({row['sido']})")
    if not args.apply:
        print("미리보기만 했다. 확인 뒤 --apply로 쓴다")
        return
    if not changes and not new_rows:
        print("바뀐 것이 없어 쓰지 않았다")
        return
    SPACES.write_text(render(header, base_rows, changes, new_rows), encoding="utf-8", newline="")
    print("data/spaces.csv에 썼다. python scripts/validate.py를 돌린다")


if __name__ == "__main__":
    main()
