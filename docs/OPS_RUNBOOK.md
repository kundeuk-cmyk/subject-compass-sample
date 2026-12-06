# OPS_RUNBOOK.md — 과목나침반 V2 운영·갱신·롤백 매뉴얼

> **적용 버전**: V2 (`2026-12-06`) · **핵심 원칙**: 자동화는 감지·검증(`--dry-run`)까지, 운영 데이터 반영(`--apply`) 및 프로덕션 배포는 반드시 관리자 사전 승인 후 실행한다.

---

## 1. 3단계 검증 체계 (일반 CI / 로컬 원문 감사 / 실 API 통합)

| 검증 구분 | 실행 명령 | 검증 범위 | 실행 조건 · 전제 |
|---|---|---|---|
| **1) 일반 CI 검증 (결정적)** | `python tests/run_all.py --mode ci` | 정책·과목마스터·데이터계약·`sample_split.json`(50+50) & 1,811교 범위·6대 엔진·전국 8계열 통합·NEIS 픽스처/P0/정적/폴백·보안서버·SEO·7페이지 UI·`axe-core`·Chromium/Firefox/WebKit·3G 성능·4페르소나 E2E·드라이런 리허설 (`37` 스위트) | 외부 유료/인증키/공시 서버 호출 없이 재현 가능 (`requirements-ci.txt` + `package-lock.json` + Ubuntu `fonts-noto-cjk` · `tbl.py` WinRT OCR은 `win32`에서만 활성) |
| **2) 로컬 원문 데이터 감사** | `python scripts/eval_w2_01_tp_fp_fn.py`, `python scripts/recover_schools_v2.py` | 원본 PDF/HWP/HWPX 첨부 재파싱, `Dev50/Holdout50/Final50` TP·FP·FN 실측, Windows OCR(`win_ocr.ps1`) | Windows 환경 + 로컬 비공개 `build/` 원문 파일 + `requirements-local-audit.txt` (`pdfplumber`, `rapidocr-onnxruntime`) |
| **3) 실 API 통합 검증** | `python tests/run_all.py --mode live-api` (또는 `--mode full`) | `open.neis.go.kr` CLI 실시간 조회 + 브라우저 CORS 연결/격리 실검증 | 로컬 루트 `.env` 또는 환경변수의 `NEIS_API_KEY` 필수 (소스·저장소·로그 노출 금지) |

보완 경로 URL 생존 확인은 `python scripts/35_verify_remediation_links.py`로 별도 실행합니다.

## 2. 데이터 원천별 정기 갱신 체계 및 연간 갱신 절차 (`W6-03`)

### 2-1. 5대 데이터 원천별 갱신 주기 · 실행 위치 구분

| 데이터 원천 | 갱신 주기 | 자동 감지 (GitHub Actions `data-health.yml`) | 로컬 실행 작업 (원문/OCR/NEIS/반영) |
|---|---|---|---|
| **1) 학교알리미 교육과정 편제표** | 연 1회(4~5월 정기) + 주간 표본 점검 | `27_refresh.py --dry-run --year <연도> --limit 16` 변동 감지 시 자동 이슈 생성 (`exit 0` 포함) | `check_data_updates.bat` / `refresh_data.bat` / `publish_data.bat` (`--apply`, Windows OCR·원문 재파싱) |
| **2) NEIS 학교정보·학기별 시간표** | 학기별(4월·10월) | 비실행 (인증키 비보관 원칙) | 로컬 `.env` `NEIS_API_KEY` 기반 `collect_neis_nationwide.py` + `tests/run_all.py --mode live-api` |
| **3) 대학별 대입 시행계획·권장과목** | 연 1회(4~5월 발표 후) | `validate_data_contract.py` 계약 검증 | `harvest_univ_2028_v2.py` · `apply_univ_expand_v2.py` · `clean_universities_v2.py` |
| **4) 교육부 교육과정·내신 정책** | 고시·훈령 개정 시(수시) | `validate_policy.py` 원문 규칙·산술 검증 | `data/policy/*.json` 원문 근거 대조 갱신 |
| **5) 공동교육과정 등 외부 이수 경로** | 반기별 + 주간 생존 점검 | `35_verify_remediation_links.py` (41개 URL HTTP 2xx/3xx 점검) | `data/remediation.json` 신규 권역 URL·성적규칙 갱신 |

- **4대 연도 축 독립 관리**: `disclosureYear`(공시년도 `--year`), `cohortYear`(고교 입학년도), `academicYear`(실제 수강 학년도), `admissionYear`(대입학년도)는 상호 혼용하지 않고 `27_refresh.py`·`cohort_store.py`에서 독립 추적합니다. 2027학년도 등 미발표 연도 조회 시 서버가 이전 연도로 폴백하면 `disclosureStatus: unpublished`로 기록하며 임의 데이터를 생성하지 않습니다.
- **학교 생애주기 무삭제 원칙**: 폐교(`closed_school`)·통폐합(`merged_or_consolidated`)·교명 변경·수집 실패 시에도 기존 영구 UUID 1,811개와 과거 편제 기록은 절대 삭제하지 않고 보존합니다.

### 2-2. Windows 로컬 실행 배치 (`check_data_updates` · `refresh_data` · `publish_data`)
1. **변경사항 확인 전용**: `check_data_updates.bat [연도] [표본수] [지역]` (`--dry-run` + 링크 41건 점검, `data/` 무변경)
2. **실수집·사본 검증·리포트 생성**: `refresh_data.bat [연도] [표본수] [지역]` (사전 백업 + `--verify-hashes` + 격리 사본 `--apply` + `.env` NEIS 실검증 + `diff_report.md` 생성)
3. **관리자 승인 기반 운영 반영**: `publish_data.bat [연도] [표본수] [지역]` (`diff_report.md` 확인 후 `Y/N` 명시적 승인 시에만 `data/` 백업·`--apply`·색인 재구축·전체 검증·`build_pages_dist.py` 실행, 무인 자동 푸시 금지)

### 2-3. CLI 직접 실행 절차
1. **기준 매니페스트 & Dry-Run(감지 전용 — 원본 무변경)**:
   ```bash
   python scripts/27_refresh.py --bootstrap --year 2026
   python scripts/27_refresh.py --dry-run --year 2026 --verify-hashes
   ```
2. **격리 사본 `--apply` 리허설 (`--data-dir`)**:
   - 실제 `data/` 폴더를 덮어쓰지 않고 사본(`build/qa/w6_03_apply_sandbox/data`)에서 `27_refresh.py --apply --year <연도> --data-dir ...`와 `python scripts/rebuild_indexes_v2.py --verify --data-dir ...`로 무결성·용량 예산(`schools_index.json <= 600KB`, `match_index.json <= 1.3MB`)을 검증합니다.
3. **승인 기반 반영(`--apply`)**:
   - 관리자 승인 확보 후에만 `--apply`를 실행하며 실행 전 `data/` 전체 백업을 생성합니다.

## 3. NEIS 실개설 시간표 검증 (`NEIS_API_KEY`)
- 인증키는 절대 소스코드/저장소에 저장하지 않고 실행 셸 환경변수 `NEIS_API_KEY`로만 주입한다.
  ```powershell
  $env:NEIS_API_KEY="<your-key>"
  python scripts/37_neis_timetable.py --atpt B10 --school-code 7010057 --ay 2026 --sem 1
  ```
- 미설정 시 오프라인 픽스처 검증(`python tests/test_neis_timetable.py`)만 수행한다.

## 4. 운영 배포 및 롤백(Rollback) 절차 (`gh-pages` 기준)

> **주의**: 현재 운영 서비스(`https://kundeuk-cmyk.github.io/subject-compass-sample/`)는 `main` 브랜치가 아니라 공개 정적 자산(80개 파일)만 분리된 **`gh-pages`** 브랜치에서 배포됩니다. 따라서 **`main` 브랜치에서 `git revert`를 실행하는 것만으로는 GitHub Pages 운영 버전이 복원되지 않으며**, 반드시 아래 `gh-pages` 또는 백업 브랜치 기준으로 복원해야 합니다.

### A. V1 직전 안정 상태(`v1-pre-v2-beta`)로 즉시 전체 복구
1. GitHub Pages 배포 소스를 V1 백업 브랜치(`backup/v1-pre-v2-beta`, 커밋 `0c60bdae131c04ac51c7059f2cf1f6dd7ba4807d`)로 전환:
   ```bash
   gh api -X PUT repos/kundeuk-cmyk/subject-compass-sample/pages -f source[branch]=backup/v1-pre-v2-beta -f source[path]=/
   gh api -X POST repos/kundeuk-cmyk/subject-compass-sample/pages/builds
   ```
2. `gh api repos/kundeuk-cmyk/subject-compass-sample/pages/builds/latest`로 `status == "built"` 및 커밋 `0c60bdae...` 반영 확인.

### B. `gh-pages` 이전 배포 커밋으로 부분 롤백 (V2.0 Beta 내 특정 배포 복원)
1. `gh-pages` 이력에서 복원 대상 커밋(`<target-gh-pages-sha>`)을 확인한 뒤, force push 없이 복원 커밋을 생성해 푸시:
   ```bash
   git checkout gh-pages
   git checkout <target-gh-pages-sha> -- .
   git commit -m "rollback(gh-pages): restore live assets from <target-gh-pages-sha>"
   git push origin gh-pages
   ```
2. 소스 저장소(`main`) 동기화가 필요한 경우 `git revert -m 1 <merge-sha>`로 이력을 보존해 되돌립니다.
3. 롤백 직후 `python scripts/verify_live_v2_beta.py --url https://kundeuk-cmyk.github.io/subject-compass-sample/` (또는 V1 확인 시 7페이지 HTTP 200)과 `data/` 1,811교 영구 UUID 보존(`python scripts/rebuild_indexes_v2.py --verify`), `CHANGELOG.md`·`DECISION_LOG.md` 기록을 완료합니다.
