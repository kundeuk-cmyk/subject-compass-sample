# TEST_TRACEABILITY_MATRIX — V2 작업별 자동 검증·수용 테스트 추적 매트릭스

> **기준일**: 2026-12-06 · **원칙**: 모든 핵심 작업 ID(`W0-01`~`W6-03`)와 실행 검증 스크립트(`tests/`, `scripts/`)를 1:1로 연결하고 실측 결과를 추적한다.

---

## 1. Phase별 작업 ID · 검증 스크립트 · 판정 추적표

| Work ID | 작업 영역 | 검증 스크립트 / 명령 | 핵심 불변량 · 수용 검증 내용 | 현재 판정 |
|---|---|---|---|---|
| `W0-01`~`W0-04` | 정책 원문·사전(`subjects_master`, `curriculum_rules`, `grading_rules`, `remediation`) | `python scripts/validate_policy.py`<br>`python scripts/build_subjects_master.py --verify`<br>`python scripts/validate_data_contract.py` | 2026.1 소급 적용, 국·수·영 81학점+T>174 상한, 5명이하 기재규칙, 공식 과목 166건·비표준 노이즈 0건, 스키마 무결성 | `VERIFIED` |
| `W1-01`~`W1-04` | `BUG-01~06` 수정·파서 정제 | `node tests/test_phase1_bugs.js`<br>`python scripts/clean_data_v2.py` | `cohortYear=null` 200교 과목 보존(BUG-01), 대원외고×서울대 의예 `0/3`(BUG-02), 물리학/물리학Ⅱ 분리(BUG-03), 행성우주과학 정정 | `VERIFIED` |
| `W1-05` | 테스트 추적 매트릭스 및 게이트 | `python tests/run_all.py` | 전수 테스트 실행(단위·전국·UI 일치·접근성·A4인쇄·3G성능·E2E) 누락 0건 | `VERIFIED` |
| `W2-01` | 고교 과목 추출 복원 및 정밀도·재현율 검증 | `python scripts/audit_partial_quality.py --verify`<br>`python scripts/eval_w2_01_tp_fp_fn.py` | `verified` 1,292교 / `<15과목 partial` 36교 / `coverageScope=full` 1,176교(`sourceCoverageEvidence`) 분리. **`NEW_HOLDOUT50` P=99.54%·R=89.99%, `FINAL_INDEPENDENT50` P=96.46%·R=89.33%(목표 97%/93% 미달)** | `IN_PROGRESS` |
| `W2-02` | 수동 확인(`needs_manual`) 분류·복원 | `python scripts/enrich_needs_manual.py --verify` | `needs_manual` 79교(<=90 목표 충족), 사유코드 4종 전수 분류 | `VERIFIED` |
| `W2-03` | 선택군(`pickLimit`) 및 학점(`credit`) 추출 | `python scripts/enrich_groups_and_credits.py --verify` | 126,052 과목 레코드 중 학점 확정 104,870건 · `pickLimit` 28,579건(`group` 35,067건, `extracted` 855교) | `VERIFIED` |
| `W2-04` | 대학 원문 정규화 · `serviceSubjectId` 연계 · 로드맵 | `python scripts/clean_universities_v2.py --verify` | 206개 대학 · 1,053개 모집단위 · broken=0 · `serviceSubjectId` 연계율 **99.85%(3,953/3,959)** · 8대 전공 로드맵 | `VERIFIED` |
| `W2-05` | 8대 전공 계열 동시 수강 로드맵 데이터 | `python scripts/clean_universities_v2.py --verify` | 8대 계열별 핵심·권장 빈도 및 표본 모집단위 실데이터 생성 | `VERIFIED` |
| `W2-06` | NEIS 시간표(`hisTimetable`) 전국 실수집·엄격 매칭·수도권20 | `python tests/test_neis_timetable.py`<br>`python tests/test_neis_browser_live.py` | 매핑 **1,787/1,811(모호 0·24교 근거분류)** · 학급 **1,786** · 시간표 **1,785** · 엄격일치 **45,060건**(타 연도 참고 37,736) · 수도권20·P0 회귀·CORS PASS | `VERIFIED` |
| `W2-07` | 경량 색인 · 영구 UUID 보존 · stats_summary | `python scripts/rebuild_indexes_v2.py --verify` | 1,811개 영구 UUID 보존, `schools_index` 572.2KB, `match_index` 1,290.1KB, `stats_summary` 222B | `VERIFIED` |
| `W3-01`~`W3-06` | 6대 엔진 구현·전국 8계열 검증·UI 일치성 | `node tests/test_policy_engine.js` · `test_match_engine.js` · `test_constraint_engine.js` · `test_grade_engine.js` · `test_remediation_engine.js` · `test_report_engine.js`<br>`node tests/test_engines_nationwide.js`<br>`python tests/test_engine_ui_parity.py` | 단위 186케이스 통과 + 8대 계열×1,811교(`feasible` 2,937건 / `infeasible` 4,759건 / `pickLimit` 738교) + Planner·상담보고서 UI 100% 일치 · 금지어 0건 | `VERIFIED` |
| `W4-01`~`W4-08` | 7개 독립 페이지 IA · 로컬 PDF · 역방향 · AI Mock · 브라우저 기능 | `node tests/test_ai_mock.js`<br>`python tests/test_v2_pages_browser.py`<br>`python tests/test_ui_exhaustive_browser.py`<br>`python scripts/28_verify_phase4.js.py` (`29/31/33/34`) | 7페이지 무손실 URL, 기본 지역·이름 정렬, 세션 API 키 경계, 상담 메모 URL/LLM 비유출, 135+ 브라우저·계약 검증 통과 | `VERIFIED` |
| `W5-01`~`W5-02` | 접근성(axe-core)·라이트 테마·크로스브라우저 인쇄 | `python tests/test_a11y_axe.py`<br>`python tests/test_print_crossbrowser.py` | 7페이지 axe-core critical/serious 0건 · 데스크톱/모바일/인쇄 A4 레이아웃 깨짐 0건 | `VERIFIED` |
| `W5-03` | 3G Fast 성능 최적화 (`index.html` TTI `<=1500ms`) | `python tests/test_perf_3g.py` | `stats_summary.json` preload + 검색 색인 지연 + `media="print"` 적용 → **`index.html` TTI 651ms (`<=1500ms`)** | `VERIFIED` |
| `W5-04`~`W5-05` | SEO 메타 · CI 워크플로 · 문서 정합성 | `python scripts/38_build_seo.py --verify`<br>`python tests/test_workflows_ci.py`<br>`python scripts/verify_doc_sync.py` | sitemap/robots/JSON-LD, GitHub Actions CI, 문서 실측 일치 및 HTML 금지어 0건 | `VERIFIED` |
| `W5-06` | 4대 페르소나 E2E + 시각 검수 패키지 | `python tests/test_e2e_4personas.py`<br>`python scripts/capture_inspection_pack.py` | 중학생·고1·수험생·진학담당교사 4페르소나 E2E 통과 + 9화면×2해상도(18 PNG) 및 A4 PDF 생성 | `VERIFIED` |
| `W6-01`~`W6-03` | 실사용자 시범운영·운영 데이터(`--apply`)·라이브 배포 | `python scripts/rehearse_refresh.py` (로컬 리허설만)<br>`python scripts/36_verify_live.py --local` | 승인 경계(`AGENTS.md §3`)에 따라 운영 반영·실사용자 시범운영·라이브 배포 미실행 | `BLOCKED` |

---

## 2. `tests/run_all.py` 통합 실행 목록

1. **데이터·정책·계약 검증(Python)**: `validate_policy.py`, `build_subjects_master.py --verify`, `validate_data_contract.py`, `audit_partial_quality.py --verify`, `enrich_needs_manual.py --verify`, `enrich_groups_and_credits.py --verify`, `clean_universities_v2.py --verify`, `test_neis_timetable.py`, `rebuild_indexes_v2.py --verify`, `38_build_seo.py --verify`, `verify_doc_sync.py`, `test_workflows_ci.py`, `rehearse_refresh.py`
2. **엔진·계약·전국 검증(Node.js)**: `test_phase1_bugs.js`, `test_policy_engine.js`, `test_match_engine.js`, `test_constraint_engine.js`, `test_grade_engine.js`, `test_remediation_engine.js`, `test_report_engine.js`, `test_ai_mock.js`, `test_engines_nationwide.js`
3. **브라우저·성능·접근성·E2E(Playwright)**: `28_verify_phase4.js.py`, `29_verify_phase4_browser.py`, `31_verify_cohort_browser.py`, `33_verify_univ_browser.py`, `34_verify_guide_browser.py`, `test_engine_ui_parity.py`, `test_neis_browser_live.py`, `test_v2_pages_browser.py`, `test_ui_exhaustive_browser.py`, `test_a11y_axe.py`, `test_print_crossbrowser.py`, `test_perf_3g.py`, `test_e2e_4personas.py`, `36_verify_live.py --local`
