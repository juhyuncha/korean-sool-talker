"""인스타그램 공식 데이터 내보내기(팔로잉 목록)를 data/spaces.csv와 대조해 후보 목록을 만든다.

규칙은 CLAUDE.md 지도·SNS 줄을 따른다. 내보내기 파일은 저장소 밖에 두고 경로를 인자로 준다.
결과는 사람이 확인할 후보일 뿐이며, 이 스크립트는 data/를 고치지 않는다. 팔로우 시각
(timestamp)은 읽지도 출력하지도 않는다.

사용법:
  python scripts/match_instagram.py <following.json> [-o <저장소 밖 결과 파일.md>]
표준 라이브러리만 쓴다.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SPACES = ROOT / "data" / "spaces.csv"

# 도메인에서 버릴 낱말(일반 접두·접미, 최상위 도메인)
GENERIC = {"www", "m", "co", "kr", "com", "net", "org", "or", "at", "io", "shop",
           "modoo", "naver", "smartstore", "blog", "instagram", "http", "https"}
MIN_LEN = 4


def handle_of(url):
    """인스타그램 URL → 소문자 아이디. /_u/ 형식도 받는다."""
    parts = [p for p in urlsplit(url.strip()).path.split("/") if p and p != "_u"]
    return parts[0].lower() if parts else ""


def read_following(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.get("relationships_following", data) if isinstance(data, dict) else data
    handles = []
    for r in rows:
        h = ""
        for s in r.get("string_list_data", []):
            h = (s.get("value") or "").lower() or handle_of(s.get("href", ""))
            if h:
                break
        h = h or (r.get("title") or "").lower()
        if h:
            handles.append(h)
    return sorted(set(handles))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def site_tokens(url):
    """홈페이지 URL → 비교용 낱말. modoo 하위 도메인, 스마트스토어 경로도 쓴다."""
    if not url:
        return set()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    parts = urlsplit(url)
    host = parts.netloc.lower().split(":")[0]
    if host.startswith("xn--") or not host.isascii():
        return set()
    labels = [l for l in host.split(".") if l not in GENERIC]
    toks = {norm(l) for l in labels}
    if "smartstore.naver.com" in host or host.endswith("modoo.at"):
        seg = [p for p in parts.path.split("/") if p]
        if seg and "smartstore" in host:
            toks.add(norm(seg[0]))
    return {t for t in toks if len(t) >= MIN_LEN}


def common_len(a, b):
    """가장 긴 공통 부분 문자열 길이."""
    best = 0
    for i in range(len(a)):
        for j in range(i + best + 1, len(a) + 1):
            if a[i:j] in b:
                best = j - i
            else:
                break
    return best


def score(handle, tokens):
    h = norm(handle)
    best = 0
    for t in tokens:
        if t in h or h in t:
            best = max(best, min(len(t), len(h)) + 10)
        else:
            best = max(best, common_len(t, h))
    return best


# --- 이름 대조: 공간 이름을 로마자로 바꿔 계정 이름과 비교한다 ---
_CHO = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj",
        "ch", "k", "t", "p", "h"]
_JUNG = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo",
         "u", "wo", "we", "wi", "yu", "eu", "ui", "i"]
_JONG = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l",
         "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"]

# 이름에서 뺄 낱말(어느 곳에나 붙는 것). 긴 것부터 뺀다
KO_STOP = sorted(["농업회사법인", "영농조합법인", "영농조합", "주식회사", "(주)", "㈜", "(농)",
                  "양조장", "주조장", "주조", "양조", "브루어리", "브루잉", "컴퍼니", "와이너리",
                  "탭하우스", "탭룸", "바틀샵", "브루펍", "펍", "증류소"], key=len, reverse=True)
# 계정에서 뺄 낱말
EN_STOP = ["brewingcompany", "brewingco", "brewery", "brewing", "brewhouse", "brew",
           "official", "offcial", "winery", "distillery", "yangjojang", "yangjo", "jujo",
           "company", "taproom", "taphouse", "korea", "the", "kr", "co"]


def romanize(text):
    out = []
    for ch in text:
        c = ord(ch) - 0xAC00
        if 0 <= c < 11172:
            out.append(_CHO[c // 588] + _JUNG[(c % 588) // 28] + _JONG[c % 28])
        elif ch.isascii() and ch.isalnum():
            out.append(ch.lower())
        else:
            out.append(" ")
    return "".join(out)


def skeleton(s):
    """헷갈리기 쉬운 로마자 표기를 하나로 모은다."""
    s = re.sub(r"[^a-z]", "", s.lower())
    for a, b in (("ui", "i"), ("eo", "o"), ("eu", "u"), ("ae", "e"), ("oe", "e"), ("ee", "i"),
                 ("oo", "u"), ("ch", "j"), ("k", "g"), ("p", "b"), ("t", "d"), ("r", "l")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def name_tokens(name):
    n = name
    for w in KO_STOP:
        n = n.replace(w, " ")
    parts = [p for p in re.split(r"[\s_()·/&]+", n) if p and not p.endswith("점")]
    roman = [romanize(p) for p in parts] + [romanize("".join(parts))]
    # 'ㅡ'를 빼고 쓰는 표기(브로 → bro)도 후보로 둔다
    roman += [re.sub(r"(?<=[bdgjkmnpst])eu(?![a-z]*ng)", "", r) for r in roman]
    toks = {skeleton(r) for r in roman}
    return {t for t in toks if len(t) >= MIN_LEN}


def handle_core(handle):
    h = re.sub(r"[^a-z]", " ", handle.lower())
    words = []
    for w in h.split():
        for s in EN_STOP:
            if w != s and w.endswith(s) and len(w) - len(s) >= 3:
                w = w[: -len(s)]
        if w not in EN_STOP:
            words.append(w)
    return skeleton("".join(words))


def name_score(core, toks):
    best = 0
    for t in toks:
        if min(len(t), len(core)) >= 5 and (t in core or core in t):
            best = max(best, min(len(t), len(core)) + 10)
        else:
            best = max(best, common_len(t, core))
    return best


def name_candidates(spaces, handles, min_score=6):
    """{handle: [(score, space_id), ...]} 점수 높은 순, 공간마다 상위 하나만."""
    targets = [(s["id"], name_tokens(s["name"])) for s in spaces]
    out = {}
    for h in handles:
        core = handle_core(h)
        if len(core) < MIN_LEN:
            continue
        found = sorted(((name_score(core, toks), sid) for sid, toks in targets if toks),
                       reverse=True)
        picks = [(sc, sid) for sc, sid in found if sc >= min_score][:3]
        if picks:
            out[h] = picks
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("following_json")
    ap.add_argument("-o", "--out", help="결과 Markdown 파일(저장소 밖). 없으면 화면에 쓴다")
    ap.add_argument("--min-common", type=int, default=5, help="부분 일치로 볼 최소 공통 길이")
    args = ap.parse_args()

    src = Path(args.following_json).resolve()
    if ROOT in src.parents:
        sys.exit("내보내기 파일은 저장소 밖에 둔다(CLAUDE.md 지도·SNS 줄)")
    if args.out and ROOT in Path(args.out).resolve().parents:
        sys.exit("결과 파일도 저장소 밖에 쓴다")

    following = read_following(src)
    fset = set(following)
    with SPACES.open(encoding="utf-8", newline="") as f:
        spaces = [r for r in csv.DictReader(f) if not r.get("merged_into")]

    used = set()
    has, missing, cand = [], [], []
    for s in spaces:
        if s["instagram"]:
            h = handle_of(s["instagram"])
            used.add(h)
            (has if h in fset else missing).append((s, h))
            continue
        toks = site_tokens(s["homepage"])
        if not toks:
            continue
        ranked = sorted(((score(h, toks), h) for h in following), reverse=True)
        picks = [(sc, h) for sc, h in ranked if sc >= args.min_common][:3]
        if picks:
            cand.append((s, toks, picks))
            used.update(h for _, h in picks)

    no_space = [h for h in following if h not in used]

    out = []
    w = out.append
    w("# 인스타그램 팔로잉 대조 결과\n")
    w(f"팔로잉 {len(following)}개, 공간 {len(spaces)}곳. 후보일 뿐이며 사람이 확인한 것만 적는다.\n")
    w(f"## 1. instagram 칸에 계정이 있고 팔로잉에도 있음: {len(has)}곳\n")
    w(f"## 2. instagram 칸에 계정이 있으나 팔로잉에 없음: {len(missing)}곳\n")
    w("계정 이름이 바뀌었거나, 아직 팔로우하지 않았거나, 폐업했을 수 있다.\n")
    w("| id | 공간 | 적힌 계정 |\n|---|---|---|")
    for s, h in missing:
        w(f"| {s['id']} | {s['name']} | {h} |")
    w(f"\n## 3. instagram 칸이 비어 있고 홈페이지와 비슷한 팔로잉 계정이 있음: {len(cand)}곳\n")
    w("점수: 포함이면 10+길이, 아니면 공통 부분 문자열 길이. 높을수록 그럴듯하다.\n")
    w("| id | 공간 | 홈페이지 | 후보(점수) |\n|---|---|---|---|")
    for s, toks, picks in cand:
        p = ", ".join(f"{h}({sc})" for sc, h in picks)
        w(f"| {s['id']} | {s['name']} | {s['homepage']} | {p} |")
    w(f"\n## 4. 어느 공간과도 짝이 없는 팔로잉 계정: {len(no_space)}개\n")
    w("저장소에 없는 양조장 후보이거나, 홈페이지가 없어 대조하지 못한 공간의 계정이다.\n")
    for h in no_space:
        w(f"- https://www.instagram.com/{h}/")

    # 5. 이름 대조: 칸에 없는 팔로잉 계정을, 칸이 비었거나 칸의 계정이 팔로잉에 없는 공간과 비교
    targets = [s for s in spaces if not s["instagram"] or handle_of(s["instagram"]) not in fset]
    names = {s["id"]: s["name"] for s in spaces}
    taken = {handle_of(s["instagram"]) for s in spaces if s["instagram"]}
    by_name = name_candidates(targets, [h for h in following if h not in taken])
    w(f"\n## 5. 이름 대조 후보(칸에 없는 팔로잉 계정 대상): {len(by_name)}개\n")
    w("공간 이름을 로마자로 바꿔 계정 이름과 비교했다. 표기 차이(eo/o, k/g 등)는 하나로 보고, "
      "포함이면 10+길이, 아니면 공통 길이를 점수로 쓴다.\n")
    w("| 계정 | 후보 공간(점수) |\n|---|---|")
    for h, picks in sorted(by_name.items(), key=lambda kv: -kv[1][0][0]):
        p = ", ".join(f"{sid} {names[sid]}({sc})" for sc, sid in picks)
        w(f"| {h} | {p} |")
    text = "\n".join(out) + "\n"

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"썼다: {args.out} (1:{len(has)} 2:{len(missing)} 3:{len(cand)} 4:{len(no_space)})")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
