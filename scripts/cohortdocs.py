#!/usr/bin/env python3
"""문서 하나에서 **입학년도별 편제표**를 나눠 뽑는다 (Phase 4 · 3개년 버전 공존).

15_parse_v2 는 문서 안에서 가장 좋은 표 **하나**(주로 2025학년도 입학생)만 골라 쓴다.
여기서는 같은 표 추출 경로를 그대로 쓰되, 표마다 붙은 입학년도(cohort)를 기준으로
묶어 **연도별로 따로** 과목 목록을 만든다.

원칙
  · 문서에 실제로 적힌 연도만 만든다. 문서에 없는 연도를 채우지 않는다.
  · 표에 연도 표제가 없고 문서 전체에 연도가 하나뿐이면 그 연도로 본다(문서 단위 귀속).
  · 연도가 여럿인데 어떤 표에 표제가 없으면 그 표는 어느 연도에도 넣지 않는다.
"""
import importlib.util
import os
import re
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'

_spec = importlib.util.spec_from_file_location(
    'p15', os.path.join(os.path.dirname(os.path.abspath(__file__)), '15_parse_v2.py'))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

tbl = P.tbl
curriculum = P.curriculum
gridparse = P.gridparse
subjectdict = P.subjectdict


def _rows_from_table(t):
    rows = []
    for r in t['rows']:
        rows.append({'subject': r['subject'], 'type': r.get('type', ''), 'gua': r.get('gua', ''),
                     'sems': r.get('sems') or [], 'credit': r.get('credit'),
                     'conditional': bool(r.get('conditional') or
                                         re.search(r'택\s*\d|↔|또는', r.get('subject') or ''))})
    curriculum.assign_groups(rows)
    return rows


def _text_pages(path):
    """PDF → 텍스트 좌표 토큰만(OCR 없이). 스캔 페이지는 토큰이 비어 표를 못 읽는다.

    버전 추출은 문서 원문의 표 구조를 그대로 읽는 것이 목적이고, 스캔 문서 OCR 은
    기본 데이터 파이프라인이 이미 한 번 거쳤다. 여기서 OCR 을 다시 돌리면 문서 한 건에
    수십 초가 들어 전체 빌드가 몇 시간으로 늘어나므로, 텍스트가 있는 페이지만 쓴다.
    """
    import pymupdf
    out = []
    try:
        doc = pymupdf.open(path)
    except Exception:
        return out
    for i, pg in enumerate(doc):
        try:
            words = pg.get_text('words') or []
        except Exception:
            continue
        toks = [[w[0], w[1], w[2], w[3], w[4], 1.0] for w in words if w[4].strip()]
        if toks:
            out.append({'page': i + 1, 'tokens': toks, 'source': 'text', 'alt': None})
    return out


def doc_tables(path, ext):
    """문서 → [{'cohort','rows','via'}] (잡음 표 포함, 연도별 묶기 전 상태)."""
    ext = (ext or '').lower()
    out = []
    if ext == '.pdf':
        pages = _text_pages(path)
        try:
            for t in tbl.extract_tables(path, pages=pages):
                if not t.get('rows'):
                    continue
                out.append({'cohort': t.get('cohort'), 'rows': _rows_from_table(t), 'via': 'table'})
        except Exception:
            pass
        prev_text = ''
        budget = 40
        for pg in pages:
            toks = pg.get('tokens') or []
            if len(toks) < 20 or not any(('학기' in x[4]) or ('학점' in x[4]) for x in toks):
                prev_text = ' '.join(x[4] for x in toks)
                continue
            if budget <= 0:
                break
            budget -= 1
            try:
                g = tbl.grid_from_tokens(toks)
                if not g:
                    continue
                text = ' '.join(x[4] for x in toks)
                t = curriculum.parse_curriculum(g, text + ' ' + prev_text[-600:])
            except Exception:
                t = None
            prev_text = ' '.join(x[4] for x in toks)
            if not t or len(t['rows']) < 5:
                continue
            out.append({'cohort': t.get('cohort'), 'rows': t['rows'], 'via': 'grid'})
    elif ext in ('.xlsx', '.xls', '.hwpx', '.hwp'):
        try:
            pairs = gridparse.tables_of(path, ext)
        except Exception:
            pairs = []
        for grid, prelude in pairs:
            try:
                t = curriculum.parse_curriculum(grid, prelude)
                if not t or len(t['rows']) < 5:
                    t = gridparse.parse_grid(grid, prelude)
                    if t:
                        curriculum.assign_groups(t['rows'])
                        t['cohort'] = t.get('cohort') or P.cohort_from_text(prelude)
            except Exception:
                t = None
            if not t or not t.get('rows'):
                continue
            out.append({'cohort': t.get('cohort'), 'rows': t['rows'], 'via': 'grid'})
    elif ext == '.zip':
        try:
            with zipfile.ZipFile(path) as z:
                members = [n for n in z.namelist()
                           if os.path.splitext(n)[1].lower() in ('.pdf', '.hwp', '.hwpx', '.xlsx', '.xls')
                           and not n.startswith('__MACOSX') and not os.path.basename(n).startswith('~$')]
                d = os.path.join(os.path.dirname(path), '_unzip_' + re.sub(r'[^\w.-]', '_',
                                                                            os.path.basename(path))[-50:])
                os.makedirs(d, exist_ok=True)
                for n in members[:8]:
                    try:
                        z.extract(n, d)
                    except Exception:
                        continue
                    p = os.path.join(d, n)
                    if os.path.exists(p):
                        out.extend(doc_tables(p, os.path.splitext(n)[1].lower()))
        except Exception:
            pass
    return out


def _line_year(text, year, p03):
    """줄 단위 파서 경로 — 표 구조를 못 읽은 문서를 '20XX학년도 입학' 구간으로 잘라 연도별로 읽는다.

    학기 열을 잃을 수 있으므로(셀 6개를 못 채운 줄은 학년만 붙는다) 표 경로가 비었을 때만 보조로 쓴다.
    """
    lines = [p03.norm_subj(l) for l in (text or '').split('\n')]
    lines = [l for l in lines if l]
    seg = p03.cohort_slice(lines, year)
    if not seg or len(seg) < 20:
        return None
    rows = []
    for r in p03.parse_rows(seg):
        try:
            grades, sem_idx, cond = p03.cells_to_grade(r.get('cells') or [])
        except Exception:
            continue
        sems = [None] * 6
        for i in (sem_idx or []):
            if 0 <= i < 6:
                sems[i] = 1
        rows.append({'subject': r['subject'], 'sems': sems, 'conditional': bool(cond),
                     'credit': None, 'credits': [None, None]})
    if len(rows) < 8:
        return None
    subs = P.rows_to_subjects(rows)
    if len(subs) < 5:
        return None
    return {'cohort': year, 'rows': rows, 'subjects': subs, 'format': 'line',
            'rowsWithSemester': sum(1 for r in rows if any(r['sems']))}


def doc_versions(path, ext):
    """문서 → {연도: {'rows': [...], 'format': str}} · 실제로 표가 있는 연도만."""
    tables = doc_tables(path, ext)
    if not tables:
        tables = []
    cohorts = sorted({t['cohort'] for t in tables if t['cohort']})
    by = {}
    for t in tables:
        c = t['cohort']
        if not c:
            # 문서 전체에 연도가 하나뿐이면 그 연도로 귀속(표에 표제만 빠진 경우)
            if len(cohorts) == 1:
                c = cohorts[0]
            else:
                continue
        by.setdefault(c, []).append(t)
    out = {}
    fmt = (ext or '').lstrip('.')
    for c, group in by.items():
        try:
            cohort, rows = P.pick_tables(group)
        except Exception:
            continue
        if not rows:
            continue
        out[c] = {'cohort': c, 'rows': rows,
                  'subjects': P.rows_to_subjects(rows), 'format': fmt,
                  'rowsWithSemester': sum(1 for r in rows if any(r.get('sems') or []))}

    # 표 경로가 비었거나 일부 연도만 잡혔으면, 줄 단위 파서로 그 연도를 채워 본다
    try:
        p03 = P.p03
        text, _kind = p03.file_text(path)
        years = sorted(set(re.findall(r'(20\d\d)\s*학년도?\s*입학', text or '')))
        for y in years:
            if y in out:
                continue
            v = _line_year(text, y, p03)
            if v:
                out[y] = v
    except Exception:
        pass
    return out


if __name__ == '__main__':
    import sys
    for path in sys.argv[1:]:
        ext = os.path.splitext(path)[1]
        v = doc_versions(path, ext)
        print('==', os.path.basename(path)[:80])
        for y, d in sorted(v.items()):
            subs = d['subjects']
            known = sum(1 for x in subs.values() if subjectdict.is_known(x['name']))
            print('   %s: subjects %d (known %d) rowsWithSem %d' % (y, len(subs), known, d['rowsWithSemester']))
