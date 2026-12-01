#!/usr/bin/env python3
"""입학처 2028 권장과목 원문(PDF)에서 모집단위별 권장과목을 뽑는다.

대교협 자료집(45교)에 없는 대학의 **대학 자체 공개 자료**를 읽는 단계다.
자료마다 표 모양이 달라, ① 표의 괘선으로 행·열을 잡는 일반 파서(parse_grid)를 쓰고
② 대학별 열 이름만 매핑한다. 파싱이 안 되는 자료는 손대지 않고 상태와 사유만 남긴다.

사용: python3 scripts/08_admission_2028.py [--fetch]
  --fetch : 입학처 원문을 내려받아 build/admission/*.pdf 에 저장(없으면 로컬 파일만 사용)
출력: build/admission_2028.json
"""
import json
import os
import re
import subprocess
import sys

import pymupdf

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
CACHE = os.path.join(BASE, 'build', 'admission')
OUT = os.path.join(BASE, 'build', 'admission_2028.json')

# 대학별 원문 — (대학명, 자료 제목, 원문 URL, 기준일)
SOURCES = [
    ('연세대학교', '2028학년도 전공연계과목 선택 가이드라인', 'https://www2.yonsei.ac.kr/entrance/plan/2028_guide.pdf', '2026-04-30'),
    ('이화여자대학교', '2028학년도 대입전형 권장 이수과목 안내',
     'https://admission.ewha.ac.kr/common/download.File.asp?strRealFileName=/upload/BBS0004/20260424112925NMLNE6.PDF&strFileName=x.pdf',
     '2026-04-30'),
]


def fetch(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return dest
    subprocess.run(['curl', '-sL', url, '-o', dest], check=True)
    return dest


def page_lines(page):
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if t:
                x0, y0, x1, y1 = l['bbox']
                out.append({'x': (x0 + x1) / 2, 'y': (y0 + y1) / 2, 't': t})
    return out


def rules(page):
    hs, vs = set(), set()
    for d in page.get_drawings():
        for it in d['items']:
            if it[0] == 'l':
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 0.8:
                    hs.add(round(a.y, 1))
                elif abs(a.x - b.x) < 0.8:
                    vs.add(round(a.x, 1))
            elif it[0] == 're':
                r = it[1]
                hs.add(round(r.y0, 1))
                hs.add(round(r.y1, 1))
                vs.add(round(r.x0, 1))
                vs.add(round(r.x1, 1))
    def dedup(vals):
        out = []
        for v in sorted(vals):
            if out and abs(v - out[-1]) < 2:
                continue
            out.append(v)
        return out
    return dedup(hs), dedup(vs)


def parse_grid(page, colmap):
    """괘선 표를 행·열로 읽는다. colmap = {열이름: (x0, x1)}"""
    lines = page_lines(page)
    rows = {}
    for l in lines:
        rows.setdefault(round(l['y'] / 6), []).append(l)
    out = []
    for k in sorted(rows):
        cells = {}
        for name, (x0, x1) in colmap.items():
            part = sorted([l for l in rows[k] if x0 <= l['x'] < x1], key=lambda l: l['x'])
            if part:
                cells[name] = ' '.join(l['t'] for l in part)
        if cells:
            out.append(cells)
    return out


def parse_yonsei(path):
    doc = pymupdf.open(path)
    colmap = {'계열': (40, 115), '대학': (115, 190), '모집단위': (190, 292),
              '수학진로': (292, 392), '과학일반': (392, 472), '과학진로': (472, 540)}
    rows = []
    for pno in (1, 2):
        if pno >= doc.page_count:
            continue
        for cells in parse_grid(doc[pno], colmap):
            unit = cells.get('모집단위', '').strip()
            math_ = cells.get('수학진로', '').strip()
            if not unit or unit in ('모집단위',):
                continue
            if math_ in ('진로선택', '일반선택') or unit in ('대학', '계열', '과학'):
                continue
            rows.append({'group': cells.get('계열', '').strip(),
                         'college': cells.get('대학', '').strip(),
                         'unit': unit,
                         'math': math_,
                         'sciGen': cells.get('과학일반', '').strip(),
                         'sciAdv': cells.get('과학진로', '').strip()})
    return rows


def yonsei_units(rows):
    """연세대 가이드: 수학 진로선택(기하·미적분Ⅱ) + 과학 일반선택(모집단위별) + 과학 진로선택 3과목 이상."""
    units = []
    seen = set()
    for r in rows:
        if not r['math'] and not r['sciGen']:
            continue                      # 인문계열 등 '전공연계과목 미제시' 줄
        key = r['unit'] + '|' + r['math'] + '|' + r['sciGen']
        if key in seen:
            continue
        seen.add(key)
        # 연세대 원문은 '수학 진로선택'도 '권장'으로만 적는다 → 핵심과목으로 올리지 않는다
        math = [s.strip() for s in re.split(r'[,·]', r['math']) if s.strip()]
        sci = [] if r['sciGen'] in ('자율선택', '') else [s.strip() for s in re.split(r'[,·]', r['sciGen']) if s.strip()]
        core, rec = [], math + sci
        note = []
        if r['sciGen'] == '자율선택':
            note.append('과학 일반선택은 물리학·화학·생명과학·지구과학 중 자율 선택')
        if r['sciAdv']:
            note.append('과학 진로선택 ' + r['sciAdv'].replace('3과목 이상', '3과목 이상(일반선택과 위계 고려)'))
        units.append({'unit': r['unit'], 'group': r['college'] or r['group'],
                      'core': '', 'recommended': ', '.join(rec),
                      'note': ' / '.join(['수학 진로선택: ' + r['math']] + note + ['원문은 핵심·권장 구분 없이 "권장 이수과목"으로 표기']),
                      'coreSubjects': [], 'recSubjects': rec})
    return units


def main():
    do_fetch = '--fetch' in sys.argv
    result = []
    for name, title, url, date in SOURCES:
        fname = os.path.join(CACHE, re.sub(r'[^0-9A-Za-z가-힣]+', '_', name) + '.pdf')
        item = {'name': name, 'sourceTitle': title, 'sourceUrl': url, 'sourceDate': date}
        try:
            if do_fetch:
                fetch(url, fname)
            if not os.path.exists(fname):
                item.update(status='needs_manual', reason='원문 파일 미확보(수집 단계에서 내려받지 못함)')
                result.append(item)
                continue
            doc = pymupdf.open(fname)
            textlen = sum(len(p.get_text().strip()) for p in doc)
            if textlen < 200:
                item.update(status='needs_manual',
                            reason='원문이 이미지 PDF(텍스트 층 없음)라 자동 추출 불가 — OCR 필요')
                result.append(item)
                continue
            if name == '연세대학교':
                rows = parse_yonsei(fname)
                units = yonsei_units(rows)
                item.update(status='parsed', units=units,
                            note='자연계열·의치약계열 모집단위. 인문·사회·예체능·간호 계열은 대학이 전공연계과목을 제시하지 않음(자신의 진로·적성에 따라 선택).')
            else:
                item.update(status='needs_manual', reason='표 구조가 대학마다 달라 자동 매핑 규칙 미적용')
        except Exception as e:                      # noqa: BLE001 — 사유를 남기고 계속
            item.update(status='needs_manual', reason=f'처리 중 오류: {type(e).__name__} {e}')
        result.append(item)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(result, open(OUT, 'w'), ensure_ascii=False, indent=1)
    for it in result:
        print(it['name'], it['status'], len(it.get('units') or []), it.get('reason', '')[:50])


if __name__ == '__main__':
    main()
