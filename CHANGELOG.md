# CHANGELOG.md — 과목나침반 변경 이력

## [2.0.0-beta] - 2026-12-14 (고교 편제표 미완 보완 · 이슈 #2 해소)
### 고교 `needs_manual` 79 → 76교 (`W2-B`, `W2-02`)
- **원문 재확인**: `needs_manual` 79교와 `<15과목 partial` 36교를 학교알리미 2-가에서 다시 수집·파싱했습니다. 30교는 첨부를 새로 받아 확인했고, **첨부 자체가 없는 학교 23교·학사일정·창체계획만 게시된 학교 7교**는 편제표 원문이 없음을 확인해 사유 문구를 사실대로 다시 적었습니다(`reasonCode` `NO_ATTACHMENT` 31 · `NARRATIVE_ONLY` 34 · `PARTIAL_TABLE` 6 · `LOW_SCAN_QUALITY` 5).
- **복원 3교** (모두 원문 근거 확인): 전주한일고 **94과목**(`2026 재학생 교육과정 편성표`), 광덕고 **86과목**(`2-가 학교교육과정 편성 운영 및 평가.hwp`), 금호중앙여고 **30과목**(운영계획서 p.29 표). 상태: `verified` 1,292(불변) · `partial` 440 → **443** · `needs_manual` 79 → **76**. 자동 인식률 95.80%.
- **파서 개선**: ① 스타일 표가 깨진 xlsx(`style_id` 범위 초과)에서 `openpyxl`이 내던 `IndexError`를 읽기 전용 모드 재시도로 해결(`gridparse._load_xlsx`). ② 학기 머리글 아래 한 칸에 `공통국어1(4) 공통수학1`처럼 여러 과목이 적힌 표를 읽는 규칙(`gridparse.multi_subject_rows`) 추가 — 사전 표기 완전 일치 또는 붙은 표기의 완전 분해만 인정하고, 매칭 글자가 칸의 70% 미만이면 버립니다(서술 문장 배제).
- **보수 규칙**: 한 페이지 표만 읽혀 학기 귀속 확인 비율이 60% 미만이면 `verified`로 올리지 않고 `partial`로 유지합니다.
- **파생 지표·검증 갱신**: `audit_partial_quality.py`(`coverageScope`·`groupExtractionStatus`, `full` 1,176교), `rebuild_indexes_v2.py`(`schools_index.json` 572.0KB · `match_index.json` 1,292.1KB), `validate_data_contract.py`, `build_subjects_master.py --verify`, `verify_doc_sync.py` 통과. 과목 레코드 126,261건.

### 이슈 #2 `[Data Health]` 해소
- **변동 1교 원인 = 서산고등학교(충남)**: 2-가에 `2026학년도 1학기 편제 및 시간배당 관리 보고서(서산고).xlsx`가 추가된 것으로, 기존 편제표를 대체하지 않는 보조 자료입니다. 기존 `verified`(2025학년도 입학생) 데이터는 유지하고 `sourceAlternatives`에 근거만 기록했습니다.
- **실패 원인 별건 수정**: 전남온라인학교 누리집(`jnonline.hs.jne.kr`)이 2026-12-14 접속 불가 → `data/remediation.json`의 `전남`·`전남광주` 링크를 고교학점제 공식 홈페이지 시·도별 바로가기(HTTP 200 확인)로 교체하고 사유를 `linkNote`에 기록했습니다. 링크 검증 40/40 통과.
- **재발 방지**: `27_refresh.py` 매니페스트 시드가 `sourceAlternatives`를 함께 읽도록 해, 이미 확인한 보조 첨부를 주간 점검이 '변동'으로 다시 잡지 않습니다(슬롯 17·18 재현 결과 변경 0교).

### 문서·UI 정리
- **README**: 전국 지역표·총계·사유 분포·과목 레코드·색인 크기·NEIS 엄격 일치 분모를 실제 데이터로 갱신(기준일 `2026-12-14`).
- **UNRESOLVED_ITEMS**: `W2-B`(2026-12-14 고교 보완) 경과표와 남은 한계(표 구조 미복원 34교·스캔 5교·원문 부재 31교)를 추가하고 `W2-02` 수치를 갱신했습니다.
- **AI 브리핑 안내**: 키·사실이 없을 때 동의 체크 전에 이유와 대안(비LLM 상담 보고서)을 먼저 보여 주도록 `js/pages/my-plan.js`를 고쳤고, 화면 문구의 개발자 용어(`FACTS`, `동의 게이트`)를 사용자 표현으로 바꿨습니다.
- **대학 `unspecified` note 정규화**: 2026-12-02·12-06 확인분(64교)과 2026-12-14 원문 대조분(74교)의 문구를 한 골격으로 맞췄습니다(원문 파일명·확인일·특수 사유는 유지, 마지막 고지 문장 통일).

## [2.0.0-beta] - 2026-12-14 (대학 권장과목 원문 74교 반영)
### 대학 권장과목 상태 원문 대조 갱신 (`W2-04`)
- **미확인 82교 중 74교 `unspecified` 반영**: 대학이 공개한 「2028학년도 대학입학전형 시행계획」 원문(PDF·HWP·HWPX·ZIP)을 내려받아 전문을 검색해 모집단위별 권장과목·전공연계과목 지정 항목이 없음을 확인했습니다. 2차 확인으로 과학기술원 4교(KAIST·GIST·DGIST·KENTECH)와 경인교육대학교(배포용 HWP 본문 복호화, 502문단)를 추가 해결했습니다. 추정으로 상태를 올린 대학은 없습니다.
- **결과**: `unspecified` 75 → **149**, `unverified` 80 → **8**, `needs_manual` 2 → **0** (`specified` 45 · `specified_admission` 4 유지). 남은 8교는 경찰대학·사관학교 4교·한국방송통신대학교·한국예술종합학교·한국전통문화대학교로, 2028 시행계획이 아직 공표되지 않았거나 원문 확보가 막혀 `unverified`를 유지했습니다.
- **메타 정합화**: `data/universities.json` `meta.statusCount`를 배열 실제 집계와 일치시키고 `unitTotal` 1013 → **1053**, `updatedAt` → 2026-12-14으로 정정했습니다.
- **미지정 문구 유지**: 모든 `unspecified` 레코드에 “권장과목 미지정은 이수 제한이 없다는 뜻이 아니며, 대학이 공개한 자료가 없다는 뜻”과 “별도 권장과목 안내 공개 시 갱신 필요” 문구를 유지했습니다.

## [2.0.0-beta] - 2026-12-07 (Maintenance Handoff)
### Operational Batch Hardening & Development Freeze (`DEC-016`)
- **자동 연도·순환 점검·차년도 확인**: `27_refresh.py`에 `--rotate`(체크포인트 순환) 및 `--rotate-weekly`(CI 46주 순환)·`--probe-next-year`(차년도 공시 확인)를 추가하고, 배치 3종과 `data-health.yml`의 `2026` 기본값 하드코딩을 제거했습니다(`AUTO` / `SC_DISCLOSURE_YEAR` / 사용자 지정 우선).
- **스테이징 매니페스트·무재수집 반영·완전 롤백·격리 배포 (`scripts/ops_staging.py`)**: 일시별 백업 무삭제 보존(`backup`), 원본/사본 SHA-256 및 원천별 구분(`neisTimetable=connection_checked_only`, `universityRecommended=out_of_batch_scope`)을 기록하는 `staging_manifest.json`(`write-manifest`), 해시 일치 시에만 재수집 없이 반영(`publish`), 신규 생성 파일까지 제거해 이전 SHA-256과 완전히 일치시키는 `rollback`, 관리자 별도 `[Y/N]` 확인 기반 `main`/`gh-pages` 배포·URL 확인(`deploy-bundle`)을 구현했습니다.
- **더블클릭·전국 `ALL`·중복 이슈 방지**: Windows `.bat` 3종에 `pushd "%~dp0"`와 `ALL` 전국 전체 옵션을 추가하고, `data-health.yml`이 기존 미해결 이슈에 코멘트를 누적(`listForRepo` + `createComment`)하도록 개선했습니다. 웹 UI·운영 `data/`·`gh-pages` 무변경 상태에서 유지보수 단계로 전환합니다(`W2-01`·`W6-01` 별도 관리).

### Annual Disclosure Refresh System (`W6-03` -> `VERIFIED`)
- **`27_refresh.py` 다년도·무손실·사본 `--apply` 고도화**: `JG_YEAR='2026'` 하드코딩 제거(`--year` 연동), 4대 연도 축(`disclosureYear`/`cohortYear`/`academicYear`/`admissionYear`) 독립 관리, 학교알리미 미발표 연도 폴백 감지(`2027` → `unpublished`), SHA-1 해시 비교(`--verify-hashes`), 폐교·통폐합·교명 변경 무삭제 감지, `cohort_store.py`/`rebuild_indexes_v2.py` `--data-dir` 사본 적용 및 `versions[y].neis` 보존 구현.
- **정기 갱신 체계 & Windows 배치 3종**: `docs/OPS_RUNBOOK.md`에 5대 데이터 원천별 갱신 주기·실행 위치 분리 명시, `.github/workflows/data-health.yml`에 `changes_detected == 'true'` 기반 변경 알림 이슈 자동 생성 구성, `check_data_updates.bat`·`refresh_data.bat`·`publish_data.bat` CRLF 배치 및 `.env` `NEIS_API_KEY` 자동 연계 구현(`build_pages_dist.py`에서 `.bat` 배포 차단).
- **2026/2027 실검증 & 조건부 운영 무변경 유지 (`DEC-015`)**: 2026 제주 24교·전국 16권역 160교 실시간 해시 조회 및 격리 사본 경북 10교 `--apply`·`30/30` SHA-256 롤백 통과. 기존 운영 `data/`·`gh-pages`(`dbba25d`)는 품질 저하/불필요한 재배포 방지를 위해 무변경 유지, `2027` 공시는 미발표(`unpublished`)로 기록.

### CI Stabilization & Freeze Policy (운영 gh-pages 무변경)
- **GitHub Actions CI 정상화 (`ci-verify.yml`)**: `tests/fixtures/qa/{sample_split.json,partial_sample_audit_100.md}` 추적 관리(`audit_partial_quality.py`), `requirements-ci.txt` / `requirements-local-audit.txt` / `package.json` / `package-lock.json`(`axe-core@4.14.1`) 의존성 고정, Ubuntu `fonts-noto-cjk`·3브라우저 Playwright 구성.
- **검증 3단계 분리 및 플랫폼 분기**: `scripts/tbl.py` `_win_ocr_available()` (`win32` 한정), `scripts/27_refresh.py --offline-preflight` (`test_workflows_ci.py`), `tests/run_all.py --mode {full,ci,live-api}`로 결정적 일반 CI·로컬 원문 감사·실 NEIS API 통합 검증을 분리.
- **운영 롤백 절차 명시 (`docs/OPS_RUNBOOK.md`, `DEC-014`)**: `main` revert가 아닌 `gh-pages` / `backup/v1-pre-v2-beta` (`0c60bda`) 기준 운영 복구 절차 문서화.

### V2.0 Beta GitHub Pages Deployment & Safety Hardening
- **비편성·수강불가능 오판정 안전장치 강화**: `js/engines/match-engine.js`·`js/engines/constraint-engine.js`에서 `coverageScope` 누락, `sourceCoverageEvidence` 미충족, `versions[cy].st !== 'verified'`, fallback 코호트인 경우 `not_offered_confirmed`·`infeasible`을 절대 반환하지 않고 `data_unavailable`·`indeterminate`를 유지하도록 강화(`test_match_engine.js` 47/47, `test_constraint_engine.js` 36/36).
- **V2.0 Beta 표시 · 데이터 기준일 · 원문 확인 안내**: `js/core/shell.js`, `index.html`, `guide.html`, `js/engines/report-engine.js`에 `V2.0 Beta` 배지, 기준일(`2026-12-06`), 베타 추출 한계(독립 표본 `FINAL_INDEPENDENT50 P=96.46%/R=89.33%`) 및 원문 확인 안내 추가(`test_report_engine.js` 26/26).
- **공개 정적 자산 분리 배포 및 라이브 16개 검증 (`W6-02` `VERIFIED`)**: `scripts/build_pages_dist.py`로 공개 정적 자산 80개 파일만 추출해 `gh-pages` 브랜치(`dbba25db16e2dee01f5dd237540121263beef344`)에 배포하고, V1 롤백 기준점(`v1-pre-v2-beta` / `backup/v1-pre-v2-beta` @ `0c60bda`)과 `release/v2.0-beta` → `main` (`v2.0-beta`)을 연계. `scripts/verify_live_v2_beta.py`로 운영 주소(`https://kundeuk-cmyk.github.io/subject-compass-sample/`) 16개 항목 전수 통과 확인(민감 파일 `.env`/`scripts/`/`tests/` HTTP 404 차단 및 CORS 실시간 NEIS 조회 포함).

## [V2.0 Beta Development History] (2026-12-06~)
### Governance & Planning
- `AGENTS.md`, `IMPLEMENTATION_STATUS.md`, `DECISION_LOG.md`, `TEST_EVIDENCE.md`, `CHANGELOG.md` 구축.
- `INTEGRATED_IMPROVEMENT_PLAN_V2.md` 부록으로 착수 전 12대 보완사항 반영.

### Phase 2 — 데이터 품질·정합성 (`W2-01` ~ `W2-07`)
- `scripts/audit_partial_quality.py`, `build/qa/sample_split.json`, `build/qa/partial_sample_audit_100.md`: `partial` 845교 층화 추출(개발50/검증50 분리) 및 1,811교 `coverageScope`·`groupExtractionStatus`·과목별 `serviceSubjectId`/`courseType`/`gradeScalePolicy`/`provenance` 보강 (`verified`/`partial`/`needs_manual` 건수 불변).
- `scripts/enrich_needs_manual.py`: `needs_manual` 123교 `reasonCode` 분류 및 홈페이지 URL 정규화.
- `scripts/curriculum.py`, `scripts/30_build_versions.py`, `scripts/enrich_groups_and_credits.py`: `택N` `pickLimit` 추출기 및 `creditConfirmed` / `defaultCreditHint` 분리 보강.
- `scripts/clean_universities_v2.py`, `data/universities.json`, `data/major_roadmaps.json`: U-07 깨진 모집단위 28건 정제, `byAdmissionYear`/`unitId`/`provenance` 추가, 8대 계열 로드맵 100% 실데이터 동적 생성.
- `data/remediation.json`, `scripts/35_verify_remediation_links.py`: 16개 권역(17개 시·도+별칭) 확장 및 `gradingRuleId` 연계, 41/41 HTTP 200 검증.
- `scripts/37_neis_timetable.py`, `tests/fixtures/neis_timetable_sample.json`, `tests/test_neis_timetable.py`: NEIS 시간표 실개설 모듈 및 픽스처 검증 구축(실수집 `NEIS_API_KEY` 대기 `BLOCKED`).
- `scripts/rebuild_indexes_v2.py`: 영구 UUID 1,811개 불변 검증 및 `schools_index.json` 574.7KB 최적화.

### Phase 3 — 6대 독립 분석 엔진 (`W3-01` ~ `W3-06`)
- `js/engines/{policy,match,constraint,grade,remediation,report}-engine.js` 및 `tests/test_*_engine.js` (186개 단위 테스트 전량 통과).

### Phase 4 ~ Phase 6 — 7페이지 UI/UX · 운영 자동화 · 검증 마감 (`W4-01` ~ `W6-03`)
- **Impeccable 라이트 디자인 시스템 & 코어/서비스**: `css/{tokens,base,layout,components,print}.css`, `js/core/{store,data-loader,url-codec,shell}.js`, `js/services/{pdf-upload,ai-briefing}.js` (API 키·PDF `sessionStorage` 보관, 설정 내보내기 API 키 제외, 메모 로컬 전용 분리, 네이티브 `<dialog>`/`popover="auto"` 적용).
- **7개 독립 기능 페이지**: `index.html`, `schools.html`, `universities.html`, `planner.html`, `grades.html`, `my-plan.html`, `guide.html`, `js/pages/*.js`, `data/changelog.json`.
- **운영·SEO·품질 검증**: `.github/workflows/{ci-verify,data-health}.yml`, `docs/OPS_RUNBOOK.md`, `scripts/38_build_seo.py` (`sitemap.xml`, `robots.txt`), `scripts/verify_doc_sync.py`, `tests/{test_v2_pages_browser,test_a11y_axe,test_print_crossbrowser,test_perf_3g,test_e2e_4personas}.py`, `tests/test_ai_mock.js`, `docs/{PILOT_PROTOCOL,LOCAL_VERIFICATION_REPORT}.md`, `scripts/{36_verify_live,rehearse_refresh}.py`.
- **기존 브라우저 검증 정정**: `scripts/{28,29,31,33,34}` V2 7페이지 아키텍처 기준 갱신 (`DECISION_LOG.md` `DEC-008`).


### Acceptance Remediation (2026-12-06 · Stages A–F)
- **Stage A (환경)**: `olefile-0.47`, `rapidocr-onnxruntime-1.4.4`, `axe-core`, Playwright `firefox`/`webkit` 로컬 검증 의존성 설치 완료(`node_modules/` `.gitignore` 제외).
- **Stage B (고교 파서·품질 복원 `W2-01`~`W2-03`, `W2-07`)**:
  - `scripts/win_ocr.ps1` COM/WinRT 스레드 복구, `scripts/hwp_native.py` OLE BinData 이미지 복구, `scripts/tbl.py` `_is_mojibake_text` 한글 예외·PyMuPDF 테이블 추출·캐시 v7, `scripts/curriculum.py` 다년도 `cohort_of()` 및 `pick_tables()` 보강, `scripts/recover_schools_v2.py`·`scripts/clean_data_v2.py` 선행 숫자/OCR 잡음 외과 정제.
  - 결과: `verified` 843 → **1,132교 (62.5%)**, `<15 partial` 189 → **51교**, `needs_manual` 123 → **81교 (4.47%, 자동 인식률 95.53%)**, 과목 **95,359건**(`subjects.json` 1,188건, 선행 숫자/구두점 잡음 0건), `creditConfirmed` **1,372교(69,506건)**, `pickLimit` **331교(6,234건)**, `rowRef` **630교**, `schools_index.json` **572.0KB**, `match_index.json` **1,015.0KB**.
  - 감사 산출물: `build/qa/w2_01_tp_fp_fn.json`, `build/qa/partial_sample_audit_100.md`(`HOLDOUT50 P=95.67%·R=67.69%` → `W2-01` `IN_PROGRESS` 유지), `build/qa/w2_02_reason_mapping.md`(81교 전수 분류), `build/qa/w2_03_group_audit_30.md`(32/32교 원문 대조).
- **Stage C (대학 2028 원문 확장 `W2-04`)**:
  - `scripts/apply_univ_expand_v2.py`, `scripts/clean_universities_v2.py`: `숙명여자대학교` 「진로진학을 위한 학과탐색 가이드」(40개 모집단위, `specified_admission`) + 공식 2028 시행계획 확인 24교(`전주교육대학교` HWP 포함) `unspecified` 반영(`unverified` 101 → **80교**, `needs_manual` 6 → **2교**, 총 **1,053** 모집단위), U-07 잔여 조각 4건 추가 정제(`broken=0`), `build/qa/w2_04_univ_audit_30.md`(42개 단위 출처 감사).
- **Stage D & E (전국 엔진·전수 UI·시각 QA)**:
  - `tests/test_engines_nationwide.js`: 전국 1,811교 대상 6대 분석 엔진 통합 검증.
  - `js/core/url-codec.js`, `js/pages/*.js`, `js/core/shell.js`, `css/*.css`: 북마크·최근조회·모집단위 초성필터·시나리오 이름변경·보고서 섹션 토글·`shortId` 단축 URL(≤150자)·`dataKey` 세션 테스트·전체 초기화 `<dialog>`·7페이지 `canonical`·정확한 키 안내 문구 반영 (`tests/test_ui_exhaustive_browser.py` 54/54 PASS, 4해상도 시각 QA).
- **Stage F (CI·접근성·성능·인쇄·문서 동기화)**:
  - `tests/test_workflows_ci.py`, `tests/test_a11y_axe.py`(14/14, 0 critical/serious), `tests/test_print_crossbrowser.py`(Chromium/Firefox/WebKit + A4 PDF), `tests/test_perf_3g.py`(3G TTI 1860-2010ms), `scripts/verify_doc_sync.py`(동적 과목수 검증), `README.md` V2 현행화 및 V1 모순·금지 어휘 제거.

### Final Quality Remediation (2026-12-06)
- **고교 파서 재현율 집중 개선 (`W2-01`)**: `hwp_native.py`, `gridparse.py`, `curriculum.py`, `15_parse_v2.py`, `tbl.py`, `clean_data_v2.py`, `recover_schools_v2.py` 개선으로 `DEV50 V4` 인메모리 `P=95.54% / R=87.95%` 달성. `harvested_all` 1,111교 재파싱 결과 `verified` **1,266교** (`<15 partial` 42교, `needs_manual` 80교, 과목 **117,928건**, `creditConfirmed` 100,213건/1,516교, `pickLimit` 22,327건/738교) 달성. 신규 비중복 `NEW_HOLDOUT50` 실측 `P=99.41% / R=78.89%`로 정밀도는 통과했으나 재현율(93%) 미달로 `W2-01`은 `IN_PROGRESS` 유지(`build/qa/w2_01_root_cause_analysis.md`, `build/qa/w2_01_before_after_comparison.md`).
- **데이터 신뢰도·대학 `serviceSubjectId` 연계 (`W2-04`)**: `subjects_master.json` 166종 확장, `clean_universities_v2.py` 실연계율 **99.85%(3,953/3,959)** 달성, `coverageScope.completeness == 'full'`을 3학년·5대 교과군 완전성 기준으로 엄격 분리(`verified` 1,266교 중 1,115교만 `full`).
- **엔진 실효성·UI 일치 (`W3-01`~`W3-06`)**: `data-loader.js` `_vdict` 전파, `match-engine.js` compact 배열 복원, `constraint-engine.js` `GROUP_MEMBERS` 해석 및 `group`/`groupId` 통일, `report-engine.js` HTML 섹션 4·5 및 `escHtml(0)` 복구. 8대 계열×1,811교 검증(`totalFeasible=2,937`, `totalInfeasible=4,759`, `pickSchools=738`) 및 Playwright `tests/test_engine_ui_parity.py` 통과.
- **홈 3G TTI(`W5-03`) & 시각 검수 패키지(`W5-06`)**: `data/stats_summary.json`(140B) preload·검색 색인 지연 로드·`css/print.css` `media="print"`로 **`index.html` 3G Fast TTI `651ms`**(`<=1500ms`) 달성. `scripts/capture_inspection_pack.py`로 9화면×2해상도(18 PNG) 및 `build/qa/sample_report_a4.pdf`(252KB) 생성, `docs/LOCAL_INSPECTION_GUIDE.md` 및 `docs/TEST_TRACEABILITY_MATRIX.md` 갱신.

### NEIS Open API Real Integration & Pre-Deploy Checks (2026-12-06)
- **전국 1,811교 NEIS 실수집 및 정적 병합 (`W2-06` -> `VERIFIED`)**: `scripts/37_neis_timetable.py`(`.env` 자동 로드·`--no-dotenv` 가드·과목명 정제) 및 `scripts/collect_neis_nationwide.py`를 통해 학교코드 **1,787/1,811교(98.67%)**, 학급정보 **1,786교**, 2025·2026 시간표 **1,785교(98.56%)** 실수집 완료. `verified_opened` **78,543/121,762건** 및 `sc.neis.neisOnlySubjects` 분리 수록, `data/neis_summary.json`·`build/qa/neis_collection_report.md` 생성.
- **NEIS 연계 `W2-01` 재현율 개선 (`V5`)**: NEIS 단독 관측 과목 단서로 `curriculum.py`(학년 병합+1/2 2단 헤더, PyMuPDF 결합 헤더 `11학기`/`학년2학기`) 및 `15_parse_v2.py` 셀 개행 다중과목 보존 적용 → 전국 `verified` **1,284교**, `<15 partial` **37교**, `cov='full'` **1,160교**, 과목 **121,762건**, `NEW_HOLDOUT50 P=99.39% · R=85.08%`(+6.19%p 향상, 목표 93% 미달로 `IN_PROGRESS` 유지).
- **운영 환경(정적 + 선택적 브라우저 실시간 CORS) 및 배포 전 HTML 정정**: `js/services/neis-live.js` 신설 및 `guide.html`/`schools.html`/`planner.html`/`report-engine.js` 연동(브라우저 `open.neis.go.kr` 실 CORS 응답·정적 기준일 vs 실시간 조회시각 분리·`sessionStorage` 키 격리·오류 폴백 확인). 7개 HTML `<link rel="canonical">` 및 `sitemap.xml`/`robots.txt`를 실제 GitHub Pages URL(`https://kundeuk-cmyk.github.io/subject-compass-sample`)로 통일. `tests/test_neis_browser_live.py` 추가 및 `DECISION_LOG.md` `DEC-011` 기록.

### Audit Defect Remediation & V6 Release Readiness (2026-12-06)
- **NEIS 입학년도·학기 엄격 매칭(P0) & 안전 매핑/재개(`W2-06`)**: `37_neis_timetable.py`·`collect_neis_nationwide.py`·`neis-live.js`·`cohort.js`·`match-engine.js`·`shell.js`·`schools.js`·`planner.js`·`guide.js`·`report-engine.js`에 `observations`(`inferredCohort`) 스키마 및 기본/연도별 `versions` 엄격 매칭 적용(`verified_opened` **45,060건** / 타 연도·학기 참고이력 **37,736건** 분리). `cands[0]` 임의 선택 제거(`ambiguous=0`), 미매핑 24교 근거 재분류(`closed_school` 19·`merged_or_consolidated` 3·`code_or_kind_mismatch` 1·`mapping_failed` 1), 동적 연도·학기·윈도우, 페이지네이션 부분수집 판별, 실패 학기만 선택 재수집, `--limit` 기존 데이터 보존, 수도권 20교 증적(`build/qa/w2_06_metro20_evidence.md`) 완료.
- **V6 `공통수학1/2`·`공통영어1/2` 복원 & `W2-01` 조기종료 개선**: `clean_data_v2.py`·`15_parse_v2.py`·`tbl.py`·`recover_schools_v2.py`·`audit_partial_quality.py` 수정 및 전국 재적용 → `verified` **1,292교**, `cov='full'` **1,176교**(`sourceCoverageEvidence` 충족), `<15 partial` **36교**, `needs_manual` **79교**, 과목 **126,052건**, `NEW_HOLDOUT50 P=99.54%·R=89.99%`, `FINAL_INDEPENDENT50(50/0) P=96.46%·R=89.33%` (`IN_PROGRESS` 유지).
- **SEO·보안 강화 로컬 미리보기 서버**: `scripts/38_build_seo.py`(XML 파싱·JSON-LD 파싱·exact canonical·동적 lastmod) 및 `scripts/safe_static_server.py`(HTTP 403 차단 `.env`·`build/`·`scripts/`·`tests/`) 구현 및 `tests/test_safe_server.py` 등록(`DECISION_LOG.md` `DEC-012`).
