#!/usr/bin/env python3
"""W6-03 운영 배치 파이프라인 통합 검증(연도 자동화·순환·매니페스트·해시 반영·보존 백업/완전 롤백·격리 배포).

주의:
  - 모든 I/O·Git·HTTP 테스트는 build/qa/ops_pipeline_test/ 임시 샌드박스에서만 수행하며
    실제 data/ 및 build/git_deploy_repo/ 를 절대 수정하지 않는다.
"""
import datetime
import functools
import http.server
import importlib.util
import json
import os
import shutil
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TMP = ''
SCRIPTS = os.path.join(BASE, 'scripts')


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cmd(cmd, cwd=BASE, expect_ok=True):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8')
    if expect_ok and res.returncode != 0:
        raise AssertionError(f'Command failed ({res.returncode}): {cmd}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}')
    if not expect_ok and res.returncode == 0:
        raise AssertionError(f'Expected failure but succeeded: {cmd}\nSTDOUT:\n{res.stdout}')
    return res


def test_rotation_and_auto_year():
    r27 = load_mod('r27_test', os.path.join(SCRIPTS, '27_refresh.py'))
    pub = r27.published_data()
    schools = r27.base_schools()
    pool = r27.build_ordered_pool(schools, None, pub)
    assert len(pool) == 1811

    # 1. Checkpoint rotation across full cycle (40 per batch -> 46 batches -> 1811 distinct, 100%)
    ckpt_path = os.path.join(TMP, 'checkpoint_test.json')
    cur_year = datetime.date.today().year
    seen_ids = []
    cycles_observed = 0
    for step in range(46):
        targets, info, next_ck = r27.select_targets(pool, 40, rotate=True, checkpoint_path=ckpt_path, year=cur_year)
        r27.save_checkpoint(ckpt_path, next_ck)
        seen_ids.extend(s['shlIdfCd'] for s in targets)
        cycles_observed = info['cycleCount']
        if step < 45:
            assert cycles_observed == 0
    assert len(seen_ids) == 1811 and len(set(seen_ids)) == 1811, f'checkpoint rotation missed/dup schools: {len(seen_ids)}/{len(set(seen_ids))}'
    assert cycles_observed == 1, f'expected cycleCount=1 after full wrap, got {cycles_observed}'

    # 2. Stateless weekly slot rotation (CI mode): 46 slots cover 100% disjointly within 1 year
    weekly_ids = []
    for slot in range(46):
        targets, info, _ = r27.select_targets(pool, 40, rotate_weekly=True, rotation_slot=slot)
        assert info['mode'] == 'weekly_slot' and info['totalSlots'] == 46
        weekly_ids.extend(s['shlIdfCd'] for s in targets)
    assert len(weekly_ids) == 1811 and len(set(weekly_ids)) == 1811

    # 3. Default year equals current system year & SC_DISCLOSURE_YEAR env respected & next-year probe offline
    res_auto = run_cmd([sys.executable, 'scripts/27_refresh.py', '--offline-preflight', '--rotate-weekly', '--probe-next-year', '--limit', '40'])
    assert f'year={cur_year}' in res_auto.stdout and 'nextProbe=offline_skipped' in res_auto.stdout
    env_next = dict(os.environ, SC_DISCLOSURE_YEAR=str(cur_year + 1))
    r_env = subprocess.run(
        [sys.executable, 'scripts/27_refresh.py', '--offline-preflight', '--limit', '0'],
        cwd=BASE, env=env_next, capture_output=True, text=True, encoding='utf-8',
    )
    assert r_env.returncode == 0 and f'year={cur_year + 1}' in r_env.stdout and 'sample=1811' in r_env.stdout


def test_backup_manifest_publish_and_rollback():
    ops = load_mod('ops_test', os.path.join(SCRIPTS, 'ops_staging.py'))
    bak_root = os.path.join(TMP, 'backups')
    live_data = os.path.join(TMP, 'live_data')
    staged_data = os.path.join(TMP, 'staged_data')
    diff_json = os.path.join(TMP, 'diff.json')
    man_path = os.path.join(TMP, 'staging_manifest.json')
    os.makedirs(os.path.join(live_data, 'schools'), exist_ok=True)
    open(os.path.join(live_data, 'schools', 'seoul.json'), 'w', encoding='utf-8').write('{"schools":[{"id":"S1"}]}\n')
    open(os.path.join(live_data, 'stats_summary.json'), 'w', encoding='utf-8').write('{"schoolCount":1811}\n')

    # Timestamped backups never overwrite or delete previous backups
    r1 = run_cmd([sys.executable, 'scripts/ops_staging.py', 'backup', '--data-dir', live_data, '--backup-root', bak_root, '--label', 'pre_refresh'])
    r2 = run_cmd([sys.executable, 'scripts/ops_staging.py', 'backup', '--data-dir', live_data, '--backup-root', bak_root, '--label', 'pre_refresh'])
    bdirs = sorted(os.listdir(bak_root))
    assert len(bdirs) == 2, f'expected 2 preserved timestamped backups, got {bdirs}'
    pre_refresh_bak = next(line.split('=', 1)[1].strip() for line in r1.stdout.splitlines() if line.startswith('BACKUP_DIR='))

    # Stage updated copy + diff.json
    shutil.copytree(live_data, staged_data)
    open(os.path.join(staged_data, 'schools', 'seoul.json'), 'w', encoding='utf-8').write('{"schools":[{"id":"S1","updated":true}]}\n')
    open(os.path.join(staged_data, 'extra_new.json'), 'w', encoding='utf-8').write('{"added":1}\n')
    json.dump({
        'disclosureStatus': 'published', 'checked': 10, 'unchanged': 9, 'changedSchools': 1,
        'failures': [], 'nextYearProbe': {'year': 2027, 'disclosureStatus': 'unpublished', 'checked': 2, 'attachmentsSeen': 0},
    }, open(diff_json, 'w', encoding='utf-8'))

    run_cmd([
        sys.executable, 'scripts/ops_staging.py', 'write-manifest',
        '--year', '2026', '--area', 'ALL', '--limit', '0',
        '--source-dir', live_data, '--staged-dir', staged_data,
        '--diff-json', diff_json, '--out', man_path,
        '--index-verify-ok', '1', '--neis-check-status', 'api_connection_test_only',
        '--pre-refresh-backup', pre_refresh_bak,
    ])
    manifest = json.load(open(man_path, encoding='utf-8'))
    assert manifest['scope'] == 'ALL_NATIONWIDE'
    assert manifest['dataSources']['schoolinfo']['dataUpdated'] is True
    assert manifest['dataSources']['neisTimetable']['status'] == 'api_connection_test_only'
    assert manifest['dataSources']['neisTimetable']['dataUpdated'] is False
    assert manifest['dataSources']['universityRecommended']['dataUpdated'] is False

    # Tampering staged file must cause publish rejection
    tamper_file = os.path.join(staged_data, 'tamper.json')
    open(tamper_file, 'w', encoding='utf-8').write('{}')
    run_cmd([sys.executable, 'scripts/ops_staging.py', 'publish', '--manifest', man_path, '--target-data-dir', live_data, '--backup-root', bak_root], expect_ok=False)
    os.remove(tamper_file)

    # Drifted live_data must also cause publish rejection
    drift_file = os.path.join(live_data, 'drift.txt')
    open(drift_file, 'w', encoding='utf-8').write('drift')
    run_cmd([sys.executable, 'scripts/ops_staging.py', 'publish', '--manifest', man_path, '--target-data-dir', live_data, '--backup-root', bak_root], expect_ok=False)
    os.remove(drift_file)

    # Clean publish applies staged copy without re-fetch & creates 3rd timestamped backup (pre_publish)
    _, orig_sha = ops.scan_tree_hashes(live_data)
    r_pub = run_cmd([sys.executable, 'scripts/ops_staging.py', 'publish', '--manifest', man_path, '--target-data-dir', live_data, '--backup-root', bak_root])
    assert 'PUBLISH_APPLIED_OK' in r_pub.stdout
    assert len(os.listdir(bak_root)) == 3
    pre_pub_bak = next(line.split('=', 1)[1].strip() for line in r_pub.stdout.splitlines() if line.startswith('PUBLISH_BACKUP_DIR='))
    _, pub_sha = ops.scan_tree_hashes(live_data)
    assert pub_sha == manifest['stagedTreeSha256'] and pub_sha != orig_sha

    # Add extra nested directory & file post-publish, then verify rollback deletes them and matches orig_sha exactly
    os.makedirs(os.path.join(live_data, 'stray_dir'), exist_ok=True)
    open(os.path.join(live_data, 'stray_dir', 'bad.json'), 'w', encoding='utf-8').write('bad')
    r_rb = run_cmd([sys.executable, 'scripts/ops_staging.py', 'rollback', '--backup-dir', pre_pub_bak, '--target-data-dir', live_data])
    assert f'treeSha256={orig_sha}' in r_rb.stdout
    assert not os.path.exists(os.path.join(live_data, 'extra_new.json'))
    assert not os.path.exists(os.path.join(live_data, 'stray_dir'))
    _, restored_sha = ops.scan_tree_hashes(live_data)
    assert restored_sha == orig_sha


def test_isolated_bundle_deploy_and_live_url_check():
    bare_repo = os.path.join(TMP, 'remote_bare.git')
    work_repo = os.path.join(TMP, 'work_repo')
    serve_clone = os.path.join(TMP, 'serve_clone')
    dist_dir = os.path.join(TMP, 'dist_bundle')
    src_data = os.path.join(TMP, 'deploy_src_data')

    run_cmd(['git', 'init', '--bare', bare_repo])
    run_cmd(['git', 'clone', bare_repo, work_repo])
    run_cmd(['git', '-C', work_repo, 'config', 'user.email', 'ci@example.local'])
    run_cmd(['git', '-C', work_repo, 'config', 'user.name', 'CI Tester'])
    run_cmd(['git', '-C', work_repo, 'checkout', '-b', 'main'])
    os.makedirs(os.path.join(work_repo, 'data'), exist_ok=True)
    open(os.path.join(work_repo, 'data', 'stats_summary.json'), 'w', encoding='utf-8').write('{"schoolCount":1810}\n')
    run_cmd(['git', '-C', work_repo, 'add', '-A'])
    run_cmd(['git', '-C', work_repo, 'commit', '-m', 'init main'])
    run_cmd(['git', '-C', work_repo, 'checkout', '-b', 'gh-pages'])
    open(os.path.join(work_repo, 'index.html'), 'w', encoding='utf-8').write('<html><body>v1</body></html>\n')
    run_cmd(['git', '-C', work_repo, 'add', '-A'])
    run_cmd(['git', '-C', work_repo, 'commit', '-m', 'init pages'])
    run_cmd(['git', '-C', work_repo, 'push', 'origin', 'main', 'gh-pages'])

    os.makedirs(os.path.join(dist_dir, 'data'), exist_ok=True)
    os.makedirs(src_data, exist_ok=True)
    open(os.path.join(dist_dir, '.nojekyll'), 'w', encoding='utf-8').write('')
    open(os.path.join(dist_dir, 'index.html'), 'w', encoding='utf-8').write('<!doctype html><html><body>V2 Updated</body></html>\n')
    open(os.path.join(dist_dir, 'data', 'stats_summary.json'), 'w', encoding='utf-8').write('{"schoolCount":1811}\n')
    open(os.path.join(src_data, 'stats_summary.json'), 'w', encoding='utf-8').write('{"schoolCount":1811}\n')

    # Deploy + push to isolated bare remote first (no --verify-url yet so we can check out gh-pages for mock server)
    r_dep = run_cmd([
        sys.executable, 'scripts/ops_staging.py', 'deploy-bundle',
        '--dist-dir', dist_dir, '--repo-dir', work_repo,
        '--source-data-dir', src_data, '--main-branch', 'main', '--pages-branch', 'gh-pages', '--push',
    ])
    assert 'DEPLOY_BUNDLE_OK' in r_dep.stdout and 'pushed=True' in r_dep.stdout

    # Serve pushed gh-pages branch from a clean HTTP server and verify deploy-bundle --verify-url
    run_cmd(['git', 'clone', '--branch', 'gh-pages', bare_repo, serve_clone])
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=serve_clone)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=serve_clone, **kw)
        def log_message(self, *a):
            pass

    httpd = socketserver.TCPServer(('127.0.0.1', 0), QuietHandler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    try:
        r_ver = run_cmd([
            sys.executable, 'scripts/ops_staging.py', 'deploy-bundle',
            '--dist-dir', dist_dir, '--repo-dir', work_repo,
            '--verify-url', f'http://127.0.0.1:{port}/',
        ])
        assert 'LIVE_URL_VERIFY_OK' in r_ver.stdout and 'schoolCount=1811' in r_ver.stdout, f'Unexpected output: {r_ver.stdout}\nERR:{r_ver.stderr}'
    finally:
        httpd.shutdown()
        httpd.server_close()


def _rmtree_force(path):
    if not os.path.exists(path):
        return

    def _on_err(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
            func(p)
        except Exception:
            pass

    shutil.rmtree(path, onerror=_on_err)


def main():
    global TMP
    qa_dir = os.path.join(BASE, 'build', 'qa')
    os.makedirs(qa_dir, exist_ok=True)
    for old_d in os.listdir(qa_dir):
        if old_d.startswith('ops_pipeline_test'):
            _rmtree_force(os.path.join(qa_dir, old_d))
    TMP = tempfile.mkdtemp(prefix='ops_pipeline_test_', dir=qa_dir)
    try:
        test_rotation_and_auto_year()
        test_backup_manifest_publish_and_rollback()
        test_isolated_bundle_deploy_and_live_url_check()
    finally:
        _rmtree_force(TMP)
    print('OK — test_ops_batch_pipeline passed (auto-year, rotation, manifest, hash-verified publish, exact rollback, isolated deploy-bundle)')


if __name__ == '__main__':
    main()
