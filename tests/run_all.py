#!/usr/bin/env python3
"""통합 회귀 테스트 러너 — Phase별 엔진·정책·계약·브라우저 검증을 순차 실행한다.

실행 모드:
  --mode full     : 로컬 전체 검증(37개 스위트 + .env 기반 NEIS 실 API 통합 검증 포함, 기본값)
  --mode ci       : 일반 CI 결정적 검증(37개 스위트 전수, 실 외부 NEIS API 호출 서브검증만 분리)
  --mode live-api : .env 또는 환경변수의 NEIS_API_KEY를 사용한 실 API 통합 검증만 실행
"""
import argparse
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def run(cmd, env=None):
    print(f'\n>>> {" ".join(cmd)}')
    res = subprocess.run(cmd, cwd=BASE, env=env)
    if res.returncode != 0:
        sys.exit(res.returncode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['full', 'ci', 'live-api'], default='full',
                    help='full=로컬 전체(+NEIS 실API), ci=일반 결정적 CI 검증, live-api=NEIS 실API 통합 검증만')
    args = ap.parse_args()

    run_env = dict(os.environ)
    run_env['SC_VERIFY_MODE'] = args.mode
    py = sys.executable

    if args.mode == 'live-api':
        for cmd in ([py, 'tests/test_neis_timetable.py'], [py, 'tests/test_neis_browser_live.py']):
            run(cmd, env=run_env)
        print('\nALL LIVE-API CHECKS PASSED')
        return
    checks = [
        [py, 'scripts/validate_policy.py'],
        [py, 'scripts/build_subjects_master.py', '--verify'],
        [py, 'scripts/validate_data_contract.py'],
        [py, 'scripts/audit_partial_quality.py', '--verify'],
        [py, 'scripts/enrich_needs_manual.py', '--verify'],
        [py, 'scripts/enrich_groups_and_credits.py', '--verify'],
        [py, 'scripts/clean_universities_v2.py', '--verify'],
        [py, 'tests/test_neis_timetable.py'],
        [py, 'scripts/rebuild_indexes_v2.py', '--verify'],
        ['node', 'tests/test_phase1_bugs.js'],
        [py, 'scripts/28_verify_phase4.js.py'],
        [py, 'scripts/29_verify_phase4_browser.py'],
        [py, 'scripts/31_verify_cohort_browser.py'],
        [py, 'scripts/33_verify_univ_browser.py'],
        [py, 'scripts/34_verify_guide_browser.py'],
    ]
    # Phase 3~6 신규 테스트 자동 탐지 추가
    optional_tests = [
        ['node', 'tests/test_policy_engine.js'],
        ['node', 'tests/test_match_engine.js'],
        ['node', 'tests/test_constraint_engine.js'],
        ['node', 'tests/test_grade_engine.js'],
        ['node', 'tests/test_remediation_engine.js'],
        ['node', 'tests/test_report_engine.js'],
        ['node', 'tests/test_ai_mock.js'],
        ['node', 'tests/test_engines_nationwide.js'],
        [py, 'scripts/38_build_seo.py', '--verify'],
        [py, 'tests/test_safe_server.py'],
        [py, 'scripts/verify_doc_sync.py'],
        [py, 'tests/test_v2_pages_browser.py'],
        [py, 'tests/test_ui_exhaustive_browser.py'],
        [py, 'tests/test_workflows_ci.py'],
        [py, 'tests/test_ops_batch_pipeline.py'],
        [py, 'tests/test_a11y_axe.py'],
        [py, 'tests/test_engine_ui_parity.py'],
        [py, 'tests/test_neis_browser_live.py'],
        [py, 'tests/test_print_crossbrowser.py'],
        [py, 'tests/test_perf_3g.py'],
        [py, 'tests/test_e2e_4personas.py'],
        [py, 'scripts/36_verify_live.py', '--local'],
        [py, 'scripts/rehearse_refresh.py'],
    ]
    for cmd in checks:
        run(cmd, env=run_env)
    for cmd in optional_tests:
        target = os.path.join(BASE, cmd[1])
        if os.path.exists(target):
            run(cmd, env=run_env)
    print(f'\nALL INTEGRATED CHECKS PASSED (mode={args.mode})')


if __name__ == '__main__':
    main()
