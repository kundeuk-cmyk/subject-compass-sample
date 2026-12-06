@echo off
chcp 65001 >nul
setlocal EnableExtensions

set "TARGET_YEAR=2026"
if not "%~1"=="" set "TARGET_YEAR=%~1"
set "TARGET_LIMIT=24"
if not "%~2"=="" set "TARGET_LIMIT=%~2"
set "TARGET_AREA=%~3"

if not exist "scripts\27_refresh.py" goto :ERR_DIR

if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if "%%A"=="NEIS_API_KEY" set "NEIS_API_KEY=%%B"
if defined NEIS_API_KEY goto :HAS_KEY
echo [WARN] .env NEIS_API_KEY 미설정 - NEIS 실 API 검증은 건너뜁니다.
goto :STEP_BACKUP

:HAS_KEY
echo [INFO] .env NEIS_API_KEY 자동 로드 완료 [출력 금지]

:STEP_BACKUP
echo [1/5] 운영 data 전체 백업 - build\backups\data_pre_refresh_%TARGET_YEAR%
if exist "build\backups\data_pre_refresh_%TARGET_YEAR%" rmdir /s /q "build\backups\data_pre_refresh_%TARGET_YEAR%"
mkdir "build\backups\data_pre_refresh_%TARGET_YEAR%" 2>nul
xcopy /E /I /Q /Y "data" "build\backups\data_pre_refresh_%TARGET_YEAR%" >nul
if errorlevel 1 goto :ERR_RUN

echo [2/5] 공시 매니페스트 및 실시간 변경 수집 [dry-run --verify-hashes]
if not exist "build\yearly\%TARGET_YEAR%\manifest.json" python scripts\27_refresh.py --bootstrap --year %TARGET_YEAR%
if "%TARGET_AREA%"=="" goto :COLLECT_ALL
python scripts\27_refresh.py --dry-run --verify-hashes --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_RUN
goto :SANDBOX_PREP

:COLLECT_ALL
python scripts\27_refresh.py --dry-run --verify-hashes --year %TARGET_YEAR% --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_RUN

:SANDBOX_PREP
echo [3/5] 격리 사본 apply 및 색인·UUID 검증 - build\qa\w6_03_refresh_sandbox\data
if exist "build\qa\w6_03_refresh_sandbox\data" rmdir /s /q "build\qa\w6_03_refresh_sandbox\data"
mkdir "build\qa\w6_03_refresh_sandbox\data" 2>nul
xcopy /E /I /Q /Y "data" "build\qa\w6_03_refresh_sandbox\data" >nul
if errorlevel 1 goto :ERR_RUN

if "%TARGET_AREA%"=="" goto :APPLY_SANDBOX_ALL
python scripts\27_refresh.py --apply --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT% --data-dir "build\qa\w6_03_refresh_sandbox\data"
if errorlevel 1 goto :ERR_RUN
goto :VERIFY_SANDBOX

:APPLY_SANDBOX_ALL
python scripts\27_refresh.py --apply --year %TARGET_YEAR% --limit %TARGET_LIMIT% --data-dir "build\qa\w6_03_refresh_sandbox\data"
if errorlevel 1 goto :ERR_RUN

:VERIFY_SANDBOX
python scripts\rebuild_indexes_v2.py --verify --data-dir "build\qa\w6_03_refresh_sandbox\data"
if errorlevel 1 goto :ERR_RUN

echo [4/5] NEIS 실 API 검증 실행
if not defined NEIS_API_KEY goto :SKIP_NEIS
python tests\run_all.py --mode live-api
if errorlevel 1 goto :ERR_RUN
goto :SHOW_REPORT

:SKIP_NEIS
echo [INFO] NEIS_API_KEY 없음 - 오프라인 픽스처 검증 실행
python tests\test_neis_timetable.py
if errorlevel 1 goto :ERR_RUN

:SHOW_REPORT
echo [5/5] 변경 리포트 생성 완료: build\yearly\%TARGET_YEAR%\diff_report.md
echo 리포트 검토 후 운영 반영을 승인하려면 publish_data.bat %TARGET_YEAR% 를 실행하세요.
exit /b 0

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
exit /b 1

:ERR_RUN
echo [ERROR] 갱신 또는 사본 검증 단계에서 실패했습니다. 운영 data 폴더는 유지됩니다.
exit /b 1
