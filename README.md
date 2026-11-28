# KOREAN SOOL TALKER

한국에서 만드는 술과 그 술을 만들고 파는 공간을 한곳에서 찾아보는 정적 사이트입니다. 공간 목록은 공개 데이터와 기존 목록에서 시작하고, 술과 방문은 운영자가 직접 마시고 가 본 것만 월 단위로 기록합니다. 평점, 남이 찍은 사진, 업장 소개문은 싣지 않습니다.

사이트: https://juhyuncha.github.io/korean-sool-talker/

## 폴더 구조
```
data/       원본 데이터(spaces·sools·logs·events CSV), 들여온 원본 파일(raw/), awesome-beer 고지문
vocab/      유형 이름(공간 유형, 술 유형, 법정 주종, 기타 유형)
scripts/    검사(validate.py)·생성(build.py)과 일회성 들여오기·대조 스크립트
site/       화면(index.html·style.css·app.js)과 생성물 data.json
tests/      스크립트 테스트
docs/       개요·계획·기록·화면 디자인 브리프
.github/    Pages 배포 워크플로
```

## 명령
Python 3(표준 라이브러리만 씀)으로 저장소 루트에서 실행합니다.

```
python scripts/validate.py          # 데이터 검사(오류가 있으면 종료 코드 1)
python scripts/build.py             # 검사 오류 0건일 때만 site/data.json 생성
python -m unittest discover -s tests
python -m http.server 8000 -d site  # 로컬 미리보기: http://localhost:8000
```

`site/data.json`은 손으로 고치지 않습니다. `data/`나 `vocab/`를 고친 뒤 `build.py`로 다시 만들어 함께 커밋합니다(테스트가 최신인지 확인합니다).

`main`에 push하면 GitHub Actions(`.github/workflows/pages.yml`)가 검사·테스트와 `site/data.json`이 최신인지 확인한 뒤 `site/` 폴더만 GitHub Pages에 배포합니다. 하나라도 실패하면 배포하지 않습니다.

## 데이터 출처와 라이선스
- 수제맥주 공간 223곳: [awesome-beer](https://github.com/resten1497/awesome-beer)(Beer-ware License)에서 들여와 이 저장소에서 관리합니다. 고지문은 [data/LICENSE-awesome-beer](data/LICENSE-awesome-beer)에 있고, 들여온 행은 `source_ref`로 원본 위치를 남깁니다.
- 찾아가는 양조장 64곳: 공공데이터포털 [한국농수산식품유통공사_찾아가는양조장정보](https://www.data.go.kr/data/15048756/fileData.do)(기준일 2026-07-31, 이용허락범위 제한 없음). 받은 파일은 `data/raw/`에 그대로 둡니다.
- 사이트 코드(`scripts/`, `site/`, `tests/`)에는 오픈소스 라이선스를 두지 않습니다(모든 권리 보유). 공개된 코드를 읽는 것은 자유지만 재사용 허락은 아닙니다.

## 더 보기
- [docs/overview.md](docs/overview.md): 목표·범위·화면·데이터 구조·검사 항목·용어
- [docs/plan.md](docs/plan.md): 단계와 상태, 미결
- [docs/log.md](docs/log.md): 결정과 외부 반영 기록
- [docs/design.md](docs/design.md): 화면 디자인 원칙·현재 상태·거른 안
