#!/usr/bin/env python3
"""W2-B 원문 재수집 — 첨부를 받지 못했던 학교들의 2-가 첨부를 다시 받아 온다.

대상: needs_manual 중 (수집 캐시에 내려받은 파일이 없거나 손상 파일만 있는) 학교.
결과: build/files_v2_recovery/, build/qa/w2b_reharvest.json
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))
BUILD = os.path.join(BASE, 'build')
QA = os.path.join(BUILD, 'qa')

import recover_schools_v2 as r2  # noqa: E402


def load_targets():
    ids = []
    for fn in sorted(os.listdir(os.path.join(BASE, 'data', 'schools'))):
        if not fn.endswith('.json'):
            continue
        for sc in json.load(open(os.path.join(BASE, 'data', 'schools', fn), encoding='utf-8'))['schools']:
            if sc.get('dataStatus') == 'needs_manual':
                ids.append(sc)
    hp = os.path.join(BUILD, 'harvest_v4.json')
    if not os.path.exists(hp):
        hp = os.path.join(BUILD, 'harvest_v4_ref.json')
    harvest = json.load(open(hp, encoding='utf-8'))
    out = []
    for sc in ids:
        rec = harvest.get(sc['id']) or {}
        dls = rec.get('downloaded') or []
        if not dls:
            out.append(sc)
            continue
        # 손상 파일(BadZipFile·NotOleFile 등)만 있는 경우도 재수집 대상
        ok = 0
        for d in dls:
            p = os.path.join(BUILD, 'files_v4', d['file'])
            if not os.path.exists(p):
                continue
            with open(p, 'rb') as f:
                head = f.read(8)
            if head[:4] == b'%PDF' or head[:2] == b'PK' or head[:4] == b'\xd0\xcf\x11\xe0':
                ok += 1
        if ok == 0:
            out.append(sc)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default=None, help='학교 이름 하나만')
    ap.add_argument('--threads', type=int, default=4)
    a = ap.parse_args()
    os.makedirs(r2.FILES_DIR, exist_ok=True)
    os.makedirs(QA, exist_ok=True)
    cache = os.path.join(QA, 'w2b_reharvest.json')
    done = json.load(open(cache, encoding='utf-8')) if os.path.exists(cache) else {}
    targets = load_targets()
    if a.only:
        targets = [t for t in targets if t['name'] == a.only]
    todo = [t for t in targets if t['id'] not in done]
    print(f'targets={len(targets)} pending={len(todo)}', flush=True)
    with ThreadPoolExecutor(max_workers=a.threads) as ex:
        futs = {ex.submit(r2.download_school_files, t): t for t in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            try:
                sid, rec = fut.result()
            except Exception as e:  # noqa: BLE001
                print('  FAIL', type(e).__name__, str(e)[:100], flush=True)
                continue
            done[sid] = rec
            print(f"  [{i}/{len(todo)}] {rec['name']}: listed={len(rec.get('files') or [])} downloaded={len(rec.get('downloaded') or [])} {rec.get('error', '')}",
                  flush=True)
            with open(cache + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(done, f, ensure_ascii=False, indent=1)
            os.replace(cache + '.tmp', cache)
    print('done', time.strftime('%H:%M:%S'))


if __name__ == '__main__':
    main()
