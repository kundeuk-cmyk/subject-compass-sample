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
| **1) 학교알리미 교육과정 편제표** | 연 1회(4~5월 정기) + 주간 순환 점검 | `27_refresh.py --dry-run --rotate-weekly --limit 40 --probe-next-year` (46주 순환으로 1,811교 연간 100% 점검 + 차년도 확인, 기존 미해결 이슈 누적 댓글) | `check_data_updates.bat` (`AUTO`/`ALL`/지역) · `refresh_data.bat` · `publish_data.bat` (`staging_manifest.json` 해시 검증 반영, Windows OCR·원문 재파싱) |
| **2) NEIS 학교정보·학기별 시간표** | 학기별(4월·10월) | 비실행 (인증키 비보관 원칙) | 로컬 `.env` `NEIS_API_KEY` 기반 `collect_neis_nationwide.py` (**배치의 `live-api`는 연결 점검 전용이며 신규 시간표 수집과 구분됨**) |
| **3) 대학별 대입 시행계획·권장과목** | 연 1회(4~5월 발표 후) | `validate_data_contract.py` 계약 검증 | `harvest_univ_2028_v2.py` · `apply_univ_expand_v2.py` · `clean_universities_v2.py` (**공시 배치 범위 외 별도 갱신**) |
| **4) 교육부 교육과정·내신 정책** | 고시·훈령 개정 시(수시) | `validate_policy.py` 원문 규칙·산술 검증 | `data/policy/*.json` 원문 근거 대조 갱신 |
| **5) 공동교육과정 등 외부 이수 경로** | 반기별 + 주간 생존 점검 | `35_verify_remediation_links.py` (41개 URL HTTP 2xx/3xx 점검) | `data/remediation.json` 신규 권역 URL·성적규칙 갱신 |

- **4대 연도 축 및 자동 연도 인식**: `--year` 미지정 시 시스템 당해 연도(`SC_DISCLOSURE_YEAR` 환경변수 또는 `datetime.date.today().year`)를 자동 사용하며, 사용자 지정 연도를 우선합니다. `disclosureYear`·`cohortYear`·`academicYear`·`admissionYear`를 독립 추적하고, `--probe-next-year`로 차년도(`year+1`) 공시 발표 여부도 함께 점검합니다. 미발표 연도 폴백 시 `disclosureStatus: unpublished`로 기록하며 임의 데이터를 생성하지 않습니다.
- **학교 생애주기 무삭제 원칙**: 폐교(`closed_school`)·통폐합(`merged_or_consolidated`)·교명 변경·수집 실패 시에도 기존 영구 UUID 1,811개와 과거 편제 기록은 절대 삭제하지 않고 보존합니다.

### 2-2. Windows 로컬 실행 배치 (`check_data_updates` · `refresh_data` · `publish_data`)
모든 `.bat` 파일은 최상단 `pushd "%~dp0"`가 적용되어 탐색기 더블클릭으로도 프로젝트 루트에서 실행되며, 일시별 백업(`build/backups/data_<label>_YYYYMMDD_HHMMSS/`)을 덮어쓰거나 삭제하지 않고 누적 보존합니다.

1. **변경사항 확인 전용**: `check_data_updates.bat [연도|AUTO] [표본수|ALL] [지역]`
   - 기본값(`AUTO`): 당해 연도 자동 인식, 체크포인트(`--rotate`) 40교 순환 + 차년도(`year+1`) 발표 확인 + 링크 41건 점검(`data/` 무변경).
   - 전국 전체 확인: `check_data_updates.bat AUTO ALL` (`--limit 0`).
2. **실수집·사본 검증·매니페스트 생성**: `refresh_data.bat [연도|AUTO] [표본수|ALL] [지역]`
   - 일시별 `pre_refresh` 백업 보존 → `--verify-hashes --probe-next-year` 수집 → 격리 사본(`build/qa/staged_refresh/data`) `--apply` 및 `rebuild_indexes_v2.py --verify` → NEIS API **연결 확인**(신규 수집 아님) → `build/qa/staged_refresh/staging_manifest.json` 생성(대상 연도·지역·범위·원본 해시·사본 해시·원천별 갱신 구분·검증 결과 기록).
   - 전국 전체 수집: `refresh_data.bat AUTO ALL`.
3. **해시 검증 반영 · 완전 롤백 · 별도 승인 배포**: `publish_data.bat [매니페스트_경로]`
   - 공시자료를 재수집·재파싱하지 않고, `staging_manifest.json`의 `sourceTreeSha256` 및 `stagedTreeSha256`이 현재 `data/`·사본과 모두 일치할 때만 `pre_publish` 일시별 백업 생성 후 반영합니다.
   - 검증 실패 시 `ops_staging.py rollback`으로 반영 이후 **신규 생성된 파일까지 제거**하여 이전 `treeSha256`과 완전히 일치하도록 복원합니다.
   - 반영 완료 후 **별도 2차 관리자 `[Y/N]` 확인**을 거쳐 `ops_staging.py deploy-bundle`로 `main` 및 `gh-pages` 배포와 운영 URL 확인을 진행할 수 있습니다(거부 시 로컬 상태 유지, 무인 자동 푸시 금지).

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
