#!/usr/bin/env python3
"""편제표 격자 파서 (Phase 3) — HWP/HWPX/XLSX 의 병합 셀·학기 열·학점 열을 함께 읽는다.

이전 `gridparse.parse_grid` 는 '1학기' 같은 단일 학기 머리글만 인식해서
  - `1-1 / 1-2 / 2-1 …` 라벨을 쓰는 표,
  - 학기마다 [과목명 · 과목명 · 운영학점] 세 칸을 되풀이하는 '블록형' 표,
  - 위쪽에 '1학년·2학년·3학년' 병합 머리글 + 아래 '1학기·2학기' 두 줄 머리글
을 모두 놓쳤다. 여기서는 학기 라벨을 열마다 매핑한 뒤, 열의 역할(교과군·유형·과목·학점)을
찾아 두 가지 배치를 같은 방식으로 읽는다. 과목별 학점과 택1 그룹도 함께 남긴다.

반환: {'cohort': '2025', 'rows': [{subject, type, gua, sems[6], credits[6], conditional, group}], 'layout': …}
"""
import re

try:
    import subjectdict as _subjectdict
except Exception:
    _subjectdict = None

SEM_TERM = {0: '1-1', 1: '1-2', 2: '2-1', 3: '2-2', 4: '3-1', 5: '3-2'}

RE_DASH = re.compile(r'^([1-3])\s*[-–~]\s*([12])$')
RE_GRADE = re.compile(r'^(?:20\d\d\s*학년도\s*)?([1-3])\s*학년')  # '1학년 (2025적용)', '2025학년도 1학년' 인식
RE_HALF = re.compile(r'^([12])\s*학기(?:\s*(?:학점수|학점|단위|시수))?$')
RE_BARE = re.compile(r'^학기$')
RE_NUM = re.compile(r'^-?\d+(?:\.\d+)?$')
SUMMARY_CONTINUE = ('소계', '중계')
SUMMARY = ('학기별 총', '교과이수학점', '학년별 총', '총 이수', '총이수', '총계', '이수단위 계', '이수학점 계', '창의적 체험활동')

HEADER_WORDS = {'구분', '교과(군)', '교과군', '과목', '과목명', '교과목', '세부교과목', '과목유형', '기본학점',
                '기준학점', '운영학점', '비고', '이수학점', '필수이수학점', '과목개설유형', '계', '소계',
                '학기', '학년', '단위', '시수', '교과', '교과영역', ''}


def cell(t):
    t = re.sub(r'[\u3000\u00a0]', ' ', str(t or ''))
    return re.sub(r'\s+', ' ', t).strip()


def num(t):
    t = cell(t).replace(',', '')
    m = re.match(r'^\(?\s*(\d+(?:\.\d+)?)\s*\)?', t)
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    return v if v > 0 else None


def sem_labelled(t):
    """셀이 학기 라벨이면 ('형식', 값) 을 돌려준다."""
    s = cell(t).replace(' ', '')
    m = RE_DASH.match(s)
    if m:
        return 'dash', (int(m.group(1)) - 1) * 2 + int(m.group(2)) - 1
    m = RE_GRADE.match(s)
    if m:
        return 'grade', int(m.group(1)) - 1
    m = RE_HALF.match(s)
    if m:
        return 'half', int(m.group(1)) - 1
    m_mg = re.match(r'^([1-3])(?:학)?([12])학기', s)
    if m_mg:
        return 'dash', (int(m_mg.group(1)) - 1) * 2 + int(m_mg.group(2)) - 1
    m_mh = re.match(r'^(?:학년|년)([12])학기', s)
    if m_mh:
        return 'half', int(m_mh.group(1)) - 1
    if RE_BARE.match(s):
        return 'bare', None
    return None, None


def row_sem_labels(row):
    out = []
    for i, t in enumerate(row):
        kind, v = sem_labelled(t)
        if kind:
            out.append((i, kind, v))
    return out


def is_header_row(cells):
    """자료 행이 아니라 머리글(구분·교과(군)·1학기 …)이 되풀이된 행."""
    nonempty = [re.sub(r'^\d\)', '', c.replace(' ', '')) for c in cells if c]
    if not nonempty:
        return True
    if any(num(c) and not sem_labelled(c)[0] for c in nonempty):
        return False
    return all(c in HEADER_WORDS or sem_labelled(c)[0] or num(c) for c in nonempty)


def find_label_row(grid):
    """학기 라벨이 가장 많이 깔린 행을 머리글 행으로.
    '1학년' 머리글만 있는 행보다 '1학기·2학기'나 '1-1' 라벨이 있는 행을 우선한다.
    '2025, 2025, 2026, 2026, 2027, 2027' + 아래 '1, 2, 1, 2, 1, 2' 형식도 인식한다."""
    best, best_score = -1, -1
    for ri, row in enumerate(grid[:40]):
        labs = row_sem_labels(row)
        score = sum(3 if k in ('dash', 'half', 'bare') else 1 for _, k, _ in labs)
        has_real = any(k in ('dash', 'half', 'bare') for _, k, _ in labs)
        if has_real and score > best_score:
            best, best_score = ri, score
    if best_score > 0:
        return best
    # 연도 헤더(2025 2025 2026 2026 2027 2027) 또는 학년 병합(1학년, 2학년, 3학년) + 하위 '1 / 2' 행 탐지
    for ri in range(min(38, len(grid) - 1)):
        yrs = [(ci, int(cell(t))) for ci, t in enumerate(grid[ri]) if re.fullmatch(r'202[3-9]', cell(t))]
        if len(yrs) >= 4:
            halves = [ci for ci, _ in yrs if ci < len(grid[ri + 1]) and cell(grid[ri + 1][ci]) in ('1', '2', '1학기', '2학기')]
            if len(halves) >= 4:
                return ri + 1
        grades = [(ci, v) for ci, kind, v in row_sem_labels(grid[ri]) if kind == 'grade']
        if len(grades) >= 2:
            min_gc = min(ci for ci, _ in grades)
            halves = [ci for ci in range(min_gc, len(grid[ri + 1])) if cell(grid[ri + 1][ci]) in ('1', '2', '1학기', '2학기')]
            if len(halves) >= 4:
                return ri + 1
    return -1


def column_semesters(grid, label_row):
    """열 → 학기 인덱스(0~5). 라벨 형식에 따라 해석한다."""
    labs = row_sem_labels(grid[label_row])
    if len(labs) < 2:
        # 연도 + 1/2 형식 확인
        if label_row >= 1:
            yr_map = {ci: int(cell(t)) for ci, t in enumerate(grid[label_row - 1]) if re.fullmatch(r'202[3-9]', cell(t))}
            if len(yr_map) >= 4:
                base_y = min(yr_map.values())
                out_y = {}
                for ci, yr in yr_map.items():
                    hv = cell(grid[label_row][ci]) if ci < len(grid[label_row]) else ''
                    if hv in ('1', '1학기'):
                        out_y[ci] = (yr - base_y) * 2
                    elif hv in ('2', '2학기'):
                        out_y[ci] = (yr - base_y) * 2 + 1
                out_y = {k: v for k, v in out_y.items() if 0 <= v <= 5}
                if len(out_y) >= 2:
                    return out_y
            # 1학년 / 2학년 / 3학년 병합 + 하위 '1 / 2' 형식 확인
            g_map = {ci: v for ci, kind, v in row_sem_labels(grid[label_row - 1]) if kind == 'grade'}
            if len(g_map) >= 2:
                min_gc = min(g_map)
                out_g = {}
                for ci in range(min_gc, len(grid[label_row])):
                    hv = cell(grid[label_row][ci])
                    if hv in ('1', '2', '1학기', '2학기'):
                        g = None
                        for gc, gv in sorted(g_map.items()):
                            if gc <= ci:
                                g = gv
                        if g is not None:
                            out_g[ci] = g * 2 + (0 if hv in ('1', '1학기') else 1)
                out_g = {k: v for k, v in out_g.items() if 0 <= v <= 5}
                if len(out_g) >= 2:
                    return out_g
        return {}
    kinds = {k for _, k, _ in labs}
    grade_span = {}
    # 위쪽에 '1학년' 병합 머리글이 있으면 학기 라벨을 학년 안에서 해석한다
    for pr in range(max(0, label_row - 2), label_row):
        for ci, t in enumerate(grid[pr]):
            kind, v = sem_labelled(t)
            if kind == 'grade':
                grade_span[ci] = v
    out = {}
    if 'dash' in kinds:
        last_g = None
        for ci, kind, v in labs:
            if kind == 'dash':
                out[ci] = v
                last_g = v // 2
            elif kind == 'half' and last_g is not None:
                cand_si = last_g * 2 + v
                if 0 <= cand_si <= 5:
                    out[ci] = cand_si
    elif 'half' in kinds:
        seen = {}
        for ci, kind, v in labs:
            if kind != 'half':
                continue
            if grade_span:
                g = None
                for gc, gv in grade_span.items():
                    if gc <= ci:
                        g = gv
                if g is not None:
                    out[ci] = g * 2 + v
                    continue
            # 학년 머리글이 없으면 라벨이 (1학기,2학기) 순으로 되풀이되는 것으로 본다
            idx = seen.get(v, -1) + 1
            seen[v] = idx
            out[ci] = idx * 2 + v
    elif 'bare' in kinds and grade_span:
        # '학기' 가 학년 병합 아래에 2개씩 있는 경우
        for ci, kind, v in labs:
            if kind != 'bare':
                continue
            g = None
            for gc, gv in grade_span.items():
                if gc <= ci:
                    g = gv
            if g is not None:
                # 같은 학년 안에서 몇 번째 '학기' 인지
                inner = len([1 for cc, kk, vv in labs if kk == 'bare' and cc <= ci and
                             [gv for gc, gv in grade_span.items() if gc <= cc][-1:] == [g]])
                out[ci] = g * 2 + (0 if inner % 2 else 1)
    out = {k: v for k, v in out.items() if 0 <= v <= 5}
    return out


ROLE_PATTERNS = (
    ('subject', ('교과목', '과목명', '세부', '과목')),
    ('credit', ('학점',)),
    ('type', ('유형',)),
    ('gua', ('교과(군)', '교과군', '교과영역', '교과 영역', '교과영역', '교과')),
)


def column_roles(grid, label_row, sem_cols):
    """열 → 역할. 머리글 행을 가장 먼저 보고, 그다음 위쪽 → 아래쪽 순으로 본다.
    제목이 병합된 행('○○고등학교 교육과정 학점'이 모든 열에 깔린 행)은 역할 판정에서 뺀다.
    한 칸이 여러 열에 걸쳐 되풀이된 머리글('과목 유형 및 기준 학점' x4)은 첫 열에만 준다.
    """
    roles = {}
    order = []
    for d in (0, -1, -2, 1, 2, -3, 3):
        r = label_row + d
        if 0 <= r < len(grid):
            order.append(r)
    for r in order:
        row = grid[r]
        ne = [cell(x) for x in row if cell(x)]
        if ne and len(set(ne)) <= 1 and len(ne) >= 3:
            continue  # 병합 제목 행
        nums = sum(1 for x in row if re.fullmatch(r'-?\d+(?:\.\d+)?', cell(x)))
        if ne and nums >= max(2, len(ne) // 3):
            continue  # 값이 늘어선 집계·자료 행(과목수 34 / 학점수 108 …)
        prev = None
        same_subj_run = 0
        for ci, t in enumerate(row):
            s = cell(t).replace(' ', '')
            role = classify_role(s) if s and len(s) <= 10 else None
            if s and s == prev:
                if role == 'subject' and same_subj_run < 3:
                    same_subj_run += 1
                else:
                    continue  # 병합되어 되풀이된 비-과목 머리글
            else:
                same_subj_run = 1 if role == 'subject' else 0
            prev = s
            if not s or len(s) > 10 or ci in roles:
                continue
            if role:
                roles[ci] = role
    return roles


def classify_role(s):
    """머리글 한 칸의 역할. '과목 유형'은 유형, '기본 학점'은 학점으로 먼저 가른다."""
    if '과목수' in s or s in ('과목수', '선택과목수', '성적산출', '성적', '이수구분', '구분', '계열', '학년'):
        return None
    if '유형' in s or s == '분류':
        return 'type'
    if '학점' in s or s in ('기준단위', '편성단위', '이수단위', '기본단위', '운영단위'):
        return 'credit'
    if s in ('과목', '과목명', '교과목', '세부', '세부교과목', '세부과목', '세부과목명'):
        return 'subject'
    if '과목' in s and len(s) <= 7:
        return 'subject'
    if '교과' in s and ('군' in s or '영역' in s):
        return 'gua'
    return None


def sem_val(t):
    """학기 칸에서 학점 숫자 또는 선택 표기('택1 3학점', '○')를 읽는다."""
    v = num(t)
    if v:
        return v
    s = cell(t)
    if not s:
        return None
    m_rep = re.fullmatch(r'([1-9])(?:\s*\1){1,14}', s)
    if m_rep:
        return float(m_rep.group(1))
    m = re.search(r'(\d+(?:\.\d+)?)\s*(?:학점|단위)', s)
    if m:
        val = float(m.group(1))
        if 0 < val <= 16:
            return val
    if re.search(r'택\s*\(?\s*[1-9]\s*\)?|[1-9]\s*택|[1-9]\s*과목\s*선택|○|●|✓|✔', s):
        return 1
    return None


def _expand_cell_subjects(nm):
    """한 칸 안의 '공통국어1, 2' 또는 '물리학 / 화학 / 생명과학' 을 개별 과목 목록으로 안전하게 분해한다."""
    s = re.sub(r'\s*\[\s*택\s*\d\s*\]\s*', '', str(nm or ''))
    s = re.sub(r'\s*\(\s*택\s*\d\s*\)\s*', '', s).strip()
    if not s:
        return []
    # 예: '공통국어 1, 2' / '공통수학1,2' -> ['공통국어1', '공통국어2']
    m_num = re.fullmatch(r'([가-힣A-Za-z·\s]+?)\s*1\s*,\s*2', s)
    if m_num:
        stem = m_num.group(1).strip()
        return [f'{stem}1', f'{stem}2']
    # 예: '영어1-영어2' / '공통국어1·2'
    m_pair = re.fullmatch(r'([가-힣A-Za-z·\s]+?)\s*1\s*[,·\-]\s*\1\s*2', s)
    if m_pair:
        stem = m_pair.group(1).strip()
        return [f'{stem}1', f'{stem}2']
    if '/' in s or '↔' in s or ',' in s:
        parts = [p.strip() for p in re.split(r'\s*[/↔,]\s*', s) if p.strip()]
        if len(parts) >= 2 and all(2 <= len(p) <= 24 and not RE_NUM.match(p) for p in parts):
            if _subjectdict is None or sum(1 for p in parts if _subjectdict.is_known(p)) >= 1:
                return parts
    return [s]


def parse_curriculum(grid, prelude='', inherited_ctx=None):
    if not grid or len(grid) < 2:
        return None
    label_row = find_label_row(grid)
    used_inherited = False
    if label_row >= 0:
        sem_cols = column_semesters(grid, label_row)
        if len(sem_cols) < 2:
            return None
        roles = column_roles(grid, label_row, sem_cols)
        subject_cols = [c for c, r in roles.items() if r == 'subject']
        credit_cols = [c for c, r in roles.items() if r == 'credit']
        gua_cols = sorted([c for c, r in roles.items() if r == 'gua'],
                          key=lambda c: (0 if any('군' in str(grid[rr][c]) for rr in range(max(0, label_row - 2), min(len(grid), label_row + 2)) if c < len(grid[rr])) else 1, c))
        type_cols = [c for c, r in roles.items() if r == 'type']
        block_subject = any(c in sem_cols for c in subject_cols)
        first_sem = min(sem_cols)
        if not subject_cols:
            left = [c for c in range(first_sem) if c not in gua_cols and c not in type_cols and c not in credit_cols]
            subject_cols = left[-2:] if len(left) >= 2 else left
            block_subject = False
        # 실제 데이터 행 검증으로 과목유형/성적산출/선택수 열이 subject_cols에 섞인 경우 제거·보정
        if subject_cols and not block_subject:
            TYPE_DATA = {'공통', '일반', '진로', '융합', '전문', '교양', '공통과목', '일반선택', '진로선택', '융합선택',
                         '학교지정', '학생선택', '지정', '선택', '필수', '5등급', '9등급', '성취도', 'P', 'P/F'}
            inspect_cols = list(subject_cols)
            if len(subject_cols) == 1:
                nxt_c = subject_cols[0] + 1
                if nxt_c < first_sem and nxt_c not in credit_cols and nxt_c not in gua_cols and nxt_c not in inspect_cols:
                    vals0 = [cell(grid[rr][subject_cols[0]]) for rr in range(label_row + 1, min(len(grid), label_row + 35))
                             if subject_cols[0] < len(grid[rr]) and cell(grid[rr][subject_cols[0]])]
                    if vals0:
                        t_cnt = sum(1 for v in vals0 if v.replace(' ', '') in TYPE_DATA)
                        if t_cnt * 2 >= len(vals0):
                            inspect_cols.append(nxt_c)
            clean_sc = []
            for sc_col in inspect_cols:
                vals = [cell(grid[rr][sc_col]) for rr in range(label_row + 1, min(len(grid), label_row + 35))
                        if sc_col < len(grid[rr]) and cell(grid[rr][sc_col])]
                if not vals:
                    continue
                t_cnt = sum(1 for v in vals if v.replace(' ', '') in TYPE_DATA)
                pick_or_num = sum(1 for v in vals if re.match(r'^택\s*\(?\s*\d', v.replace(' ', '')) or RE_NUM.match(v))
                if t_cnt * 2 >= len(vals):
                    if sc_col not in type_cols:
                        type_cols.append(sc_col)
                elif (t_cnt + pick_or_num) * 2 < len(vals):
                    clean_sc.append(sc_col)
            if clean_sc:
                subject_cols = clean_sc
        start = label_row + 1
        for r in range(start, min(len(grid), start + 2)):
            joined = ' '.join(cell(x) for x in grid[r])
            if '과목' in joined and not any(num(x) for x in grid[r] if cell(x)):
                start = r + 1
            else:
                break
    elif inherited_ctx and abs(len(grid[0]) - inherited_ctx['ncols']) <= 1 and len(grid) >= 3:
        sem_cols = inherited_ctx['sem_cols']
        subject_cols = inherited_ctx['subject_cols']
        credit_cols = inherited_ctx['credit_cols']
        gua_cols = inherited_ctx['gua_cols']
        type_cols = inherited_ctx['type_cols']
        block_subject = inherited_ctx['block_subject']
        start = 0
        used_inherited = True
    else:
        return None

    rows, last = [], {'gua': '', 'type': '', 'choice_grp': '', 'choice_sems': None, 'choice_pick': None}
    for ri in range(start, len(grid)):
        row = grid[ri]
        joined = [cell(x) for x in row]
        line = ' '.join(joined)
        if not line.strip():
            continue
        if is_header_row(joined):
            continue
        # 표 중간 소계('학교지정 소계', '총 이수')에서 break 하지 않고 건너뛰어 하단 선택과목을 보존
        if any(s in line for s in SUMMARY) and sum(1 for x in joined if num(x)) >= 2:
            continue
        if any(s in line for s in SUMMARY_CONTINUE) or line.strip().endswith(('소계', '합계')):
            continue
        if any(cw in line for cw in ('자율·자치활동', '동아리활동', '진로활동', '봉사활동', '자율활동')):
            continue
        gua = next((joined[c] for c in gua_cols if c < len(joined) and joined[c]), '')
        typ = next((joined[c] for c in type_cols if c < len(joined) and joined[c]), '')
        if gua:
            last['gua'] = gua
        if typ:
            last['type'] = typ

        if block_subject:
            row_tak = any(re.search(r'택\s*\(?\s*\d|[1-9]\s*과목\s*선택', x) for x in joined)
            row_pick = extract_pick_limit(joined)
            for ci, si in sem_cols.items():
                if ci not in subject_cols:
                    continue
                nm = joined[ci] if ci < len(joined) else ''
                nm = re.sub(r'\s+', ' ', nm).strip()
                if not nm or RE_NUM.match(nm.replace('(', '').replace(')', '')):
                    continue
                if rows and rows[-1]['subject'] == nm and rows[-1]['sems'][si]:
                    continue  # 병합 셀이 여러 열에 되풀이된 경우
                credit = None
                for cc in credit_cols:
                    if cc in sem_cols and sem_cols[cc] == si:
                        credit = num(joined[cc]) if cc < len(joined) else None
                pick_val = row_pick if row_pick is not None else extract_pick_limit([nm])
                for sub_nm in _expand_cell_subjects(nm):
                    rows.append({'subject': sub_nm, 'type': typ or last['type'], 'gua': last['gua'],
                                 'sems': [None] * 6, 'credits': [None] * 6,
                                 'conditional': row_tak or bool(re.search(r'택\s*\d|↔|또는|/|\[택', nm)),
                                 'pickLimit': pick_val, 'rowRef': f'row {ri + 1}', 'layout': 'block'})
                    rows[-1]['sems'][si] = credit or 1
                    if credit:
                        rows[-1]['credits'][si] = credit
        else:
            names = []
            for c in subject_cols:
                if c < len(joined) and joined[c]:
                    names.append(joined[c])
            dedup = []
            for n in names:
                if n not in dedup:
                    dedup.append(n)
            # 한 행의 여러 '과목' 열에 서로 다른 표준 과목이 나란히 놓인 경우 (해운대고 택1 다열 선택군 등)
            if len(dedup) >= 2 and _subjectdict is not None:
                known_cols = [n for n in dedup if _subjectdict.is_known(n)]
                if len(known_cols) >= 2:
                    sems, creds = [None] * 6, [None] * 6
                    for ci, si in sem_cols.items():
                        if ci < len(joined):
                            v = sem_val(joined[ci])
                            if v:
                                sems[si] = v
                    if any(sems):
                        for cc in credit_cols:
                            if cc in sem_cols and cc < len(joined):
                                v = num(joined[cc])
                                if v:
                                    creds[sem_cols[cc]] = v
                            elif cc < len(joined):
                                v = num(joined[cc])
                                if v:
                                    for si in range(6):
                                        creds[si] = creds[si] or v
                        pick_val = extract_pick_limit(joined)
                        if not any([c for c in creds if c]):
                            creds = [v if (isinstance(v, (int, float)) and 0 < v <= 12) else None for v in sems]
                        for knm in known_cols:
                            for sub_nm in _expand_cell_subjects(knm):
                                rows.append({'subject': sub_nm, 'type': typ or last['type'], 'gua': last['gua'],
                                             'sems': list(sems), 'credits': list(creds),
                                             'conditional': True,
                                             'pickLimit': pick_val, 'rowRef': f'row {ri + 1}', 'layout': 'classic'})
                        continue
            nm = ' '.join(dedup).strip()
            if not nm or RE_NUM.match(nm) or nm in ('과목명', '과목'):
                continue
            sems, creds = [None] * 6, [None] * 6
            for ci, si in sem_cols.items():
                if ci < len(joined):
                    v = sem_val(joined[ci])
                    if v:
                        sems[si] = v
            row_creds_vals = []
            for cc in credit_cols:
                if cc in sem_cols:
                    v = num(joined[cc]) if cc < len(joined) else None
                    if v:
                        creds[sem_cols[cc]] = v
                        row_creds_vals.append(v)
                elif cc < len(joined):
                    v = num(joined[cc])
                    if v:
                        row_creds_vals.append(v)
                        for si in range(6):
                            creds[si] = creds[si] or v
            pick_val = extract_pick_limit(joined + [nm])
            row_grp = cell(joined[0]) if joined and re.search(r'선택|택\s*\(?\s*\d', joined[0]) else ''
            if any(sems):
                if row_grp:
                    last['choice_grp'] = row_grp
                    last['choice_sems'] = list(sems)
                    last['choice_pick'] = pick_val
            else:
                if row_grp and row_grp == last.get('choice_grp') and last.get('choice_sems'):
                    sems = list(last['choice_sems'])
                    if pick_val is None:
                        pick_val = last.get('choice_pick')
                elif _subjectdict is not None and row_creds_vals and any(_subjectdict.is_known(p) for p in _expand_cell_subjects(nm)):
                    pass  # 학점 열이 있는 확정 과목 행은 학기 칸 병합·생략 상태에서도 과목·학점 보존
                else:
                    continue  # 머리글·구역 표기 행
            if not any([c for c in creds if c]) and any(sems):
                creds = [v if (isinstance(v, (int, float)) and 0 < v <= 12) else None for v in sems]
            exp_list = _expand_cell_subjects(nm)
            is_multi_split = len(exp_list) > 1
            for sub_nm in exp_list:
                rows.append({'subject': sub_nm, 'type': typ or last['type'], 'gua': last['gua'],
                             'sems': list(sems), 'credits': list(creds),
                             'conditional': (pick_val is not None)
                                            or is_multi_split
                                            or any(re.search(r'택\s*\(?\s*\d|[1-9]\s*과목\s*선택', x) for x in joined)
                                            or bool(re.search(r'택\s*\(?\s*\d|↔|또는', nm)),
                             'pickLimit': pick_val, 'rowRef': f'row {ri + 1}', 'layout': 'classic'})
    if len(rows) < (2 if used_inherited else 4):
        return None
    for r in rows:
        r['subject'] = re.sub(r'\s*[\(\[]\s*택\s*\d\s*[\)\]]', '', r['subject']).strip()
    assign_groups(rows)
    row_head_txt = ' '.join(' '.join(cell(x) for x in rr) for rr in grid[:3])
    cohort = cohort_of(f'{prelude} {row_head_txt}')
    ctx_out = {
        'ncols': len(grid[0]),
        'sem_cols': sem_cols,
        'subject_cols': subject_cols,
        'credit_cols': credit_cols,
        'gua_cols': gua_cols,
        'type_cols': type_cols,
        'block_subject': block_subject,
        'cohort': cohort,
    }
    return {'cohort': cohort, 'rows': rows, 'layout': 'block' if block_subject else 'classic', 'ctx': ctx_out}


def cohort_of(text):
    """표제에서 대상 입학생 연도를 읽는다. 표 바로 위 표제를 우선하도록 마지막 일치를 고른다."""
    t = text or ''
    ms = re.findall(r'(20\d\d)\s*(?:학년도?|년도?|년)\s*(?:입학생|입학|신입생)', t)
    if ms:
        return ms[-1]
    ms = re.findall(r'(20\d\d)\s*학년도[^0-9]{0,40}(?:편제|교육과정|학점\s*배당)', t)
    if ms:
        return ms[-1]
    years = re.findall(r'(20\d\d)\s*학년도', t)
    return years[-1] if years else None


RE_PICK_LIMIT = re.compile(r'택\s*\(\s*([1-9])\s*\)|택\s*([1-9])|([1-9])\s*과목\s*선택|\d+\s*과목\s*중\s*([1-9])|[1-9]\s*택\s*([1-9])')


def extract_pick_limit(texts):
    """행/셀 텍스트에서 '택N', 'N과목 선택', 'M과목 중 N', 'M택N' 제한 수를 추출한다. 미확인 시 None."""
    for t in texts or ():
        m = RE_PICK_LIMIT.search(str(t or ''))
        if m:
            for g in m.groups():
                if g:
                    return int(g)
    return None


def assign_groups(rows):
    """택N 표시가 있는 행을 (교과군, 학기 조합) 단위로 묶어 그룹 ID를 붙인다.
    편제표에 그룹 ID 자체는 없으므로, 같은 학기·같은 교과군에서 선택 표시된
    행들을 하나의 선택 그룹으로 본다(화면·시뮬레이터 고지 유지).
    '음악 ↔ 미술'처럼 한 칸 안에 선택지가 적힌 행은 그 자체가 선택이므로 그룹을 만들지 않는다."""
    buckets = {}
    for r in rows:
        if not r.get('conditional'):
            continue
        if re.search(r'↔|또는', r['subject']):
            continue
        sig = (r.get('gua', ''), tuple(i for i, v in enumerate(r.get('sems') or []) if v))
        buckets.setdefault(sig, []).append(r)
    for (gua, sig), group in buckets.items():
        if len(group) < 2:
            continue
        label = 'T%s-%s' % ('-'.join(SEM_TERM[i] for i in sig)[:8], gua or '기타')
        picks = [r.get('pickLimit') for r in group if isinstance(r.get('pickLimit'), int) and r.get('pickLimit') > 0]
        grp_pick = picks[0] if picks else None
        for r in group:
            r['group'] = label
            if 'pickLimit' not in r or r['pickLimit'] is None:
                r['pickLimit'] = grp_pick
    return rows
