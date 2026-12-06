@echo off
chcp 65001 >nul
setlocal EnableExtensions

set "TARGET_YEAR=2026"
if not "%~1"=="" set "TARGET_YEAR=%~1"
set "TARGET_LIMIT=24"
if not "%~2"=="" set "TARGET_LIMIT=%~2"
set "TARGET_AREA=%~3"

echo [1/4] 작업 폴더 확인: %CD%
if not exist "scripts\27_refresh.py" goto :ERR_DIR

if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if "%%A"=="NEIS_API_KEY" set "NEIS_API_KEY=%%B"
if defined NEIS_API_KEY goto :KEY_OK
echo [INFO] .env NEIS_API_KEY 미설정 - 공시 및 링크 점검만 진행합니다.
goto :RUN_CHECKS

:KEY_OK
echo [INFO] .env NEIS_API_KEY 로드 완료 [값 비노출]

:RUN_CHECKS
echo [2/4] %TARGET_YEAR%학년도 학교알리미 공시 변경 감지 [dry-run, 표본 %TARGET_LIMIT%교]
if "%TARGET_AREA%"=="" goto :RUN_ALL_AREA
python scripts\27_refresh.py --dry-run --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_RUN
goto :LINK_CHECK

:RUN_ALL_AREA
python scripts\27_refresh.py --dry-run --year %TARGET_YEAR% --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_RUN

:LINK_CHECK
echo [3/4] 외부 이수 보완 경로 URL 생존 확인
python scripts\35_verify_remediation_links.py
if errorlevel 1 goto :ERR_RUN

echo [4/4] 변경 리포트 위치: build\yearly\%TARGET_YEAR%\diff_report.md
echo [OK] 공시 변경 확인 완료 [운영 data 폴더는 변경되지 않았습니다]
exit /b 0

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
exit /b 1

:ERR_RUN
echo [ERROR] 공시 또는 링크 점검 중 오류가 발생했습니다.
exit /b 1
