@echo off
chcp 65001 >nul
setlocal EnableExtensions
pushd "%~dp0"

if not exist "scripts\ops_staging.py" goto :ERR_DIR
set "MANIFEST_PATH=%~1"
if "%MANIFEST_PATH%"=="" set "MANIFEST_PATH=build\qa\staged_refresh\staging_manifest.json"
if not exist "%MANIFEST_PATH%" goto :ERR_NO_MANIFEST

if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if "%%A"=="NEIS_API_KEY" set "NEIS_API_KEY=%%B"

echo ====================================================================
echo  과목나침반 검증 완료 사본 운영 반영 및 배포 [관리자 승인 필요]
echo ====================================================================
python scripts\ops_staging.py show-manifest --manifest "%MANIFEST_PATH%"
if errorlevel 1 goto :ERR_RUN

set "TARGET_YEAR="
for /f "usebackq delims=" %%Y in (`python -c "import json; print(json.load(open(r'%MANIFEST_PATH%', encoding='utf-8')).get('targetYear', ''))"`) do set "TARGET_YEAR=%%Y"
if not exist "build\yearly\%TARGET_YEAR%\diff_report.md" goto :SKIP_REPORT_PREVIEW
echo --- 변경 리포트 미리보기 [상위 25줄] ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Content -Encoding UTF8 'build\yearly\%TARGET_YEAR%\diff_report.md' | Select-Object -First 25"
echo ----------------------------------------

:SKIP_REPORT_PREVIEW

set "APPROVAL="
set /p "APPROVAL=위 매니페스트 해시와 검증 결과를 확인했으며 재수집 없이 사본을 운영 data 에 반영합니까? [Y/N]: "
if /I "%APPROVAL%"=="Y" goto :DO_PUBLISH
echo [ABORT] 관리자 승인 거부 - 운영 데이터 및 배포 번들을 변경하지 않고 종료합니다.
popd
exit /b 2

:DO_PUBLISH
echo [1/4] 해시 일치 검증 · 일시별 사전 백업 · 검증 사본 운영 data 반영 [재수집·재파싱 없음]
set "PRE_PUB_BACKUP="
for /f "usebackq tokens=1,* delims==" %%A in (`python scripts\ops_staging.py publish --manifest "%MANIFEST_PATH%" --target-data-dir data --backup-root build\backups`) do (
  if "%%A"=="PUBLISH_BACKUP_DIR" set "PRE_PUB_BACKUP=%%B"
  if "%%A"=="PUBLISH_BACKUP_SHA256" echo [BACKUP] pre_publish treeSha256=%%B
  if "%%A"=="PUBLISH_APPLIED_OK" echo [APPLY] %%B
)
if errorlevel 1 goto :ERR_PUBLISH_FAIL
if "%PRE_PUB_BACKUP%"=="" goto :ERR_PUBLISH_FAIL

echo [2/4] 색인 재구축 및 전체 통합 검증 [rebuild_indexes_v2 + run_all]
python scripts\rebuild_indexes_v2.py --verify
if errorlevel 1 goto :ERR_ROLLBACK
python tests\run_all.py --mode full
if errorlevel 1 goto :ERR_ROLLBACK

echo [3/4] 공개 정적 자산 번들 빌드 [build\pages_dist]
python scripts\build_pages_dist.py
if errorlevel 1 goto :ERR_ROLLBACK

echo [4/4] 운영 data 반영 및 build\pages_dist 검증 완료
set "DEPLOY_OK="
set /p "DEPLOY_OK=검증된 정적 번들을 main 및 gh-pages 에 배포하고 운영 URL 을 검증합니까? [Y/N]: "
if /I "%DEPLOY_OK%"=="Y" goto :DO_DEPLOY
echo [INFO] 원격 배포를 건너뛰었습니다. 로컬 운영 data 와 build\pages_dist 반영만 완료되었습니다.
popd
exit /b 0

:DO_DEPLOY
if not exist "build\git_deploy_repo\.git" goto :ERR_NO_REPO
python scripts\ops_staging.py deploy-bundle --dist-dir build\pages_dist --repo-dir build\git_deploy_repo --source-data-dir data --main-branch main --pages-branch gh-pages --push --verify-url "https://kundeuk-cmyk.github.io/subject-compass-sample/"
if errorlevel 1 goto :ERR_DEPLOY
echo [OK] main 및 gh-pages 원격 배포와 운영 URL 검증을 완료했습니다.
popd
exit /b 0

:ERR_NO_MANIFEST
echo [ERROR] 검증 사본 매니페스트가 없습니다: %MANIFEST_PATH%
echo         먼저 refresh_data.bat 를 실행해 사본과 매니페스트를 생성하세요.
popd
exit /b 1

:ERR_DIR
echo [ERROR] 프로젝트 루트 폴더에서 실행하세요.
popd
exit /b 1

:ERR_RUN
echo [ERROR] 매니페스트 조회 중 오류가 발생했습니다.
popd
exit /b 1

:ERR_PUBLISH_FAIL
echo [ERROR] 매니페스트 또는 해시 불일치로 운영 data 반영을 차단했습니다. 운영 data 는 무변경입니다.
popd
exit /b 1

:ERR_ROLLBACK
echo [ERROR] 검증 실패 - 일시별 백업(%PRE_PUB_BACKUP%)에서 신규 생성 파일 포함 SHA-256 완전 복원을 실행합니다.
python scripts\ops_staging.py rollback --backup-dir "%PRE_PUB_BACKUP%" --target-data-dir data
if errorlevel 1 goto :ERR_ROLLBACK_FAIL
echo [ROLLBACK] data 폴더를 백업 상태와 SHA-256 완전 일치로 복원했습니다.
popd
exit /b 1

:ERR_ROLLBACK_FAIL
echo [CRITICAL] 자동 롤백 중 오류가 발생했습니다. %PRE_PUB_BACKUP% 을 확인하세요.
popd
exit /b 1

:ERR_NO_REPO
echo [ERROR] build\git_deploy_repo 저장소가 없습니다. 로컬 반영은 유지됩니다.
popd
exit /b 1

:ERR_DEPLOY
echo [ERROR] 원격 배포 또는 운영 URL 검증에 실패했습니다.
popd
exit /b 1
