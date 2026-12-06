# OPS_RUNBOOK.md — 과목나침반 V2 운영·갱신·롤백 매뉴얼

> **적용 버전**: V2 (`2026-12-06`) · **핵심 원칙**: 자동화는 감지·검증(`--dry-run`)까지, 운영 데이터 반영(`--apply`) 및 프로덕션 배포는 반드시 관리자 사전 승인 후 실행한다.

---

## 1. 일상 검증 절차 (CI & 로컬)
1. 통합 회귀 실행:
   ```bash
   python tests/run_all.py
   ```
2. 보완 경로 URL 생존 확인:
   ```bash
   python scripts/35_verify_remediation_links.py
   ```
3. 정책·과목 마스터·데이터 계약 확인:
   ```bash
   python scripts/validate_policy.py
   python scripts/build_subjects_master.py --verify
   python scripts/validate_data_contract.py
   ```

## 2. 연간·정기 공시 데이터 갱신 절차 (`W6-03`)
1. **Dry-Run(감지 전용 — 원본 무변경)**:
   ```bash
   python scripts/27_refresh.py --dry-run
   ```
2. **임시 사본 리허설**:
   - 실제 `data/` 폴더를 덮어쓰지 않고 임시 사본 디렉토리에서 빌드 결과를 확인하고 `python scripts/audit_partial_quality.py --verify` 및 `python scripts/rebuild_indexes_v2.py --verify`로 무결성·용량 예산(`schools_index.json <= 600KB`, `match_index.json <= 1.3MB`)을 검증한다.
3. **승인 기반 반영(`--apply`)**:
   - 관리자 승인 확보 후에만 `--apply`를 실행하며 실행 전 `data/` 전체 백업을 생성한다.

## 3. NEIS 실개설 시간표 검증 (`NEIS_API_KEY`)
- 인증키는 절대 소스코드/저장소에 저장하지 않고 실행 셸 환경변수 `NEIS_API_KEY`로만 주입한다.
  ```powershell
  $env:NEIS_API_KEY="<your-key>"
  python scripts/37_neis_timetable.py --atpt B10 --school-code 7010057 --ay 2026 --sem 1
  ```
- 미설정 시 오프라인 픽스처 검증(`python tests/test_neis_timetable.py`)만 수행한다.

## 4. 롤백(Rollback) 절차
1. `data/` 스냅샷 백업 복원 (또는 이전 릴리스 아티팩트 복구).
2. `python scripts/rebuild_indexes_v2.py --verify` 및 `python tests/run_all.py` 재실행으로 1,811교 영구 UUID 및 화면 정상 동작 확인.
3. `CHANGELOG.md` 및 `DECISION_LOG.md`에 롤백 사유·시각 기록.
