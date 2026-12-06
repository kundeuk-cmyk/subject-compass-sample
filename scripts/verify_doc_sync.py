#!/usr/bin/env python3
"""W5-05: 문서 정합성 감사 — README/CHANGELOG/IMPLEMENTATION_STATUS/TEST_EVIDENCE/UNRESOLVED_ITEMS/PARSE_REPORT 대조."""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def main():
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))
    master = json.load(open(os.path.join(BASE, 'data', 'subjects_master.json'), encoding='utf-8'))

    n_schools = len(idx['schools'])
    n_unis = len(unis['universities'])
    n_units = sum(len(u.get('units') or []) for u in unis['universities'])
    n_master = len(master['subjects'])
    n_subj_records = 0
    for fp in glob.glob(os.path.join(BASE, 'data', 'schools', '*.json')):
        sd = json.load(open(fp, encoding='utf-8'))
        n_subj_records += sum(len(sc.get('subjects') or []) for sc in sd.get('schools') or [])

    readme = open(os.path.join(BASE, 'README.md'), encoding='utf-8').read()
    assert f'{n_schools:,}' in readme, f'{n_schools:,} missing in README.md'
    assert f'{n_unis}' in readme, f'{n_unis} missing in README.md'
    assert f'{n_units:,}' in readme, f'{n_units:,} missing in README.md'
    assert f'{n_master}' in readme, f'{n_master} missing in README.md'
    assert f'{n_subj_records:,}' in readme, f'{n_subj_records:,} subject records missing in README.md'

    for doc in ('IMPLEMENTATION_STATUS.md', 'DECISION_LOG.md', 'TEST_EVIDENCE.md', 'CHANGELOG.md',
                'UNRESOLVED_ITEMS.md', 'PARSE_REPORT.md', 'ROADMAP.md', 'docs/OPS_RUNBOOK.md', 'docs/PILOT_PROTOCOL.md'):
        p = os.path.join(BASE, doc)
        assert os.path.exists(p), f'missing required doc: {doc}'

    # 금지 어휘가 사용자 노출 HTML 7페이지에 없는지 재확인
    forbidden = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리']
    for html_name in ('index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html'):
        txt = open(os.path.join(BASE, html_name), encoding='utf-8').read()
        for w in forbidden:
            assert w not in txt, f'forbidden term "{w}" found in static HTML {html_name}'

    print(f'OK — W5-05 doc sync verified ({n_schools} schools, {n_unis} unis, {n_units} units, {n_master} master, 0 static forbidden terms)')


if __name__ == '__main__':
    main()
