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

echo ====================================================================
echo  과목나침반 연간 공시 데이터 운영 반영 [관리자 승인 필요]
echo ====================================================================
echo 대상 공시년도: %TARGET_YEAR%
if not exist "build\yearly\%TARGET_YEAR%\diff_report.md" goto :ERR_NO_REPORT

echo --- 변경 리포트 미리보기 [상위 30줄] ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Content -Encoding UTF8 'build\yearly\%TARGET_YEAR%\diff_report.md' | Select-Object -First 30"
echo ----------------------------------------

set "APPROVAL="
set /p "APPROVAL=위 변경 리포트를 검토했으며 운영 data 반영을 승인합니까? [Y/N]: "
if /I "%APPROVAL%"=="Y" goto :DO_PUBLISH
echo [ABORT] 관리자 승인 거부 - 운영 데이터 및 배포 번들을 변경하지 않고 종료합니다.
exit /b 2

:DO_PUBLISH
echo [1/5] 운영 data 전체 사전 백업 - build\backups\data_pre_publish_%TARGET_YEAR%
if exist "build\backups\data_pre_publish_%TARGET_YEAR%" rmdir /s /q "build\backups\data_pre_publish_%TARGET_YEAR%"
mkdir "build\backups\data_pre_publish_%TARGET_YEAR%" 2>nul
xcopy /E /I /Q /Y "data" "build\backups\data_pre_publish_%TARGET_YEAR%" >nul
if errorlevel 1 goto :ERR_RUN

echo [2/5] 운영 data 반영 [--apply]
if "%TARGET_AREA%"=="" goto :PUB_ALL
python scripts\27_refresh.py --apply --year %TARGET_YEAR% --area "%TARGET_AREA%" --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_ROLLBACK
goto :PUB_REBUILD

:PUB_ALL
python scripts\27_refresh.py --apply --year %TARGET_YEAR% --limit %TARGET_LIMIT%
if errorlevel 1 goto :ERR_ROLLBACK

:PUB_REBUILD
echo [3/5] 색인 재구축 및 전체 통합 검증
python scripts\rebuild_indexes_v2.py --verify
if errorlevel 1 goto :ERR_ROLLBACK
python tests\run_all.py --mode full
if errorlevel 1 goto :ERR_ROLLBACK

echo [4/5] 공개 정적 자산 번들 빌드 [build\pages_dist]
python scripts\build_pages_dist.py
if errorlevel 1 goto :ERR_ROLLBACK

echo [5/5] 운영 data 반영 및 검증 완료 [무인 자동 git push 미실행]
echo 다음 단계: build\git_deploy_repo 에서 diff 검토 후 main 및 gh-pages 에 수동 배포하세요.
exit /b 0

:ERR_NO_REPORT
echo [ERROR] build\yearly\%TARGET_YEAR%\diff_report.md 가 없습니다. 먼저 refresh_data.bat %TARGET_YEAR% 를 실행하세요.
exit /b 1

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
exit /b 1

:ERR_ROLLBACK
echo [ERROR] 검증 실패 - 운영 data 백업에서 즉시 복원합니다.
xcopy /E /I /Q /Y "build\backups\data_pre_publish_%TARGET_YEAR%" "data" >nul
echo [ROLLBACK] data 폴더를 백업 상태로 복원했습니다.
exit /b 1
