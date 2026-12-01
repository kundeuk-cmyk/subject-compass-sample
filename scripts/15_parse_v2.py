#!/usr/bin/env python3
"""Phase 2-A — 편제표 파서 v2.

경로
  1) PDF(텍스트 층) — 단어 좌표로 표의 열(교과·유형·과목·6개 학기)을 복원한다.
  2) PDF(스캔)     — RapidOCR(한국어 인식 모델)로 같은 좌표를 얻어 동일 로직을 적용한다.
  3) XLSX·HWPX·HWP — 셀 주소가 있는 표를 격자로 읽어 같은 열 규칙을 적용한다(HWP는 hwp5html 변환).
  4) 위 경로가 실패하면 기존 줄 단위 파서(scripts/03_parse_schools.py)로 폴백한다.

상태
  verified  : 2025학년도 입학생(2028 대입 대상) 편제표에서 과목과 학년·학기 귀속을 모두 확인
  partial   : 과목은 확인, 학년·학기 또는 대상 학년도가 다름/미확인
  needs_manual : 편제표를 찾지 못했거나 스캔·변환 불가
"""
import importlib.util, json, os, re, sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tbl
import gridparse

_spec = importlib.util.spec_from_file_location('p03', os.path.dirname(os.path.abspath(__file__)) + '/03_parse_schools.py')
p03 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p03)

CORE = set(p03.key_of(x) for x in (
    '공통국어1 공통국어2 공통수학1 공통수학2 공통영어1 공통영어2 한국사 통합사회 통합과학 과학탐구실험 '
    '문학 독서 수학Ⅰ 수학Ⅱ 영어Ⅰ 영어Ⅱ 음악 미술 체육 스포츠 생활 운동과 건강 '
    '확률과 통계 기하 대수 미적분Ⅰ 미적분Ⅱ 화법과 언어 독서와 작문 세계사 사회와 문화 물리학 화학 생명과학 지구과학 '
    '국어 수학 영어').split())

TARGET_COHORT = '2025'
COHORT_ORDER = ['2025', '2026', '2024', '2023']
SEM_GRADE = [1, 1, 2, 2, 3, 3]
SEM_TERM = [1, 2, 1, 2, 1, 2]

_OFFICIAL = None


def official_subjects():
    global _OFFICIAL
    if _OFFICIAL is None:
        _OFFICIAL = {}
        try:
            d = json.load(open(os.path.join(BASE, 'data', 'subjects.json')))
            for s in d['subjects']:
                _OFFICIAL[p03.key_of(s['name'])] = s['name']
        except Exception:
            pass
    return _OFFICIAL


GUA_SET = ['국어', '수학', '영어', '사회', '과학', '체육', '예술', '기술·가정/정보', '제2외국어/한문',
           '교양', '창의적 체험활동', '기초', '한국사', '교과']
TYPE_SET = ['공통', '일반', '진로', '융합', '전문', '교양']


def _lev(a, b):
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def fix_vocab(txt, cands):
    t = re.sub(r'[^가-힣·/]', '', txt or '')
    if not t:
        return ''
    if t in cands:
        return t
    best, bd = '', 99
    for c in cands:
        d = _lev(t, c)
        if d < bd:
            best, bd = c, d
    return best if bd <= 2 else ''


def fix_name(name):
    nm = re.sub(r'\s+', ' ', name or '').strip(' .·-–"\'”’`[](){}[]')
    nm = nm.replace('용합', '융합')
    if not nm:
        return nm
    off = official_subjects()
    k = p03.key_of(nm)
    if k in off:
        return off[k]
    if 2 <= len(nm) <= 12 and len(k) >= 4:
        best, bd = None, 3
        for ok, onm in off.items():
            if abs(len(ok) - len(k)) > 1:
                continue
            d = sum(1 for a, b in zip(k, ok) if a != b) + abs(len(k) - len(ok))
            if d < bd:
                best, bd = onm, d
        if bd == 1:
            return best
    return nm


TYPE_WORDS = ('공통', '일반', '진로', '융합', '전문', '교양')


def clean_subject(text, typ=''):
    t = re.sub(r'\s+', ' ', text or '').strip(' .·-–')
    while True:
        t2 = re.sub(r'\s+\d+(\.\d+)?\s*$', '', t).strip(' .·-–')
        if t2 == t:
            break
        t = t2
    parts = t.split()
    if len(parts) > 1 and parts[0] in TYPE_WORDS:
        if not typ:
            typ = parts[0]
        t = ' '.join(parts[1:])
    return t, typ


def rows_to_subjects(rows):
    subs = {}
    for r in rows:
        _nm, _typ = clean_subject(r['subject'], r.get('type', ''))
        r = dict(r, subject=_nm, type=_typ)
        nm = fix_name(r['subject'])
        if not nm or len(nm) < 2 or not p03.looks_like_subject(nm) or re.fullmatch(r'[\d\s.\-]+', nm):
            continue
        k = p03.key_of(nm)
        grades, terms = set(), set()
        for i, v in enumerate(r.get('sems') or []):
            if v:
                grades.add(SEM_GRADE[i])
                terms.add(f'{SEM_GRADE[i]}-{SEM_TERM[i]}')
        rec = subs.get(k)
        if rec:
            rec['grades'] = sorted(set(rec['grades']) | grades)
            rec['terms'] = sorted(set(rec['terms']) | terms)
            rec['conditional'] = rec['conditional'] or bool(r.get('conditional'))
        else:
            subs[k] = {'name': nm, 'grades': sorted(grades), 'terms': sorted(terms),
                       'conditional': bool(r.get('conditional')),
                       'type': fix_vocab(r.get('type', ''), TYPE_SET),
                       'gua': fix_vocab(r.get('gua', ''), GUA_SET)}
    return subs


def cohort_from_text(txt):
    if not txt:
        return None
    tail = txt[-400:]
    pat = r'(20\d\d)\s*학년도?\s*(?:입학|신입생)'
    m = re.search(pat, tail) or re.search(pat, txt)
    return m.group(1) if m else None


def decide(cohort, subs, rows, fmt):
    with_sem = sum(1 for r in rows if any(r.get('sems') or []))
    res = {'status': None, 'format': fmt, 'cohortYear': cohort, 'subjects': subs,
           'rows': len(rows), 'rowsWithSemester': with_sem}
    if len(subs) < 5:
        res['status'] = 'needs_manual'
        res['reason'] = '편제표에서 과목명을 5개 이상 확인하지 못함'
        return res
    if len(subs) < 20:
        res['status'] = 'partial'
        res['reason'] = f'편제표 일부만 인식(과목 {len(subs)}개) — 학년·학기 귀속 일부만 확인'
        return res
    if cohort == TARGET_COHORT and with_sem >= 5:
        res['status'] = 'verified'
        res['reason'] = ''
    elif cohort == TARGET_COHORT:
        res['status'] = 'partial'
        res['reason'] = '2025학년도 입학생 편제표에서 과목은 확인했으나 학기별 배정 값이 비어 있음'
    elif cohort:
        res['status'] = 'partial'
        res['reason'] = f'{cohort}학년도 입학생 편제표로 대체(2025학년도 입학생 편제표 미공시)'
    else:
        res['status'] = 'partial'
        res['reason'] = '편제표는 찾았으나 입학생 연도 표제를 확인하지 못함'
    return res


def group_tables(tables):
    """표 목록 → {cohort: rows}. 표마다 (cohort, rows[with sems]) 형태."""
    by = {}
    for t in tables:
        if not t:
            continue
        by.setdefault(t['cohort'], []).extend(t['rows'])
    return by


def choose(by):
    order = [c for c in COHORT_ORDER if c in by] + [c for c in by if c not in COHORT_ORDER]
    return (order[0] if order else None), (by.get(order[0]) if order else [])


# ---------- 형식별 ----------
def parse_pdf_doc(path):
    tables = tbl.extract_tables(path)
    if not tables:
        pages = tbl.page_tokens(path)
        if any(p.get('source', '').startswith('ocr') for p in pages):
            rows = tbl.headerless_rows(pages)
            subs = rows_to_subjects(rows)
            if len(subs) >= 8:
                return {'status': 'partial', 'format': 'pdf-ocr', 'cohortYear': None, 'subjects': subs,
                        'rows': len(rows), 'rowsWithSemester': 0,
                        'reason': '스캔 이미지 PDF — OCR로 과목명만 확인(학기 열 구조 미인식)',
                        'cohorts': []}
        return None
    parsed = []
    for t in tables:
        rows = [{'subject': r['subject'], 'type': r['type'], 'gua': r['gua'], 'sems': r['sems'],
                 'conditional': bool(re.search(r'택\s*\d', ' '.join(str(x) for x in (r.get('sems') or []))))}
                for r in t['rows']]
        parsed.append({'cohort': t['cohort'], 'rows': rows})
    if not parsed:
        return None
    by = group_tables(parsed)
    cohort, rows = choose(by)
    ocr = any(t['source'] == 'ocr' for t in tables)
    res = decide(cohort, rows_to_subjects(rows), rows, 'pdf-ocr' if ocr else 'pdf')
    res['cohorts'] = [c for c in by]
    return res


def parse_grid_doc(path, ext):
    pairs = gridparse.tables_of(path, ext)
    if not pairs:
        return None
    parsed = []
    for grid, prelude in pairs:
        t = gridparse.parse_grid(grid, prelude)
        if not t:
            continue
        t['cohort'] = cohort_from_text(prelude)
        parsed.append(t)
    if not parsed:
        return None
    by = group_tables(parsed)
    cohort, rows = choose(by)
    res = decide(cohort, rows_to_subjects(rows), rows, ext.lstrip('.'))
    res['cohorts'] = list(by)
    return res


def parse_line_doc(path):
    try:
        r = p03.parse_doc(path)
    except Exception as e:
        return {'status': 'needs_manual', 'format': 'error', 'cohortYear': None, 'subjects': {},
                'reason': f'파서 오류: {type(e).__name__} {str(e)[:100]}'}
    return {'status': r['status'], 'format': r.get('format', ''), 'cohortYear': r.get('cohortYear'),
            'subjects': r['subjects'], 'reason': r.get('reason', ''), 'chars': r.get('chars')}


def parse_hwp_images(path):
    try:
        pages = tbl.hwp_image_pages(path)
    except Exception:
        return None
    if not pages:
        return None
    tables = tbl.ocr_pages_to_tables(pages)
    rows = [r for t in tables for r in t['rows']]
    if len(rows) < 8:
        rows = tbl.headerless_rows(pages)
    subs = rows_to_subjects(rows)
    if len(subs) < 8:
        return None
    return {'status': 'partial', 'format': 'hwp-image', 'cohortYear': None, 'subjects': subs,
            'rows': len(rows), 'rowsWithSemester': sum(1 for r in rows if any(r.get('sems') or [])),
            'reason': 'HWP에 삽입된 스캔 이미지 — OCR로 과목명만 확인(학기 열 구조 미인식)'}


def quality(res):
    """줄 단위 파서 결과와 비교할 때 쓰는 점수: 표준 과목명 수, 그다음 과목 수"""
    if not res:
        return (-1, -1)
    subs = res.get('subjects') or {}
    core = sum(1 for k in subs if k in CORE)
    return (core, len(subs))


def parse_file(path, ext):
    ext = ext.lower()
    primary = None
    if ext == '.pdf':
        primary = parse_pdf_doc(path)
    elif ext in ('.xlsx', '.hwpx', '.hwp'):
        primary = parse_grid_doc(path, ext)
    if ext == '.hwp' and quality(primary)[0] < 3:
        img = parse_hwp_images(path)
        if img and quality(img) > quality(primary):
            primary = img
    # 표 구조로 읽은 결과가 학기 값을 담고 있으면 그것을 신뢰한다(줄 단위 파서는 학기 열을 잃는다)
    if primary and (primary.get('status') == 'verified' or (primary.get('rowsWithSemester') or 0) >= 3):
        return primary
    alt = parse_line_doc(path)
    if quality(alt) > quality(primary):
        alt['fallbackFrom'] = (primary or {}).get('format')
        return alt
    if primary is None:
        return alt
    if quality(primary)[0] < 1 and quality(alt)[0] < 1:
        # 표준 과목명이 어느 쪽에도 없으면 과목 수가 많은 쪽을 남긴다
        return primary if quality(primary)[1] >= quality(alt)[1] else alt
    return primary


def main():
    schools = json.load(open(os.path.join(BASE, 'build', 'schools_base_v2.json')))
    harvest = json.load(open(os.path.join(BASE, 'build', 'harvest_v2_all.json')))
    FILES = os.path.join(BASE, 'build', 'files_v2')
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*')
    ap.add_argument('--out', default=None)
    ap.add_argument('--worker', type=int, default=0)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--jsonl', default=None)
    a = ap.parse_args()
    only = set(a.names) or None
    out = []
    done = set()
    if a.jsonl and os.path.exists(a.jsonl):
        for line in open(a.jsonl):
            line = line.strip()
            if line:
                try:
                    done.add(json.loads(line)['shlIdfCd'])
                except Exception:
                    pass
    for idx, s in enumerate(schools):
        if only and s['name'] not in only:
            continue
        if idx % a.workers != a.worker or s['shlIdfCd'] in done:
            continue
        h = harvest.get(s['shlIdfCd'], {})
        rec = dict(s)
        rec['students'] = (h.get('counts') or {}).get('students')
        rec['classes'] = (h.get('counts') or {}).get('classes')
        rec['sourceFiles'] = [{'title': d['title'], 'file': d['file']} for d in h.get('downloaded', [])]
        best, errors = None, []
        for d in h.get('downloaded', []):
            path = os.path.join(FILES, d['file'])
            if not os.path.exists(path):
                continue
            try:
                r = parse_file(path, d['ext'])
            except Exception as e:
                errors.append(f"{d['title'][:30]}: {type(e).__name__} {str(e)[:70]}")
                continue
            r['file'] = d['title']
            score = (1 if r['status'] == 'verified' else 0, len(r.get('subjects') or {}))
            cur = (1 if best and best['status'] == 'verified' else 0, len((best or {}).get('subjects') or {}))
            if best is None or score > cur:
                best = r
        if best is None:
            det = ''
            if errors:
                det = ' / ' + '; '.join(errors)[:160]
            rec.update({'dataStatus': 'needs_manual', 'subjects': {},
                        'reason': '2-가 공시 첨부파일을 내려받지 못했거나(손상·오류 페이지) 편제표가 아님' + det})
        else:
            rec['dataStatus'] = best['status']
            rec['parseFormat'] = best.get('format')
            rec['cohortYear'] = best.get('cohortYear')
            rec['sourceFile'] = best.get('file')
            rec['subjects'] = best.get('subjects') or {}
            rec['reason'] = best.get('reason', '')
            if best.get('cohorts'):
                rec['cohorts'] = best['cohorts']
            if best.get('rows'):
                rec['rowsParsed'] = best['rows']
                rec['rowsWithSemester'] = best.get('rowsWithSemester')
            if rec['dataStatus'] == 'verified' and rec.get('reason'):
                rec['dataStatus'] = 'partial'
        out.append(rec)
        if a.jsonl:
            with open(a.jsonl, 'a') as fj:
                fj.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(f"{s['name']}({s['district']}): {rec['dataStatus']} [{rec.get('parseFormat')}] "
              f"과목 {len(rec['subjects'])} cohort={rec.get('cohortYear')} {rec.get('reason', '')[:60]}", flush=True)

    if a.jsonl:
        print(Counter(r['dataStatus'] for r in out))
        return
    target = a.out or os.path.join(BASE, 'build', 'schools_parsed_v2.json')
    if only:
        target = a.out or os.path.join(BASE, 'build', 'schools_parsed_v2_partial.json')
    json.dump(out, open(target, 'w'), ensure_ascii=False, indent=1)
    print(Counter(r['dataStatus'] for r in out), '→', target)


if __name__ == '__main__':
    main()
