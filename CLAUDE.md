# KOREAN SOOL TALKER 에이전트 규칙

한국에서 만드는 술과 그 장소를 큐레이션해 보여주는 정적 사이트. 폴더·저장소 이름은 `korean-sool-talker`다. 목표·범위·용어·데이터 구조는 [docs/overview.md](docs/overview.md), 단계·상태·미결은 [docs/plan.md](docs/plan.md), 결정과 외부 반영 기록은 [docs/log.md](docs/log.md)에, 화면 디자인 원칙·현재 상태·거른 안은 [docs/design.md](docs/design.md)에 둔다. 화면 디자인을 다루기 전에 design.md를 읽는다. 진행 상태·결정·미결은 각각 그 한 문서에만 쓴다.

- 공간·제조사·술·기록의 원본은 이 저장소의 `data/*.csv`이고, 유형 이름은 `vocab/*.csv` 한 곳에서만 정한다. awesome-beer 수제맥주 장소는 한 번 들여온 뒤 이 저장소에서 관리한다(들여온 행은 `source_ref`로 추적). Google 스프레드시트의 `spaces` 탭은 사람이 고치는 편집용 사본이다. 시트 내용은 `scripts/apply_sheet.py`로만 `spaces.csv`에 반영하고, 시트를 내보낸 뒤 반영할 때까지 에이전트는 `spaces.csv`를 고치지 않는다(절차는 `docs/overview.md` '편집용 시트' 절).
- 술을 파는 곳은 사실로 적지 않고 기록(`logs`, 월 단위)으로만 남긴다. 술 전체 목록을 만들지 않는다.
- awesome-beer 저장소(`C:\Users\User\work\projects\awesome-beer`)의 파일은 이 프로젝트 세션에서 고치지 않는다. 어긋난 점은 목록으로 보고한다.
- 생성 파일은 손으로 고치지 않고 스크립트로 만든다. `site/data.json`은 `python scripts/build.py`(검사 오류 0건일 때만 쓴다)로 만들어 커밋한다. `data/`·`vocab/`를 고친 뒤에는 `python scripts/validate.py`(오류 0건이어야 생성)와 `python scripts/build.py`를, `scripts/validate.py`를 고친 뒤에는 `python -m unittest discover -s tests`도 돌린다.
- 지도·SNS(네이버·카카오 지도, 인스타그램)를 스크립트나 API로 대량 수집해 데이터에 넣지 않고, 리뷰·사진·소개문을 복사하지 않는다(이용약관·저작권). 영업 여부 재확인 때 에이전트는 사용자가 요청한 장소만 네이버 지도와 공식 인스타그램 페이지를 한 건씩 사람 속도로 열어 판단 근거(최근 리뷰 월, 마지막 게시 월, 휴업·이전·폐업 공지, 영업시간 표시)를 요약할 수 있다. 원문은 저장하지 않고, 로그인은 하지 않으며(이미 로그인된 브라우저는 그대로 쓴다), 차단·보안문자·추가 인증이 나오면 멈춘다. 카카오맵은 열지 않는다(robots.txt가 AI 조회 금지). 최종 판정과 기록은 사람이 한다. 사이트 공식 인스타그램 계정의 팔로잉 목록은 인스타그램 공식 데이터 내보내기 파일로만 대조 자료로 쓴다. 파일은 저장소 밖에 두고, 에이전트가 브라우저로 팔로잉 목록을 훑지 않으며, 사람이 확인한 계정 URL만 `instagram` 칸에 적는다.
- 외부 목록(전통주 등)은 이용 조건을 확인하고 `docs/log.md`에 적은 뒤에만 가져온다. 가져온 행에는 출처를 남긴다.
- 평점, 남이 찍은 사진, 업장 소개문 복사는 넣지 않는다. 이미지는 직접 찍었거나 업장이 허락한 것만, 허락 사실을 `docs/log.md`에 적은 뒤 쓴다.
- Cloudflare 계정·Worker 배포도 외부 반영이다. 방문자 집계는 IP·User-Agent를 저장하지 않는다.
- 공개 저장소가 될 예정이다. 개인 정보(블로그 외 개인 계정, 연락처, 정확한 방문 날짜 등)와 인증 정보를 넣지 않는다. 방문 시기는 월 단위까지만 적는다.
- git init·커밋 전에 계정 스킬 `git-commit-rules`를 부른다. 커밋은 사용자가 승인할 때만 한다.
- GitHub 저장소 생성, push, Pages 설정 같은 외부 반영은 매번 확인받고, 한 뒤 바로 `docs/log.md`에 적는다.
