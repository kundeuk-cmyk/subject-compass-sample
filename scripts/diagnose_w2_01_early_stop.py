#!/usr/bin/env python3
"""W2-01 DEV50 조기 종료 및 누락 과목 원인 계측 스크립트 (독립 검증 표본 비접촉)."""
import glob
import importlib.util
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))

_p15 = __import__('15_parse_v2')
_rec = __import__('recover_schools_v2')
import eval_w2_01_tp_fp_fn as ev
import subjectdict


def parse_pdf_no_early_exit(path):
    """463행 조기 종료 없이 fitz + pdf-tokens/ocr + grid 경로를 모두 실행한 과목 집합 비교."""
    import tbl, curriculum, gridparse
    cands = _p15._pdf_fitz_tables(path)
    merged = {}
    for r in cands:
        for k, v in (r.get('subjects') or {}).items():
            if subjectdict.is_known(v['name']):
                merged.setdefault(k, v['name'])

    pages = tbl.page_tokens(path)
    tables = tbl.extract_tables(path)
    for t in (tables or []):
        for r in t.get('rows') or []:
            nm = _p15.norm_subj(r.get('subject', ''))
            if subjectdict.is_known(nm):
                merged.setdefault(_p15.subj_key(nm), nm)
    return merged


def main():
    split = json.load(open(os.path.join(BASE, 'build', 'qa', 'sample_split.json'), encoding='utf-8'))
    harvest = json.load(open(os.path.join(BASE, 'build', 'qa', 'w2_recovery_harvest.json'), encoding='utf-8'))
    files_dir = os.path.join(BASE, 'build', 'files_v2_recovery')
    dev_ids = split['dev_sample_ids']

    sc_map = {}
    for fp in glob.glob(os.path.join(BASE, 'data', 'schools', '*.json')):
        for s in json.load(open(fp, encoding='utf-8')).get('schools', []):
            sc_map[s['id']] = s

    early_463_hits = []
    early_att_hits = []
    long_scan_docs = []
    fn_common_schools = []

    key_to_disp, ignore_keys = ev.load_known_dict()
    dev_res = ev.eval_group(dev_ids, sc_map, harvest, key_to_disp, ignore_keys)

    for sid in dev_ids:
        sc = sc_map.get(sid)
        h = harvest.get(sid) or {}
        dls = sorted(h.get('downloaded') or [], key=lambda d: d.get('score', 0), reverse=True)
        if not sc or not dls:
            continue

        # 1. Check 463 early exit on primary PDF
        d0 = dls[0]
        p0 = os.path.join(files_dir, d0['file'])
        if d0['ext'] == '.pdf' and os.path.exists(p0):
            import pymupdf
            try:
                doc = pymupdf.open(p0)
                n_pages = len(doc)
                doc.close()
            except Exception:
                n_pages = 0
            if n_pages > 25:
                long_scan_docs.append((sc['name'], n_pages, len(sc.get('subjects') or [])))

            fitz_cands = _p15._pdf_fitz_tables(p0)
            for fc in fitz_cands:
                known = sum(1 for v in (fc.get('subjects') or {}).values() if subjectdict.is_known(v['name']))
                cr_cnt = sum(1 for v in (fc.get('subjects') or {}).values() if v.get('credit'))
                if fc.get('status') == 'verified' and known >= 65 and cr_cnt >= 25:
                    full_subs = parse_pdf_no_early_exit(p0)
                    diff = sorted(set(full_subs.keys()) - set(fc['subjects'].keys()))
                    diff_names = [full_subs[k] for k in diff]
                    early_463_hits.append((sc['name'], len(fc['subjects']), len(full_subs), diff_names[:10]))
                    break

        # 2. Check multi-attachment break (>20 / >=40)
        if len(dls) >= 2:
            b_subs = set()
            extra_from_rest = set()
            for idx, d in enumerate(dls):
                fp = os.path.join(files_dir, d['file'])
                if not os.path.exists(fp):
                    continue
                try:
                    r = _p15.parse_file(fp, d['ext'])
                except Exception:
                    r = None
                if not r:
                    continue
                sks = {subjectdict.key_of(v['name']): v['name'] for v in (r.get('subjects') or {}).values() if subjectdict.is_known(v['name'])}
                if idx == 0:
                    b_subs = set(sks.keys())
                else:
                    new_k = set(sks.keys()) - b_subs
                    if new_k and len(b_subs) >= 20:
                        for nk in new_k:
                            extra_from_rest.add(sks[nk])
            if extra_from_rest:
                early_att_hits.append((sc['name'], len(b_subs), len(extra_from_rest), sorted(extra_from_rest)[:10]))

    # 3. Check FN common subjects from dev_res
    for r in dev_res['schools']:
        if r.get('skipped'):
            continue
        fns = r.get('fnSample') or []
        if any(x.startswith(('공통국어', '공통수학', '공통영어', '통합사회', '통합과학')) for x in fns):
            fn_common_schools.append((r['name'], r['fn'], fns[:8]))

    lines = [
        '# W2-01 DEV50 조기 종료 손실 및 주요 누락 원인 실측 감사',
        '',
        '> **대상**: 개발 표본(`DEV50`) 한정 실측 (검증 표본 `HOLDOUT50`·`NEW_HOLDOUT50` 비접촉)',
        '',
        f"- **DEV50 현재 기준선**: evaluated={dev_res['evaluated']}/50, TP={dev_res['TP']}, FP={dev_res['FP']}, FN={dev_res['FN']}, P={dev_res['precisionPct']}%, R={dev_res['recallPct']}%",
        f'- **15_parse_v2.py:463 조기 종료(`known>=65 & cr>=25`) 적중 학교**: {len(early_463_hits)}교',
        f'- **다중 첨부파일 조기 중단(`>=20`/`>=40`) 시 후속 첨부 추가 과목 존재 학교**: {len(early_att_hits)}교',
        f'- **25쪽 초과 PDF 문서**: {len(long_scan_docs)}교',
        f'- **1학년 공통과목(`공통국어/수학/영어/통합사회/과학`) FN 포함 학교**: {len(fn_common_schools)}교',
        '',
        '## 1. 463행 조기 종료로 생략된 추가 확인 과목',
    ]
    for nm, k0, k1, dnames in early_463_hits:
        lines.append(f'- {nm}: fitz={k0}과목 → 전체 경로 합산={k1}과목 (추가 {len(dnames)}+: {", ".join(dnames)})')

    lines.extend(['', '## 2. 다중 첨부파일 조기 중단 손실 후보'])
    for nm, c0, dc, ex in early_att_hits[:15]:
        lines.append(f'- {nm}: 1순위={c0}과목 · 후속 첨부 추가 가능={dc}과목 ({", ".join(ex)})')

    lines.extend(['', '## 3. 25쪽 초과 PDF 현황'])
    for nm, npg, nsub in long_scan_docs:
        lines.append(f'- {nm}: {npg}페이지 (현재 추출 {nsub}과목)')

    lines.extend(['', '## 4. 공통과목 FN 주요 사례'])
    for nm, fn_c, fns in fn_common_schools[:15]:
        lines.append(f'- {nm} (FN={fn_c}): {", ".join(fns)}')

    out_md = os.path.join(BASE, 'build', 'qa', 'w2_01_early_stop_audit.md')
    with open(out_md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'Wrote {out_md}: early_463={len(early_463_hits)}, early_att={len(early_att_hits)}, long_pdf={len(long_scan_docs)}, fn_common={len(fn_common_schools)}')


if __name__ == '__main__':
    main()
