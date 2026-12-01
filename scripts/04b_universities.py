#!/usr/bin/env python3
"""대교협 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」 PART 02 파싱 → universities.json

페이지가 90도 회전된 표라서, 표의 '행'은 x축, '열'은 y축으로 나타난다.
· 열 경계: 페이지에 그려진 상수 y 선 (대학명 / 모집단위 / 핵심과목 / 권장과목 / 비고)
· 행 경계: 페이지에 그려진 상수 x 선
"""
import json, re, sys, pymupdf

SRC = sys.argv[1] if len(sys.argv) > 1 else 'scratch/kj2028.pdf'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'out/universities_raw.json'

LABELS = {'비고': '비고', '권장과목': '권장', '핵심과목': '핵심', '모집단위': '모집단위', '대학명': '대학명'}

CANON = [
    ('가톨릭대학교', '가톨릭대', '서울'), ('강원대학교(춘천)', '강원대(춘천)', '강원'), ('강원대학교(삼척·도계)', '강원대(삼척·도계)', '강원'),
    ('건국대학교', '건국대', '서울'), ('건국대학교(글로컬)', '건국대(글로컬)', '충북'),
    ('경기대학교', '경기대', '경기'), ('경북대학교', '경북대', '대구'), ('경성대학교', '경성대', '부산'),
    ('경희대학교', '경희대', '서울'), ('고려대학교', '고려대', '서울'), ('광신대학교', '광신대', '광주'),
    ('광운대학교', '광운대', '서울'), ('광주교육대학교', '광주교육대', '광주'), ('광주대학교', '광주대', '광주'),
    ('국립한밭대학교', '국립한밭대', '대전'), ('국민대학교', '국민대', '서울'), ('단국대학교', '단국대', '경기'),
    ('단국대학교(천안)', '단국대(천안)', '충남'), ('덕성여자대학교', '덕성여대', '서울'), ('동국대학교', '동국대', '서울'),
    ('동명대학교', '동명대', '부산'), ('동아대학교', '동아대', '부산'), ('부산대학교', '부산대', '부산'),
    ('서울과학기술대학교', '서울과기대', '서울'), ('서울대학교', '서울대', '서울'), ('서울시립대학교', '서울시립대', '서울'),
    ('성결대학교', '성결대', '경기'), ('수원대학교', '수원대', '경기'), ('숭실대학교', '숭실대', '서울'),
    ('아주대학교', '아주대', '경기'), ('영남대학교', '영남대', '경북'), ('원광대학교', '원광대', '전북'),
    ('인하대학교', '인하대', '인천'), ('전남대학교', '전남대', '광주'), ('전북대학교', '전북대', '전북'),
    ('전주대학교', '전주대', '전북'), ('조선대학교', '조선대', '광주'), ('중앙대학교', '중앙대', '서울'),
    ('진주교육대학교', '진주교육대', '경남'), ('창신대학교', '창신대', '경남'), ('충남대학교', '충남대', '대전'),
    ('충북대학교', '충북대', '충북'), ('포항공과대학교', 'POSTECH', '경북'), ('한국기술교육대학교', '한국기술교육대', '충남'),
    ('한국체육대학교', '한국체대', '서울'), ('한국항공대학교', '한국항공대', '경기'), ('한라대학교', '한라대', '강원'),
    ('한양대학교', '한양대', '서울'), ('한양대학교(ERICA)', '한양대(ERICA)', '경기'), ('협성대학교', '협성대', '경기'),
    ('호남대학교', '호남대', '광주'),
]
# 이름이 긴 것부터 매칭되도록 정렬
CANON_SORTED = sorted(CANON, key=lambda c: -len(c[1]))


def norm(s):
    return re.sub(r'\s+', '', s or '')


def canon_of(raw):
    n = norm(raw)
    if not n:
        return None
    # 1) 완전일치 우선
    for full, short, city in CANON:
        if n == norm(short) or n == norm(full):
            return (full, short, city)
    # 2) 입력이 더 길다(예: '강원대(춘천)') → 가장 긴 접두 일치
    pre = [c for c in CANON if n.startswith(norm(c[1])) or n.startswith(norm(c[0]))]
    if pre:
        return max(pre, key=lambda c: len(norm(c[1])))
    # 3) 입력이 더 짧다(페이지 경계에서 이름이 쪼개짐) → 가장 짧은 후보
    suf = [c for c in CANON if norm(c[1]).startswith(n) or norm(c[0]).startswith(n)]
    if suf:
        return min(suf, key=lambda c: len(norm(c[1])))
    return None


def col_bands(page):
    hs = sorted({round(it['rect'].y0, 1) for it in page.get_drawings()
                 if abs(it['rect'].y0 - it['rect'].y1) < 1 and it['rect'].width > 20})
    if len(hs) < 3:
        return None
    labels = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if t in LABELS:
                labels.append(((l['bbox'][1] + l['bbox'][3]) / 2, LABELS[t]))
    bands = []
    for i in range(len(hs) - 1):
        y0, y1 = hs[i], hs[i + 1]
        mid = (y0 + y1) / 2
        name = min(labels, key=lambda L: abs(L[0] - mid))[1] if labels else None
        bands.append((y0, y1, name))
    return bands


def row_bands(page):
    return sorted({round(it['rect'].x0, 1) for it in page.get_drawings()
                   if abs(it['rect'].x0 - it['rect'].x1) < 1 and it['rect'].height > 20})


def page_lines(page):
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if not t:
                continue
            x0, y0, x1, y1 = l['bbox']
            out.append({'x': (x0 + x1) / 2, 'y': (y0 + y1) / 2, 't': t})
    return out


def collect(page):
    """대학명 열의 이름 줄 위치를 기준으로 페이지를 대학별 구간으로 나누고,
    구간 안에서 행 구분선 단위로 셀을 모은다."""
    bands = col_bands(page)
    if not bands:
        return None
    xs = row_bands(page)
    lines = page_lines(page)
    if not lines:
        return None
    name_band = next(((y0, y1) for y0, y1, n in bands if n == '대학명'), None)
    if not name_band:
        return None
    names = sorted([l for l in lines if name_band[0] <= l['y'] < name_band[1]], key=lambda l: l['x'])
    if not names:
        return None
    # 이름 줄이 두 줄로 쪼개진 경우(예: '강원대' / '(춘천)') 붙인다
    groups = []
    for l in names:
        if groups and l['x'] - groups[-1][-1]['x'] < 14:
            groups[-1].append(l)
        else:
            groups.append([l])
    anchors = [(g[0]['x'], ' '.join(x['t'] for x in g)) for g in groups]
    xmin, xmax = min(xs[0], anchors[0][0]), max(xs[-1], anchors[-1][0] + 1)
    segs = []
    for i, (ax, nm) in enumerate(anchors):
        end = anchors[i + 1][0] if i + 1 < len(anchors) else xmax
        cell_lines = [l for l in lines if ax <= l['x'] < end]
        rows = []
        cuts = [ax] + [x for x in xs if ax < x < end] + [end]
        for j in range(len(cuts) - 1):
            r0, r1 = cuts[j], cuts[j + 1]
            part = [l for l in cell_lines if r0 <= l['x'] < r1]
            if not part:
                continue
            cells = {}
            for y0, y1, name in bands:
                if not name:
                    continue
                sel = sorted([l for l in part if y0 <= l['y'] < y1], key=lambda l: (l['x'], l['y']))
                if sel:
                    cells[name] = '\n'.join(l['t'] for l in sel)
            if cells:
                rows.append(cells)
        segs.append({'name': nm, 'rows': rows})
    return segs


def clean(s):
    if not s:
        return ''
    s = s.replace('\u00a0', ' ').replace('\uf0a7', ' ')
    s = re.sub(r'[ \t]+', ' ', s)
    return '\n'.join(l.strip() for l in s.split('\n') if l.strip())


def main():
    doc = pymupdf.open(SRC)
    start = next(i for i, p in enumerate(doc) if 'PART 02. 대학별' in p.get_text())
    schools, order = {}, []
    region, city = '', ''
    cur = None
    for i in range(start, doc.page_count):
        page = doc[i]
        text = page.get_text()
        m = re.search(r'[ⅠⅡⅢⅣ]\.\s*(수도권|영남권|중부권|호남·제주권)', text)
        if m:
            region = m.group(1)
        m = re.search(r'\n\d\.\s*(서울|인천|경기|부산|대구|경북|경남|대전|강원|충북|충남|광주|전북|전남|제주)\n', '\n' + text)
        if m:
            city = m.group(1)
        segs = collect(page)
        if not segs:
            print('  skip page', i + 1, text.strip().split('\n')[0][:40])
            continue
        for seg in segs:
            nm = clean(seg['name'])
            c = canon_of(nm)
            if c is None and cur is not None:
                merged = canon_of(schools[cur]['name'] + nm) or canon_of(nm + schools[cur]['name'])
                if merged:
                    schools[cur]['name'] = merged[0]
                    c = None
                    nm = merged[0]
                else:
                    print('  !! 미매칭 대학명:', repr(nm), 'page', i + 1)
                    c = None
            if c:
                key = c[0]
                if key not in schools:
                    schools[key] = {'name': c[0], 'short': c[1], 'city': c[2], 'region': region,
                                    'units': [], 'pages': []}
                    order.append(key)
                cur = key
                schools[key]['pages'].append(i + 1)
            if cur is None:
                continue
            for r in seg['rows']:
                unit = clean(r.get('모집단위', ''))
                core = clean(r.get('핵심', ''))
                rec = clean(r.get('권장', ''))
                note = clean(r.get('비고', ''))
                if unit in ('모집단위', '(계열, 단과대, 학과)', '(계열,단과대,학과)') or '핵심과목' in core \
                        or '권장과목' in rec or '반영과목' in (core + rec):
                    continue
                if not (unit or core or rec):
                    continue
                schools[cur]['units'].append({'unit': unit, 'core': core, 'recommended': rec, 'note': note})
    out = []
    for k in order:
        s = schools[k]
        seen, units = set(), []
        for u in s['units']:
            key = norm(u['unit'] + '|' + u['core'] + '|' + u['recommended'])
            if key in seen:
                continue
            seen.add(key)
            units.append(u)
        s['units'] = units
        s['pages'] = sorted(set(s['pages']))
        s['page_from'] = s['pages'][0]
        out.append(s)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('대학 수', len(out), '/ 표준목록', len(CANON))
    print('누락:', [c[0] for c in CANON if c[0] not in {s['name'] for s in out}])
    for s in out:
        print(f"  {s['name']:<22} {s['city']:<4} units={len(s['units']):<3} pages={s['pages'][:4]}")


if __name__ == "__main__":
    main()
