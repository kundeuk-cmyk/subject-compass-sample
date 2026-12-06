#!/usr/bin/env python3
"""운영 배치 스테이징·백업·해시 검증 반영·롤백·정적 번들 배포 도구.

원칙:
  - 백업은 항상 실행 일시별 디렉토리로 보존하며 기존 백업을 삭제하지 않는다.
  - refresh_data.bat 가 생성한 staging_manifest.json 의 원본/사본 SHA-256 해시가
    모두 일치할 때만 publish 가 운영 data 에 반영한다(재수집·재파싱 금지).
  - rollback 은 백업 이후 신규 생성된 파일까지 제거해 이전 SHA-256 과 완전 일치를 보장한다.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FORBIDDEN_DIRS = {'scripts', 'tests', 'docs', 'build', 'out', 'node_modules', '.git', '.github', '__pycache__'}
FORBIDDEN_NAMES = {'.env', '.env.example', 'AGENTS.md', 'package.json', 'package-lock.json'}
FORBIDDEN_EXTS = {'.py', '.md', '.pdf', '.hwp', '.hwpx', '.pyc', '.log', '.bak', '.tmp', '.bat', '.cmd', '.ps1'}


def read_env_secret():
    env_path = os.path.join(BASE, '.env')
    if not os.path.exists(env_path):
        return ''
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            if k.strip() == 'NEIS_API_KEY':
                return v.strip().strip('"').strip("'")
    return ''


def scan_tree_hashes(root_dir):
    root_abs = os.path.abspath(root_dir)
    if not os.path.isdir(root_abs):
        raise FileNotFoundError(f'Directory not found: {root_abs}')
    files = {}
    for cur, dirs, names in os.walk(root_abs):
        dirs.sort()
        for fn in sorted(names):
            if fn == 'backup_manifest.json' and cur == root_abs:
                continue
            full = os.path.join(cur, fn)
            rel = os.path.relpath(full, root_abs).replace('\\', '/')
            h = hashlib.sha256()
            sz = 0
            with open(full, 'rb') as fp:
                while True:
                    chunk = fp.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
                    sz += len(chunk)
            files[rel] = {'sha256': h.hexdigest(), 'bytes': sz}
    tree_h = hashlib.sha256()
    for rel in sorted(files):
        ent = files[rel]
        tree_h.update(f"{rel}|{ent['sha256']}|{ent['bytes']}\n".encode('utf-8'))
    return files, tree_h.hexdigest()


def mirror_tree(src_dir, dst_dir, preserve_names=None):
    src_abs = os.path.abspath(src_dir)
    dst_abs = os.path.abspath(dst_dir)
    preserve = set(preserve_names or ())
    os.makedirs(dst_abs, exist_ok=True)
    src_files, _ = scan_tree_hashes(src_abs)

    # 1. Remove any files/dirs in dst_abs not present in src_files (deletes newly created stray files too)
    for cur, dirs, names in os.walk(dst_abs, topdown=False):
        if cur == dst_abs:
            dirs[:] = [d for d in dirs if d not in preserve]
        for fn in names:
            full = os.path.join(cur, fn)
            rel = os.path.relpath(full, dst_abs).replace('\\', '/')
            if rel.split('/')[0] in preserve:
                continue
            if rel not in src_files:
                os.remove(full)
        if cur != dst_abs:
            rel_d = os.path.relpath(cur, dst_abs).replace('\\', '/')
            if rel_d.split('/')[0] in preserve:
                continue
            if not os.listdir(cur):
                os.rmdir(cur)

    # 2. Copy all files cleanly
    for rel in sorted(src_files):
        s_full = os.path.join(src_abs, rel.replace('/', os.sep))
        d_full = os.path.join(dst_abs, rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(d_full), exist_ok=True)
        shutil.copy2(s_full, d_full)


def create_backup(data_dir, backup_root, label):
    src_abs = os.path.abspath(data_dir)
    root_abs = os.path.abspath(backup_root)
    os.makedirs(root_abs, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    cand = os.path.join(root_abs, f'data_{label}_{stamp}')
    seq = 1
    while os.path.exists(cand):
        cand = os.path.join(root_abs, f'data_{label}_{stamp}_{seq:02d}')
        seq += 1

    mirror_tree(src_abs, cand)
    files, tree_sha = scan_tree_hashes(cand)
    src_files, src_sha = scan_tree_hashes(src_abs)
    assert tree_sha == src_sha and len(files) == len(src_files), 'Backup integrity verification failed'
    meta = {
        'createdAt': datetime.datetime.now().isoformat(timespec='seconds'),
        'label': label,
        'sourceDir': src_abs,
        'fileCount': len(files),
        'treeSha256': tree_sha,
        'files': files,
    }
    with open(os.path.join(cand, 'backup_manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return cand, tree_sha, len(files)


def cmd_backup(args):
    bdir, sha, cnt = create_backup(args.data_dir, args.backup_root, args.label)
    print(f'BACKUP_DIR={bdir}')
    print(f'BACKUP_TREE_SHA256={sha}')
    print(f'BACKUP_OK: label={args.label}, files={cnt}, treeSha256={sha}, dir={bdir}')


def cmd_write_manifest(args):
    src_files, src_sha = scan_tree_hashes(args.source_dir)
    stg_files, stg_sha = scan_tree_hashes(args.staged_dir)
    added = sorted(set(stg_files) - set(src_files))
    removed = sorted(set(src_files) - set(stg_files))
    modified = sorted(k for k in (set(src_files) & set(stg_files)) if src_files[k]['sha256'] != stg_files[k]['sha256'])

    diff_summary = {}
    if args.diff_json and os.path.exists(args.diff_json):
        dj = json.load(open(args.diff_json, encoding='utf-8'))
        diff_summary = {
            'disclosureStatus': dj.get('disclosureStatus', 'unknown'),
            'checked': dj.get('checked', 0),
            'unchanged': dj.get('unchanged', 0),
            'changedSchools': dj.get('changedSchools', 0),
            'failuresCount': len(dj.get('failures') or []),
            'lifecycleEventsCount': len(dj.get('lifecycleEvents') or []),
            'nextYearProbe': dj.get('nextYearProbe'),
            'rotationProgress': dj.get('rotationProgress'),
        }

    area_val = (args.area or 'ALL').strip() or 'ALL'
    limit_val = int(args.limit)
    if limit_val == 0 and area_val.upper() == 'ALL':
        scope = 'ALL_NATIONWIDE'
    elif limit_val == 0:
        scope = f'ALL_AREA:{area_val}'
    else:
        scope = f'SAMPLE_{limit_val}:{area_val}'

    neis_st = args.neis_check_status
    neis_label = (
        'API 연결 확인만 수행(신규 시간표 수집 미실행)'
        if neis_st == 'api_connection_test_only'
        else ('오프라인 픽스처 검증만 수행(신규 수집 미실행)' if neis_st == 'offline_fixture_only' else '건너뜀')
    )
    has_data_delta = bool(added or removed or modified or (diff_summary.get('changedSchools') or 0) > 0)
    idx_ok = bool(int(args.index_verify_ok))

    manifest = {
        'schemaVersion': '1.0',
        'createdAt': datetime.datetime.now().isoformat(timespec='seconds'),
        'targetYear': int(args.year),
        'area': area_val,
        'limit': limit_val,
        'scope': scope,
        'sourceDataDir': os.path.abspath(args.source_dir),
        'sourceFileCount': len(src_files),
        'sourceTreeSha256': src_sha,
        'stagedDataDir': os.path.abspath(args.staged_dir),
        'stagedFileCount': len(stg_files),
        'stagedTreeSha256': stg_sha,
        'preRefreshBackupDir': os.path.abspath(args.pre_refresh_backup) if args.pre_refresh_backup else None,
        'changedFiles': {'added': added, 'modified': modified, 'removed': removed},
        'disclosureSummary': diff_summary,
        'dataSources': {
            'schoolinfo': {
                'status': 'staged_verified',
                'dataUpdated': has_data_delta,
                'note': '공시 변경이 반영된 격리 사본 검증 완료' if has_data_delta else '신규·교체 공시 변경 없음(운영 데이터와 동일)',
            },
            'neisTimetable': {
                'status': neis_st,
                'dataUpdated': False,
                'note': f'{neis_label} — 실제 NEIS 시간표 신규 수집은 scripts/collect_neis_nationwide.py 별도 실행',
            },
            'universityRecommended': {
                'status': 'out_of_batch_scope',
                'dataUpdated': False,
                'note': '대학 권장과목은 본 공시 배치 범위 외(입학처 공지 기준 별도 갱신)',
            },
        },
        'verification': {
            'indexRebuildVerify': idx_ok,
            'passed': idx_ok,
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f'MANIFEST_WRITTEN: {args.out}')
    print(f'SOURCE_TREE_SHA256={src_sha}')
    print(f'STAGED_TREE_SHA256={stg_sha}')


def cmd_show_manifest(args):
    m = json.load(open(args.manifest, encoding='utf-8'))
    ds = m.get('disclosureSummary') or {}
    cf = m.get('changedFiles') or {}
    src = m.get('dataSources') or {}
    np = ds.get('nextYearProbe') or {}
    print(f"매니페스트 생성시각 : {m.get('createdAt')}")
    print(f"대상 연도 / 범위   : {m.get('targetYear')}학년도 | 지역={m.get('area')} | 범위={m.get('scope')}")
    print(f"공시 상태          : {ds.get('disclosureStatus', 'unknown')} (확인 {ds.get('checked', 0)}교, 변경 {ds.get('changedSchools', 0)}교, 실패 {ds.get('failuresCount', 0)}교)")
    if np:
        print(f"차년도({np.get('year')}) 상태   : {np.get('disclosureStatus')} (확인 {np.get('checked', 0)}교, 첨부 {np.get('attachmentsSeen', 0)}건)")
    print(f"원본 해시(SHA-256) : {m.get('sourceTreeSha256')} ({m.get('sourceFileCount')} files)")
    print(f"사본 해시(SHA-256) : {m.get('stagedTreeSha256')} ({m.get('stagedFileCount')} files)")
    print(f"파일 변경 요약     : +{len(cf.get('added') or [])} / ~{len(cf.get('modified') or [])} / -{len(cf.get('removed') or [])}")
    print(f"검증 결과          : {'PASS' if (m.get('verification') or {}).get('passed') else 'FAIL'}")
    print(f" - 학교알리미      : {(src.get('schoolinfo') or {}).get('note')}")
    print(f" - NEIS 시간표     : {(src.get('neisTimetable') or {}).get('note')}")
    print(f" - 대학 권장과목   : {(src.get('universityRecommended') or {}).get('note')}")


def cmd_publish(args):
    if not os.path.exists(args.manifest):
        raise FileNotFoundError(f'Manifest not found: {args.manifest}')
    m = json.load(open(args.manifest, encoding='utf-8'))
    if not (m.get('verification') or {}).get('passed'):
        raise ValueError('Staging manifest did not pass verification; publish aborted')

    staged_dir = m['stagedDataDir']
    _, cur_staged_sha = scan_tree_hashes(staged_dir)
    if cur_staged_sha != m['stagedTreeSha256']:
        raise ValueError(
            f"Staged directory SHA-256 mismatch: expected {m['stagedTreeSha256']}, got {cur_staged_sha}"
        )

    target_dir = os.path.abspath(args.target_data_dir)
    _, cur_target_sha = scan_tree_hashes(target_dir)
    if cur_target_sha != m['sourceTreeSha256']:
        raise ValueError(
            f"Target data directory changed since staging: expected {m['sourceTreeSha256']}, got {cur_target_sha}"
        )

    bdir, bsha, bcnt = create_backup(target_dir, args.backup_root, 'pre_publish')
    print(f'PUBLISH_BACKUP_DIR={bdir}')
    print(f'PUBLISH_BACKUP_SHA256={bsha}')

    mirror_tree(staged_dir, target_dir)
    final_files, final_sha = scan_tree_hashes(target_dir)
    if final_sha != m['stagedTreeSha256']:
        raise RuntimeError(f"Post-publish SHA-256 mismatch: expected {m['stagedTreeSha256']}, got {final_sha}")
    print(f'PUBLISH_APPLIED_OK: files={len(final_files)}, treeSha256={final_sha}, backupFiles={bcnt}')


def cmd_rollback(args):
    bdir = os.path.abspath(args.backup_dir)
    man_path = os.path.join(bdir, 'backup_manifest.json')
    if not os.path.exists(man_path):
        raise FileNotFoundError(f'backup_manifest.json missing in {bdir}')
    meta = json.load(open(man_path, encoding='utf-8'))
    expected_sha = meta['treeSha256']
    target_dir = os.path.abspath(args.target_data_dir)

    mirror_tree(bdir, target_dir)
    restored_files, restored_sha = scan_tree_hashes(target_dir)
    if restored_sha != expected_sha:
        raise RuntimeError(f'Rollback SHA-256 mismatch: expected {expected_sha}, got {restored_sha}')
    print(f'ROLLBACK_SHA256_OK: files={len(restored_files)}, treeSha256={restored_sha}')


def audit_dist_bundle(dist_dir):
    dist_abs = os.path.abspath(dist_dir)
    if not os.path.isdir(dist_abs):
        raise FileNotFoundError(f'Dist directory not found: {dist_abs}')
    secret = read_env_secret()
    count = 0
    for root, dirs, names in os.walk(dist_abs):
        for dn in dirs:
            if dn in FORBIDDEN_DIRS:
                raise ValueError(f'Forbidden directory in dist: {dn}')
        for fn in names:
            rel = os.path.relpath(os.path.join(root, fn), dist_abs).replace('\\', '/')
            if fn != '.nojekyll' and fn.startswith('.'):
                raise ValueError(f'Hidden file in dist: {rel}')
            if fn in FORBIDDEN_NAMES or os.path.splitext(fn)[1].lower() in FORBIDDEN_EXTS:
                raise ValueError(f'Forbidden file in dist: {rel}')
            full = os.path.join(root, fn)
            count += 1
            if secret and os.path.getsize(full) > 0:
                blob = open(full, 'rb').read()
                if secret.encode('utf-8') in blob:
                    raise ValueError(f'Secret leaked in dist: {rel}')
    return count


def _run_git(repo_dir, git_args):
    res = subprocess.run(['git', '-C', repo_dir] + git_args, capture_output=True, text=True, encoding='utf-8')
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(git_args)} failed: {res.stderr or res.stdout}")
    return res.stdout.strip()


def cmd_deploy_bundle(args):
    dist_abs = os.path.abspath(args.dist_dir)
    repo_abs = os.path.abspath(args.repo_dir)
    cnt = audit_dist_bundle(dist_abs)
    if not os.path.isdir(os.path.join(repo_abs, '.git')):
        raise FileNotFoundError(f'Git deploy repo not found: {repo_abs}')

    orig_branch = _run_git(repo_abs, ['rev-parse', '--abbrev-ref', 'HEAD'])
    committed_main = False
    committed_pages = False
    try:
        if args.source_data_dir:
            _run_git(repo_abs, ['checkout', args.main_branch])
            mirror_tree(args.source_data_dir, os.path.join(repo_abs, 'data'))
            _run_git(repo_abs, ['add', 'data'])
            st = _run_git(repo_abs, ['status', '--porcelain'])
            if st:
                _run_git(repo_abs, ['commit', '-m', args.commit_msg or 'chore(data): publish verified data snapshot'])
                committed_main = True

        _run_git(repo_abs, ['checkout', args.pages_branch])
        mirror_tree(dist_abs, repo_abs, preserve_names={'.git'})
        _run_git(repo_abs, ['add', '-A'])
        st_p = _run_git(repo_abs, ['status', '--porcelain'])
        if st_p:
            _run_git(repo_abs, ['commit', '-m', args.commit_msg or 'deploy: update verified pages dist bundle'])
            committed_pages = True

        main_sha = _run_git(repo_abs, ['rev-parse', args.main_branch])
        pages_sha = _run_git(repo_abs, ['rev-parse', args.pages_branch])

        if args.push:
            _run_git(repo_abs, ['push', 'origin', args.main_branch, args.pages_branch])
    finally:
        try:
            _run_git(repo_abs, ['checkout', args.main_branch if args.main_branch else orig_branch])
        except Exception:
            pass

    if args.verify_url:
        base_url = args.verify_url.rstrip('/') + '/'
        req_html = urllib.request.urlopen(base_url, timeout=20)
        assert req_html.status == 200, f'HTTP {req_html.status} for {base_url}'
        body = req_html.read().decode('utf-8', errors='replace')
        assert '<html' in body.lower(), 'Invalid HTML response from verify_url'
        req_stats = urllib.request.urlopen(base_url + 'data/stats_summary.json', timeout=20)
        assert req_stats.status == 200, f'HTTP {req_stats.status} for stats_summary.json'
        stats = json.loads(req_stats.read().decode('utf-8'))
        assert 'schoolCount' in stats, 'stats_summary.json missing schoolCount'
        print(f'LIVE_URL_VERIFY_OK: url={base_url}, schoolCount={stats["schoolCount"]}')

    print(
        f'DEPLOY_BUNDLE_OK: distFiles={cnt}, mainSha={main_sha}, pagesSha={pages_sha}, '
        f'committedMain={committed_main}, committedPages={committed_pages}, pushed={bool(args.push)}'
    )


def main():
    ap = argparse.ArgumentParser(description='과목나침반 운영 배치 스테이징·백업·해시검증·롤백·배포 유틸')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_bak = sub.add_parser('backup')
    p_bak.add_argument('--data-dir', required=True)
    p_bak.add_argument('--backup-root', required=True)
    p_bak.add_argument('--label', required=True)

    p_man = sub.add_parser('write-manifest')
    p_man.add_argument('--year', required=True, type=int)
    p_man.add_argument('--area', default='ALL')
    p_man.add_argument('--limit', required=True, type=int)
    p_man.add_argument('--source-dir', required=True)
    p_man.add_argument('--staged-dir', required=True)
    p_man.add_argument('--diff-json', default=None)
    p_man.add_argument('--out', required=True)
    p_man.add_argument('--index-verify-ok', required=True)
    p_man.add_argument('--neis-check-status', required=True,
                       choices=['api_connection_test_only', 'offline_fixture_only', 'skipped'])
    p_man.add_argument('--pre-refresh-backup', default=None)

    p_show = sub.add_parser('show-manifest')
    p_show.add_argument('--manifest', required=True)

    p_pub = sub.add_parser('publish')
    p_pub.add_argument('--manifest', required=True)
    p_pub.add_argument('--target-data-dir', required=True)
    p_pub.add_argument('--backup-root', required=True)

    p_rb = sub.add_parser('rollback')
    p_rb.add_argument('--backup-dir', required=True)
    p_rb.add_argument('--target-data-dir', required=True)

    p_dep = sub.add_parser('deploy-bundle')
    p_dep.add_argument('--dist-dir', required=True)
    p_dep.add_argument('--repo-dir', required=True)
    p_dep.add_argument('--main-branch', default='main')
    p_dep.add_argument('--pages-branch', default='gh-pages')
    p_dep.add_argument('--source-data-dir', default=None)
    p_dep.add_argument('--verify-url', default=None)
    p_dep.add_argument('--push', action='store_true')
    p_dep.add_argument('--commit-msg', default=None)

    args = ap.parse_args()
    handlers = {
        'backup': cmd_backup,
        'write-manifest': cmd_write_manifest,
        'show-manifest': cmd_show_manifest,
        'publish': cmd_publish,
        'rollback': cmd_rollback,
        'deploy-bundle': cmd_deploy_bundle,
    }
    handlers[args.cmd](args)


if __name__ == '__main__':
    main()
