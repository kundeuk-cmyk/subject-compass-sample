#!/usr/bin/env python3
"""W2-B 2차 진단 — needs_manual 학교 첨부 원문에 '표준 과목명이 실제로 있는지'를 센다.

표 구조 인식이 막힌 것인지, 편제표가 그림/부재인지 구분하기 위한 사전 조사.
결과: build/qa/w2b_text_scan.json
"""
import importlib.util
import json
import os
import re
import sys
import zipfile

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))
BUILD = os.path.join(BASE, 'build')
FILES = os.path.join(BUILD, 'files_v4')


def load_mod(name, fname=None):
    spec = importlib.util.spec_from_file_location(name, os.path.join(BASE, 'scripts', (fname or name) + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


hwp5 = load_mod('hwp5')


def text_of(path, ext):
    ext = (ext or '').lower()
    try:
        if ext == '.hwp':
            return hwp5.extract(path)
        if ext == '.hwpx':
            out = []
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if n.startswith('Contents/') and n.endswith('.xml'):
                        x = z.read(n).decode('utf-8', 'replace')
                        out.append(re.sub(r'<[^>]+>', ' ', x))
            return '\n'.join(out)
        if ext == '.pdf':
            import fitz
            doc = fitz.open(path)
            t = []
            for i, pg in enumerate(doc):
                t.append(pg.get_text('text'))
                if i > 80:
                    break
            doc.close()
            return '\n'.join(t)
        if ext in ('.xlsx', '.xls'):
            import openpyxl
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            out = []
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    out.append(' '.join(str(c) for c in row if c is not None))
            wb.close()
            return '\n'.join(out)
    except Exception as e:  # noqa: BLE001
        return 'ERR:' + type(e).__name__ + ':' + str(e)[:120]
    return ''


def main():
    subj = json.load(open(os.path.join(BASE, 'data', 'subjects.json'), encoding='utf-8'))['subjects']
    names = sorted({(s.get('name') or '').strip() for s in subj if len((s.get('name') or '').strip()) >= 2},
                   key=len, reverse=True)

    hp = os.path.join(BUILD, 'harvest_v4.json')
    if not os.path.exists(hp):
        hp = os.path.join(BUILD, 'harvest_v4_ref.json')
    harvest = json.load(open(hp, encoding='utf-8'))

    targets = []
    for fn in sorted(os.listdir(os.path.join(BASE, 'data', 'schools'))):
        if fn.endswith('.json'):
            for sc in json.load(open(os.path.join(BASE, 'data', 'schools', fn), encoding='utf-8'))['schools']:
                if sc.get('dataStatus') == 'needs_manual':
                    targets.append(sc)

    out = []
    for sc in targets:
        rec = harvest.get(sc['id']) or {}
        item = {'id': sc['id'], 'name': sc['name'], 'area': sc['area'], 'files': []}
        for d in (rec.get('downloaded') or []):
            path = os.path.join(FILES, d['file'])
            if not os.path.exists(path):
                continue
            txt = text_of(path, d.get('ext'))
            hit = []
            seen = set()
            for n in names:
                if n in txt and n not in seen:
                    seen.add(n)
                    hit.append(n)
            item['files'].append({
                'title': d['title'], 'ext': d.get('ext'), 'chars': len(txt),
                'distinctKnown': len(hit), 'hits': hit[:60],
                'err': txt[:60] if txt.startswith('ERR:') else None,
            })
        out.append(item)

    with open(os.path.join(BUILD, 'qa', 'w2b_text_scan.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for it in out:
        best = max(it['files'], key=lambda x: x['distinctKnown']) if it['files'] else None
        print(f"{it['name']}\t{it['area']}\t{best['distinctKnown'] if best else 0}\t{best['chars'] if best else 0}\t{(best['ext'] if best else '-')}\t{(best['err'] or '') if best else ''}")


if __name__ == '__main__':
    main()
