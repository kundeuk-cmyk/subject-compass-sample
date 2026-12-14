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
import curriculum
import subjectdict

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
    nm = nm.replace('용합', '융합').replace('확율', '확률')
    if not nm:
        return nm
    if subjectdict.is_known(nm):
        return subjectdict.DICT_KEYS[subjectdict.key_of(nm)]
    off = official_subjects()
    k = p03.key_of(nm)
    if k in off:
        return off[k]
    return nm


TYPE_WORDS = ('공통', '일반', '진로', '융합', '전문', '교양')


JUNK_NAMES = ('과목', '과목명', '과목유형', '교과목', '구분', '비고', '계', '소계', '합계', '세부교과목')


def clean_subject(text, typ=''):
    t = re.sub(r'\s+', ' ', text or '').strip(' .·-–')
    t = re.sub(r'^\d\)\s*', '', t)                      # '2)과목' 같은 머리글 번호
    t = re.sub(r'^[★☆※○●◎◇◆*·\-–]+\s*', '', t)         # 표의 강조 기호
    t = re.sub(r'\s*[★☆※*·]+$', '', t)
    t = re.sub(r'\s*[O○◦ㅇ✓✔∨V]+\s*$', '', t)          # 표의 체크 표시
    t = re.sub(r'\s*(?:지정|선택|택1|필수|선택과목)\s*$', '', t).strip(' .·-–')  # 선택/지정 구분 열
    t = t.strip(' .·-–')
    while True:
        t2 = re.sub(r'\s+\d+(\.\d+)?\s*$', '', t).strip(' .·-–')
        if t2 == t:
            break
        t = t2
    PREFIX_GROUPS = {'국어', '수학', '영어', '사회', '과학', '체육', '예술', '기술·가정', '기술가정', '제2외국어', '한국사'}
    while True:
        t_clean = re.sub(r'^(?:\(역사\s*|/도덕\s*|포함\)\s*|/진로\s+|/융합\s+|과목군\d+\s+|선택\s+|필수\s+)', '', t).strip()
        if t_clean != t and len(re.sub(r'[\d\s.\-]', '', t_clean)) >= 2:
            t = t_clean
            continue
        parts = t.split()
        if len(parts) > 1 and parts[0].lstrip('/') in TYPE_WORDS:
            if not typ:
                typ = parts[0].lstrip('/')
            cand = ' '.join(parts[1:]).strip()
            if len(re.sub(r'[\d\s.\-]', '', cand)) >= 2:
                t = cand
                continue
        if len(parts) > 1 and parts[0] in PREFIX_GROUPS:
            cand = ' '.join(parts[1:]).strip()
            if len(re.sub(r'[\d\s.\-]', '', cand)) >= 2:
                t = cand
                continue
        break
    return t, typ


def strip_type_suffix(nm, known):
    """'공통국어1공통'처럼 뒤에 과목유형이 붙어 온 이름을 공식 과목명으로 되돌린다."""
    for w in ('공통', '일반', '진로', '융합', '전문', '교양'):
        if nm.endswith(w) and len(nm) - len(w) >= 2:
            cand = nm[:-len(w)]
            if p03.key_of(cand) in known:
                return cand
    return nm


def expand_merged(rows):
    """한 칸에 두 과목 이상이 붙어 내려온 행을 표준 사전 완전 일치로만 나눈다.

    나눈 조각이 2개이고 행의 학기 칸도 그 수만큼 비어 있으면 왼쪽 칸부터 차례로 대응시킨다
    (표의 열 순서와 세부과목 표기 순서가 같기 때문). 그렇지 않으면 조각 모두에
    같은 학기 묶음을 준다 — 원문보다 좁게 단정하지 않는다.
    """
    out = []
    for r in rows:
        name = r.get('subject') or ''
        parts = subjectdict.split_merged(name)
        if not parts:
            out.append(r)
            continue
        sems = list(r.get('sems') or [None] * 6)
        creds = list(r.get('credits') or [None] * 6)
        pos = [i for i, v in enumerate(sems) if v]
        if len(pos) == len(parts) and pos:
            for j, p in enumerate(parts):
                i = pos[j]
                rs = [None] * 6
                rs[i] = sems[i]
                rc = [None] * 6
                rc[i] = creds[i] if i < len(creds) else None
                out.append(dict(r, subject=p, sems=rs, credits=rc, splitFrom=name))
        else:
            for p in parts:
                out.append(dict(r, subject=p, splitFrom=name))
    return out


def rows_to_subjects(rows):
    subs = {}
    known = official_subjects()
    expanded_pre = []
    for r in rows:
        raw_nm = str(r.get('subject') or '')
        m_pick = re.search(r'\[\s*택\s*(\d+)\s*\]|\(\s*택\s*(\d+)\s*\)|택\s*\(\s*(\d+)\s*\)', raw_nm)
        r_cur = dict(r)
        if m_pick:
            pv = next((int(g) for g in m_pick.groups() if g), None)
            if pv and not r_cur.get('pickLimit'):
                r_cur['pickLimit'] = pv
            r_cur['conditional'] = True
            raw_nm = re.sub(r'\s*(?:\[\s*택\s*\d+\s*\]|\(\s*택\s*\d+\s*\)|택\s*\(\s*\d+\s*\))\s*', ' ', raw_nm)
        raw_nm = re.sub(r'(?:\s+\d+(?:\.\d+)?)+\s*$', '', raw_nm).strip()
        if any(sep in raw_nm for sep in ('/', '↔', ',')):
            parts = curriculum._expand_cell_subjects(raw_nm)
            if len(parts) >= 2:
                if len(parts) >= 2 and ('/' in raw_nm or '↔' in raw_nm):
                    r_cur['conditional'] = True
                for p in parts:
                    expanded_pre.append(dict(r_cur, subject=p))
                continue
        expanded_pre.append(dict(r_cur, subject=raw_nm))
    rows = expand_merged(expanded_pre)
    for r in rows:
        _nm, _typ = clean_subject(r['subject'], r.get('type', ''))
        r = dict(r, subject=strip_type_suffix(_nm, known), type=_typ)
        nm = fix_name(r['subject'])
        if (not nm or len(nm) < 2 or nm.replace(' ', '') in JUNK_NAMES
                or not p03.looks_like_subject(nm) or re.fullmatch(r'[\d\s.\-]+', nm)):
            continue
        k = p03.key_of(nm)
        grades, terms = set(), set()
        for i, v in enumerate(r.get('sems') or []):
            if v:
                grades.add(SEM_GRADE[i])
                terms.add(f'{SEM_GRADE[i]}-{SEM_TERM[i]}')
        credit = r.get('credit')
        if not credit:
            cr = [v for v in (r.get('credits') or []) if isinstance(v, (int, float)) and 0 < v <= 12]
            credit = max(cr) if cr else None
        if not credit and r.get('layout') != 'block':
            sn = [v for v in (r.get('sems') or []) if isinstance(v, (int, float)) and 0 < v <= 12]
            if sn:
                credit = max(sn)
        pick_lim = r.get('pickLimit')
        src_page = r.get('sourcePage')
        row_ref = r.get('rowRef')
        rec = subs.get(k)
        if rec:
            rec['grades'] = sorted(set(rec['grades']) | grades)
            rec['terms'] = sorted(set(rec['terms']) | terms)
            rec['conditional'] = rec['conditional'] or bool(r.get('conditional'))
            if credit and not rec.get('credit'):
                rec['credit'] = credit
            if r.get('group') and not rec.get('group'):
                rec['group'] = r['group']
            if pick_lim and not rec.get('pickLimit'):
                rec['pickLimit'] = pick_lim
            if src_page and not rec.get('sourcePage'):
                rec['sourcePage'] = src_page
            if row_ref and not rec.get('rowRef'):
                rec['rowRef'] = row_ref
        else:
            subs[k] = {'name': nm, 'grades': sorted(grades), 'terms': sorted(terms),
                       'conditional': bool(r.get('conditional')),
                       'type': fix_vocab(r.get('type', ''), TYPE_SET),
                       'gua': fix_vocab(r.get('gua', ''), GUA_SET)}
            if credit:
                subs[k]['credit'] = credit
            if r.get('group'):
                subs[k]['group'] = r['group']
            if pick_lim:
                subs[k]['pickLimit'] = pick_lim
            if src_page:
                subs[k]['sourcePage'] = src_page
            if row_ref:
                subs[k]['rowRef'] = row_ref
    return subs


def cohort_from_text(txt):
    if not txt:
        return None
    tail = txt[-400:]
    pat = r'(20\d\d)\s*(?:학년도?|년도?|년)\s*(?:입학생|입학|신입생)'
    m = re.search(pat, tail) or re.search(pat, txt)
    if m:
        return m.group(1)
    return curriculum.cohort_of(txt)


def decide(cohort, subs, rows, fmt):
    with_sem = sum(1 for r in rows if any(r.get('sems') or []))
    known_cnt = sum(1 for v in subs.values() if subjectdict.is_known(v['name']))
    res = {'status': None, 'format': fmt, 'cohortYear': cohort, 'subjects': subs,
           'rows': len(rows), 'rowsWithSemester': with_sem}
    if len(subs) < 5 or known_cnt < 3:
        res['status'] = 'needs_manual'
        res['reason'] = '편제표에서 표준 과목명을 충분히 확인하지 못함'
        return res
    if len(subs) < 20 or known_cnt < 10:
        res['status'] = 'partial'
        res['reason'] = f'편제표 일부만 인식(과목 {len(subs)}개·표준 {known_cnt}개) — 학년·학기 귀속 일부만 확인'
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


def table_score(t):
    """표 하나의 점수 — 표준 과목명과 정확히 일치하는 과목 수, 그다음 전체 과목 수."""
    subs = rows_to_subjects(t['rows'])
    known = {k for k, v in subs.items() if subjectdict.is_known(v['name'])}
    return len(known), len(subs), known


def pick_tables(parsed):
    """문서 안 여러 표 중 대상 입학년도의 모든 연속/분할 편제표(학교지정·학생선택·다중 페이지)를 결합한다."""
    scored = []
    for idx_t, t in enumerate(parsed):
        k, n, known = table_score(t)
        is25 = 1 if (t.get('cohort') == TARGET_COHORT and k >= 12) else 0
        is25_any = 1 if t.get('cohort') == TARGET_COHORT else 0
        scored.append((is25, k, is25_any, n, idx_t, t, known))
    if not scored:
        return None, []
    scored.sort(key=lambda x: (x[0], x[1], x[2], x[3]), reverse=True)
    best = scored[0][5]
    cohort = best.get('cohort')
    best_idx = scored[0][4]
    rows = list(best['rows'])
    merged_indices = {best_idx}
    for _is25, k, _is25a, n, idx_t, t, known in scored[1:]:
        if idx_t in merged_indices or k < 3 or len(known) > 130:
            continue
        t_coh = t.get('cohort')
        if t_coh == cohort and (cohort is not None or abs(idx_t - best_idx) <= 6):
            rows.extend(t['rows'])
            merged_indices.add(idx_t)
        elif t_coh is None and cohort is not None:
            # 직전 표와 이어지는 헤더리스/연도미표기 연속 편제표(예: 학생선택 분표, 다중 페이지) 포함
            if t.get('inherited_cohort') == cohort or (0 < idx_t - best_idx <= 6):
                rows.extend(t['rows'])
                merged_indices.add(idx_t)
    curriculum.assign_groups(rows)
    return cohort, rows


def choose(by):
    order = [c for c in COHORT_ORDER if c in by] + [c for c in by if c not in COHORT_ORDER]
    return (order[0] if order else None), (by.get(order[0]) if order else [])


# ---------- 형식별 ----------
def _pdf_grids(pages):
    """PDF 페이지 좌표 → 격자 목록(표 후보 페이지 전부)."""
    out = []
    for pg in pages:
        toks = pg.get('tokens') or []
        if len(toks) < 20:
            continue
        try:
            g = tbl.grid_from_tokens(toks)
        except Exception:
            g = None
        if g and len(g) >= 4:
            out.append(g)
    return out


def _clean_fitz_cell(raw):
    s = str(raw or '').strip()
    if '\n' in s:
        lines = [re.sub(r'\s+', ' ', ln).strip() for ln in s.splitlines() if ln.strip()]
        if len(lines) >= 2 and sum(1 for ln in lines if subjectdict.is_known(ln)) >= 2:
            return ' / '.join(lines)
    return re.sub(r'\s+', ' ', re.sub(r'(?<=[가-힣0-9])\s*\n\s*(?=[가-힣0-9])', '', s)).strip()


def _pdf_fitz_tables(path):
    """Extract clean vector tables via PyMuPDF find_tables() on non-mojibake text pages."""
    import pymupdf
    candidates = []
    try:
        doc = pymupdf.open(path)
    except Exception:
        return candidates
    fitz_parsed = []
    prev_txt = ''
    prev_ctx = None
    try:
        for pi, pg in enumerate(doc):
            if pi >= 160:
                break
            txt = pg.get_text() or ''
            if not txt or tbl._is_mojibake_text(txt):
                prev_txt = ''
                continue
            flat_txt = ' '.join(txt.split())
            pg_coh = cohort_from_text(flat_txt + ' ' + prev_txt[-400:])
            if any(w in flat_txt for w in ('과목', '학기', '학점', '편성', '편제', '공통국어')) or prev_ctx:
                try:
                    ft = pg.find_tables()
                    tbls = ft.tables if ft else []
                except Exception:
                    tbls = []
                for ftbl in tbls:
                    try:
                        raw_grid = ftbl.extract()
                    except Exception:
                        continue
                    if not raw_grid or len(raw_grid) < 3:
                        continue
                    grid = [[_clean_fitz_cell(c) for c in row] for row in raw_grid]
                    t = curriculum.parse_curriculum(grid, flat_txt + ' ' + prev_txt[-600:], inherited_ctx=prev_ctx)
                    if not t or len(t['rows']) < 4:
                        t2 = gridparse.parse_grid(grid, flat_txt + ' ' + prev_txt[-600:])
                        if t2 and (not t or len(t2.get('rows') or []) > len(t.get('rows') or [])):
                            t = t2
                            curriculum.assign_groups(t['rows'])
                            t['cohort'] = t.get('cohort') or pg_coh
                    if t and t.get('rows'):
                        if t.get('ctx'):
                            prev_ctx = t['ctx']
                        elif pg_coh and not t.get('cohort'):
                            t['cohort'] = pg_coh
                        if not t.get('cohort') and prev_ctx and prev_ctx.get('cohort'):
                            t['inherited_cohort'] = prev_ctx['cohort']
                        for rr in t['rows']:
                            rr['sourcePage'] = f'p.{pi + 1}'
                        curriculum.assign_groups(t['rows'])
                        fitz_parsed.append(t)
            prev_txt = flat_txt
    finally:
        doc.close()
    if fitz_parsed:
        cohort, rows = pick_tables(fitz_parsed)
        subs = rows_to_subjects(rows)
        res = decide(cohort, subs, rows, 'pdf-fitz')
        res['cohorts'] = sorted({t.get('cohort') for t in fitz_parsed if t.get('cohort')})
        candidates.append(res)
    return candidates


def _has_full_pdf_coverage(res, path):
    """단일 추출 경로가 1·2·3학년과 5대 교과, 1학년 공통과목, 이미지 표까지 모두 포괄했는지 검증한다."""
    if not res or res.get('status') != 'verified':
        return False
    subs = (res.get('subjects') or {}).values()
    grades = {g for s in subs for g in (s.get('grades') or []) if g in (1, 2, 3)}
    groups = {s.get('gua') for s in subs if s.get('gua') in ('국어', '수학', '영어', '사회', '과학')}
    common_cnt = sum(
        1 for s in subs
        if s.get('name', '').startswith(('공통국어', '공통수학', '공통영어', '통합사회', '통합과학'))
    )
    if len(grades) < 3 or len(groups) < 5 or common_cnt < 3:
        return False
    try:
        import pymupdf
        doc = pymupdf.open(path)
        has_img_curr = any(
            (len(pg.get_images()) > 0 and len((pg.get_text() or '').strip()) < 120)
            for pg in doc[:min(60, len(doc))]
        )
        doc.close()
        if has_img_curr:
            return False
    except Exception:
        pass
    return True


def parse_pdf_doc(path):
    candidates = _pdf_fitz_tables(path)
    for r in candidates:
        if _has_full_pdf_coverage(r, path):
            return r

    pages = tbl.page_tokens(path)
    tables = tbl.extract_tables(path)
    if tables:
        parsed = []
        for t in tables:
            pg_ref = f"p.{t['page']}" if t.get('page') else None
            rows = [{'subject': r['subject'], 'type': r['type'], 'gua': r['gua'], 'sems': r['sems'],
                     'credit': r.get('credit'), 'credits': r.get('credits'),
                     'pickLimit': r.get('pickLimit'), 'sourcePage': pg_ref, 'rowRef': r.get('rowRef'),
                     'conditional': bool(r.get('pickLimit') is not None or re.search(r'택\s*\d|↔|또는|[1-9]\s*과목\s*선택', r['subject']))}
                    for r in t['rows']]
            curriculum.assign_groups(rows)
            parsed.append({'cohort': t['cohort'], 'rows': rows})
        if parsed:
            cohort, rows = pick_tables(parsed)
            ocr = any(t['source'] == 'ocr' for t in tables)
            res = decide(cohort, rows_to_subjects(rows), rows, 'pdf-ocr' if ocr else 'pdf')
            res['cohorts'] = sorted({p.get('cohort') for p in parsed if p.get('cohort')})
            candidates.append(res)

    # 좌표 → 격자 경로: 학기 블록 배치(과목·과목·학점 반복)와 '1-1' 라벨 표·연속 페이지를 읽는다.
    grid_parsed = []
    grid_budget = 140
    prev_text = ''
    prev_ctx = None
    for pg in pages:
        toks = pg.get('tokens') or []
        if len(toks) < 20:
            continue
        if not prev_ctx and not any(('학기' in t[4]) or ('학점' in t[4]) for t in toks):
            continue
        if grid_budget <= 0:
            break
        grid_budget -= 1
        try:
            g = tbl.grid_from_tokens(toks)
        except Exception:
            g = None
        if not g:
            continue
        text = ' '.join(t[4] for t in (pg['tokens'] or []))
        t = curriculum.parse_curriculum(g, text + ' ' + prev_text[-600:], inherited_ctx=prev_ctx)
        prev_text = text
        if not t or len(t['rows']) < 4:
            continue
        if t.get('ctx'):
            prev_ctx = t['ctx']
        if not t.get('cohort') and prev_ctx and prev_ctx.get('cohort'):
            t['inherited_cohort'] = prev_ctx['cohort']
        for rr in t['rows']:
            rr['sourcePage'] = f"p.{pg.get('page')}"
        curriculum.assign_groups(t['rows'])
        grid_parsed.append(t)
    if grid_parsed:
        cohort, rows = pick_tables(grid_parsed)
        ocr = any(p.get('source', '').startswith('ocr') for p in pages)
        res = decide(cohort, rows_to_subjects(rows), rows, 'pdf-ocr-grid' if ocr else 'pdf-grid')
        res['cohorts'] = sorted({t.get('cohort') for t in grid_parsed if t.get('cohort')})
        candidates.append(res)

    best = None
    for r in candidates:
        if best is None:
            best = r
            continue
        def rank(x):
            subs_v = (x.get('subjects') or {}).values()
            kn = sum(1 for v in subs_v if subjectdict.is_known(v['name']))
            cr = sum(1 for v in subs_v if v.get('credit'))
            return (1 if x['status'] == 'verified' else 0, kn, cr, len(subs_v))
        if rank(r) > rank(best):
            best = r
    if best:
        # 동일 입학년도(또는 연속 OCR·텍스트 혼합 경로) 후보 간 상호 보완 과목 병합
        best_subs = best.setdefault('subjects', {})
        best_coh = best.get('cohortYear')
        for r in candidates:
            if r is best:
                continue
            r_coh = r.get('cohortYear')
            if r_coh and best_coh and r_coh != best_coh:
                continue
            if not best_coh and r_coh:
                continue
            for sk, sv in (r.get('subjects') or {}).items():
                if not subjectdict.is_known(sv.get('name', '')):
                    continue
                if sk not in best_subs:
                    best_subs[sk] = dict(sv)
                else:
                    cur = best_subs[sk]
                    if not cur.get('terms') and sv.get('terms'):
                        cur['terms'] = list(sv['terms'])
                        cur['grades'] = sorted(set(cur.get('grades') or []) | set(sv.get('grades') or []))
                    if not cur.get('credit') and sv.get('credit'):
                        cur['credit'] = sv['credit']
        known = sum(1 for v in best.get('subjects', {}).values() if subjectdict.is_known(v['name']))
        if known >= 5:
            return best
        hs = harvest_grid_subjects([g for g in _pdf_grids(pages)][:80])
        if hs and len(hs) > known:
            for v in hs.values():
                v['grades'] = sorted(v['grades'])
                v['terms'] = sorted(t for t in v['terms'] if not t.startswith('?'))
            return {'status': 'partial', 'format': 'pdf-loose', 'cohortYear': None, 'subjects': hs,
                    'rows': len(hs), 'rowsWithSemester': sum(1 for v in hs.values() if v['terms']),
                    'reason': '표 구조를 일부만 인식 — 칸에 적힌 과목명만 확인(학년·학기 귀속 일부 미확인)',
                    'cohorts': []}
    if any(p.get('source', '').startswith('ocr') for p in pages):
        rows = tbl.headerless_rows(pages)
        subs = rows_to_subjects(rows)
        if len(subs) >= 8:
            return {'status': 'partial', 'format': 'pdf-ocr', 'cohortYear': None, 'subjects': subs,
                    'rows': len(rows), 'rowsWithSemester': 0,
                    'reason': '스캔 이미지 PDF — OCR로 과목명만 확인(학기 열 구조 미인식)',
                    'cohorts': []}
    return best if (best and sum(1 for v in best.get('subjects', {}).values() if subjectdict.is_known(v['name'])) > 0) else None


def parse_grid_doc(path, ext):
    pairs = gridparse.tables_of(path, ext)
    if not pairs:
        return None
    parsed = []
    prev_ctx = None
    for ti, (grid, prelude) in enumerate(pairs):
        t = curriculum.parse_curriculum(grid, prelude, inherited_ctx=prev_ctx)
        if not t or len(t['rows']) < 4:
            t2 = gridparse.parse_grid(grid, prelude)
            if t2 and (not t or len(t2.get('rows') or []) > len(t.get('rows') or [])):
                t = t2
                curriculum.assign_groups(t['rows'])
                t['cohort'] = t.get('cohort') or cohort_from_text(prelude)
        if not t:
            continue
        if t.get('ctx'):
            prev_ctx = t['ctx']
        if not t.get('cohort') and prev_ctx and prev_ctx.get('cohort'):
            t['inherited_cohort'] = prev_ctx['cohort']
        for rr in t.get('rows') or []:
            if not rr.get('sourcePage'):
                rr['sourcePage'] = f"{ext.lstrip('.')}-tbl#{ti + 1}"
        parsed.append(t)
    best = None
    if parsed:
        cohort, rows = pick_tables(parsed)
        res = decide(cohort, rows_to_subjects(rows), rows, ext.lstrip('.'))
        res['cohorts'] = sorted({t.get('cohort') for t in parsed if t.get('cohort')})
        best = res

    def score(res):
        if not res:
            return (-1, -1)
        ks = [v for v in res.get('subjects', {}).values() if subjectdict.is_known(v['name'])]
        return (len(ks) + 2 * sum(1 for v in ks if v.get('terms')), len(ks))

    known = score(best)[1]
    if known < 15:
        # ① 그림으로 붙은 편제표 OCR ② 칸 안의 표준 과목명만 모으기 ③ 학기 열 아래 여러 과목이 나열된 칸
        img = None
        if ext == '.hwpx':
            img = parse_hwpx_images(path)
        elif ext == '.hwp':
            img = parse_hwp_images(path)
        loose = None
        hs = harvest_grid_subjects([g for g, _p in pairs[:60]])
        if hs and len(hs) > known:
            for v in hs.values():
                v['grades'] = sorted(v['grades'])
                v['terms'] = sorted(t for t in v['terms'] if not t.startswith('?'))
            rows = [{'subject': v['name'], 'grades': v['grades'], 'terms': v['terms']}
                    for v in hs.values()]
            loose = {'status': 'partial', 'format': ext.lstrip('.') + '-loose',
                     'cohortYear': None, 'subjects': hs, 'rows': len(rows),
                     'rowsWithSemester': sum(1 for v in hs.values() if v['terms']),
                     'reason': '표 구조를 일부만 인식 — 칸에 적힌 과목명만 확인(학년·학기 귀속 일부 미확인)'}
        multi = None
        mt = gridparse.multi_subject_rows(pairs)
        if mt:
            mrows = mt['rows']
            curriculum.assign_groups(mrows)
            mr = decide(mt.get('cohort'), rows_to_subjects(mrows), mrows, ext.lstrip('.') + '-cell')
            mr['cohorts'] = [mt['cohort']] if mt.get('cohort') else []
            multi = mr
        cands = [x for x in (best, img, loose, multi) if x]
        if cands:
            return max(cands, key=score)
    return best


def parse_line_doc(path):
    try:
        r = p03.parse_doc(path)
    except Exception as e:
        return {'status': 'needs_manual', 'format': 'error', 'cohortYear': None, 'subjects': {},
                'reason': f'파서 오류: {type(e).__name__} {str(e)[:100]}'}
    return {'status': r['status'], 'format': r.get('format', ''), 'cohortYear': r.get('cohortYear'),
            'subjects': r['subjects'], 'reason': r.get('reason', ''), 'chars': r.get('chars')}


def harvest_grid_subjects(grids):
    """표 구조를 못 읽어도, 칸에 **표준 과목명과 정확히 같은** 글자가 있으면 과목을 모은다.

    평가계획표처럼 학년·학기를 행 머리글로 두고 과목을 세로로 늘어놓은 표를 위한 경로다.
    학년·학기 표기가 같은 행이나 바로 앞 행에 있으면 귀속을 붙이고, 아니면 비워 둔다.
    표준 사전에 없는 글자는 과목으로 쓰지 않는다.
    """
    best = None
    for grid in grids:
        subs = {}
        cur_grade = cur_sem = None
        for row in grid:
            cells = [re.sub(r'\s+', ' ', str(x or '')).strip() for x in row]
            gl = sl = None
            for c in cells:
                k = c.replace(' ', '')
                m = re.fullmatch(r'([1-3])학년', k)
                if m:
                    gl = int(m.group(1))
                m = re.fullmatch(r'([12])학기', k)
                if m:
                    sl = int(m.group(1))
            found = []
            for c in cells:
                if not c or len(c) > 24:
                    continue
                if subjectdict.is_known(c):
                    found.append(subjectdict.DICT_KEYS[subjectdict.key_of(c)])
                else:
                    p = subjectdict.split_merged(c)
                    if p:
                        found.extend(p)
            if not found:
                continue
            for nm in found:
                k = subjectdict.key_of(nm)
                r = subs.setdefault(k, {'name': nm, 'grades': set(), 'terms': set(),
                                        'conditional': False})
                # 학년·학기는 **같은 행**에 적혀 있을 때만 붙인다(다른 행 표기를 끌어오면 오귀속)
                if gl:
                    r['grades'].add(gl)
                    if sl:
                        r['terms'].add(f'{gl}-{sl}')
                elif sl:
                    r['terms'].add(f'?-{sl}')
        if len(subs) >= 5 and (best is None or len(subs) > len(best)):
            best = subs
    return best


def parse_image_pages(pages, fmt):
    """그림으로 붙은 편제표 — OCR 좌표에서 표 구조를 먼저 되살리고, 안 되면 과목명만 모은다."""
    if not pages:
        return None
    tables = []
    for p in pages:
        try:
            g = tbl.grid_from_tokens(p['tokens'])
            t = curriculum.parse_curriculum(g, '') if g else None
        except Exception:
            t = None
        if t and len(t['rows']) >= 5:
            tables.append(t)
    if tables:
        cohort, rows = pick_tables(tables)
        res = decide(cohort, rows_to_subjects(rows), rows, fmt + '-grid')
        known = sum(1 for v in res['subjects'].values() if subjectdict.is_known(v['name']))
        if known >= 5:
            if res['status'] == 'verified':
                res['status'] = 'partial'
                res['reason'] = '편제표를 그림에서 OCR로 읽음 — 입학년도·학기 귀속 일부 미확인'
            return res
    rows = [r for t in tbl.ocr_pages_to_tables(pages) for r in t['rows']]
    if len(rows) < 8:
        rows = tbl.headerless_rows(pages)
    subs = rows_to_subjects(rows)
    if len(subs) < 8:
        return None
    return {'status': 'partial', 'format': fmt, 'cohortYear': None, 'subjects': subs,
            'rows': len(rows), 'rowsWithSemester': sum(1 for r in rows if any(r.get('sems') or [])),
            'reason': '편제표를 그림에서 OCR로 읽음 — 과목명만 확인(학기 열 구조 미인식)'}


def parse_hwp_images(path):
    try:
        pages = tbl.hwp_image_pages(path)
    except Exception:
        return None
    return parse_image_pages(pages, 'hwp-image')


def parse_hwpx_images(path):
    try:
        pages = tbl.hwpx_image_pages(path)
    except Exception:
        return None
    return parse_image_pages(pages, 'hwpx-image')


def parse_zip_doc(path):
    """첨부가 zip 인 경우 안의 문서를 풀어 가장 좋은 결과를 쓴다."""
    import zipfile
    out = None
    try:
        with zipfile.ZipFile(path) as z:
            members = [n for n in z.namelist()
                       if os.path.splitext(n)[1].lower() in ('.pdf', '.hwp', '.hwpx', '.xlsx', '.xls')
                       and not n.startswith('__MACOSX') and not os.path.basename(n).startswith('~$')]
            if not members:
                return None
            d = os.path.join(os.path.dirname(path), '_unzip_' + re.sub(r'[^\w.-]', '_', os.path.basename(path))[-50:])
            os.makedirs(d, exist_ok=True)
            for n in members[:8]:
                try:
                    z.extract(n, d)
                except Exception:
                    continue
                p = os.path.join(d, n)
                if not os.path.exists(p):
                    continue
                try:
                    r = parse_file(p, os.path.splitext(n)[1].lower())
                except Exception:
                    continue
                if not r:
                    continue
                if out is None or (r['status'] == 'verified', len(r.get('subjects') or {})) > \
                        (out['status'] == 'verified', len(out.get('subjects') or {})):
                    r['file'] = os.path.basename(n)
                    out = r
    except Exception:
        return None
    return out


def quality(res):
    """줄 단위 파서 결과와 비교할 때 쓰는 점수: 표준 과목명 수, 그다음 과목 수"""
    if not res:
        return (-1, -1)
    subs = res.get('subjects') or {}
    known = sum(1 for v in subs.values() if subjectdict.is_known(v.get('name', '')))
    core = sum(1 for k in subs if k in CORE)
    return (known, core, len(subs))


def parse_file(path, ext):
    ext = ext.lower()
    primary = None
    if ext == '.pdf':
        primary = parse_pdf_doc(path)
    elif ext in ('.xlsx', '.xls', '.hwpx', '.hwp'):
        primary = parse_grid_doc(path, ext)
    elif ext == '.zip':
        primary = parse_zip_doc(path)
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
        return primary if quality(primary)[2] >= quality(alt)[2] else alt
    return primary


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=os.path.join(BASE, 'build', 'schools_base_v2.json'))
    ap.add_argument('--harvest', default=os.path.join(BASE, 'build', 'harvest_v2_all.json'))
    ap.add_argument('--files', default=os.path.join(BASE, 'build', 'files_v2'))
    ap.add_argument('names', nargs='*')
    ap.add_argument('--ids', default=None, help='쉼표로 구분한 학교 ID 목록만 다시 파싱')
    ap.add_argument('--out', default=None)
    ap.add_argument('--worker', type=int, default=0)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--jsonl', default=None)
    a = ap.parse_args()
    schools = json.load(open(a.base))
    harvest = json.load(open(a.harvest))
    FILES = a.files
    only = set(a.names) or None
    only_ids = set(x for x in (a.ids or '').split(',') if x) or None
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
        if only_ids and s['shlIdfCd'] not in only_ids:
            continue
        if idx % a.workers != a.worker or s['shlIdfCd'] in done:
            continue
        h = harvest.get(s['shlIdfCd'], {})
        rec = dict(s)
        rec['students'] = (h.get('counts') or {}).get('students')
        rec['classes'] = (h.get('counts') or {}).get('classes')
        rec['sourceFiles'] = [{'title': d['title'], 'file': d['file']} for d in h.get('downloaded', [])]
        best, errors = None, []
        # 첨부 제목 점수가 높은 것부터 본다(Phase 3: 목표 학년도 표를 먼저 찾으면 나머지는 건너뛴다)
        downloads = sorted(h.get('downloaded', []), key=lambda d: d.get('score', 0), reverse=True)
        for d in downloads:
            if d.get('score', 0) <= -12 and best and len(best.get('subjects') or {}) >= 15:
                continue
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
    target = a.out or os.path.join(BASE, 'build', 'schools_parsed_v3.json')
    if only:
        target = a.out or os.path.join(BASE, 'build', 'schools_parsed_v3_partial.json')
    json.dump(out, open(target, 'w'), ensure_ascii=False, indent=1)
    print(Counter(r['dataStatus'] for r in out), '→', target)


if __name__ == '__main__':
    main()
