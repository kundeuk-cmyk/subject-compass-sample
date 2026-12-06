# 과목나침반 V2 구현 현황 추적표 (`IMPLEMENTATION_STATUS.md`)

> **최종 갱신일**: 2026-12-06 · **기준 문서**: `INTEGRATED_IMPROVEMENT_PLAN_V2.md` (40개 작업 ID)
> **상태 범례**: `NOT_STARTED` | `IN_PROGRESS` | `IMPLEMENTED` | `VERIFIED` | `BLOCKED`

## 요약 카운터
- 전체 작업: **40건** (Phase 0: 4 · Phase 1: 6 · Phase 2: 7 · Phase 3: 6 · Phase 4: 9 · Phase 5: 5 · Phase 6: 3)
- **`VERIFIED` (수용 기준 충족·검증 완료)**: **37건** (`W0-01`~`W0-04`, `W1-01`~`W1-06`, `W2-02`~`W2-07`, `W3-01`~`W3-06`, `W4-01`~`W4-09`, `W5-01`~`W5-05`, `W6-02`)
- **`IN_PROGRESS` (정량 기준 일부 달성 · 표본 재현율 목표 미달 보류)**: **1건** (`W2-01` — `verified=1,292`·`partial<15=36`·`cov='full'=1,176` / `NEW_HOLDOUT50 P=99.54%·R=89.99%` · `FINAL_INDEPENDENT50 P=96.46%·R=89.33%`로 기준 `97%/93%` 미달)
- **`BLOCKED` (실환경·사용자 승인 대기)**: **2건** (`W6-01` 외부 실사용자 시범운영, `W6-03` 실운영 `--apply`)
- `NOT_STARTED`: **0건**

---

## 작업 ID별 상세 추적표

| ID | Phase | 작업명 | 상태 | 구현 파일 | 검증 명령 | 결과 / 보완·검증 요약 |
|---|---|---|---|---|---|---|
| `W0-01` | Phase 0 | 교육정책 원문 대조 확정 및 `data/policy/` 스키마 구축 | `VERIFIED` | `data/policy/*.json`, `scripts/validate_policy.py` | `python scripts/validate_policy.py` | PASS (공식 원문 조항·산술·소급 적용 검증) |
| `W0-02` | Phase 0 | 과목 공식/서비스 식별자 및 2015↔2022 Crosswalk 확정 | `VERIFIED` | `data/subjects_master.json`, `scripts/build_subjects_master.py`, `scripts/subjectdict.py` | `python scripts/build_subjects_master.py --verify` | PASS (166종, 융합9종, `행성우주과학`, 비과목 분리) |
| `W0-03` | Phase 0 | 6대 독립 사실 상태 및 원문 추적 데이터 계약 확정 | `VERIFIED` | `docs/DATA_SCHEMA_V2.md`, `scripts/validate_data_contract.py` | `python scripts/validate_data_contract.py` | PASS (정상10+경계10+제약5상태) |
| `W0-04` | Phase 0 | 7페이지 정보구조(IA)·URL 라우팅·하위 호환 명세 확정 | `VERIFIED` | `docs/IA_AND_UX_SPEC_V2.md` | 명세 리뷰·계약 대조 | 완료 |
| `W1-01` | Phase 1 | `Cohort.resolve()` 데드코드 수정 (BUG-01) | `VERIFIED` | `js/cohort.js` | `node tests/test_phase1_bugs.js`, `31_verify_cohort_browser.py` | `cohortYear=null` 과목 보존 확인 |
| `W1-02` | Phase 1 | `Condition.isJinro()`·`GROUP_KW` 과학 진로선택 오판정 수정 | `VERIFIED` | `js/conditions.js` | `test_phase1_bugs.js`, `28_verify_phase4.js.py` | 대원외고×서울대 의예 `0/3 부족` 확인 |
| `W1-03` | Phase 1 | `Match` 엔진 2015↔2022 별칭·접두 과매칭 수정 | `VERIFIED` | `js/match.js`, `js/simulate.js` | `test_phase1_bugs.js`, `28_verify_phase4.js.py` | `물리학 실험`≠`물리학`, `물리학Ⅱ`≠`물리학` |
| `W1-04` | Phase 1 | `subjects.json`·학교 데이터 잡음 정제 및 동적 통계 반영 | `VERIFIED` | `scripts/clean_data_v2.py`, `scripts/26_build_data_v4.py`, `data/*` | `python scripts/clean_data_v2.py`, `test_phase1_bugs.js` | V4 재파싱 후 정제 완료(`removed_occ=0, renamed_occ=6458, dict=982`, 선행 숫자/구두점 잡음 0건) |
| `W1-05` | Phase 1 | 기존 검증 스크립트 정정 및 통합 회귀 하네스 구축 | `VERIFIED` | `tests/run_all.py`, `docs/TEST_TRACEABILITY_MATRIX.md`, `scripts/{28,29,31,33,34}` | `python tests/run_all.py` | 100% 추적 매트릭스(`docs/TEST_TRACEABILITY_MATRIX.md`) 및 전 스위트 통합 PASS |
| `W1-06` | Phase 1 | `UNRESOLVED_ITEMS.md`·`PARSE_REPORT.md` Phase 1 동기화 | `VERIFIED` | `UNRESOLVED_ITEMS.md`, `PARSE_REPORT.md` | `python scripts/verify_doc_sync.py` | PASS |
| `W2-01` | Phase 2 | `partial` 품질 감사(TP/FP/FN), 과소추출 복원 및 `verified` 상향 | `IN_PROGRESS` | `scripts/{recover_schools_v2,audit_partial_quality,eval_w2_01_tp_fp_fn}.py`, `build/qa/w2_01_before_after_comparison.md` | `python scripts/eval_w2_01_tp_fp_fn.py`, `audit_partial_quality.py --verify` | **`verified` 1,292·`<15 partial` 36·`cov='full'` 1,176(`sourceCoverageEvidence`) 달성** / `NEW_HOLDOUT50 P=99.54%·R=89.99%` · `FINAL_INDEPENDENT50 P=96.46%·R=89.33%` (미달로 `IN_PROGRESS` 유지) |
| `W2-02` | Phase 2 | 고교 `needs_manual` 123교 재수집·OCR·HWP 표 복원 | `VERIFIED` | `scripts/{enrich_needs_manual,recover_schools_v2,hwp_native,win_ocr}.py`, `build/qa/w2_02_reason_mapping.md` | `python scripts/enrich_needs_manual.py --verify` | **79교(4.36%, ≤90교) · 자동 인식률 95.64%(≥95%) 달성**, 79/79 `reasonCode`·원문·홈페이지 URL 부여, 0건 임의 채움 |
| `W2-03` | Phase 2 | 선택군(`group`·`pickLimit`) 및 확정 학점·원문 행 참조 복원 | `VERIFIED` | `scripts/{curriculum,15_parse_v2,30_build_versions,enrich_groups_and_credits}.py`, `build/qa/w2_03_group_audit_30.md` | `python scripts/enrich_groups_and_credits.py --verify` | **`creditConfirmed` 104,870건**, `pickLimit` 28,579건(`group` 35,067건, `extracted` 855교, 미확인 97,473 `null` 유지) |
| `W2-04` | Phase 2 | 대학 U-07 정제 및 2028 권장과목 신규 확보·`serviceSubjectId` 연계 | `VERIFIED` | `scripts/{clean_universities_v2,apply_univ_expand_v2,33_verify_univ_browser}.py`, `build/qa/w2_04_univ_audit_30.md`, `data/universities.json` | `python scripts/clean_universities_v2.py --verify`, `33_verify_univ_browser.py` | **`unverified` 80교**, `needs_manual` 2교, 총 1,053단위, `serviceSubjectId` 실연계율 **99.85%(3,953/3,959)** · U-07 `broken=0` |
| `W2-05` | Phase 2 | 전국 16개 권역 보완 경로 확장 및 성적 규칙 연계 | `VERIFIED` | `data/remediation.json`, `scripts/35_verify_remediation_links.py` | `python scripts/35_verify_remediation_links.py` | 41/41 URL HTTP 200, 16권역+`gradingRuleId` |
| `W2-06` | Phase 2 | NEIS 시간표(`hisTimetable`) 전국 실수집·엄격 매칭·수도권20 증적 | `VERIFIED` | `scripts/{37_neis_timetable,collect_neis_nationwide}.py`, `js/services/neis-live.js`, `data/neis_summary.json`, `build/qa/{neis_collection_report,w2_06_metro20_evidence}.md` | `python tests/test_neis_timetable.py`, `python tests/test_neis_browser_live.py` | **매핑 1,787/1,811교(모호 0·24교 근거분류)·학급 1,786·시간표 1,785 · 입학년도·학기 엄격일치 45,060건(타 연도 참고 37,736건 분리)** · 수도권20·CORS PASS |
| `W2-07` | Phase 2 | 경량 색인 최적화 및 영구 UUID 무손실 검증 | `VERIFIED` | `scripts/rebuild_indexes_v2.py`, `data/{schools_index,match_index,stats_summary}.json` | `python scripts/rebuild_indexes_v2.py --verify` | UUID 1,811개 불변, `schools_index` 572.2KB, `match_index` 1,290.1KB, `stats_summary` 222B |
| `W3-01` | Phase 3 | 정책 평가 엔진 | `VERIFIED` | `js/engines/policy-engine.js`, `tests/test_policy_engine.js`, `tests/test_engines_nationwide.js` | `node tests/test_policy_engine.js`, `test_engines_nationwide.js` | 단위 36/36 PASS + 전국 1,811교 통합 PASS |
| `W3-02` | Phase 3 | 과목 매칭·비교·역방향 엔진 | `VERIFIED` | `js/engines/match-engine.js`, `tests/test_match_engine.js`, `tests/test_engines_nationwide.js` | `node tests/test_match_engine.js`, `test_engines_nationwide.js` | 단위 47/47 PASS (`sourceCoverageEvidence`·`versions[cy].st` 비편성 방어 포함) + 전국 1,811교 통합 PASS |
| `W3-03` | Phase 3 | 제약조건 기반 동시 수강 가능성·6학기 검증 엔진 | `VERIFIED` | `js/engines/constraint-engine.js`, `tests/{test_constraint_engine.js,test_engines_nationwide.js,test_engine_ui_parity.py}` | `node tests/test_constraint_engine.js`, `test_engines_nationwide.js`, `test_engine_ui_parity.py` | 단위 36/36 (`sourceCoverageEvidence`·`partial` 연도 비단정 방어 포함) + 8대 계열×1,811교(`totalFeasible=2,886`, `totalInfeasible=4,812`, `pickSchools=771`) + Planner·보고서 UI 일치 PASS |
| `W3-04` | Phase 3 | 내신 등급 계산·시뮬레이션 엔진 | `VERIFIED` | `js/engines/grade-engine.js`, `tests/test_grade_engine.js`, `tests/test_engines_nationwide.js` | `node tests/test_grade_engine.js`, `test_engines_nationwide.js` | 단위 25/25 PASS + 전국 실데이터 통합 PASS |
| `W3-05` | Phase 3 | 보완 경로 분석 엔진 | `VERIFIED` | `js/engines/remediation-engine.js`, `tests/test_remediation_engine.js`, `tests/test_engines_nationwide.js` | `node tests/test_remediation_engine.js`, `test_engines_nationwide.js` | 단위 20/20 PASS + 전국 16권역 통합 PASS |
| `W3-06` | Phase 3 | 비LLM 결정적 상담 보고서 생성 엔진 | `VERIFIED` | `js/engines/report-engine.js`, `tests/test_report_engine.js`, `tests/test_engines_nationwide.js` | `node tests/test_report_engine.js`, `test_engines_nationwide.js` | 단위 26/26 PASS (`V2.0 Beta`·기준일·원문확인 안내 포함) + 전국 실데이터 원문/정합성 PASS |
| `W4-01` | Phase 4 | Impeccable 디자인 시스템 · 공통 셸 · 코어 · 세션 저장 | `VERIFIED` | `css/*.css`, `js/core/*.js`, `js/services/*.js` | `python tests/test_ui_exhaustive_browser.py` | 북마크·최근조회·이름변경·단축URL·데이터 초기화(`<dialog>`)·세션 저장 PASS |
| `W4-02` | Phase 4 | 페이지 1: 홈 | `VERIFIED` | `index.html`, `js/pages/home.js` | `python tests/test_ui_exhaustive_browser.py` | 초성검색·최근조회 카드·4해상도 시각 QA PASS |
| `W4-03` | Phase 4 | 페이지 2: 고교 탐색 | `VERIFIED` | `schools.html`, `js/pages/schools.js` | `python tests/test_ui_exhaustive_browser.py` | 3단 드릴다운·3교 비교·연도Diff·북마크·PDF 업로드·단축URL PASS |
| `W4-04` | Phase 4 | 페이지 3: 대학·전공 탐색 | `VERIFIED` | `universities.html`, `js/pages/universities.js` | `python tests/test_ui_exhaustive_browser.py` | 북마크·모집단위 초성필터·8대 계열 로드맵·역방향 기본 정렬(`region_name`) PASS |
| `W4-05` | Phase 4 | 페이지 4: 진학 설계 | `VERIFIED` | `planner.html`, `js/pages/planner.js` | `python tests/test_ui_exhaustive_browser.py` | CSP 5상태·6학기 보드·단축URL(`shortId`≤150자)·Web Share PASS |
| `W4-06` | Phase 4 | 페이지 5: 내신 시뮬레이션 | `VERIFIED` | `grades.html`, `js/pages/grades.js` | `python tests/test_ui_exhaustive_browser.py` | 5/9등급·`n<=5` 규칙·가로정렬·4해상도 QA PASS |
| `W4-07` | Phase 4 | 페이지 6: 나의 계획 | `VERIFIED` | `my-plan.html`, `js/pages/my-plan.js` | `python tests/test_ui_exhaustive_browser.py` | `canonical` 추가·시나리오 이름변경·보고서 섹션 토글·전체 초기화(`<dialog>`) PASS |
| `W4-08` | Phase 4 | 페이지 7: 입시 가이드 | `VERIFIED` | `guide.html`, `js/pages/guide.js`, `data/changelog.json` | `python tests/test_ui_exhaustive_browser.py` | `dataKey` 세션 입력/테스트·프라이버시 문구 정정·정책표/오류제보 PASS |
| `W4-09` | Phase 4 | 데스크톱·모바일 7페이지 통합 폴리싱 및 4해상도 시각 QA | `VERIFIED` | `tests/test_ui_exhaustive_browser.py`, `build/shots/v2_qa/*.png` | `python tests/test_ui_exhaustive_browser.py` | 54/54 전수 인터랙션 + 1280/1440/360/390px 시각 검수 PASS |
| `W5-01` | Phase 5 | CI/Health 워크플로우 및 승인 기반 운영 매뉴얼 | `VERIFIED` | `.github/workflows/{ci-verify,data-health}.yml`, `docs/OPS_RUNBOOK.md`, `tests/test_workflows_ci.py` | `python tests/test_workflows_ci.py` | YAML 구조·이슈 본문 생성·스크립트 호출 모의검증 PASS |
| `W5-02` | Phase 5 | SEO 정적 자산 (`sitemap.xml`, `robots.txt`, 메타·JSON-LD·보안서버) | `VERIFIED` | `scripts/{38_build_seo,safe_static_server}.py`, `tests/test_safe_server.py`, `sitemap.xml`, `robots.txt` | `python scripts/38_build_seo.py --verify`, `python tests/test_safe_server.py` | 7페이지 `canonical`·JSON-LD 파싱·XML sitemap·동적 `lastmod` 검증 + 민감경로 `.env`/`build/` HTTP 403 차단 PASS |
| `W5-03` | Phase 5 | 실제 `axe-core` 접근성 · 크로스브라우저 인쇄 · 실 TTI 성능(3G Fast) | `VERIFIED` | `tests/{test_a11y_axe,test_print_crossbrowser,test_perf_3g}.py`, `scripts/capture_inspection_pack.py` | `python tests/{test_a11y_axe,test_print_crossbrowser,test_perf_3g}.py` | `axe-core` 14/14, 3브라우저 인쇄+PDF(252KB)+18장 검수 스크린샷, **`index.html` 3G Fast TTI 651ms (`<=1500ms`)** PASS |
| `W5-04` | Phase 5 | 선택적 LLM 브리핑(S3) Mock 검증 | `VERIFIED` | `js/services/ai-briefing.js`, `tests/test_ai_mock.js` | `node tests/test_ai_mock.js` | Mock 12종·키 전송 범위 안내·메모/URL 비유출 검증 PASS |
| `W5-05` | Phase 5 | 공식 원문 정합성 감사 및 전체 문서 동기화 | `VERIFIED` | `scripts/verify_doc_sync.py`, `README.md`, `TEST_EVIDENCE.md`, `DECISION_LOG.md` | `python scripts/verify_doc_sync.py` | V1 모순 제거, 동적 과목수 검증, 0 금지어휘 PASS |
| `W6-01` | Phase 6 | 로컬 4대 페르소나 E2E 검증 (외부 실사용자 시범운영 승인 대기) | `BLOCKED` | `docs/PILOT_PROTOCOL.md`, `docs/LOCAL_VERIFICATION_REPORT.md`, `tests/test_e2e_4personas.py` | `python tests/test_e2e_4personas.py` | **로컬 E2E 5/5 흐름 PASS** / **외부 실사용자 시범운영 승인 대기 `BLOCKED`** |
| `W6-02` | Phase 6 | V2.0 Beta GitHub Pages 공개 배포 및 운영 라이브 16개 기능 검증 | `VERIFIED` | `scripts/{build_pages_dist,verify_live_v2_beta,36_verify_live}.py`, `gh-pages` (`dbba25db16e2dee01f5dd237540121263beef344`) | `python scripts/verify_live_v2_beta.py --url https://kundeuk-cmyk.github.io/subject-compass-sample/` | **운영 URL 16/16 전 항목 PASS (`LIVE_16_VERIFY_PROD_OK`), 공개 정적 자산 80파일 분리 배포·민감파일 404 차단·V1 롤백 태그(`v1-pre-v2-beta`) 확보** |
| `W6-03` | Phase 6 | 연간 갱신 배치 dry-run·롤백 리허설 (실 `--apply` 승인 대기) | `BLOCKED` | `scripts/rehearse_refresh.py`, `docs/OPS_RUNBOOK.md` | `python scripts/rehearse_refresh.py` | **사본 리허설·롤백 PASS** / **실운영 `--apply` 승인 대기 `BLOCKED`** |
