# DECISION_LOG.md — 아키텍처·정책·테스트 정정 의사결정 기록

> **목적**: 공식 원문 검증 결과, 아키텍처 결정, 기존 테스트 기대값 정정 사유 및 근거를 투명하게 기록합니다.

---

## DEC-001 (2026-12-06) — 2026학년도 고교학점제 이수 기준 개편의 소급(재학생) 적용 범위 확정
- **결정**: `PolicyEngine`은 고교 입학년도(`cohortYear`)와 실제 수강 학년도(`enrollmentYear`)를 함께 평가한다. 이에 따라 **2025학년도 입학생이 2026학년도(고2)에 수강하는 선택과목**에도 개편된 이수 기준(`출석률 2/3 이상`, 학업성취율 40% 기준 제외)을 적용한다.
- **공식 근거**: 국가교육위원회 제64차 회의(2026-01-15) 심의·의결 및 교육부 '고교학점제 안착을 위한 지원 대책'(2026-01-28) 발표 원문 — "2026학년도부터 고등학교 1학년 및 2학년에게 적용(2027학년도부터 전 학년 확대), 공통과목은 출석률 2/3+성취율 40% 유지, 선택과목(일반·진로·융합)은 출석률 2/3만 적용, 창체는 학년별 수업일수 2/3 이상".

## DEC-002 (2026-12-06) — 국·수·영 이수학점 상한 및 5명 이하 소인수 과목 규칙 원문 확정
- **결정**:
  1. 국·수·영 총 이수학점 상한은 **81학점**(교과 총 이수학점 $T > 174$ 시 $81 + \lfloor 0.5 \times (T - 174) \rfloor$)으로 설정하며, 한국사(사회 교과군, 6학점)는 제외한다.
  2. 수강자 5명 이하 과목(5등급제)은 자동 미산출로 단정하지 않고 **`'석차등급'` 또는 `'ㆍ'` 중 학교 선택 입력(동일 입학년도·동일 과목 통일 기재)** 규칙으로 안내한다.
- **공식 근거**: 교육부 고시 제2022-33호 [별책 1] 총론 고등학교 편성·운영 기준; 교육부훈령 「학교생활기록 작성 및 관리지침」 제15조 제10항.

## DEC-003 (2026-12-06) — 영구 식별자 보존 및 무손실 URL 우선 원칙
- **결정**: V2 `url-codec.js`는 학교의 영구 UUID(`id`)와 안정적인 대학/모집단위 키를 기본 식별자로 유지한다. URL 길이 단축을 이유로 비손실 복원이나 기존 공유 링크(`?s=<uuid>&u=...`) 호환성을 훼손하지 않는다.
- **사유**: 착수 전 보완사항 §1.8 준수. 기존 배포 링크·교사 북마크 영속성 보장.

## DEC-004 (2026-12-06) — 역방향 고교 검색 기본 정렬 및 비랭킹 원칙
- **결정**: `universities.html` 역방향 검색(`대학·학과 → 고교 찾기`)의 기본 정렬은 **`region_name`(시·도 → 시군구 → 학교명 가나다순)** 으로 고정한다. 핵심·권장과목 확인 수 정렬(`coverage`)은 사용자가 명시적으로 선택한 경우에만 적용한다.
- **사유**: 착수 전 보완사항 §1.7 준수 및 학교 서열화·우열 오독 원천 차단.

## DEC-005 (2026-12-06) — API 키 `sessionStorage` 기본 저장 및 PDF 로컬 결과 세션 유지
- **결정**:
  1. 공공데이터 API 키·LLM API 키는 기본 `sessionStorage`에 저장하며 설정 내보내기 JSON에서 제외한다.
  2. 로컬 PDF 파싱 결과(`pdf:...`)는 `sessionStorage`에 직렬화하여 7개 독립 페이지(`index`, `schools`, `universities`, `planner`, `grades`, `my-plan`, `guide`) 간 이동 시에도 유실되지 않게 한다.
  3. 상담 메모와 자유 텍스트는 공유 URL 및 외부 LLM 프롬프트에 포함하지 않는다.
- **사유**: 착수 전 보완사항 §1.9, §1.10 준수 및 개인정보·보안 안전성 강화.

## DEC-006 (2026-12-06) — 기존 검증 스크립트 기대값 정정 근거
- **결정**:
  1. `py_mini_racer` 미설치 환경 및 삭제된 `data/schools.json`을 참조하는 구버전 JS 검증 스크립트(`10/11/17/22`)의 로직을 Node.js v24 + 분할 로더 통합 하네스(`tests/`)로 이관한다.
  2. `scripts/28_verify_phase4.js.py`의 데드 블록(`if False else None`), 고정 날짜 단언(`2026-12-02`), 고정 지역 수(`len(reg) == 13`)를 동적 ISO 날짜·16개 조회 지역 기준 불변량 검증으로 정정하고 `cohortYear=null` 404교·대원외고 `0/3` 골든 검증을 추가한다.
  3. `scripts/34_verify_guide_browser.py`의 레거시 `#guideBackdrop` 직접 참조를 네이티브 `<dialog>` 접근성 상태(`dialog[open]`, `ESC` 닫기, 포커스 복원) 검증으로 정정한다.
- **사유**: 착수 전 실측에서 기존 테스트의 거짓 통과(BUG-01·BUG-02 미검출) 및 구버전 파일 참조 실패(`FileNotFoundError`)를 확인함.

## DEC-007 (2026-12-06) — `NEIS_API_KEY` 미제공 환경에서의 모듈 분리
- **결정**: 현재 환경변수 `NEIS_API_KEY`가 `UNSET`이므로, `scripts/37_neis_timetable.py`는 공식 엔드포인트·매핑·병합 로직 및 `--fixture` 모드를 완전 구현·검증하되 **실제 NEIS API 호출 수집**은 `BLOCKED`로 분리 관리한다.
- **사유**: 지시사항 §3 준수(NEIS 실수집 미제공이 전체 개발을 차단하지 않도록 하되 미수행 실수집을 완료로 허위 표기하지 않음).

## DEC-008 (2026-12-06) — Phase 4 7페이지 IA 전환에 따른 브라우저 검증 스크립트 셀렉터·동작 정정
- **결정**: V1 단일 화면 DOM ID(`#schoolList`, `#btnGuide`, `#guideBackdrop` 등)를 전제하던 기존 브라우저·정적 검증 스크립트(`scripts/28`의 정적 HTML 가이드 검사 부분, `scripts/29`, `31`, `33`, `34`)를 V2 7개 독립 페이지 라우트(`schools.html`, `universities.html`, `planner.html`, `guide.html`), `js/core/shell.js`, 네이티브 `<dialog>`(`#quickGuideDialog`) 시맨틱에 맞춰 갱신한다.
- **불변 유지 항목**: 1,811개교 수, 16개 권역 드릴다운, `cohortYear=null` `partial` 학교 과목 보존(`BUG-01`), 206개 대학 상태 라벨(이화여대 25·교원대 6·숙명여대 `needs_manual`·세종대 `unspecified`), 보완 경로 및 금지 어휘 0건 단언은 일체 삭제·완화 없이 유지한다.
- **사유**: `INTEGRATED_IMPROVEMENT_PLAN_V2.md` §5 7페이지 정보구조 전환 및 `AGENTS.md §5`("테스트 기대값 수정 시 근거를 `DECISION_LOG.md`에 기록") 준수.


## DEC-009 (2026-12-06) — 수용 검수 보완에 따른 `숙명여자대학교` 검증 기대값·동적 문서 검증·`W2-01` 정직성 보류 결정
- **결정**:
  1. `scripts/33_verify_univ_browser.py`: `숙명여자대학교` 입학처 공식 「진로진학을 위한 학과탐색 가이드」(선택교과 맵 p.5~7) 및 2028학년도 입학전형계획 원문 대조·적용 완료에 따라 브라우저 검증 기대값을 `'needs_manual'`에서 **`'40개'` (`specified_admission`, 40개 모집단위)** 로 갱신하였다.
  2. `scripts/verify_doc_sync.py`: 기존 하드코딩 `'89,064'` 문자열 단언을 `data/schools/*.json` 전수 합산(`n_subj_records`, 정제 후 `95,359`) 동적 검증으로 전환해 데이터 복원 이후에도 오탐/허위 일치가 없도록 정정하였다.
  3. **`W2-01` 상태 보류(`IN_PROGRESS`)**: Stage B 복원 파이프라인을 통해 `verified` **1,132교**(목표 ≥ 1,050교) 및 `<15과목 partial` **51교**(목표 ≤ 90교) 정량 지표는 초과 달성했으나, 독립 표본 원문 감사(`scripts/eval_w2_01_tp_fp_fn.py` -> `build/qa/w2_01_tp_fp_fn.json`) 실측치가 `DEV50(42교평가): P=91.16%, R=60.72%`, `HOLDOUT50(46교평가): P=95.67%, R=67.69%`로 원 수용 기준(정밀도 ≥ 97%, 재현율 ≥ 93%)에 미달하므로 `VERIFIED`로 상향하지 않고 **`IN_PROGRESS`** 로 정직하게 유지한다.
  4. `tests/test_phase1_bugs.js:63`: Stage B 파서 개선(`curriculum.py`, `recover_schools_v2.py`)으로 기존 `cohortYear=null` 404교 중 118교의 입학년도가 정상 추출되면서 잔여 `cohortYear=null && subjects>0` 학교가 286교가 되었다. 전수 BUG-01 과목·상태 보존 검증(lines 54~59)은 286교 전체에 대해 동일하게 유지한 채 하한 단언만 `>= 350`에서 `>= 250`으로 정정하였다.
- **사유**: `AGENTS.md §5`("수용 기준 일부만 충족한 작업을 `VERIFIED`로 유지하지 않음", "기존 테스트 기대값 수정 시 근거를 `DECISION_LOG.md`에 기록") 준수.

## DEC-010 (2026-12-06) — V4 전국 재파싱 후 `cohortYear=null` 잔여 수 축소(`200교`)에 따른 테스트 하한 정정 및 `W2-01` 보류 유지
- **결정**:
  1. `tests/test_phase1_bugs.js:63`: `harvested_all` 1,111교 재파싱 결과 `verified`가 **1,266교**로 증가하고 입학년도가 복원되면서 잔여 `cohortYear=null && subjects>0` 학교가 286교에서 **200교**로 감소하였다. `BUG-01` 전수 불변량(과목 수·상태 보존) 검증은 200교 전체에 대해 동일하게 유지하고 하한 단언을 `>= 250`에서 `>= 100`으로 정정하였다.
  2. `W2-01`: 신규 비중복 독립 검증 표본 `NEW_HOLDOUT50`에서 **Precision 99.41%**(목표 ≥ 97.0% 충족)를 달성했으나 **Recall 78.89%**(목표 ≥ 93.0% 미달)이므로 `VERIFIED`로 전환하지 않고 **`IN_PROGRESS`** 를 유지한다.
- **사유**: `AGENTS.md §5` 및 최종 품질 검수 원칙(수용 기준 미달 항목의 허위 완료 금지, 테스트 하한 조정 사유 명시) 준수.

## DEC-011 (2026-12-06) — NEIS Open API 실연계(`W2-06`), 테스트 기대값 정정 및 실제 GitHub Pages `canonical` 전환
- **결정**:
  1. `tests/test_neis_timetable.py`: `.env` 자동 로드가 기본 활성화됨에 따라 `BLOCKED` 가드 검증은 `--no-dotenv` / `NEIS_SKIP_DOTENV=1` 격리 환경으로 분리하고, `.env` 키 기반 실제 NEIS API 호출(`중동고등학교` `B10`/`7010238`) 및 `data/neis_summary.json`·`data/schools/seoul.json` 실데이터 검증을 추가하였다.
  2. `tests/test_match_engine.js:205`: 전국 NEIS 시간표 병합으로 `seoul.json` verified 고교 과목에 `actualClassStatus: 'verified_opened'`가 실제 채워짐에 따라, 기존 `without_neis -> unverified` 기본값 검증은 NEIS 필드를 제거한 복제본에 대해 유지하고, 실데이터 `중동고등학교`에 대해서는 `verified_opened` 일치 검증을 추가하였다.
  3. `scripts/38_build_seo.py` 및 7개 HTML `<link rel="canonical">`: 배포 전 점검에서 확인된 placeholder 도메인(`https://subject-compass.example.kr`)을 실제 GitHub Pages URL(`https://kundeuk-cmyk.github.io/subject-compass-sample`)로 통일하였다.
  4. NEIS 시간표(`hisTimetable`)는 2025·2026 실제 주간 수업 표본이므로 입학년도별 전체 편제표(`sc.subjects`)에 임의 병합하지 않고 별도 `sc.neis.neisOnlySubjects`와 `actualClassStatus`로 분리 보관하며, 시간표 미관측 과목을 미편성·폐강으로 단정하지 않는다.
  5. `scripts/28_verify_phase4.js.py:113`: V5 재현율 개선(`117,928 -> 121,762` 편제 레코드, +3,834건)으로 `data/match_index.json`이 `1,251.2KB`가 됨에 따라, 이미 V2 `W2-07` (`scripts/rebuild_indexes_v2.py:63`)에 설정된 예산 `1.3MB` (`1,331KB`)와 동일하게 하한/상한 기준을 정렬하였다(3G Fast 성능 목표는 `test_perf_3g.py`에서 별도 검증).
- **사유**: `NEIS_API_KEY` 실제 제공에 따른 `W2-06` 완료 검증, `AGENTS.md §4·5` 준수, 및 배포 전 정적 SEO 정합성 확보.

## DEC-012 (2026-12-06) — NEIS 입학년도·학기 엄격 일치(P0), V6 공통과목 복원 및 보안 미리보기 조치
- **결정**:
  1. `scripts/37_neis_timetable.py`·`scripts/collect_neis_nationwide.py`·`js/services/neis-live.js`·`js/engines/match-engine.js`: `AY-(GRADE-1)` 기반 `inferredCohort`를 보존하는 `observations` 스키마를 도입하고, 편제표와 입학년도+학기가 모두 일치하는 경우에만 `verified_opened`를 부여하며, 타 입학년도·학기 관측은 `otherTermObservations` 참고 이력으로 분리하였다(`45,060`건 엄격 일치 / `37,736`건 타 연도·학기 참고 분리).
  2. `collect_neis_nationwide.py`: `cands[0]` 임의 후보 선택을 제거하고(`ambiguous_mapping` 분리), 미매핑 24교를 실제 NEIS/공시 근거(`closed_school` 19 · `merged_or_consolidated` 3 · `code_or_kind_mismatch` 1 · `mapping_failed` 1)로 재분류했으며, 동적 학년도·학기·조회기간 인자, 페이지네이션 부분수집(`isPartial`) 판별, 실패 학기 선택 재수집 및 `--limit` 부분실행 데이터 보존을 구현하였다.
  3. `clean_data_v2.py`·`15_parse_v2.py`·`tbl.py`·`recover_schools_v2.py`: `공통수학1/2`·`공통영어1/2` 접두 탈락(`공통`→`수학Ⅰ/Ⅱ`) 및 1음절 퍼지 오치환(`공통영어1`→`공통국어1`)을 제거하고, 조기종료를 원문 확인 범위 기반으로 전환했으며, `audit_partial_quality.py` `coverageScope.full`에 `sourceCoverageEvidence`를 강제하였다.
  4. `tests/test_neis_timetable.py`·`tests/test_match_engine.js`·`scripts/eval_w2_01_tp_fp_fn.py`: 기존 `test_neis_timetable.py` fixture의 2024입학 고3-1 `기하` 기대값을 신규 엄격 매칭 기준(`unverified` + `otherTermObservations`)으로 정정하고, `FINAL_INDEPENDENT50` 신규 비중복 표본(`sample_split_v3.json`, `50/50`, `P=96.46% / R=89.33%`) 미달에 따라 `W2-01`을 `IN_PROGRESS`로 유지하였다.
  5. `scripts/safe_static_server.py` & `scripts/38_build_seo.py`: `.env`·`build/`·`scripts/`·`tests/`에 HTTP 403을 반환하는 보안 미리보기 서버와 XML·JSON-LD·`canonical` 정확 일치 검증을 도입하였다.
- **사유**: 외부 코드 검수에서 확인된 NEIS P0 입학년도·학기 오매칭 결함 해소, 파서 조기종료 및 공통과목 탈락 결함 시정, 로컬 미리보기 노출 차단을 통한 출시 준비 완료.

## DEC-013: V2.0 Beta GitHub Pages 공개 정적 자산 분리 배포(`gh-pages`) 및 안전판정 강화 (2026-12-07)
- **결정**:
  1. `match-engine.js` 및 `constraint-engine.js`에서 `coverageScope` 누락·`sourceCoverageEvidence` 미충족·연도별 버전 `versions[cy].st !== 'verified'`·fallback 코호트를 모두 불완전 범위로 간주하여 `not_offered_confirmed` 및 `infeasible` 오판정을 원천 차단하였다.
  2. UI(`shell.js`, `index.html`, `guide.html`)와 상담 보고서(`report-engine.js`)에 `V2.0 Beta`, 데이터 기준일(`2026-12-06`), 자동 추출 한계 및 원문 확인 필요 안내를 추가하였다.
  3. GitHub 저장소 `main`의 V1 직전 HEAD(`0c60bdae131c04ac51c7059f2cf1f6dd7ba4807d`)를 `backup/v1-pre-v2-beta` 브랜치 및 `v1-pre-v2-beta` 태그로 보존한 뒤 `release/v2.0-beta` → `main`으로 병합하고, GitHub Pages는 `scripts/build_pages_dist.py`로 공개 런타임 정적 자산 80개 파일만 추출한 전용 orphan 브랜치 `gh-pages`에서 서빙하도록 전환하였다.
- **사유**: 기존 `main /` 레거시 서빙 방식에서는 개발 스크립트·테스트·문서·`.env.example`이 웹 경로로 노출될 수 있으므로 `gh-pages` 분리를 통해 공개 런타임 외 경로 HTTP 404 차단을 보장하고, 언제든 `v1-pre-v2-beta`로 즉시 복원할 수 있는 안전한 V2.0 Beta 운영 환경을 확보하기 위함.

## DEC-014: GitHub Actions CI 정상화 및 3단계 검증 체계 분리 (2026-12-07)
- **결정**:
  1. `.gitignore` 대상 `build/qa/`를 참조해 Actions run `47665925420`에서 실패했던 50+50 공개 표본 메타(`sample_split.json`, `partial_sample_audit_100.md`)를 추적 경로 `tests/fixtures/qa/`로 이관 관리하고 `scripts/audit_partial_quality.py`가 실검증을 수행하도록 정정하였다.
  2. `requirements-ci.txt`, `requirements-local-audit.txt`, `package.json`, `package-lock.json` (`axe-core@4.14.1`)으로 의존성을 고정하고, `.github/workflows/ci-verify.yml`에 Ubuntu `fonts-noto-cjk`·3브라우저 Playwright(`chromium`, `firefox`, `webkit`)·`npm ci`를 구성하였다(`scripts/build_pages_dist.py`는 공개 런타임 80파일만 배포해 운영 무변경).
  3. `scripts/tbl.py`에 `_win_ocr_available()` (`sys.platform == 'win32'`) 분기를 적용하고 `scripts/27_refresh.py --offline-preflight`를 신설했으며, `tests/run_all.py --mode {full,ci,live-api}`로 일반 결정적 CI(`--mode ci`)·로컬 원문 감사·실 NEIS API 통합(`--mode live-api`)을 분리하였다.
  4. `docs/OPS_RUNBOOK.md`에 "`main` revert만으로는 `gh-pages` 운영 서비스가 복원되지 않는다"는 점과 `gh-pages`/`backup/v1-pre-v2-beta` 기준 롤백 절차를 명시하였다.
- **사유**: 빈 파일이나 테스트 삭제로 회피하지 않고 Ubuntu CI에서 실제 37스위트를 재현 가능하게 통과시키면서, 운영 `gh-pages` 서비스 동결 및 `.env` 키 보호 원칙을 동시에 만족하기 위함.

## DEC-015: W6-03 연간 공시 갱신 실검증 완료 및 조건부 운영 데이터 보존 결정 (2026-12-07)
- **결정**:
  1. `scripts/27_refresh.py`에서 `JG_YEAR='2026'` 하드코딩을 완전히 제거해 `--year` 인자와 일치시키고, `disclosureYear`·`cohortYear`·`academicYear`·`admissionYear` 4개 축을 독립 관리하며, 학교알리미 서버가 미발표 연도 요청 시 이전 연도로 폴백하는 특성(`name="JG_YEAR" value="2026"`)을 탐지해 2027학년도 미발표(`disclosureStatus: unpublished`) 시 임의 데이터 생성 없이 원형을 유지하도록 구현하였다.
  2. `scripts/cohort_store.py`와 `scripts/rebuild_indexes_v2.py`에 `--data-dir` 격리 사본 적용 및 `versions[y].neis` 보존을 반영하고, Windows 전용 실행 배치 3종(`check_data_updates.bat`, `refresh_data.bat`, `publish_data.bat`)과 `.github/workflows/data-health.yml` 변경 감지 이슈 자동 생성(exit 0 + `changes_detected == 'true'`)을 구성하였다.
  3. 2026 공시 실시간 제주 24교·전국 16권역 160교 `--verify-hashes` 대조 및 격리 사본 경북 10교 `--apply` + 30/30 SHA-256 롤백 검증을 완료했으나, 감지된 차이(`한영외고` OCR 잡음 등)가 이미 V6 정제 및 NEIS 엄격 매칭을 거친 기존 운영 `data/` 대비 실질적 품질 향상을 제공하지 않으므로 **운영 `data/`와 `gh-pages`(`dbba25d`)는 불필요하게 변경·재배포하지 않고 기존 기준일(`2026-12-06`)을 유지**하기로 결정하였다.
- **사유**: 실제 변경 감지·재파싱·사본 적용·롤백·정기 워크플로우·배치 체계(`W6-03`)는 모두 실검증을 통과했으나, 무의미한 재배포와 데이터 품질 저하를 방지하라는 승인 조건(원칙 5)을 준수하기 위함.

## DEC-016: 운영 배치 10대 안정화 보완 및 신규 기능 개발 종료·유지보수 전환 (2026-12-07)
- **결정**:
  1. `check_data_updates.bat`·`refresh_data.bat`·`publish_data.bat` 및 `.github/workflows/data-health.yml`에서 `2026` 기본값 하드코딩을 제거해 당해 연도 자동 인식(`AUTO` / `SC_DISCLOSURE_YEAR`) + 사용자 지정 연도 우선 + 차년도(`--probe-next-year`) 공시 확인을 적용하고, 배치 파일 더블클릭 루트 고정(`pushd "%~dp0"`)과 전국 전체 수집(`ALL`) 옵션을 명시하였다.
  2. `scripts/27_refresh.py`에 체크포인트 순환(`--rotate`)과 CI 주간 무상태 슬롯 순환(`--rotate-weekly`, `--limit 40`, 46주 내 1,811교 100% 점검)을 구현하여 동일 학교 반복 점검을 해소하고 주기 진행률(`coveragePct`)을 리포트·출력에 기록하였다.
  3. `scripts/ops_staging.py`를 신설하여 일시별 누적 백업(`backup`, 기존 백업 무삭제), 사본·원본 SHA-256 및 원천별 구분(`neisTimetable=connection_checked_only`, `universityRecommended=out_of_batch_scope`)을 기록하는 `staging_manifest.json`(`write-manifest`), 재수집/재파싱 없는 해시 검증 반영(`publish`), 신규 생성 파일까지 제거해 SHA-256 완전 일치를 보장하는 `rollback`, 관리자 별도 `[Y/N]` 승인 기반 정적 번들 배포·운영 URL 점검(`deploy-bundle`)을 구현하였다.
  4. `data-health.yml`에서 `listForRepo` + `createComment`로 기존 미해결 Issue에 점검 결과를 누적해 중복 Issue 생성을 차단하였으며, 기존 웹 UI·운영 `data/`·`gh-pages`(`dbba25db16e2dee01f5dd237540121263beef344`)를 무변경 유지한 채 신규 기능 개발을 종료하고 유지보수 단계로 전환한다(`W2-01`·`W6-01`은 별도 트랙으로 유지).
- **사유**: 외부 코드 검수에서 지적된 10개 운영 안정성 결함을 해소하고, 무인 덮어쓰기·백업 유실·이슈 도배 없는 장기 운영 유지보수 체계를 확정하기 위함.

## DEC-017: 데이터 기준일 표기를 실제 데이터(2026-12-14)로 동기화 — 테스트 기대값 1건 정정 (2026-12-14)
- **결정**: 화면·보고서에 하드코딩돼 있던 데이터 기준일을 `2026-12-14`로 맞췄다(`js/core/shell.js` 푸터·30초 안내, `index.html`, `guide.html`, `js/engines/report-engine.js` 기본값·베타 고지, `js/app.js` 폴백).
- **테스트 정정**: `tests/test_report_engine.js` `25_beta_notice_and_reference_date_included`의 기대값 `dataReferenceDate`를 `'2026-12-06'` → `'2026-12-14'`로 바꿨다. 12-14 데이터 갱신(고교 `needs_manual` 79→76교, 대학 `unspecified` 74교)으로 `data/stats_summary.json` `generatedAt`이 2026-12-14이 되었는데 화면·보고서만 12-06을 표시하던 불일치를 없애기 위한 것이다. 그 외 기대값·검증 항목은 변경하지 않았다.
- **사유**: `AGENTS.md §5`(테스트 기대값 수정 시 근거 기록) 준수. 데이터 기준일은 사용자가 보고서의 신선도를 판단하는 근거이므로 실제 데이터 날짜와 다르면 안 된다.
