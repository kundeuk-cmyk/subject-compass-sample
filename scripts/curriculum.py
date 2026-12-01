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

SEM_TERM = {0: '1-1', 1: '1-2', 2: '2-1', 3: '2-2', 4: '3-1', 5: '3-2'}

RE_DASH = re.compile(r'^([1-3])\s*[-–~]\s*([12])$')
RE_GRADE = re.compile(r'^([1-3])\s*학년')  # '1학년 (2025적용)' 처럼 꼬리말이 붙어도 인식
RE_HALF = re.compile(r'^([12])\s*학기$')
RE_BARE = re.compile(r'^학기$')
RE_NUM = re.compile(r'^-?\d+(?:\.\d+)?$')
SUMMARY = ('소계', '합계', '총계', '학기별 총', '교과이수학점', '학년별 총', '총 이수')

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
    '1학년' 머리글만 있는 행보다 '1학기·2학기'나 '1-1' 라벨이 있는 행을 우선한다."""
    best, best_score = -1, -1
    for ri, row in enumerate(grid[:40]):
        labs = row_sem_labels(row)
        score = sum(3 if k in ('dash', 'half', 'bare') else 1 for _, k, _ in labs)
        has_real = any(k in ('dash', 'half', 'bare') for _, k, _ in labs)
        if has_real and score > best_score:
            best, best_score = ri, score
    return best if best_score > 0 else -1


def column_semesters(grid, label_row):
    """열 → 학기 인덱스(0~5). 라벨 형식에 따라 해석한다."""
    labs = row_sem_labels(grid[label_row])
    if len(labs) < 2:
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
        for ci, kind, v in labs:
            if kind == 'dash':
                out[ci] = v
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
        for ci, t in enumerate(row):
            s = cell(t).replace(' ', '')
            if s and s == prev:
                continue  # 병합되어 되풀이된 머리글
            prev = s
            if not s or len(s) > 10 or ci in roles:
                continue
            role = classify_role(s)
            if role:
                roles[ci] = role
    return roles


def classify_role(s):
    """머리글 한 칸의 역할. '과목 유형'은 유형, '기본 학점'은 학점으로 먼저 가른다."""
    if '과목수' in s or s in ('과목수', '선택과목수'):
        return None
    if '유형' in s:
        return 'type'
    if '학점' in s:
        return 'credit'
    if s in ('과목', '과목명', '교과목', '세부', '세부교과목'):
        return 'subject'
    if '과목' in s and len(s) <= 6:
        return 'subject'
    if '교과' in s and ('군' in s or '영역' in s):
        return 'gua'
    return None


def parse_curriculum(grid, prelude=''):
    if not grid or len(grid) < 4:
        return None
    label_row = find_label_row(grid)
    if label_row < 0:
        return None
    sem_cols = column_semesters(grid, label_row)
    if len(sem_cols) < 2:
        return None
    roles = column_roles(grid, label_row, sem_cols)

    subject_cols = [c for c, r in roles.items() if r == 'subject']
    credit_cols = [c for c, r in roles.items() if r == 'credit']
    gua_cols = [c for c, r in roles.items() if r == 'gua']
    type_cols = [c for c, r in roles.items() if r == 'type']

    block_subject = any(c in sem_cols for c in subject_cols)
    first_sem = min(sem_cols)
    # 과목 열을 못 찾으면 학기 열 왼쪽 영역을 과목 열로 본다
    if not subject_cols:
        left = [c for c in range(first_sem) if c not in gua_cols and c not in type_cols
                and c not in credit_cols]
        subject_cols = left[-2:] if len(left) >= 2 else left
        block_subject = False

    start = label_row + 1
    # 머리글 역할 행('과목명' 등)이 라벨 아래에 있으면 건너뛴다
    for r in range(start, min(len(grid), start + 2)):
        joined = ' '.join(cell(x) for x in grid[r])
        if '과목' in joined and not any(num(x) for x in grid[r] if cell(x)):
            start = r + 1
        else:
            break

    rows, last = [], {'gua': '', 'type': ''}
    for ri in range(start, len(grid)):
        row = grid[ri]
        joined = [cell(x) for x in row]
        line = ' '.join(joined)
        if not line.strip():
            continue
        if is_header_row(joined):
            continue
        if any(s in line for s in SUMMARY) and sum(1 for x in joined if num(x)) >= 2:
            break
        gua = next((joined[c] for c in gua_cols if c < len(joined) and joined[c]), '')
        typ = next((joined[c] for c in type_cols if c < len(joined) and joined[c]), '')
        if gua:
            last['gua'] = gua
        if typ:
            last['type'] = typ

        if block_subject:
            row_tak = any(re.search(r'택\s*\d', x) for x in joined)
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
                rows.append({'subject': nm, 'type': typ or last['type'], 'gua': last['gua'],
                             'sems': [None] * 6, 'credits': [None] * 6,
                             'conditional': row_tak or bool(re.search(r'택\s*\d|↔|또는', nm))})
                rows[-1]['sems'][si] = credit or 1
                if credit:
                    rows[-1]['credits'][si] = credit
        else:
            names = []
            for c in subject_cols:
                if c < len(joined) and joined[c]:
                    names.append(joined[c])
            # 같은 값이 병합으로 되풀이된 경우 한 번만
            dedup = []
            for n in names:
                if n not in dedup:
                    dedup.append(n)
            nm = ' '.join(dedup).strip()
            if not nm or RE_NUM.match(nm) or nm in ('과목명', '과목'):
                continue
            sems, creds = [None] * 6, [None] * 6
            for ci, si in sem_cols.items():
                if ci < len(joined):
                    v = num(joined[ci])
                    if v:
                        sems[si] = v
            if not any(sems):
                continue  # 머리글·구역 표기 행
            for cc in credit_cols:
                if cc in sem_cols:
                    v = num(joined[cc]) if cc < len(joined) else None
                    if v:
                        creds[sem_cols[cc]] = v
                elif cc < len(joined):
                    v = num(joined[cc])
                    if v:
                        # 과목당 기준학점 한 칸
                        for si in range(6):
                            creds[si] = creds[si] or v
            rows.append({'subject': nm, 'type': typ or last['type'], 'gua': last['gua'],
                         'sems': sems, 'credits': creds,
                         'conditional': any(re.search(r'택\s*\d', x) for x in joined)
                                        or bool(re.search(r'택\s*\d|↔|또는', nm))})
    if len(rows) < 4:
        return None
    for r in rows:
        r['subject'] = re.sub(r'\s*\(\s*택\s*\d\s*\)', '', r['subject']).strip()
    assign_groups(rows)
    cohort = cohort_of(prelude)
    return {'cohort': cohort, 'rows': rows, 'layout': 'block' if block_subject else 'classic'}


def cohort_of(text):
    """표제에서 대상 입학생 연도를 읽는다. '○○학년도 입학생'이 가장 확실한 표제다."""
    t = text or ''
    m = re.search(r'(20\d\d)\s*학년도?\s*(?:입학생|신입생)', t)
    if m:
        return m.group(1)
    m = re.search(r'(20\d\d)\s*학년도[^0-9]{0,40}(?:편제|교육과정|학점\s*배당)', t)
    if m:
        return m.group(1)
    years = re.findall(r'(20\d\d)\s*학년도', t)
    return years[-1] if years else None


def assign_groups(rows):
    """택1 표시가 있는 행을 (교과군, 학기 조합) 단위로 묶어 그룹 ID를 붙인다.
    편제표에 그룹 ID 자체는 없으므로, 같은 학기·같은 교과군에서 '택1'로 표시된
    행들을 하나의 선택 그룹으로 본다(화면·시뮬레이터 고지 유지).
    '"음악 ↔ 미술'처럼 한 칸 안에 선택지가 적힌 행은 그 자체가 선택이므로 그룹을 만들지 않는다."""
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
        for r in group:
            r['group'] = label
    return rows
