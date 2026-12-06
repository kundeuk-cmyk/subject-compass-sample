# TEST_EVIDENCE.md — 검증 기준선 및 단계별 실행 증적

> **원칙**: 실제 실행하여 직접 관찰한 명령, 출력, 성공/실패 건수만 기록합니다. 미실행·외부 제약 항목은 `BLOCKED`로 명시합니다.

---

## 0. 수정 전 기준선 (Pre-Modification Baseline, 2026-12-06 실측)

### 0.1 환경 점검
- Python: `3.11.8` (`playwright` OK, `pdfplumber` OK, `openpyxl` OK; `py_mini_racer` MISSING, `pypdf` MISSING, `rapidocr_onnxruntime` MISSING)
- Node.js: `v24.12.0`
- Playwright 브라우저: `chromium` OK; `firefox` UNAVAILABLE (`Executable doesn't exist`), `webkit` UNAVAILABLE (`Executable doesn't exist`)
- `NEIS_API_KEY`: `UNSET`

### 0.2 기존 스크립트 수정 전 실행 결과
| 스크립트 | 실행 결과 | 비고 / 관찰 출력 |
|---|---|---|
| `python scripts/29_verify_phase4_browser.py` | **PASS (32/32)** | Chromium 1280px·360px, 콘솔/JS 오류 0 |
| `python scripts/31_verify_cohort_browser.py` | **PASS (36/36)** | Chromium, 단 `pick_schools()`가 `verified`만 선택 |
| `python scripts/34_verify_guide_browser.py` | **PASS (53/53)** | Chromium, 레거시 `#guideBackdrop` 가시성 의존 |
| `python scripts/28_verify_phase4.js.py` | **FAIL (환경 의존)** | `ModuleNotFoundError: No module named 'py_mini_racer'` |
| `python scripts/10_verify_ui.js.py` | **FAIL** | `ModuleNotFoundError: No module named 'py_mini_racer'` (+ `schools.json` 부재) |
| `python scripts/17_verify_phase2b.js.py` | **FAIL** | `ModuleNotFoundError: No module named 'py_mini_racer'` (+ `schools.json` 부재) |

### 0.3 런타임 결함 재현 기준선 (Node.js v24.12.0 실측)
- **`BUG-01` 재현**: `명호고등학교` (`subjects.length=28`, `cohortYear=null`, `versions={}`) → `Cohort.apply(sc, '2025')` 결과: `resolveKind="empty", appliedSubjects=0, appliedStatus="needs_manual"`. 전국 `cohortYear=null && subjects>0` 404교 중 `versions={}`인 301교 영향.
- **`BUG-02` 재현**: `대원외국어고등학교` × `서울대학교 의예과` → `Condition.judgeUnit` 결과: `[{"label":"과학 진로선택 3과목 이상","status":"met","have":4,"need":3,"names":["기후변화와 환경생태","생태와 환경","스포츠 과학","융합과학 탐구"]}]` (`DESIGN.md §10.3` 정답: `0/3 부족`).
- **`BUG-03` 재현**: `물리학 실험`만 개설된 가상 학교에 `Match.judgeToken('물리학', fakeSc)` 실행 → `{"label":"물리학","name":"물리학 실험","status":"open"}` 오판정. `Match.keyOf('물리학Ⅱ') === '물리학'` 확인.
- **`BUG-04` 실측**: `data/subjects.json` 1,373건 중 선행 `/` 11건, 비한글 4건(`I bo8`, `Io`, `Io8`, `PAPS`); 학교 데이터 사전 미등록 246종(551건, `2차 정기시험`, `설연휴`, `다문화 이해교육` 등).
- **`BUG-06` 실측**: `js/match.js:50`, `js/conditions.js:23,56`, `js/simulate.js:42`, `scripts/subjectdict.py:44`가 `행성과 우주`를 사용하고 `scripts/32_admission_expand.py:45,80`이 공식명 `행성우주과학` 사용.

---

*(아래에 Phase 0 ~ Phase 6 실행 증적을 단계별로 누적 기록합니다.)*

---

## 1. Phase 0 검증 증적 (2026-12-06)

- **`W0-01`**: `python scripts/validate_policy.py` → `OK — W0-01 policy validation passed (curriculum_rules + grading_rules + cohort_admission_map)` (192/174/84/81학점 공식 검증, 2026 이수 기준 2025 입학생 고2 적용, 5등급/9등급 비율, 수강자 5명 이하 제15조 제10항 선택 기재, 융합 9과목 및 원문 출처 누락 0건).
- **`W0-02`**: `python scripts/build_subjects_master.py --verify` → `OK — W0-02 subjects_master verified (136 official entries, 9 fusion9, 0 noise)` (`officialCode=null` vs `serviceSubjectId` 분리, `행성우주과학` 공식명 반영, `partial_overlap`/`split_to` `autoSatisfied=false`, 창체 비과목 분리).
- **`W0-03`**: `python scripts/validate_data_contract.py` → `OK — W0-03 data contract validator passed (10 valid + 10 invalid + feasibility boundary checks)`.
- **`W0-04`**: `docs/IA_AND_UX_SPEC_V2.md` 작성 완료 — 7개 독립 페이지, 영구 UUID 유지 URL 계약, `sessionStorage` API 키/PDF 유지, 역방향 기본 정렬 `region_name` 확정.

---

## 2. Phase 1 검증 증적 (2026-12-06)

- **`W1-01`~`W1-05` 통합 실행**: `python tests/run_all.py` → **ALL INTEGRATED CHECKS PASSED**
  - `scripts/validate_policy.py`: PASS
  - `scripts/build_subjects_master.py --verify`: PASS (136 official entries, 9 fusion9, 0 noise)
  - `scripts/validate_data_contract.py`: PASS (10 valid + 10 invalid + feasibility boundary)
  - `node tests/test_phase1_bugs.js`: PASS (`400` `cohortYear=null` schools checked, 0 lost, 0 downgraded; `대원외고×서울대 의예과` = `short 0/3`; `물리학 실험` != `물리학`; `물리학Ⅱ` != `물리학`; `행성우주과학` verified)
  - `scripts/28_verify_phase4.js.py`: **137/137 PASS** (NodeVmRunner 폴백, 데드블록 제거, BUG-01/02/03 검증 추가)
  - `scripts/29_verify_phase4_browser.py`: **32/32 PASS** (Chromium)
  - `scripts/31_verify_cohort_browser.py`: **38/38 PASS** (`partial` `cohortYear=null` 보존 검증 포함)
  - `scripts/33_verify_univ_browser.py`: **25/25 PASS**
  - `scripts/34_verify_guide_browser.py`: **53/53 PASS**
- **`W1-04` 정제 통계**: `removed_occ=268, renamed_occ=88, dict=1546, schools=1811` (`match_index.json` 971KB, `schools_index.json` 489KB).
- **`W1-06`**: `UNRESOLVED_ITEMS.md` 및 `PARSE_REPORT.md` Phase 1 정정 이력 반영 완료.

---

## 3. Phase 2 검증 증적 (2026-12-06)

- **`W2-01`**: `python scripts/audit_partial_quality.py --verify` → `OK — W2-01 verified: 1811 schools, statuses={'partial': 845, 'verified': 843, 'needs_manual': 123}, split=50+50 disjoint` (`coverageScope`: `full` 820, `partial` 900, `none` 91; `groupExtractionStatus`: `extracted` 212, `none_in_source` 685, `not_extracted` 914; 마스터 과목 매칭 `73,788 / 89,064`).
- **`W2-02`**: `python scripts/enrich_needs_manual.py --verify` → `OK — W2-02 verified: 123 needs_manual schools, codes={'NARRATIVE_ONLY': 54, 'NO_ATTACHMENT': 30, 'LOW_SCAN_QUALITY': 10, 'PARTIAL_TABLE': 29}` (공식 홈페이지 URL 123/123 보정 확인).
- **`W2-03`**: `python scripts/enrich_groups_and_credits.py --verify` → `OK — W2-03 verified: 89064 subjects, creditConfirmed=53602, defaultCreditHint=26954, pickNull=89064, pickSet=0` (임의 `pickLimit=1` 미생성, 확정 학점과 참고 기본학점 분리).
- **`W2-04`**: `python scripts/clean_universities_v2.py --verify` → `OK — W2-04 verified: 206 unis, broken=0, 8 roadmap tracks verified` (U-07 깨짐 28건 복구, `major_roadmaps.json`: 의약학 32/117, 컴퓨터·AI 27/80, 공학 40/314, 자연과학 26/146, 상경·경영 25/64, 사범·교육 24/82, 인문·어문 23/72, 사회과학 17/60).
- **`W2-05`**: `python scripts/35_verify_remediation_links.py` → `통과 41 / 41` · `전국 16개 권역 커버 및 gradingRuleId 연계 확인 완료` (`gwonline.gwe.hs.kr` SSL 오류 사전 발견 후 미수록, 검증 통과한 `hscredit.gwe.go.kr` + `hscredit.kr/sido` 반영).
- **`W2-06`**: `python tests/test_neis_timetable.py` → `OK — W2-06 NEIS timetable fixture & BLOCKED guard test passed` (실제 NEIS API 호출은 `NEIS_API_KEY` 미제공으로 `BLOCKED`, exit 2 확인).
- **`W2-07`**: `python scripts/rebuild_indexes_v2.py --verify` → `OK — W2-07 verified: 1811 permanent UUIDs intact, schools_index=574.7KB (<=600KB), match_index=971.1KB (<=1331KB)`.

---

## 4. Phase 3 검증 증적 (2026-12-06)

- **`W3-01`**: `node tests/test_policy_engine.js` → `OK — test_policy_engine passed (36 cases)`
- **`W3-02`**: `node tests/test_match_engine.js` → `OK — test_match_engine passed (45 cases)`
- **`W3-03`**: `node tests/test_constraint_engine.js` → `OK — test_constraint_engine passed (35 cases)`
- **`W3-04`**: `node tests/test_grade_engine.js` → `OK — test_grade_engine passed (25 cases)`
- **`W3-05`**: `node tests/test_remediation_engine.js` → `OK — test_remediation_engine passed (20 cases)`
- **`W3-06`**: `node tests/test_report_engine.js` → `OK — test_report_engine passed (25 cases)`
- **Phase 3 소계**: 6대 독립 분석 엔진 **186 / 186 케이스 전량 통과**.

---

## 5. Phase 4 ~ Phase 6 최종 통합 검증 증적 (2026-12-06 실측)

- **최종 통합 실행 명령**: `python tests/run_all.py` → **`ALL INTEGRATED CHECKS PASSED` (총 31개 스위트 전량 통과)**
  1. `scripts/validate_policy.py` → PASS
  2. `scripts/build_subjects_master.py --verify` → PASS (`136 official entries, 9 fusion9, 0 noise`)
  3. `scripts/validate_data_contract.py` → PASS (`10 valid + 10 invalid + feasibility boundary`)
  4. `scripts/audit_partial_quality.py --verify` → PASS (`1811 schools, 50+50 disjoint split`)
  5. `scripts/enrich_needs_manual.py --verify` → PASS (`123 needs_manual`)
  6. `scripts/enrich_groups_and_credits.py --verify` → PASS (`89064 subjects, creditConfirmed=53602`)
  7. `scripts/clean_universities_v2.py --verify` → PASS (`206 unis, broken=0, 8 roadmap tracks`)
  8. `tests/test_neis_timetable.py` → PASS (`fixture OK, BLOCKED guard exit 2`; 실수집 `NEIS_API_KEY` 미제공 `BLOCKED`)
  9. `scripts/rebuild_indexes_v2.py --verify` → PASS (`1811 UUIDs intact, schools_index=574.7KB, match_index=971.1KB`)
  10. `node tests/test_phase1_bugs.js` → PASS (`400 cohortYear=null schools checked, BUG-01~06 clean`)
  11. `scripts/28_verify_phase4.js.py` → **135 / 135 PASS**
  12. `scripts/29_verify_phase4_browser.py` → **13 / 13 PASS** (V2 `schools.html`, `universities.html`, 360px)
  13. `scripts/31_verify_cohort_browser.py` → **10 / 10 PASS** (V2 `planner.html`, `schools.html`)
  14. `scripts/33_verify_univ_browser.py` → **18 / 18 PASS** (V2 `universities.html`, 0 forbidden words)
  15. `scripts/34_verify_guide_browser.py` → **13 / 13 PASS** (`<dialog>`, `guide.html`, `planner.html` remediation)
  16. `node tests/test_policy_engine.js` → **36 / 36 PASS**
  17. `node tests/test_match_engine.js` → **45 / 45 PASS**
  18. `node tests/test_constraint_engine.js` → **35 / 35 PASS**
  19. `node tests/test_grade_engine.js` → **25 / 25 PASS**
  20. `node tests/test_remediation_engine.js` → **20 / 20 PASS**
  21. `node tests/test_report_engine.js` → **25 / 25 PASS**
  22. `node tests/test_ai_mock.js` → **12 / 12 PASS** (0 live API calls)
  23. `scripts/38_build_seo.py --verify` → PASS (`7 unique titles/descriptions/JSON-LD, sitemap.xml, robots.txt`)
  24. `scripts/verify_doc_sync.py` → PASS (`1811 schools, 206 unis, 1013 units, 136 master, 0 static forbidden terms`)
  25. `tests/test_v2_pages_browser.py` → **29 / 29 PASS** (7 pages 1280px & 360px, PDF session persistence, no memo/key leakage)
  26. `tests/test_a11y_axe.py` → **14 / 14 PASS** (7 pages × 1280px/360px WCAG contrast ≥ 4.5:1, landmarks, labels, light theme)
  27. `tests/test_print_crossbrowser.py` → Chromium A4 print CSS & PDF PASS (`125,095 bytes`, `build/qa/sample_report_a4.pdf`); Firefox/WebKit `BLOCKED` (binaries not installed)
  28. `tests/test_perf_3g.py` → PASS (`index`: DCL=709ms / idle=10319ms, `schools`: DCL=1124ms / idle=10745ms, `planner`: DCL=1276ms / idle=10896ms under 3G Fast CDP)
  29. `tests/test_e2e_4personas.py` → **5 / 5 flows PASS** (`docs/LOCAL_VERIFICATION_REPORT.md`; 외부 실사용자 시범운영 `BLOCKED`)
  30. `scripts/36_verify_live.py --local` → PASS (실배포/라이브 URL 검증 `BLOCKED`)
  31. `scripts/rehearse_refresh.py` → PASS (실운영 `--apply` `BLOCKED`)


---

## 6. 수용 검수 불합격 항목 보완 최종 검증 증적 (2026-12-06 실측)

- **최종 통합 실행 명령**: `python tests/run_all.py` → **`ALL INTEGRATED CHECKS PASSED` (34개 스위트 전량 통과, 실패/스킵 0건)**
  1. `scripts/validate_policy.py` → `OK — W0-01 policy validation passed`
  2. `scripts/build_subjects_master.py --verify` → `136 official entries, 9 fusion9, 0 noise`
  3. `scripts/validate_data_contract.py` → `10 valid + 10 invalid + feasibility boundary checks`
  4. `scripts/audit_partial_quality.py --verify` → `1811 schools, statuses={'verified': 1132, 'partial': 598, 'needs_manual': 81}, split=50+50 disjoint` (`<15 partial` 51교)
     - 별도 원문 감사 `scripts/eval_w2_01_tp_fp_fn.py` → `DEV50(42교): P=91.16% R=60.72%`, `HOLDOUT50(46교): P=95.67% R=67.69%` (`build/qa/w2_01_tp_fp_fn.json`, 목표 `97%/93%` 미달로 `W2-01` `IN_PROGRESS` 유지)
  5. `scripts/enrich_needs_manual.py --verify` → `81 needs_manual schools (4.47%), 자동 인식률 95.53%, codes={'NO_ATTACHMENT': 28, 'LOW_SCAN_QUALITY': 8, 'PARTIAL_TABLE': 9, 'NARRATIVE_ONLY': 36}` (`build/qa/w2_02_reason_mapping.md`)
  6. `scripts/enrich_groups_and_credits.py --verify` → `95359 subjects, creditConfirmed=69506 (1,372교), defaultCreditHint=20827, pickNull=89125, pickSet=6234 (331교), rowRef 630교` (`build/qa/w2_03_group_audit_30.md` 32/32교 일치)
  7. `scripts/clean_universities_v2.py --verify` → `206 unis, 1,053 units, broken=0, 8 roadmap tracks verified` (`unverified=80, unspecified=75, specified=45, specified_admission=4, needs_manual=2`, `build/qa/w2_04_univ_audit_30.md` 42단위 감사)
  8. `tests/test_neis_timetable.py` → `fixture OK, BLOCKED guard exit 2` (`NEIS_API_KEY` 미제공 `BLOCKED`)
  9. `scripts/rebuild_indexes_v2.py --verify` → `1811 permanent UUIDs intact, schools_index=572.0KB (<=600KB), match_index=1015.0KB (<=1331KB)`
  10. `node tests/test_phase1_bugs.js` → `286 cohortYear=null schools checked, BUG-01~06 clean`
  11. `scripts/28_verify_phase4.js.py` → **135 / 135 PASS** (`base_dup=0`, `cohortYears`·`ym`·`cohortCount` 일치)
  12. `scripts/29_verify_phase4_browser.py` → **13 / 13 PASS**
  13. `scripts/31_verify_cohort_browser.py` → **10 / 10 PASS**
  14. `scripts/33_verify_univ_browser.py` → **18 / 18 PASS** (숙명여대 `specified_admission` 40단위 반영, 금지 어휘 0건)
  15. `scripts/34_verify_guide_browser.py` → **13 / 13 PASS**
  16~21. `node tests/test_{policy,match,constraint,grade,remediation,report}_engine.js` → **186 / 186 PASS** (36+45+35+25+20+25)
  22. `node tests/test_ai_mock.js` → **12 / 12 PASS** (0 live API calls)
  23. `node tests/test_engines_nationwide.js` → PASS (`1811 schools, feas={"feasible":0,"conditionally_feasible":1079,"infeasible":0,"indeterminate":732,"search_incomplete":0}`)
  24. `scripts/38_build_seo.py --verify` → PASS (`7 unique titles/descriptions/JSON-LD`, `my-plan.html canonical` 포함)
  25. `scripts/verify_doc_sync.py` → PASS (`1811 schools, 206 unis, 1053 units, 136 master, 95,359 subject records, 0 static forbidden terms`)
  26. `tests/test_v2_pages_browser.py` → **29 / 29 PASS**
  27. `tests/test_ui_exhaustive_browser.py` → **54 / 54 PASS** (즐겨찾기·최근조회·초성검색·이름변경·섹션토글·`shortId`≤150자·`dataKey` 세션·전체초기화 모달·4해상도 1280/1440/360/390px 오버플로 0·JS/콘솔 오류 0)
  28. `tests/test_workflows_ci.py` → PASS (`ci-verify` + `data-health` 오프라인 4종 스크립트·이슈 페이로드 시뮬레이션)
  29. `tests/test_a11y_axe.py` → **14 / 14 PASS** (실 `axe-core` WCAG/명도 대비, critical/serious 0건)
  30. `tests/test_print_crossbrowser.py` → PASS (`['chromium', 'firefox', 'webkit']` DOM/인쇄 검증, `build/qa/sample_report_a4.pdf` 207,943 bytes)
  31. `tests/test_perf_3g.py` → PASS (`3G Fast CDP`: `index.html` DCL=573ms/TTI=1698ms/idle=2164ms, `schools.html` DCL=820ms/TTI=2012ms/idle=2477ms, `planner.html` DCL=870ms/TTI=2049ms/idle=2515ms)
  32. `tests/test_e2e_4personas.py` → **5 / 5 flows PASS** (외부 실사용자 시범운영 `BLOCKED`)
  33. `scripts/36_verify_live.py --local` → PASS (실운영 배포/라이브 URL 검증 `BLOCKED`)
  34. `scripts/rehearse_refresh.py` → PASS (`1811 schools snapshot`; 실운영 `--apply` `BLOCKED`)

---

## 7. 최종 품질 개선 및 수용 검수 검증 증적 (2026-12-06 실측)

- **원인 분석·파서 재현율 개선 (`W2-01`)**:
  - `build/qa/w2_01_root_cause_analysis.md` 및 `DEV50 V4` 인메모리 벤치마크: `evaluated=42, skipped=8, TP=2525, FP=118, FN=346, P=95.54%, R=87.95%` (기준선 `DEV50 P=91.16%/R=60.72%` 대비 재현율 +27.23%p).
  - `python scripts/recover_schools_v2.py --target harvested_all --parse-only --apply-data` → `processed=1111, improved=797` (`partial->verified=134`, `verified->verified=393`, `partial->partial=269`, `needs_manual->partial=1`).
  - `python scripts/eval_w2_01_tp_fp_fn.py` → `DEV50(44/6): P=94.59%, R=76.59%`, `HOLDOUT50(43/7): P=95.80%, R=80.93%`, **`NEW_HOLDOUT50(45/5): TP=3027, FP=18, FN=810, P=99.41%, R=78.89%`** (`build/qa/w2_01_before_after_comparison.md` 기록, 재현율 목표 93% 미달로 `W2-01` `IN_PROGRESS` 유지).
- **전국 데이터·대학 연계·성능·검수 산출물**:
  - `verified=1266, partial=465 (<15과목 42교), needs_manual=80, coverageScope.completeness=='full'=1115`, `subjectKept=117,928`, `creditConfirmed=100,213 (1,516교)`, `pickLimit=22,327 (738교)`.
  - `scripts/build_subjects_master.py --verify`: `166 official entries, 9 fusion9, 0 noise`.
  - `scripts/clean_universities_v2.py --verify`: `206 unis, broken=0, 8 roadmap tracks verified, subjectId linkage=3953/3959 (99.85%, groupReqs=1186)`.
  - `node tests/test_engines_nationwide.js`: `1811 schools, 8 tracks (totalFeasible=2937, totalInfeasible=4759, pickSchools=738)` (`build/qa/nationwide_engine_verification.md`).
  - `python tests/test_engine_ui_parity.py`: 3개 실데이터 시나리오(`feasible`, `infeasible`, `conditionally_feasible`) × `planner.html` + `my-plan.html` 보고서 일치 PASS (콘솔/페이지 오류 0건).
  - `python tests/test_perf_3g.py`: **`index.html` 3G Fast `DCL=605ms / TTI=651ms / idle=2289ms`** (`<= 1500ms` 통과).
  - `python scripts/capture_inspection_pack.py`: 9화면×2해상도 `18장` PNG(`build/shots/inspection/*.png`) + `build/qa/sample_report_a4.pdf`(`252KB`) 생성 및 육안 검수 PASS.
- **최종 통합 스위트(`python tests/run_all.py`)**: **`ALL INTEGRATED CHECKS PASSED`** (35개 전수 스위트 PASS, 실패/스킵 0건 · `verify_doc_sync.py` PASS · 금지 어휘 0건).
  - `test_perf_3g.py` (3G Fast CDP): `index.html` DCL=612ms / **TTI=665ms** (`<=1500ms`) / idle=2289ms, `schools.html` TTI=2036ms, `planner.html` TTI=2046ms.
  - `test_print_crossbrowser.py`: `['chromium', 'firefox', 'webkit']` PASS, `A4 PDF = 277,430 bytes`.
  - `test_engine_ui_parity.py`: 3개 시나리오 × `planner.html` + `my-plan.html` 보고서 일치 PASS.
  - `test_engines_nationwide.js`: 1,811교 × 8대 계열 PASS (`totalFeasible=2937, totalInfeasible=4759, pickSchools=738`).
  - `BLOCKED` 유지: `test_neis_timetable.py` 실수집(`NEIS_API_KEY` 미제공), `test_e2e_4personas.py` 외부 시범운영(`W6-01`), `36_verify_live.py --local` 실배포(`W6-02`), `rehearse_refresh.py` 실 `--apply`(`W6-03`).

---

## 8. NEIS Open API 실연계(`W2-06`) · V5 재현율 개선 · 최종 36스위트 검증 (2026-12-06 실측)

- **NEIS 실데이터 전국 수집 및 교차검증(`W2-06` `VERIFIED`)**:
  - `python scripts/collect_neis_nationwide.py` (`.env` `NEIS_API_KEY` 자동 로드, 키 출력·저장 0건):
    - `1,811`개교 중 `1,787`교 NEIS 학교코드 매핑(`98.67%`), `1,786`교 `classInfo`(`98.62%`), `1,785`교 `hisTimetable`(`98.56%`, 대상 `2025-1/2`, `2026-1/2`) 실수집 (`build/qa/neis_collection_report.md`, `data/neis_summary.json`).
    - 기존 편제표와 교차검증: 전체 `121,762` 편제 레코드 중 `78,543`건(`64.51%`) `verified_opened` 확인, 시간표 단독 관측(`neisOnlySubjects`) `145,577`건 분리 저장(`sc.subjects` 비혼입 · NEIS 미관측 과목 미편성/폐강 단정 금지).
  - `python tests/test_neis_timetable.py` → PASS (픽스처 매칭 + `--no-dotenv` `BLOCKED` exit-2 + `.env` 실 API `중동고등학교` `B10/7010238` 검증 + 정적 산출물 검증).
  - `python tests/test_neis_browser_live.py` → PASS (`schools.html`·`guide.html` 정적 NEIS 패널/개설확인 배지 + 브라우저 직접 `open.neis.go.kr` CORS 실시간 조회 + 키 미입력/오류 시 정적 폴백 + `sessionStorage` 경계).
- **V5 NEIS 연계 `W2-01` 재현율 개선(`IN_PROGRESS` 유지)**:
  - `python scripts/eval_w2_01_tp_fp_fn.py` (`build/qa/w2_01_before_after_comparison.md`):
    - `DEV50(44/6)`: `P=94.91%, R=81.21%`
    - `HOLDOUT50(43/7)`: `P=95.91%, R=83.22%`
    - **`NEW_HOLDOUT50(45/5)`: `TP=3278, FP=20, FN=575, P=99.39%, R=85.08%`** (V4 `78.89%` 대비 +6.19%p 향상, 목표 `93%` 미달로 `IN_PROGRESS` 유지)
  - 전국 `1,811`교: `verified=1,284 (70.9%)`, `partial=447 (24.7%, <15과목 37교)`, `needs_manual=80 (4.42%)`, `completeness=='full'=1,160`, 편제 레코드 `121,762`건(`creditConfirmed=100,827`, `pickLimit=27,663`).
- **배포 전 정적 HTML·SEO·시각 점검**:
  - `python scripts/38_build_seo.py --verify` → PASS (7개 HTML `canonical` `https://kundeuk-cmyk.github.io/subject-compass-sample` 정렬, `sitemap.xml`·`robots.txt` 생성, 중복 ID·깨진 로컬 링크·금지 어휘 0건).
  - `python scripts/capture_inspection_pack.py` → PASS (`18`장 PNG + `build/qa/sample_report_a4.pdf` `258KB`, `schools.html`·`my-plan.html` NEIS 표출 육안 점검).
- **인증키 비유출 보안 점검 & 최종 36개 통합 스위트(`python tests/run_all.py`)**:
  - `.env` `NEIS_API_KEY` 32자 전수 스캔 (`data/`, `js/`, `scripts/`, `tests/`, `docs/`, `build/qa/`, `build/neis_cache/`, 루트 `*.html`/`*.md`/`sitemap.xml`/`robots.txt`) → `SECRET_AUDIT_PASS: 0 leaks across workspace outputs`.
  - **`python tests/run_all.py` → `ALL INTEGRATED CHECKS PASSED`** (36개 전수 스위트 PASS, 실패/스킵 0건 · `verify_doc_sync.py` PASS · 금지 어휘 0건):
    - `test_engines_nationwide.js`: `1,811`교 × 8대 계열 PASS (`pickSchools=756, totalFeasible=2831, totalInfeasible=4881`).
    - `scripts/28_verify_phase4.js.py`: 135건 통과 (`schools_index=572KB`, `match_index=1251KB <= 1.3MB` — `DEC-011` 정렬).
    - `test_perf_3g.py` (`3G Fast CDP`): `index.html` `DCL=641ms / TTI=699ms (<=1500ms) / idle=2339ms`, `schools.html` `DCL=839ms / TTI=2073ms`, `planner.html` `DCL=834ms / TTI=2096ms`.
    - `test_print_crossbrowser.py`: `['chromium', 'firefox', 'webkit']` PASS (`A4 PDF = 281,936 bytes`).
    - `test_a11y_axe.py`: 14개 `page×viewport` 실 `axe-core` WCAG 대비/접근성 PASS (`0 critical/serious`).
    - `test_neis_browser_live.py`: 정적 NEIS 패널·개설확인 배지 + 실시간 `open.neis.go.kr` CORS 조회 + 폴백 + `sessionStorage` 경계 PASS.
    - `test_engine_ui_parity.py`: 3개 시나리오 × `planner.html` + `my-plan.html` 보고서 일치 PASS.
    - `BLOCKED` 유지(사전 승인 필요): `test_e2e_4personas.py` 외부 시범운영(`W6-01`), `36_verify_live.py --local` 실배포(`W6-02`), `rehearse_refresh.py` 실 `--apply`(`W6-03`).

---

## 9. 외부 코드 검수 결함 수정 · V6 재현율/안전성 개선 · 37개 통합 스위트 검증 (2026-12-06 실측)

- **NEIS 입학년도·학기 엄격 매칭(P0) · 안전 매핑 · 선택 재개 (`W2-06` `VERIFIED`)**:
  - `python scripts/collect_neis_nationwide.py --workers 14 --apply-static` → 전국 `1,811`교 중 확정 매핑 `1,787`교(`98.67%`), 복수 후보 미확정(`ambiguous_mapping`) `0`교, 미매핑 `24`교 근거 재분류(`closed_school` 19·`merged_or_consolidated` 3·`code_or_kind_mismatch` 1·`mapping_failed` 1), 학급정보 `1,786`교, 시간표 `1,785`교, 대상 주간 미공시 `2`교.
  - V6 병합 최종 집계: 편제 `126,052`건 중 **입학년도·학기 엄격 일치(`verified_opened`) `45,060`건(35.75%)**, **타 연도·학기 참고 이력(`unverified` + `otherTermObservations`) `37,736`건(29.94%)**, 단순 과목명 합산 `82,796`건, NEIS 단독 관측 `141,339`건 (`data/neis_summary.json`, `build/qa/neis_collection_report.md`).
  - 수도권 20교(`서울` 8·`경기` 8·`인천` 4) 실제 NEIS 응답 대조 증적: `build/qa/w2_06_metro20_evidence.md` 생성 완료.
  - `python tests/test_neis_timetable.py` → PASS (P0 `2025 입학생 고2-2 물리학` vs `NEIS 2025 고3-1` 불일치 회귀·`versions['2023']` 매칭·복수 후보 `ambiguous_mapping`·페이지네이션 `isPartial` 절단·일부 학기 실패 선택 재수집·`--limit` 미수집 학교 기존 NEIS 데이터 보존·`.env` 실 API 호출 검증).
- **V6 `W2-01` 조기 종료/공통과목 복원 및 `coverageScope.full` 엄격화 (`IN_PROGRESS` 유지)**:
  - `DEV50` 실측(`build/qa/w2_01_early_stop_audit.md`)을 거쳐 `clean_data_v2.py`·`15_parse_v2.py`·`tbl.py`·`recover_schools_v2.py`·`audit_partial_quality.py` 개선 후 1,111교 재파싱(`improved=759`).
  - 전국 현황: `verified=1,292 (71.3%)`, `cov=='full'=1,176` (`sourceCoverageEvidence` 충족), `partial=440 (<15과목 36교)`, `needs_manual=79 (4.36%)`, 과목 `126,052`건(`creditConfirmed=104,870`, `pickSet=28,579`, `group=35,067`), `subjects_index=572.2KB`, `match_index=1,290.1KB <= 1.3MB`.
  - `python scripts/eval_w2_01_tp_fp_fn.py`: `DEV50(44/6) P=94.41%/R=81.66%`, `HOLDOUT50(43/7) P=94.93%/R=87.37%`, **`NEW_HOLDOUT50(45/5) P=99.54%/R=89.99%`**, 신규 비중복 **`FINAL_INDEPENDENT50(50/0) TP=4092/FP=150/FN=489, P=96.46%, R=89.33%`** (목표 97%/93% 미달로 `IN_PROGRESS` 유지).
- **SEO 검증 강화 · 보안 미리보기 서버 · 키 비유출 스캔**:
  - `python scripts/38_build_seo.py --verify` → PASS (`7 canonical URLs`, JSON-LD `json.loads`, XML `sitemap.xml`, `robots.txt` 일치).
  - `python tests/test_safe_server.py` → PASS (`/.env`, `/.env.example`, `/.gitignore`, `/build/neis_cache/...`, `/scripts/...`, `/tests/...`, `/../.env` 7종 HTTP 403 차단 / 공개 정적 자원 HTTP 200).
  - 인증키 스캔 → `SECRET_AUDIT_PASS: 0 leaks (has_dot_git=False, env_preserved=True, env_ex_preserved=True, gitignore_preserved=True)`.
- **최종 37개 통합 스위트(`python tests/run_all.py`) & 시각 검수**:
  - **`python tests/run_all.py` → `ALL INTEGRATED CHECKS PASSED`** (37개 전수 스위트 PASS, 실패/스킵 0건 · `verify_doc_sync.py` PASS · 금지 어휘 0건):
    - `test_match_engine.js`: `46 cases` PASS (버전 `versions` + `otherTermObservations` 포함).
    - `test_engines_nationwide.js`: `1811 schools, pickSchools=771, totalFeasible=2886, totalInfeasible=4812` PASS.
    - `test_ui_exhaustive_browser.py`: `54/54 checks` PASS (4해상도 넘침/JS/콘솔 오류 0건).
    - `test_a11y_axe.py`: `14 page×viewport real axe-core`, `0 critical/serious` PASS.
    - `test_neis_browser_live.py`: 정적 엄격 일치/참고이력 + 브라우저 CORS 실시간 + 폴백 + 세션 경계 PASS.
    - `test_engine_ui_parity.py`: 3 scenarios × `planner` + `my-plan` report parity PASS.
    - `test_print_crossbrowser.py`: `['chromium', 'firefox', 'webkit']` PASS (`A4 PDF = 297,567 bytes`).
    - `test_perf_3g.py`: `index.html DCL=632ms / TTI=673ms (<=1500ms) / idle=2330ms`, `schools.html DCL=868ms / TTI=2123ms`, `planner.html DCL=835ms / TTI=2090ms`.
  - `python scripts/capture_inspection_pack.py` → `18` PNG + `build/qa/sample_report_a4.pdf` (`273KB`) 및 [02_schools_profile_desktop.png](build/shots/inspection/02_schools_profile_desktop.png)·[08_my_plan_report_desktop.png](build/shots/inspection/08_my_plan_report_desktop.png) 육안 점검 완료 (`18과목 개설확인` + `26과목 타 연도·학기 참고 이력` 분리 표출 확인).
  - `BLOCKED` 유지(사전 승인 필요): `W6-01` 외부 실사용자 시범운영, `W6-02` GitHub Pages 실배포, `W6-03` 운영 `--apply`.

---

## 10. V2.0 Beta GitHub Pages 배포 · 보안 감사 · 운영 URL 16개 기능 실검증 (2026-12-07 실측)

- **배포 전 안전조치 & 단위·통합 검증**:
  - `js/engines/match-engine.js` · `js/engines/constraint-engine.js`: `coverageScope` 누락, `sourceCoverageEvidence` 미충족, `versions[cy].st !== 'verified'`, fallback 코호트에서 절대 `not_offered_confirmed` 또는 `infeasible`을 도출하지 않도록 방어 강화(`test_match_engine.js` 47/47 PASS, `test_constraint_engine.js` 36/36 PASS).
  - UI(`js/core/shell.js`, `index.html`, `guide.html`) 및 상담 보고서(`js/engines/report-engine.js`): `V2.0 Beta` 배지, 데이터 기준일(`2026-12-06`), 자동 추출 한계 및 학교·입학처 원문 확인 필요 안내 반영(`test_report_engine.js` 26/26 PASS).
  - 배포 직전 `python tests/run_all.py` → **`ALL INTEGRATED CHECKS PASSED`** (37개 전수 스위트 PASS, `test_perf_3g` `index.html` TTI=`669ms`, `test_a11y_axe` 14/14 0 critical/serious, `test_print_crossbrowser` A4 PDF `316,956 bytes`).
- **GitHub 저장소 연계 · 백업 · 공개 정적 자산 분리 · 보안 감사**:
  - V1 롤백 기준점 확보: `0c60bdae131c04ac51c7059f2cf1f6dd7ba4807d`에 `backup/v1-pre-v2-beta` 브랜치 + `v1-pre-v2-beta` 태그 선행 푸시 (`1,811/1,811` 영구 UUID 및 학교명 100% 일치 확인).
  - `release/v2.0-beta` (`130ce57`) 커밋 및 `main` `--no-ff` 병합 (`ed743a8`, 태그 `v2.0-beta`) 푸시.
  - 보안 감사: staged 197개 tracked 파일·staged diff·전체 커밋 이력(`git log --all -S`) 기준 `NEIS_API_KEY` 0건(`GIT_SECURITY_AUDIT_PASS`, `HISTORY_SECRET_AUDIT_PASS`), `.env`/`build/`/`node_modules/`/`*.pdf` 비포함 확인.
  - 공개 정적 자산 분리 배포(`scripts/build_pages_dist.py` → `gh-pages` orphan `dbba25db16e2dee01f5dd237540121263beef344`): 오직 7개 `*.html`, `css/`, `js/`, `data/`, `sitemap.xml`, `robots.txt`, `.nojekyll` 총 80개 파일만 `gh-pages`에 배포(`PAGES_DIST_OK: files=80, bytes=143337737, leak_count=0`)하고 GitHub Pages 소스를 `gh-pages` (`/`)로 전환 (`status: "built"`).
- **운영 URL 16개 기능 라이브 검증 (`python scripts/verify_live_v2_beta.py --url https://kundeuk-cmyk.github.io/subject-compass-sample/`)**:
  - **`LIVE_16_VERIFY_PROD_OK` (16/16 PASS)**:
    1. 7페이지 HTTP 200 + `V2.0 Beta` 배지·기준일·메뉴 전환 PASS
    2. 고교·대학 초성/키워드 검색(`ㅈㄷㄱ→중동고등학교`, `ㅅㅇㄷ→서울대학교`, `의예`) PASS
    3. 고교 3개교 병렬 비교 테이블 (`th=4`) PASS
    4. 입학년도별 편제표 (`휘문고등학교` Diff + 코호트 전환) PASS
    5. 대학 권장 과목 매칭 (`중동고등학교×서울대 의예과`, 금지 어휘 0건) PASS
    6. 동시 수강 가능성 분석 + `partial` 고교 비단정(`확인 불가`) 방어 PASS
    7. 6학기 수강계획 자동 배치 + `174학점`·`국수영 81학점` 검증 PASS
    8. 내신 5등급 시뮬레이션 (`5명 이하` 특수 규칙 + `5등급/9등급` 전환) PASS
    9. 시나리오 저장·A/B 비교 (`2건`) PASS
    10. NEIS 정적 데이터 표시 (`guide.html`, `schools.html` `7010238` 입학년도·학기 일치 vs 참고이력 구분) PASS
    11. 운영 URL 브라우저 CORS `open.neis.go.kr` 실시간 연결·조회·`sessionStorage` 격리·삭제 PASS
    12. 공유 URL 복원(새 컨텍스트 무손실 복원) PASS
    13. 상담 보고서(`V2.0 Beta`·기준일·원문확인 포함) 및 A4 PDF 출력(`306,704 bytes`) PASS
    14. 모바일 뷰포트(`360x800`) 7페이지 가로 오버플로 0건 + 하단 5탭/더보기 Popover PASS
    15. 콘솔 오류·페이지 오류·앱 요청 오류 0건 PASS
    16. 민감/개발 파일 HTTP 404 차단(`.env`, `.env.example`, `build/neis_cache/school_mapping.json`, `scripts/37_neis_timetable.py`, `tests/run_all.py`, `AGENTS.md` 모두 `404`) PASS
  - 미완료/보류 유지: `W2-01` `IN_PROGRESS` (`FINAL_INDEPENDENT50 P=96.46%/R=89.33%`), `W6-01`(외부 실사용자 시범운영) · `W6-03`(연간 갱신 실 `--apply`) `BLOCKED`.
  - 참고: `main` 푸시 시 GitHub Actions `ci-verify.yml` run `47665925420`은 `.gitignore` 대상인 `build/qa/sample_split.json` 미존재로 `audit_partial_quality.py --verify` 단계에서 실패 확인됨(운영 배포 `gh-pages`와는 별도 — 아래 Section 11에서 해결).

---

## 11. GitHub Actions CI 정상화 · 3단계 검증 분리 · 원격 `success` 실측 증적 (2026-12-07 실측)

- **원인 진단 및 단계별 수정 이력**:
  1. `47665925420` (실패): `.gitignore` 대상 `build/qa/sample_split.json` 미추적으로 `audit_partial_quality.py --verify` 실패 → 공개 50+50 표본 메타데이터만 `tests/fixtures/qa/{sample_split.json,partial_sample_audit_100.md}`로 추적 이관하고 `audit_partial_quality.py`가 실검증하도록 수정.
  2. `47706427468` (실패): `ubuntu-latest`가 `ubuntu26.04-x64`로 이동해 `playwright==1.58.0 --with-deps` 미지원 오류 → `.github/workflows/ci-verify.yml` 러너를 `ubuntu-24.04`로 고정하고 `requirements-ci.txt`, `requirements-local-audit.txt`, `package.json`/`package-lock.json`(`axe-core@4.14.1`), `fonts-noto-cjk` 구성.
  3. `47706707295` (실패): `.env`가 없는 CI에서 `tests/test_neis_timetable.py:216`의 `api_key not in json.dumps(ns)`가 빈 문자열 `""` 검사로 실패 → `if api_key:` 가드 적용(`NEIS_SKIP_DOTENV=1 SC_VERIFY_MODE=ci` 로컬 재현 통과).
- **로컬 3단계 검증 분리 실측 (`tests/run_all.py --mode {full,ci,live-api}`)**:
  - `python tests/run_all.py --mode ci` → **`ALL INTEGRATED CHECKS PASSED (mode=ci)`** (37 스위트 전수 통과, `test_perf_3g` `index.html` TTI `742ms`, `Cross-browser` 3브라우저 PASS).
  - `python tests/run_all.py --mode live-api` → **`ALL LIVE-API CHECKS PASSED`** (`.env` 기반 NEIS CLI + 브라우저 CORS 실시간 조회·`sessionStorage` 격리 검증).
  - `python scripts/build_pages_dist.py` → `PAGES_DIST_OK: files=80, bytes=143337737, leak_count=0` (신규 의존성/픽스처 파일이 공개 배포 번들에 유입되지 않음).
- **원격 GitHub Actions `V2 Verification Suite` 실제 `success` 결과**:
  - **`main` (`9ff7acc`, Run `47707109501`)**: **`completed success` (5m25s)** — https://github.com/kundeuk-cmyk/subject-compass-sample/actions/runs/47707109501
  - **`release/v2.0-beta` (`ad48075`, Run `47707109437`)**: **`completed success` (5m5s)** — https://github.com/kundeuk-cmyk/subject-compass-sample/actions/runs/47707109437
  - 원격 Ubuntu 로그 실측: `W2-01` (`tests/fixtures/qa/sample_split.json`), `test_a11y_axe` (14 `page×viewport` 0 critical/serious), `Cross-browser` (`['chromium', 'firefox', 'webkit']`, A4 PDF `209,565 bytes`), `test_perf_3g` (`index.html` DCL `572ms` / TTI `629ms`), `ALL INTEGRATED CHECKS PASSED (mode=ci)`.
- **운영 보존 확인**:
  - 운영 `gh-pages` 브랜치 최신 커밋 `dbba25db16e2dee01f5dd237540121263beef344` 및 V1 롤백 백업(`backup/v1-pre-v2-beta` / `v1-pre-v2-beta` @ `0c60bda`) 무변경 보존.
  - `docs/OPS_RUNBOOK.md`에 "`main` revert만으로는 `gh-pages` 운영 서비스가 복원되지 않음"과 `gh-pages` 기준 롤백 절차를 명시(`DECISION_LOG.md` `DEC-014`).

## 12. W6-03 연간 공시 데이터 갱신 실검증 및 운영체계 구축

- **핵심 코드·워크플로우 개선**:
  - `scripts/27_refresh.py`의 `JG_YEAR='2026'` 하드코딩을 제거하고 `--year` 기반 동적 조회(`build_curr_params`, `build_student_params`, `build_download_params`), 4개 독립 연도 축(`disclosureYear`, `cohortYear`, `academicYear`, `admissionYear`), HTML 응답의 실제 `JG_YEAR` 검증(`parse_actual_jg_year` -> 미공시 시 `unpublished` 판정 및 허위 수집 방지), 생애주기 이벤트 탐지(`closed_school`/`merged_or_consolidated`/`name_changed`/`fetch_failed`), `--verify-hashes` SHA-1 대조, `--data-dir` 샌드박스 `--apply` 및 `GITHUB_OUTPUT` 출력을 구현.
  - `scripts/cohort_store.py`와 `scripts/rebuild_indexes_v2.py`에 `--data-dir` 격리 지원 및 `versions[y].neis` 보존을 추가하고, `scripts/build_pages_dist.py`의 `FORBIDDEN_EXTS`에 `.bat`/`.cmd`/`.ps1`를 추가.
- **실공시 및 샌드박스 검증 결과**:
  - 오프라인 프리플라이트(`--year 2026`, `2027`): `OFFLINE_PREFLIGHT_OK` / 부트스트랩(`--bootstrap --year 2026`): 1,811교 기준 매니페스트 생성.
  - 전체 운영 데이터 백업: `build/backups/data_v2_beta_20261207/` (`BACKUP_OK: files=30`, `data_v2_beta_20261207_sha256.json`).
  - 제주 2026 실조회(`--area 제주 --limit 24 --verify-hashes`): `공시상태=published | 확인 24교 · 변경 없음 24교 · 변경 0교 · 실패 0교`.
  - 세종 2027 미공시 실조회(`--area 세종 --limit 5`): `공시상태=unpublished | 확인 5교 · 변경 없음 5교 · 변경 0교 · 실패 0교`.
  - 전국 16개 시·도 2026 실조회(`--limit 160 --budget 200 --verify-hashes`): `공시상태=published | 확인 160교 · 변경 없음 146교 · 변경 14교 · 실패 0교 · 생애주기 24건`. 차이 학교(`diff_report.md`) 확인 결과 기존 V6 `data/` 대비 신규 품질 개선 근거가 없어 운영 `data/` 및 `gh-pages`는 무변경 유지(`DEC-015`).
  - 샌드박스 `--apply` 및 롤백 검증(`--area 경북 --limit 10 --data-dir build/qa/w6_03_apply_sandbox/data`): `OK — W2-07 verified: 1811 permanent UUIDs intact`, `SANDBOX_APPLY_INTEGRITY_OK: 132 Gyeongbuk schools UUID/subjects/NEIS intact`, `SANDBOX_ROLLBACK_SHA256_OK: 30/30 files exact match`.
- **Windows 운영 배치 3종 & 통합 스위트 검증**:
  - `cmd /c "check_data_updates.bat 2027 2 세종"` -> `.env` `NEIS_API_KEY` 자동 로드(값 비노출), `공시상태=unpublished`, `통과 41 / 41`, exit 0, 한글 깨짐 0건.
  - `cmd /c "refresh_data.bat 2026 3 제주"` -> 백업, `--verify-hashes`, 샌드박스 `--apply`, `W2-07 verified`, `ALL LIVE-API CHECKS PASSED`, exit 0, 한글 깨짐 0건.
  - `cmd /c "echo N| publish_data.bat 2027"` -> `[ABORT]` 정상 중단 및 `data/` 무변경.
  - `python scripts/build_pages_dist.py` -> `PAGES_DIST_OK: files=80, bytes=143337737, leak_count=0`.
  - `python tests/run_all.py --mode full` -> `ALL INTEGRATED CHECKS PASSED (mode=full)` (37개 스위트 전체, 실제 `.env` NEIS API 및 3개 브라우저·axe-core 포함).

## 13. 운영 배치 10대 안정화 보완 및 유지보수 전환 검증 (`DEC-016`)

- **연도 자동화·순환 점검·차년도 확인 (`scripts/27_refresh.py`)**:
  - `python scripts/27_refresh.py --offline-preflight --rotate --probe-next-year --limit 40` -> `year=2026`, `rot=checkpoint(0..40)`, `nextProbe=offline_skipped`.
  - `python scripts/27_refresh.py --offline-preflight --rotate-weekly --rotation-slot 3 --probe-next-year --limit 40` -> `rot=weekly_slot(120..160)`.
  - `python scripts/27_refresh.py --offline-preflight --limit 0 --probe-next-year` -> `sample=1811, rot=full(0..1811)`.
- **격리 파이프라인 단위·통합 검증 (`tests/test_ops_batch_pipeline.py`)**:
  - 연속 2회 실행 PASS (`check_point` 46회=1,811교 100% 무중복 순환·`cycleCount=1`, 주간 슬롯 46개=1,811교 100% 분리 커버, 일시별 다중 백업 보존, `staging_manifest.json` 원천 구분 기록, 변조·드리프트 해시 차단, 무재수집 `publish`, 신규 생성 파일 삭제 포함 SHA-256 완전 롤백, 격리 bare 원격+HTTP 로컬 서버 `deploy-bundle --push --verify-url` `LIVE_URL_VERIFY_OK` 전수 통과).
- **비루트 경로 Windows `.bat` 3종 & 38개 전체 통합 검증**:
  - `cmd /c "cd /d build && ..\check_data_updates.bat AUTO 2 세종"` -> `pushd` 루트 복원, `대상 연도=2026`, `공시상태=published | 차년도(2027)=unpublished`, `통과 41 / 41`, exit 0.
  - `cmd /c "cd /d build && ..\refresh_data.bat AUTO 2 제주"` -> 일시별 백업(`data_pre_refresh_20261207_075716`, 기존 백업 보존), `--probe-next-year` 유지(`차년도(2027)=unpublished`), `ALL LIVE-API CHECKS PASSED` (API 연결 확인 전용 명시), `staging_manifest.json`(`e527342f...`) 생성, exit 0.
  - `cmd /c "cd /d build && echo N| ..\publish_data.bat"` -> 매니페스트·리포트 출력 및 `[ABORT]` 정상 중단(exit 2, 운영 `data/` 무변경).
  - `python scripts/build_pages_dist.py` -> `PAGES_DIST_OK: files=80, bytes=143337737, leak_count=0`.
  - `python tests/run_all.py --mode full` -> `ALL INTEGRATED CHECKS PASSED (mode=full)` (`38`개 스위트 전수 통과).
