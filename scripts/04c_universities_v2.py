#!/usr/bin/env python3
"""대교협 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」 PART 02 재파싱 (v2, 병합 셀 대응)

v1(04b)은
  · 표의 세로 구분선 x좌표를 페이지 전체 합집합으로 써서 행을 잘랐고,
  · '모집단위' 칸 아래 두 하위 칸(계열·단과대 / 학과)을 같은 이름으로 덮어써 계열값이 모집단위를 덮었으며,
  · 세로 병합된 셀(핵심·권장·비고가 여러 모집단위 행에 걸침)의 글을 엉뚱한 행에 붙였다  (L1)

v2는 표를 '칸' 단위로 다시 읽는다.
  1) 가로 구분선으로 열 밴드 6개를 만든다: 비고 / 권장과목 / 핵심과목 / 모집단위 / 계열·단과대 / 대학명.
     모집단위 하위 두 칸은 머리글이 한 칸에 걸쳐 있어 라벨로 나눌 수 없으므로, 핵심 쪽에 붙은 칸 = 학과,
     대학명 쪽에 붙은 칸 = 계열·단과대로 정한다.
  2) 세로 구분선으로 밴드마다 칸 경계를 따로 만든다(병합된 칸은 경계가 없어 여러 행에 걸친다).
  3) 모든 구분선을 합친 가장 잘은 행 격자를 만들고, 단어(word) 단위 좌표로 각 행·각 칸에 글을 넣는다.
     → 병합된 칸은 걸친 모든 행에 같은 값이 들어가고, 한 칸에 여러 학과가 줄줄이 적힌 경우 줄마다 행에 들어간다.
  4) 페이지를 넘어가며 끊긴 모집단위는 이어 붙인다.

출력: out/universities_v2.json
"""
import json
import re
import sys

import pymupdf

SRC = sys.argv[1] if len(sys.argv) > 1 else 'scratch/kj2028.pdf'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out/universities_v2.json'

CANON = [
    ('가톨릭대학교', '가톨릭대', '서울'), ('강원대학교(춘천)', '강원대(춘천)', '강원'),
    ('강원대학교(삼척·도계)', '강원대(삼척·도계)', '강원'),
    ('건국대학교', '건국대', '서울'), ('건국대학교(글로컬)', '건국대(글로컬)', '충북'),
    ('경기대학교', '경기대', '경기'), ('경북대학교', '경북대', '대구'), ('경성대학교', '경성대', '부산'),
    ('경희대학교', '경희대', '서울'), ('고려대학교', '고려대', '서울'), ('광신대학교', '광신대', '광주'),
    ('광운대학교', '광운대', '서울'), ('광주교육대학교', '광주교육대', '광주'), ('광주대학교', '광주대', '광주'),
    ('국립한밭대학교', '국립한밭대', '대전'), ('국민대학교', '국민대', '서울'), ('단국대학교', '단국대', '경기'),
    ('단국대학교(천안)', '단국대(천안)', '충남'), ('덕성여자대학교', '덕성여대', '서울'),
    ('동국대학교', '동국대', '서울'), ('동명대학교', '동명대', '부산'), ('동아대학교', '동아대', '부산'),
    ('부산대학교', '부산대', '부산'), ('서울과학기술대학교', '서울과기대', '서울'), ('서울대학교', '서울대', '서울'),
    ('서울시립대학교', '서울시립대', '서울'), ('성결대학교', '성결대', '경기'), ('수원대학교', '수원대', '경기'),
    ('숭실대학교', '숭실대', '서울'), ('아주대학교', '아주대', '경기'), ('영남대학교', '영남대', '경북'),
    ('원광대학교', '원광대', '전북'), ('인하대학교', '인하대', '인천'), ('전남대학교', '전남대', '광주'),
    ('전북대학교', '전북대', '전북'), ('전주대학교', '전주대', '전북'), ('조선대학교', '조선대', '광주'),
    ('중앙대학교', '중앙대', '서울'), ('진주교육대학교', '진주교육대', '경남'), ('창신대학교', '창신대', '경남'),
    ('충남대학교', '충남대', '대전'), ('충북대학교', '충북대', '충북'), ('포항공과대학교', 'POSTECH', '경북'),
    ('한국기술교육대학교', '한국기술교육대', '충남'), ('한국체육대학교', '한국체대', '서울'),
    ('한국항공대학교', '한국항공대', '경기'), ('한라대학교', '한라대', '강원'), ('한양대학교', '한양대', '서울'),
    ('한양대학교(ERICA)', '한양대(ERICA)', '경기'), ('협성대학교', '협성대', '경기'), ('호남대학교', '호남대', '광주'),
]

LABEL_ROLE = {'비고': 'note', '권장과목': 'rec', '핵심과목': 'core', '대학명': 'name'}


def norm(s):
    return re.sub(r'\s+', '', s or '')


def canon_of(raw):
    n = norm(raw)
    if not n:
        return None
    for full, short, city in CANON:
        if n == norm(short) or n == norm(full):
            return (full, short, city)
    pre = [c for c in CANON if n.startswith(norm(c[1])) or n.startswith(norm(c[0]))]
    if pre:
        return max(pre, key=lambda c: len(norm(c[1])))
    suf = [c for c in CANON if norm(c[1]).startswith(n) or norm(c[0]).startswith(n)]
    if suf:
        return min(suf, key=lambda c: len(norm(c[1])))
    return None


def words_of(page):
    out = []
    for x0, y0, x1, y1, w, *_ in page.get_text('words'):
        out.append({'x': (x0 + x1) / 2, 'y': (y0 + y1) / 2, 'x0': x0, 'x1': x1,
                    'y0': y0, 'y1': y1, 't': w})
    return out


def geometry(page):
    """가로 구분선(조각) 목록과 세로 구분선 목록."""
    hs, vs = [], []
    for d in page.get_drawings():
        for it in d['items']:
            if it[0] == 'l':
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 0.8:
                    hs.append((round(a.y, 1), round(min(a.x, b.x), 1), round(max(a.x, b.x), 1)))
                elif abs(a.x - b.x) < 0.8:
                    vs.append((round(a.x, 1), round(min(a.y, b.y), 1), round(max(a.y, b.y), 1)))
            elif it[0] == 're':
                r = it[1]
                hs.append((round(r.y0, 1), round(r.x0, 1), round(r.x1, 1)))
                hs.append((round(r.y1, 1), round(r.x0, 1), round(r.x1, 1)))
                vs.append((round(r.x0, 1), round(r.y0, 1), round(r.y1, 1)))
                vs.append((round(r.x1, 1), round(r.y0, 1), round(r.y1, 1)))
    return hs, vs


def header_xs(words):
    """머리글 칸('대학명')이 놓인 x 목록. 한 페이지에 표가 여러 개 놓이면 여러 개다."""
    return [w['x'] for w in words if w['t'] == '대학명']


def band_edges(hs, vs):
    """열 밴드 경계 y 목록.

    가로 구분선은 칸마다 조각으로 그려지므로, 같은 y에서 그어진 조각의 길이 합이
    표 너비의 30%를 넘는 y만 '열 경계'로 본다. 핵심·권장을 나누는 선이 거의 없는
    표(예: 영남대·전주대)에서는 그 선이 경계에서 빠져 '반영과목' 한 칸이 된다.
    """
    if not vs:
        return []
    lo = min(v[0] for v in vs)
    hi = max(v[0] for v in vs)
    width = hi - lo
    cover = {}
    for y, x0, x1 in hs:
        k = round(y / 3)
        cover.setdefault(k, [0.0, []])
        cover[k][0] += max(0.0, min(x1, hi) - max(x0, lo))
        cover[k][1].append(y)
    edges = [min(v[1] for v in vs), max(v[2] for v in vs)]
    for k, (cov, ys) in cover.items():
        if cov >= width * 0.3:
            edges.append(sorted(ys)[len(ys) // 2])
    edges.sort()
    out = []
    for y in edges:
        if out and abs(y - out[-1]) < 4:
            continue
        out.append(y)
    return out


def bands_of(hs, vs, words):
    """열 밴드에 역할을 붙인다: 비고 / (핵심·권장 또는 반영) / 모집단위 / 계열·단과대 / 대학명."""
    edges = band_edges(hs, vs)
    if len(edges) < 5 or len(edges) > 8:
        return []
    raw = [{'y0': edges[i], 'y1': edges[i + 1], 'role': None} for i in range(len(edges) - 1)]

    def band_with(label):
        for b in raw:
            for w in words:
                if w['t'] == label and b['y0'] <= w['y'] < b['y1']:
                    return b
        return None

    note_b, name_b = band_with('비고'), band_with('대학명')
    core_b, rec_b = band_with('핵심과목'), band_with('권장과목')
    if not note_b or not name_b:
        return []
    note_b['role'], name_b['role'] = 'note', 'name'
    middle = [b for b in raw if b not in (note_b, name_b) and b['y0'] >= note_b['y1'] - 1
              and b['y1'] <= name_b['y0'] + 1]
    if len(middle) < 2 or len(middle) > 4:
        return []
    middle.sort(key=lambda b: b['y0'])
    if core_b and rec_b and core_b is not rec_b and core_b in middle and rec_b in middle:
        core_b['role'], rec_b['role'] = 'core', 'rec'
    else:
        # 핵심·권장 구분 없이 '반영과목' 한 칸으로 적힌 표
        ans = [b for b in middle if not b['role']][:max(1, len(middle) - 2)]
        for b in ans:
            b['role'] = 'answer'
    rest = [b for b in middle if not b['role']]
    if len(rest) not in (1, 2):
        return []
    rest.sort(key=lambda b: b['y0'])
    rest[0]['role'] = 'unit'
    if len(rest) == 2:
        rest[1]['role'] = 'group'
    return [b for b in raw if b['role']]


def cuts_in_band(vs, band):
    lo, hi = band['y0'], band['y1']
    span = hi - lo
    xs = set()
    for x, a, b in vs:
        if min(hi, b) - max(lo, a) > span * 0.6:
            xs.add(x)
    out = []
    for x in sorted(xs):
        if out and abs(x - out[-1]) < 2:
            continue
        out.append(x)
    return out


def cells_in_band(ws, band, cuts):
    sel = [w for w in ws if band['y0'] <= w['y'] < band['y1']]
    if not sel:
        return []
    if cuts and len(cuts) > 1:
        bounds = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
        bounds = [(-1e9, bounds[0][1])] + bounds[1:-1] + [(bounds[-1][0], 1e9)]
    else:
        bounds = [(-1e9, 1e9)]
    cells = []
    for x0, x1 in bounds:
        part = [w for w in sel if x0 <= w['x'] < x1]
        if part:
            cells.append({'x0': x0, 'x1': x1, 'words': part})
    return cells


def text_of(words):
    """칸 안 단어를 읽기 순서(행 우선, 왼쪽→오른쪽은 y 감소)로 붙인다."""
    if not words:
        return ''
    rows = {}
    for w in words:
        rows.setdefault(round(w['x'] / 6), []).append(w)
    lines = []
    for k in sorted(rows):
        line = sorted(rows[k], key=lambda w: -w['y'])
        lines.append(' '.join(w['t'] for w in line))
    return '\n'.join(lines)


def clean(s):
    """칸 글자 정리 — 각주·쪽번호·머리말 조각은 버린다."""
    if not s:
        return ''
    s = s.replace('\u00a0', ' ').replace('\uf0a7', ' ')
    s = re.sub(r'[ \t]+', ' ', s)
    keep = []
    for line in s.split('\n'):
        t = line.strip()
        if not t:
            continue
        if t.startswith('※'):
            continue
        if re.fullmatch(r'\d{1,3}', t):
            continue
        t = re.sub(r'(PART 02[^ ]*|2028 모집단위별 반영과목 및 대학별|권장과목|반영과목|모집단위)', ' ', t)
        t = re.sub(r'[ \t]+', ' ', t).strip()
        if t and t != '-':
            keep.append(t)
        elif t == '-':
            keep.append('-')
    return '\n'.join(keep)


def row_grid(vs):
    xs = sorted({round(x, 1) for x, a, b in vs})
    dedup = []
    for x in xs:
        if dedup and abs(x - dedup[-1]) < 2:
            continue
        dedup.append(x)
    return [(dedup[i], dedup[i + 1]) for i in range(len(dedup) - 1)]


def has_rule(hs, y, x0, x1, ratio=0.6):
    """y 높이에 x0~x1 구간을 덮는 가로 구분선이 있는가."""
    width = max(1e-6, x1 - x0)
    cover = 0.0
    for y0, a, b in hs:
        if abs(y0 - y) < 2.5:
            cover += max(0.0, min(b, x1) - max(a, x0))
    return cover >= width * ratio


def parse_page(page, page_no, region_state):
    words = words_of(page)
    hs, vs = geometry(page)
    bands = bands_of(hs, vs, words)
    if not bands:
        return None
    text = page.get_text()
    region, city = region_state.get('region', ''), region_state.get('city', '')
    m = re.search(r'[ⅠⅡⅢⅣ]\.\s*(수도권|영남권|중부권|호남·제주권)', text)
    if m:
        region = m.group(1)
    m = re.search(r'\n\d\.\s*(서울|인천|경기|부산|대구|경북|경남|대전|강원|충북|충남|광주|전북|전남|제주)\b', text)
    if m:
        city = m.group(1)
    region_state.update(region=region, city=city)

    by_role = {b['role']: cells_in_band(words, b, cuts_in_band(vs, b)) for b in bands}
    band_by_role = {b['role']: b for b in bands}
    if 'unit' not in by_role:
        return None
    hxs = header_xs(words)
    unit_cells = sorted(by_role['unit'], key=lambda c: c['x0'])

    def overlap(*roles, cell):
        hit = [c for r in roles for c in by_role.get(r, [])
               if min(cell['x1'], c['x1']) - max(cell['x0'], c['x0']) > 2]
        return clean(text_of([w for c in hit for w in c['words']]))

    def is_header(cell):
        return any(cell['x0'] <= hx < cell['x1'] for hx in hxs)

    # 모집단위 칸이 계열 칸 자리(바깥쪽)에 적힌 줄: 그 줄에는 모집단위 칸이 비어 있다
    unit_spans = [(c['x0'], c['x1']) for c in unit_cells]
    for c in by_role.get('group', []):
        if is_header(c) or not c['words']:
            continue
        if any(min(c['x1'], x1) - max(c['x0'], x0) > 2 for x0, x1 in unit_spans):
            continue
        unit_cells.append({'x0': c['x0'], 'x1': c['x1'], 'words': c['words'], 'as_unit': True})
    unit_cells.sort(key=lambda c: c['x0'])

    out = []
    for cell in unit_cells:
        if is_header(cell):
            continue                      # 머리글 줄
        unit = clean(text_of(cell['words']))
        merged = 'answer' in by_role
        # 이 줄만 핵심·권장 구분선이 없으면(칸이 위아래로 합쳐짐) 두 칸을 합쳐 읽는다
        if not merged and 'core' in by_role and 'rec' in by_role:
            if not has_rule(hs, band_by_role['core']['y0'], cell['x0'], cell['x1']):
                merged = True
        row = {'rowRef': f"p.{page_no}-x{int(cell['x0'])}", 'x0': cell['x0'], 'x1': cell['x1'],
               'unit': unit, 'group': '' if cell.get('as_unit') else overlap('group', cell=cell),
               'core': overlap('answer', 'core', 'rec', cell=cell) if merged else overlap('core', cell=cell),
               'rec': '' if merged else overlap('rec', cell=cell),
               'note': overlap('note', cell=cell), 'uni': '', 'answerMerged': merged}
        if row['unit'].strip().startswith('모집단위'):
            continue
        # 한 칸에 여러 학과가 줄줄이 적혔고 비고도 줄 수가 같으면 학과별로 나눈다
        entries = [e.strip() for e in re.split(r',', ' '.join(row['unit'].split('\n'))) if e.strip()]
        note_lines = [l.strip() for l in row['note'].split('\n') if l.strip()]
        if len(entries) > 1 and len(entries) == len(note_lines):
            for k, (e, nl) in enumerate(zip(entries, note_lines)):
                sub = dict(row)
                sub.update(unit=e, note=nl, rowRef=f"{row['rowRef']}-{k + 1}")
                out.append(sub)
        else:
            out.append(row)

    # 모집단위 칸이 계열 칸 자리까지 걸쳐 적힌 경우(한 대학만 있는 줄) 보정
    gcount = {}
    for r in out:
        if r['group']:
            gcount[r['group']] = gcount.get(r['group'], 0) + 1
    for r in out:
        if not r['unit'] and r['group'] and gcount.get(r['group']) == 1:
            r['unit'], r['group'] = r['group'], ''

    # 대학명: 이름 칸의 x 구간으로 각 행에 붙인다
    names = []
    for cell in by_role.get('name', []):
        t = clean(text_of(cell['words']))
        t = re.sub(r'(PART 02[^\n]*|2028 모집단위별 반영과목 및 대학별 권장과목|대학명|권장과목)', ' ', t)
        t = re.sub(r'\s+', ' ', t).strip()
        if t:
            names.append({'x0': cell['x0'], 'x1': cell['x1'], 'text': t})
    edges = [(n['x0'], names[i + 1]['x0'] if i + 1 < len(names) else 1e9, n['text'])
             for i, n in enumerate(names)]
    for r in out:
        cx = (r['x0'] + r['x1']) / 2
        r['uni'] = clean(next((t for a, b, t in edges if a <= cx < b), ''))
    return {'rows': out, 'names': names, 'region': region, 'city': city}


def main():
    doc = pymupdf.open(SRC)
    start = next(i for i, p in enumerate(doc) if 'PART 02. 대학별' in p.get_text())
    state = {}
    unis, order = {}, []
    cur = None
    for i in range(start, doc.page_count):
        res = parse_page(doc[i], i + 1, state)
        if not res or not res['rows']:
            continue
        for r in res['rows']:
            if r['uni']:
                c = canon_of(r['uni'])
                if c is None and cur is not None:
                    merged = canon_of(unis[cur]['name'] + ' ' + r['uni'])
                    if merged:
                        unis[cur]['name'] = merged[0]
                        cur = merged[0]
                        if cur not in unis:
                            order.append(cur)
                    else:
                        print('  !! 미매칭 대학명:', repr(r['uni']), 'p', i + 1)
                elif c:
                    key = c[0]
                    if key not in unis:
                        unis[key] = {'name': c[0], 'short': c[1], 'city': c[2], 'region': res['region'],
                                     'units': [], 'pages': []}
                        order.append(key)
                    cur = key
                if cur and i + 1 not in unis[cur]['pages']:
                    unis[cur]['pages'].append(i + 1)
            if cur is None:
                continue
            if not (r['unit'] or r['core'] or r['rec'] or r['note']):
                continue
            u = {'group': r['group'], 'unit': r['unit'], 'core': r['core'],
                 'recommended': r['rec'], 'note': r['note'], 'page': i + 1, 'rowRef': r['rowRef'],
                 'answerMerged': bool(r.get('answerMerged'))}
            if not u['unit'] and unis[cur]['units']:
                prev = unis[cur]['units'][-1]
                if prev['page'] == i + 1 or prev['page'] == i:
                    prev['core'] = prev['core'] or u['core']
                    prev['recommended'] = prev['recommended'] or u['recommended']
                    prev['note'] = (prev['note'] + '\n' + u['note']).strip() if u['note'] else prev['note']
                    continue
            unis[cur]['units'].append(u)

    out = []
    for k in order:
        s = unis[k]
        seen, units = set(), []
        for u in s['units']:
            key = norm(u['group'] + '|' + u['unit'] + '|' + u['core'] + '|' + u['recommended'])
            if key in seen:
                continue
            seen.add(key)
            units.append(u)
        s['units'] = units
        s['pages'] = sorted(set(s['pages']))
        s['page_from'] = s['pages'][0] if s['pages'] else None
        out.append(s)

    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('대학 수', len(out), '/ 표준목록', len(CANON))
    print('누락:', [c[0] for c in CANON if c[0] not in {s['name'] for s in out}])
    print('모집단위 합계', sum(len(s['units']) for s in out))
    for s in out:
        empty = sum(1 for u in s['units'] if not u['unit'])
        print(f"  {s['name']:<22} {s['city']:<3} units={len(s['units']):<3} 빈모집단위={empty} pages={s['pages'][:4]}")


if __name__ == '__main__':
    main()
