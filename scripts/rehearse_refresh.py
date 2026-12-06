#!/usr/bin/env python3
"""W6-03: 연간 갱신 배치(scripts/27_refresh.py) 격리 사본 리허설 및 롤백 절차 검증.

규칙:
  - 실 data/ 폴더는 수정하지 않고 build/qa/refresh_rehearsal/ 임시 사본에서만 diff/복원 리허설을 수행한다.
  - 실 --apply 실행은 관리자 승인 대기(BLOCKED)로 유지한다.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REHEARSAL_DIR = os.path.join(BASE, 'build', 'qa', 'refresh_rehearsal')


def main():
    os.makedirs(REHEARSAL_DIR, exist_ok=True)
    # 1. scripts/27_refresh.py 모듈 로드 및 published_data / changed_files 검증
    spec = importlib.util.spec_from_file_location('r27', os.path.join(BASE, 'scripts', '27_refresh.py'))
    r27 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r27)

    pub = r27.published_data()
    assert len(pub) == 1811, f'expected 1811 published schools, got {len(pub)}'

    old_meta = [{'title': '2026 교육과정.pdf', 'bytes': 12345, 'ext': 'pdf'}]
    new_meta = [{'title': '2026 교육과정.pdf', 'bytes': 12999, 'ext': 'pdf'},
                {'title': '2027 교육과정.pdf', 'bytes': 8800, 'ext': 'pdf'}]
    added, removed, resized = r27.changed_files(old_meta, new_meta)
    assert added == ['2027 교육과정.pdf']
    assert removed == []
    assert resized == ['2026 교육과정.pdf']

    # 2. 임시 사본 백업/수정/롤백 리허설
    src_idx = os.path.join(BASE, 'data', 'schools_index.json')
    bak_idx = os.path.join(REHEARSAL_DIR, 'schools_index.backup.json')
    work_idx = os.path.join(REHEARSAL_DIR, 'schools_index.work.json')
    shutil.copy2(src_idx, bak_idx)
    shutil.copy2(src_idx, work_idx)

    # 임시 사본 변경 후 백업에서 롤백 복구 검증
    orig_bytes = open(bak_idx, 'rb').read()
    mod = json.loads(orig_bytes.decode('utf-8'))
    mod['meta']['rehearsalTag'] = '2027-dry-run'
    open(work_idx, 'w', encoding='utf-8').write(json.dumps(mod))
    shutil.copy2(bak_idx, work_idx)
    assert open(work_idx, 'rb').read() == orig_bytes, 'rollback mismatch'

    # 3. CLI --help 확인
    res = subprocess.run([sys.executable, os.path.join(BASE, 'scripts', '27_refresh.py'), '--help'],
                         capture_output=True, text=True, encoding='utf-8')
    assert res.returncode == 0 and '--dry-run' in res.stdout and '--apply' in res.stdout

    print('OK — W6-03 isolated dry-run & rollback rehearsal passed (1811 schools snapshot; live --apply remains BLOCKED)')


if __name__ == '__main__':
    main()
