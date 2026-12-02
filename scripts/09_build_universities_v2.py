#!/usr/bin/env python3
"""data/universities.json (v2) — 전국 4년제 대학 마스터 + 권장과목 상태

입력
  · data/university_master.json            전국 4년제 206개교 마스터(대교협 회원 197 + 과기원 5 + 캠퍼스 4)
  · build/universities_booklet_v2.json     대교협 2028 자료집 재파싱(45개교, 병합 셀 보정본)
  · build/admission_2028.json              입학처 원문 파싱·확인 결과(연세대 파싱, 이화여대 이미지 PDF)
  · data/schools.json                      과목명 정제 기준(2개 이상 학교 등장·표준 목록)

상태(specStatus)
  specified            대교협 자료집에 모집단위별 핵심·권장과목이 있음
  specified_admission  대학 입학처 원문에서 확인해 파싱함
  unspecified          대학이 2028 권장과목을 지정·공개하지 않음 (자료집에 그렇게 적힌 경우)
  needs_manual         원문은 있으나 자동 파싱 불가 — 사유 기록
  unverified           이번 수록에서 입학처 원문을 확인하지 않음(미지정이라는 뜻이 아님)

출력: data/universities.json
"""
import json
import os
import re
import sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
DATA = os.path.join(BASE, 'data')
BUILD = os.path.join(BASE, 'build')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util

spec = importlib.util.spec_from_file_location('build05', os.path.join(os.path.dirname(os.path.abspath(__file__)), '05_build_data.py'))
b05 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b05)

key_of = b05.key_of
subjects_from_text = b05.subjects_from_text
CANON_KEYS = b05.CANON_KEYS
gua = b05.gua

STATUS_NOTE = {
    'unspecified': '이 대학은 2028학년도 모집단위별 권장(권장 이수) 과목을 지정·공개하지 않았습니다. '
                   '이는 "이수 제한이 없다"는 뜻이 아니며, 대학이 공개한 자료가 없다는 뜻입니다.',
    'needs_manual': '대학이 공개한 자료는 있으나 자동 추출이 되지 않았습니다. 사유를 확인하고 원문을 직접 보세요.',
    'unverified': '이번 수록에서 이 대학의 2028 권장과목 원문을 확인하지 않았습니다. '
                  '"미지정"이 아니라 "확인 전" 상태입니다. 대학 입학처에서 확인이 필요합니다.',
}


# 자료집·입학처 표기와 마스터 표기가 다른 이름
ALIASES = {
    '강원대학교(춘천)': '강원대학교',
}

# 검색어 보조 — 정식 명칭과 통칭이 크게 다른 대학
SEARCH_ALIAS = {
    '한국과학기술원': '카이스트 KAIST',
    '광주과학기술원': '지스트 GIST',
    '울산과학기술원': '유니스트 UNIST',
    '대구경북과학기술원': '디지스트 DGIST',
    '한국에너지공과대학교': '켄텍 KENTECH',
    '포항공과대학교': '포스텍 포항공대',
    '한국예술종합학교': '한예종',
    '한국방송통신대학교': '방통대',
    '한국교원대학교': '교원대',
    '한국외국어대학교': '한국외대 외대',
    '이화여자대학교': '이화여대',
    '숙명여자대학교': '숙명여대',
    '성신여자대학교': '성신여대',
    '동덕여자대학교': '동덕여대',
    '서울여자대학교': '서울여대',
    '덕성여자대학교': '덕성여대',
    '광주여자대학교': '광주여대',
    '한국체육대학교': '체대',
    '육군사관학교': '육사',
    '해군사관학교': '해사',
    '공군사관학교': '공사',
    '국군간호사관학교': '국간사',
    '경찰대학': '경찰대',
    '서울과학기술대학교': '서울과기대',
    '한국기술교육대학교': '한기대',
    '국립한밭대학교': '한밭대',
}


def load_schools():
    """Phase 4 이후 학교 데이터는 data/schools/{시도}.json 으로 나뉘어 있다."""
    p = os.path.join(DATA, 'schools.json')
    if os.path.exists(p):
        return json.load(open(p))['schools']
    idx = json.load(open(os.path.join(DATA, 'schools_index.json'), encoding='utf-8'))
    out = []
    for area, slug in idx['meta']['areaSlug'].items():
        out.extend(json.load(open(os.path.join(DATA, 'schools', slug + '.json'), encoding='utf-8'))['schools'])
    return out


def norm(s):
    return re.sub(r'\s+', '', s or '')


def main():
    master = json.load(open(os.path.join(DATA, 'university_master.json')))
    booklet = json.load(open(os.path.join(BUILD, 'universities_booklet_v2.json')))
    adm = json.load(open(os.path.join(BUILD, 'admission_2028.json')))
    schools = load_schools()

    # 과목명 정제: 2개 이상 학교에서 등장했거나 표준 과목명 목록에 있는 이름만 남긴다(1차와 같은 기준)
    freq = Counter()
    for s in schools:
        for x in s.get('subjects', []):
            freq[key_of(x['name'])] += 1

    def keep(name):
        if not (2 <= len(name) <= 26):
            return False
        return freq.get(key_of(name), 0) >= 2 or key_of(name) in CANON_KEYS

    def subjects(txt):
        out, seen = [], set()
        for t in subjects_from_text(txt):
            t = re.sub(r'\s+', ' ', t).strip()
            if not t or not keep(t) or norm(t) in seen:
                continue
            seen.add(norm(t))
            out.append(t)
        return out

    by_name = {ALIASES.get(u['name'], u['name']): u for u in booklet}
    adm_by_name = {ALIASES.get(a['name'], a['name']): a for a in adm}

    # 자료집 표지에만 있고 상세 표가 없는 대학 / 미지정 대학
    NOT_IN_BOOKLET_TABLE = ['광신대학교', '광주대학교', '동명대학교', '수원대학교', '창신대학교', '호남대학교']

    out = []
    stats = Counter()
    for m in master['universities']:
        name = m['name']
        entry = {
            'id': m['id'],
            'name': name,
            'short': m['short'],
            'campus': m.get('campus', '본교'),
            'kind': m.get('kind', ''),
            'category': m.get('category', '일반대학'),
            'region': m.get('region', ''),
            'city': m.get('sido', ''),
            'homepage': m.get('home', ''),
            'units': [],
            'specStatus': 'unverified',
            'sourceType': '',
            'sourceTitle': '',
            'sourceUrl': '',
            'sourcePage': None,
            'specDate': '',
            'note': STATUS_NOTE['unverified'],
            'searchAlias': SEARCH_ALIAS.get(name, ''),
        }

        b = by_name.get(name)
        a = adm_by_name.get(name)

        if b and b['units']:
            entry['specStatus'] = 'specified'
            entry['sourceType'] = 'kcue_booklet_2028'
            entry['sourceTitle'] = '한국대학교육협의회 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」'
            entry['sourceUrl'] = 'https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26239'
            entry['sourcePage'] = b.get('page_from')
            entry['specDate'] = '2025-09-30'
            entry['note'] = ''
            for u in b['units']:
                core = subjects(u['core'])
                rec = subjects(u['recommended'])
                entry['units'].append({
                    'unit': re.sub(r'\s*\n\s*', ' ', u['unit']).strip(),
                    'group': re.sub(r'\s*\n\s*', ' ', u.get('group') or '').strip(),
                    'core': re.sub(r'\s*\n\s*', ' ', u['core']).strip(),
                    'recommended': re.sub(r'\s*\n\s*', ' ', u['recommended']).strip(),
                    'note': re.sub(r'\s*\n\s*', ' ', u['note']).strip(),
                    'coreSubjects': core,
                    'recSubjects': rec,
                    'answerMerged': bool(u.get('answerMerged')),
                    'rawRowRef': u.get('rowRef', ''),
                })
        elif a and a.get('status') == 'parsed' and a.get('units'):
            entry['specStatus'] = 'specified_admission'
            entry['sourceType'] = 'admission_office_2028'
            entry['sourceTitle'] = a['sourceTitle']
            entry['sourceUrl'] = a['sourceUrl']
            entry['specDate'] = a['sourceDate']
            entry['note'] = a.get('note', '')
            for u in a['units']:
                entry['units'].append({
                    'unit': u['unit'], 'group': u.get('group', ''),
                    'core': u.get('core', ''), 'recommended': u.get('recommended', ''),
                    'note': u.get('note', ''),
                    'coreSubjects': subjects(u.get('core', '')),
                    'recSubjects': subjects(u.get('recommended', '')),
                })
        elif a and a.get('status') == 'needs_manual':
            entry['specStatus'] = 'needs_manual'
            entry['sourceType'] = 'admission_office_2028'
            entry['sourceTitle'] = a['sourceTitle']
            entry['sourceUrl'] = a['sourceUrl']
            entry['specDate'] = a['sourceDate']
            entry['note'] = f"{a.get('reason', '')} — 대학이 공개한 권장과목 안내는 있으나 자동 추출하지 못했습니다. 원문을 확인하세요."
        elif name in ('건양대학교', '삼육대학교', '상지대학교', '서강대학교', '성균관대학교', '위덕대학교', '한성대학교'):
            entry['specStatus'] = 'unspecified'
            entry['sourceType'] = 'kcue_booklet_2028'
            entry['sourceTitle'] = '한국대학교육협의회 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」'
            entry['sourceUrl'] = 'https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26239'
            entry['specDate'] = '2025-09-30'
            entry['note'] = '자료집에 "권장과목 미지정"으로 표기된 대학입니다. ' + STATUS_NOTE['unspecified']
        elif name in NOT_IN_BOOKLET_TABLE:
            entry['specStatus'] = 'needs_manual'
            entry['sourceType'] = 'kcue_booklet_2028'
            entry['sourceTitle'] = '한국대학교육협의회 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」'
            entry['sourceUrl'] = 'https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26239'
            entry['note'] = '자료집 표지 목록에는 있으나 상세 표가 수록되지 않았습니다. 대학 입학처 원문 확인이 필요합니다.'

        out.append(entry)

    # ── 3단계: 주요 대학 입학처 원문 보완(build/admission_expand.json) ──────────
    exp_path = os.path.join(BUILD, 'admission_expand.json')
    expand = {}
    if os.path.exists(exp_path):
        for e in json.load(open(exp_path, encoding='utf-8')):
            expand[norm(e['name'])] = e

    for entry in out:
        e = expand.get(norm(entry['name']))
        if not e:
            continue
        entry['specStatus'] = {'parsed': 'specified_admission'}.get(e['status'], e['status'])
        entry['sourceType'] = 'admission_office_2028'
        entry['sourceTitle'] = e['sourceTitle']
        entry['sourceUrl'] = e['sourceUrl']
        entry['specDate'] = e['sourceDate']
        if e['status'] == 'parsed':
            entry['note'] = e.get('note', '')
            entry['units'] = []
            for u in e.get('units') or []:
                rec = subjects(u.get('recommended', ''))
                core = subjects(u.get('core', ''))
                entry['units'].append({
                    'unit': u['unit'], 'group': u.get('group', ''),
                    'core': u.get('core', ''), 'recommended': u.get('recommended', ''),
                    'note': u.get('note', ''),
                    'coreSubjects': core, 'recSubjects': rec,
                })
        elif e['status'] == 'unspecified':
            entry['units'] = []
            entry['note'] = e.get('note', '') + ' ' + STATUS_NOTE['unspecified']
        else:                                   # needs_manual
            entry['units'] = []
            entry['note'] = e.get('reason', '') + ' — 대학이 공개한 자료는 있으나 자동 추출·확인이 되지 않았습니다. 원문을 확인하세요.'

    stats = Counter(x['specStatus'] for x in out)

    # 자료집·입학처에 있는데 마스터에 없는 이름(캠퍼스 명칭 차이 등) 점검
    master_names = {u['name'] for u in out}
    missing = [n for n in list(by_name) + list(adm_by_name) if n not in master_names]

    units_total = sum(len(u['units']) for u in out)
    meta = {
        'generatedAt': '2026-12-01',
        'total': len(out),
        'unitTotal': units_total,
        'statusCount': dict(stats),
        'sources': {
            'kcue_booklet_2028': '한국대학교육협의회 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」(대입정보포털 어디가 2025.9.30. 탑재분)',
            'admission_office_2028': '각 대학 입학처가 공개한 2028학년도 권장과목·전공연계과목 안내 원문',
        },
        'note': ('전국 4년제 대학 206개교를 수록했다(대교협 회원 197 + 비회원 과학기술원 5 + 자료집 캠퍼스 4). '
                 '권장과목이 확인된 대학은 대교협 자료집 %d개교·입학처 원문 %d개교이고, 나머지는 미지정·확인 필요·미확인으로 구분했다. '
                 '"미확인(unverified)"은 미지정이 아니라 이번에 원문을 확인하지 않았다는 뜻이다.'
                 % (sum(1 for x in out if x['specStatus'] == 'specified'),
                    sum(1 for x in out if x['specStatus'] == 'specified_admission'))),
        'notInMaster': missing,
    }
    json.dump({'meta': meta, 'universities': out},
              open(os.path.join(DATA, 'universities.json'), 'w'), ensure_ascii=False, indent=1)

    # 과목 사전(참고용) — 기존 학교 편제 과목 사전에 대학 권장과목 낱말을 더한다
    sc_path = os.path.join(DATA, 'subjects.json')
    catalog = {}
    if os.path.exists(sc_path):
        for x in json.load(open(sc_path)).get('subjects', []):
            catalog[key_of(x['name'])] = x
    for u in out:
        for x in u['units']:
            for t in x['coreSubjects'] + x['recSubjects']:
                k = key_of(t)
                catalog.setdefault(k, {'name': t, 'gua': gua(t), 'schools': 0, 'unisOnly': True})
    json.dump({'count': len(catalog), 'subjects': sorted(catalog.values(), key=lambda x: x['name'])},
              open(os.path.join(DATA, 'subjects.json'), 'w'), ensure_ascii=False, indent=1)
    print('과목 사전', len(catalog))

    print('대학', len(out), '모집단위', units_total, dict(stats))
    if missing:
        print('마스터에 없는 이름:', missing)


if __name__ == '__main__':
    main()
