@echo off
chcp 65001 >nul
setlocal EnableExtensions
pushd "%~dp0"

if not exist "scripts\27_refresh.py" goto :ERR_DIR
if not exist "scripts\ops_staging.py" goto :ERR_DIR

set "ARG_YEAR=%~1"
if "%ARG_YEAR%"=="" goto :AUTO_YEAR
if /I "%ARG_YEAR%"=="AUTO" goto :AUTO_YEAR
set "TARGET_YEAR=%ARG_YEAR%"
goto :PARSE_LIMIT

:AUTO_YEAR
for /f %%Y in ('python -c "import datetime; print(datetime.date.today().year)"') do set "TARGET_YEAR=%%Y"
if "%TARGET_YEAR%"=="" goto :ERR_RUN

:PARSE_LIMIT
set "ARG_LIMIT=%~2"
set "BUDGET_SEC=240"
if "%ARG_LIMIT%"=="" set "TARGET_LIMIT=24"
if "%ARG_LIMIT%"=="" goto :PARSE_AREA
if /I "%ARG_LIMIT%"=="ALL" goto :SET_ALL_LIMIT
if "%ARG_LIMIT%"=="0" goto :SET_ALL_LIMIT
set "TARGET_LIMIT=%ARG_LIMIT%"
set "BUDGET_SEC=600"
goto :PARSE_AREA

:SET_ALL_LIMIT
set "TARGET_LIMIT=0"
set "BUDGET_SEC=7200"

:PARSE_AREA
set "TARGET_AREA=%~3"
if /I "%TARGET_AREA%"=="ALL" set "TARGET_AREA="
set "AREA_LABEL=%TARGET_AREA%"
if "%AREA_LABEL%"=="" set "AREA_LABEL=ALL"

echo ====================================================================
echo  과목나침반 공시 격리 사본 갱신 및 검증 [연도=%TARGET_YEAR%, 표본=%TARGET_LIMIT%, 지역=%AREA_LABEL%]
echo  전국 전체 수집 예시: refresh_data.bat AUTO ALL
echo ====================================================================

if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if "%%A"=="NEIS_API_KEY" set "NEIS_API_KEY=%%B"
if defined NEIS_API_KEY goto :HAS_KEY
echo [WARN] .env NEIS_API_KEY 미설정 - NEIS 실 API 연결 확인은 건너뜁니다.
goto :STEP_BACKUP

:HAS_KEY
echo [INFO] .env NEIS_API_KEY 자동 로드 완료 [출력 금지]

:STEP_BACKUP
echo [1/5] 일시별 운영 data 전체 백업 생성 [기존 백업 보존]
set "PRE_REFRESH_BAK="
for /f "usebackq tokens=1,* delims==" %%A in (`python scripts\ops_staging.py backup --data-dir data --backup-root build\backups --label pre_refresh`) do (
  if "%%A"=="BACKUP_DIR" set "PRE_REFRESH_BAK=%%B"
  if "%%A"=="BACKUP_TREE_SHA256" echo [BACKUP] treeSha256=%%B
)
if "%PRE_REFRESH_BAK%"=="" goto :ERR_RUN
echo [BACKUP] 경로: %PRE_REFRESH_BAK%

echo [2/5] 공시 매니페스트 및 실시간 변경 수집 [dry-run --verify-hashes --probe-next-year]
if not exist "build\yearly\%TARGET_YEAR%\manifest.json" python scripts\27_refresh.py --bootstrap --year %TARGET_YEAR%
if "%TARGET_AREA%"=="" goto :COLLECT_ALL
python scripts\27_refresh.py --dry-run --verify-hashes --probe-next-year --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT% --budget %BUDGET_SEC%
if errorlevel 1 goto :ERR_RUN
goto :SANDBOX_PREP

:COLLECT_ALL
python scripts\27_refresh.py --dry-run --verify-hashes --probe-next-year --year %TARGET_YEAR% --limit %TARGET_LIMIT% --budget %BUDGET_SEC%
if errorlevel 1 goto :ERR_RUN

:SANDBOX_PREP
echo [3/5] 격리 사본 apply 및 색인·UUID 검증 - build\qa\staged_refresh\data
if exist "build\qa\staged_refresh\data" rmdir /s /q "build\qa\staged_refresh\data"
mkdir "build\qa\staged_refresh\data" 2>nul
xcopy /E /I /Q /Y "data" "build\qa\staged_refresh\data" >nul
if errorlevel 1 goto :ERR_RUN

if "%TARGET_AREA%"=="" goto :APPLY_SANDBOX_ALL
python scripts\27_refresh.py --apply --probe-next-year --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT% --budget %BUDGET_SEC% --data-dir "build\qa\staged_refresh\data"
if errorlevel 1 goto :ERR_RUN
goto :VERIFY_SANDBOX

:APPLY_SANDBOX_ALL
python scripts\27_refresh.py --apply --probe-next-year --year %TARGET_YEAR% --limit %TARGET_LIMIT% --budget %BUDGET_SEC% --data-dir "build\qa\staged_refresh\data"
if errorlevel 1 goto :ERR_RUN

:VERIFY_SANDBOX
python scripts\rebuild_indexes_v2.py --verify --data-dir "build\qa\staged_refresh\data"
if errorlevel 1 goto :ERR_RUN

echo [4/5] NEIS API 연결 확인 [신규 시간표 수집과는 별도]
set "NEIS_CHECK_STATUS=offline_fixture_only"
if not defined NEIS_API_KEY goto :SKIP_NEIS
python tests\run_all.py --mode live-api
if errorlevel 1 goto :ERR_RUN
set "NEIS_CHECK_STATUS=api_connection_test_only"
goto :WRITE_MANIFEST

:SKIP_NEIS
echo [INFO] NEIS_API_KEY 없음 - 오프라인 픽스처 검증만 실행
python tests\test_neis_timetable.py
if errorlevel 1 goto :ERR_RUN

:WRITE_MANIFEST
echo [INFO] NEIS 및 대학 권장과목 데이터는 본 공시 사본 갱신과 구분되어 별도 절차로 수집됩니다.
echo [5/5] 검증 완료 사본 매니페스트 생성 - build\qa\staged_refresh\staging_manifest.json
python scripts\ops_staging.py write-manifest --year %TARGET_YEAR% --area "%AREA_LABEL%" --limit %TARGET_LIMIT% --source-dir data --staged-dir "build\qa\staged_refresh\data" --diff-json "build\yearly\%TARGET_YEAR%\diff.json" --out "build\qa\staged_refresh\staging_manifest.json" --index-verify-ok 1 --neis-check-status %NEIS_CHECK_STATUS% --pre-refresh-backup "%PRE_REFRESH_BAK%"
if errorlevel 1 goto :ERR_RUN

echo [OK] 사본 검증 및 매니페스트 작성 완료
echo 리포트 확인: build\yearly\%TARGET_YEAR%\diff_report.md
echo 사본 매니페스트: build\qa\staged_refresh\staging_manifest.json
echo 운영 반영 승인을 진행하려면 publish_data.bat 를 실행하세요.
popd
exit /b 0

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
popd
exit /b 1

:ERR_RUN
echo [ERROR] 갱신 또는 사본 검증 단계에서 실패했습니다. 운영 data 폴더는 유지됩니다.
popd
exit /b 1
