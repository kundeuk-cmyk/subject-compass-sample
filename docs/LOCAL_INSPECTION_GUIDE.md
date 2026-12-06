# 로컬 검수 및 미리보기 안내서 (`LOCAL_INSPECTION_GUIDE.md`)

> **기준일**: 2026-12-06 · **대상**: `c:\Users\user\Documents\subject-compass-sample-main`  
> **원칙**: 외부 유료 API·라이브 배포 없이 로컬 정적 서버에서 모든 기능·엔진·PDF 보고서를 직접 점검할 수 있습니다.

---

## 1. 로컬 미리보기 서버 실행 방법

프로젝트 루트에서 보안 강화 정적 서버(`.env`·`build/`·`scripts/`·`tests/` HTTP 403 차단)를 실행합니다:

```powershell
cd c:\Users\user\Documents\subject-compass-sample-main
python scripts/safe_static_server.py --port 8000
```

브라우저에서 `http://localhost:8000/` 접속 (종료: `Ctrl + C`).

---

## 2. 7개 독립 페이지 및 9개 주요 화면 검수 URL

1. **홈 · 통합 검색 (`index.html`)**
   - URL: `http://localhost:8000/index.html`
   - 확인 포인트: `stats_summary.json` 기반 4대 현황(`1,811개교`, `206개교`, `1,053개`, `16개 권역`) 즉시 표시, 고교/대학·모집단위/과목 초성 통합 검색(`컴퓨터`, `ㄱㅇㄷ` 등), 4대 설계 카드.
2. **고교 탐색 — 단일 고교 종합 프로파일 (`schools.html`)**
   - URL: `http://localhost:8000/schools.html?s=00e26f2b-b9de-4d5e-8122-0f7b3b648f2b` *(또는 목록에서 `중동고등학교`·`대원외국어고등학교` 선택)*
   - 확인 포인트: 16개 권역→시군구→학교명 3단 드릴다운, `dataStatus`·`coverageScope`·`groupExtractionStatus` 분리 배지, NEIS 실제 시간표 보조 교차검증(`정적 기준일`·`시간표 개설확인` 배지·선택적 실시간 시간표 조회), 입학년도별 Diff, 원문 출처, 로컬 PDF 업로드(`pdf:...`).
3. **고교 탐색 — 다중 고교 구조 비교 (`schools.html`)**
   - 절차: 2~3개 고교에서 `구조 비교에 추가` 클릭 → 하단 `다중 고교 구조 비교` 카드 확인.
4. **대학 탐색 — 대학별 원문 · 8대 전공 계열 로드맵 (`universities.html`)**
   - URL: `http://localhost:8000/universities.html`
   - 절차: 상단 `8대 계열 로드맵` 탭 클릭 → 의약학·컴퓨터·AI·공학·자연과학·상경·경영·사범·교육·인문·어문·사회과학 핵심/권장 빈도 및 표본 모집단위 확인.
5. **대학 탐색 — 역방향 고교 찾기 (`universities.html`)**
   - 절차: 상단 `역방향 고교 찾기` 탭 클릭 → 대학·모집단위 선택 → 기본 정렬(`지역·학교명 가나다순`, `region_name`) 및 명시 선택 시 확인 수(`coverage`) 정렬 동작 확인(학교 순위 번호 미제공).
6. **진학·교육과정 설계 (`planner.html`)**
   - **시나리오 A (`feasible` 실사례)**: `http://localhost:8000/planner.html?s=<중동고_UUID>&c=2025&u=<가톨릭대_ID>::의예과&tab=feasibility` (또는 상단에서 `중동고등학교` + `가톨릭대학교 의예과` 선택 후 `2. 동시 수강 가능성·제약` 탭 확인 → `동시 수강 가능` 판정).
   - **시나리오 B (`infeasible` 실사례 — 필수 미편성 / 선택군 충돌)**: `대원외국어고등학교` × `가톨릭대학교 의예과` (`not_offered_required` → `수강 제약 충돌`) 또는 `양정고등학교` 선택군 `T-수 학`(`pickLimit=1`) 동시 요구.
   - **시나리오 C (`6학기 수강계획 검증`)**: `3. 6학기 수강계획 검증` 탭에서 `자동 배정`, `192학점`, `국·수·영 81학점 상한`, `선수과목` 검증.
7. **내신 5등급제 시뮬레이션 (`grades.html`)**
   - URL: `http://localhost:8000/grades.html`
   - 확인 포인트: 전체 수강자 수 `5명 이하` 입력 시 `'석차등급' 또는 'ㆍ' 중 학교 선택` 규칙 배너 활성화, 5등급 vs 9등급 구간 비교, 교과별 성취도·석차등급 규칙 검색(`미적분Ⅱ` 등).
8. **나의 계획 · 비LLM 상담 보고서 (`my-plan.html`)**
   - URL: `http://localhost:8000/my-plan.html`
   - 확인 포인트: 시나리오 최대 10개 저장/비교, 로컬 상담 메모(공유 URL·LLM 비유출), 세션 API 키 경계(`sessionStorage`), 5개 섹션 토글과 일치하는 비LLM 결정적 상담 보고서(`1~5` 섹션) 및 A4 인쇄/PDF.
9. **정책 출처 · 검증 가이드 (`guide.html`)**
   - URL: `http://localhost:8000/guide.html`
   - 확인 포인트: 교육부 고시 제2022-33호, 2026.1 고교학점제 지원 대책(재학생 소급), 학생부 기재요령 출처·버전, 금지 어휘 0건 고지, `#neisStaticSummaryBox` 정적 NEIS 수집 현황 요약 및 `#btnTestDataKey` 실시간 NEIS CORS 연결 확인.

---

## 3. 생성된 시각 검수 패키지 및 인쇄 PDF

`python scripts/capture_inspection_pack.py` 실행으로 아래 19개 산출물을 생성·검증했습니다(Playwright 콘솔·페이지 오류 0건):

- **A4 상담 보고서 샘플 PDF**: [sample_report_a4.pdf](file:///c:/Users/user/Documents/subject-compass-sample-main/build/qa/sample_report_a4.pdf) (`273KB`)
- **데스크톱(`1280×900`) 9개 화면**:
  - [01_index_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/01_index_desktop.png)
  - [02_schools_profile_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/02_schools_profile_desktop.png)
  - [03_schools_compare_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/03_schools_compare_desktop.png)
  - [04_universities_roadmap_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/04_universities_roadmap_desktop.png)
  - [05_universities_reverse_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/05_universities_reverse_desktop.png)
  - [06_planner_feasibility_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/06_planner_feasibility_desktop.png)
  - [07_grades_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/07_grades_desktop.png)
  - [08_my_plan_report_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/08_my_plan_report_desktop.png)
  - [09_guide_desktop.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/09_guide_desktop.png)
- **모바일(`360×800`) 9개 화면**:
  - [01_index_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/01_index_mobile.png)
  - [02_schools_profile_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/02_schools_profile_mobile.png)
  - [03_schools_compare_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/03_schools_compare_mobile.png)
  - [04_universities_roadmap_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/04_universities_roadmap_mobile.png)
  - [05_universities_reverse_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/05_universities_reverse_mobile.png)
  - [06_planner_feasibility_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/06_planner_feasibility_mobile.png)
  - [07_grades_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/07_grades_mobile.png)
  - [08_my_plan_report_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/08_my_plan_report_mobile.png)
  - [09_guide_mobile.png](file:///c:/Users/user/Documents/subject-compass-sample-main/build/shots/inspection/09_guide_mobile.png)

---

## 4. 통합 회귀 검증 실행 명령

```powershell
python tests/run_all.py
python tests/test_neis_browser_live.py
python tests/test_safe_server.py
python scripts/verify_doc_sync.py
```
