@echo off
chcp 65001 >nul
setlocal EnableExtensions
pushd "%~dp0"

if not exist "scripts\27_refresh.py" goto :ERR_DIR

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
set "ROT_FLAG=--rotate"
set "BUDGET_SEC=180"
if "%ARG_LIMIT%"=="" set "TARGET_LIMIT=40"
if "%ARG_LIMIT%"=="" goto :PARSE_AREA
if /I "%ARG_LIMIT%"=="ALL" goto :SET_ALL_LIMIT
if "%ARG_LIMIT%"=="0" goto :SET_ALL_LIMIT
set "TARGET_LIMIT=%ARG_LIMIT%"
set "BUDGET_SEC=360"
goto :PARSE_AREA

:SET_ALL_LIMIT
set "TARGET_LIMIT=0"
set "ROT_FLAG="
set "BUDGET_SEC=7200"

:PARSE_AREA
set "TARGET_AREA=%~3"
if /I "%TARGET_AREA%"=="ALL" set "TARGET_AREA="

echo ====================================================================
echo  과목나침반 공시 변경 점검 [사용법: check_data_updates.bat [연도^|AUTO] [표본수^|ALL] [지역]]
echo ====================================================================
echo [1/4] 작업 루트 폴더: %CD%
echo [INFO] 대상 연도=%TARGET_YEAR% [차년도 자동 탐색 포함] / 표본=%TARGET_LIMIT% [0=전국전체]

if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if "%%A"=="NEIS_API_KEY" set "NEIS_API_KEY=%%B"
if defined NEIS_API_KEY goto :KEY_OK
echo [INFO] .env NEIS_API_KEY 미설정 - 공시 및 링크 점검만 진행합니다.
goto :RUN_CHECKS

:KEY_OK
echo [INFO] .env NEIS_API_KEY 로드 완료 [값 비노출]

:RUN_CHECKS
echo [2/4] %TARGET_YEAR%학년도 학교알리미 공시 순환 점검 및 차년도 발표 확인 [dry-run]
if "%TARGET_AREA%"=="" goto :RUN_ALL_AREA
python scripts\27_refresh.py --dry-run --probe-next-year %ROT_FLAG% --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT% --budget %BUDGET_SEC%
if errorlevel 1 goto :ERR_RUN
goto :LINK_CHECK

:RUN_ALL_AREA
python scripts\27_refresh.py --dry-run --probe-next-year %ROT_FLAG% --year %TARGET_YEAR% --limit %TARGET_LIMIT% --budget %BUDGET_SEC%
if errorlevel 1 goto :ERR_RUN

:LINK_CHECK
echo [3/4] 외부 이수 보완 경로 URL 생존 확인
python scripts\35_verify_remediation_links.py
if errorlevel 1 goto :ERR_RUN

echo [4/4] 리포트: build\yearly\%TARGET_YEAR%\diff_report.md
echo [INFO] NEIS 시간표 신규 수집 및 대학 권장과목 갱신은 별도 절차로 관리됩니다.
echo [OK] 공시 변경 확인 완료 [운영 data 폴더는 변경되지 않았습니다]
popd
exit /b 0

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
popd
exit /b 1

:ERR_RUN
echo [ERROR] 공시 또는 링크 점검 중 오류가 발생했습니다.
popd
exit /b 1
