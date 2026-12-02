#!/usr/bin/env python3
"""입학년도별 편제 버전의 저장 형식(공용).

시도별 상세 파일(data/schools/{slug}.json)에 파일 단위 이름 사전 `vdict` 를 두고,
학교마다 `versions: {연도: {st, r, f, subs: [[이름,학년,학기,택1,학점,그룹], ...]}}` 를 담는다.
이름 사전을 파일 안에 두므로 `data/subjects.json` 순서가 바뀌어도 깨지지 않는다.

  st  상태(verified/partial)
  r   사유(부분 인식 등)
  f   출처 첨부 제목
  subs 는 배열 항목으로, 뒤쪽 빈 값은 잘라 쓴다
"""
import json
import os
import re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
DATA = os.path.join(BASE, 'data')
SEMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2']


def _slug(area):
    idx = json.load(open(os.path.join(DATA, 'schools_index.json'), encoding='utf-8'))
    return idx['meta']['areaSlug'][area]


def load_area(area, slug=None):
    slug = slug or _slug(area)
    p = os.path.join(DATA, 'schools', slug + '.json')
    doc = json.load(open(p, encoding='utf-8'))
    doc.setdefault('vdict', [])
    return doc


def save_area(area, doc):
    slug = doc.get('_slug') or _slug(area)
    doc.pop('_slug', None)
    p = os.path.join(DATA, 'schools', slug + '.json')
    json.dump(doc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return p


def name_idx(doc, name, gua):
    d = doc.setdefault('vdict', [])
    for i, pair in enumerate(d):
        if pair[0] == name:
            return i
    d.append([name, gua or '기타'])
    return len(d) - 1


def norm_group(g):
    """택1 그룹 표기 정리 — 'T2-1-사 회 (역사/도덕 포함)' → 'T2-1-사회'.
    기본 데이터의 그룹 표기(`T2-1-사회`)와 같은 모양으로 맞춘다."""
    if not g:
        return None
    g = re.sub(r'\([^)]*\)', '', str(g))
    g = re.sub(r'\s+', '', g)
    return g or None


def encode_item(doc, x):
    gb = 0
    for g in (x.get('grades') or []):
        if g in (1, 2, 3):
            gb |= 1 << (g - 1)
    tb = 0
    for t in (x.get('terms') or []):
        if t in SEMS:
            tb |= 1 << SEMS.index(t)
    ni = name_idx(doc, x['name'], x.get('gua'))
    cr = x.get('credit')
    cr = int(cr) if isinstance(cr, (int, float)) and float(cr).is_integer() else cr
    row = [ni, gb, tb, 1 if x.get('conditional') else 0, cr, norm_group(x.get('group'))]
    while len(row) > 4 and row[-1] in (None, 0):
        row.pop()
    return row


def decode_item(doc, row):
    d = doc.get('vdict') or []
    ni = row[0]
    name, gua = (d[ni] if 0 <= ni < len(d) else ['', '기타'])
    gb = row[1] if len(row) > 1 else 0
    tb = row[2] if len(row) > 2 else 0
    return {
        'name': name, 'gua': gua,
        'grades': [g for g in (1, 2, 3) if gb & (1 << (g - 1))],
        'terms': [SEMS[i] for i in range(6) if tb & (1 << i)],
        'conditional': bool(row[3]) if len(row) > 3 else False,
        'credit': row[4] if len(row) > 4 else None,
        'group': row[5] if len(row) > 5 else None,
    }


def set_versions(doc, school, versions, seen=None, base_year=None):
    """학교 레코드에 버전을 심는다(기존 연도는 지우지 않고 병합)."""
    cur = decode_versions(doc, school)
    for y, v in (versions or {}).items():
        cur[y] = v
    enc = {}
    for y in sorted(cur, key=lambda k: str(k)):
        v = cur[y]
        if base_year and str(y) == str(base_year):
            continue
        enc[str(y)] = {'st': v.get('st') or 'partial', 'r': v.get('r') or '',
                       'f': v.get('f') or '',
                       'subs': [encode_item(doc, x) for x in (v.get('subjects') or [])]}
    school['versions'] = enc
    years = set(enc)
    if base_year:
        years.add(str(base_year))
    school['cohortYears'] = sorted(years, key=lambda k: str(k))
    seen_all = set(str(x) for x in (seen or [])) | years
    if seen_all - years:
        school['cs'] = sorted(seen_all - years)
    else:
        school.pop('cs', None)
    return school


def decode_versions(doc, school):
    out = {}
    for y, v in (school.get('versions') or {}).items():
        out[y] = {'st': v.get('st'), 'r': v.get('r'), 'f': v.get('f'),
                  'subjects': [decode_item(doc, row) for row in (v.get('subs') or [])]}
    return out


def year_bits(years):
    """색인용 압축 표기 — 2023~2027 을 1·2·4·8·16 비트로."""
    base = 2023
    m = 0
    for y in years or []:
        try:
            i = int(y) - base
        except Exception:
            continue
        if 0 <= i <= 4:
            m |= 1 << i
    return m


def bits_years(m):
    base = 2023
    return [str(base + i) for i in range(5) if (m or 0) & (1 << i)]


NOTE = ('연도별 편제 버전: 실제 공시 첨부에 그 입학년도 표가 있는 학교만 담는다. '
        '2028학년도 대입 대상은 2025학년도 고등학교 입학생(2022 개정 교육과정).')


def refresh_index():
    """색인(schools_index.json)의 연도 비트·연도별 학교 수를 상세 파일 기준으로 다시 맞준다."""
    p = os.path.join(DATA, 'schools_index.json')
    idx = json.load(open(p, encoding='utf-8'))
    meta = idx['meta']
    detail = {}
    for area, slug in meta['areaSlug'].items():
        doc = json.load(open(os.path.join(DATA, 'schools', slug + '.json'), encoding='utf-8'))
        for s in doc['schools']:
            detail[s['id']] = s
    cnt = Counter()
    for row in idx['schools']:
        d = detail.get(row['id']) or {}
        years = d.get('cohortYears') or ([str(d['cohortYear'])] if d.get('cohortYear') else [])
        row['ym'] = year_bits(years)
        for y in years:
            cnt[y] += 1
    meta['cohortYears'] = ['2025', '2026', '2027']
    meta['cohortCount'] = dict(sorted(cnt.items()))
    meta['cohortNote'] = NOTE
    json.dump(idx, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return dict(sorted(cnt.items()))
