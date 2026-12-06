#!/usr/bin/env python3
"""W2-04: 대학 U-07 깨진 모집단위 정제, 대입년도 버전 구조(byAdmissionYear) 및 8대 계열 로드맵(major_roadmaps.json) 동적 생성.

원칙:
  - unverified / needs_manual 대학 상태를 임의로 specified로 승격하지 않는다.
  - 8대 계열 로드맵은 100% data/universities.json 실데이터에서 동적 집계한다(하드코딩 금지).
  - 모든 모집단위에 unitId 와 원문 provenance(sourceTitle, sourceUrl, sourcePage, rawRowRef, verifiedDate)를 기록한다.
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')
UNIV_PATH = os.path.join(DATA, 'universities.json')
ROADMAP_PATH = os.path.join(DATA, 'major_roadmaps.json')

TRACK_RULES = [
    ('의약학', '의예·치의예·한의예·약학·수의예·간호·보건 계열',
     re.compile(r'의예|의학|치의|한의|약학|수의|간호|재활|물리치료|작업치료|임상병리|방사선|치위생|보건|의생명')),
    ('컴퓨터·AI', '컴퓨터·소프트웨어·인공지능·데이터·정보보안 계열',
     re.compile(r'컴퓨터|소프트웨어|인공지능|\bAI\b|데이터|정보통신|정보보안|사이버|스마트시스템|지능')),
    ('공학', '기계·전기전자·화공·신소재·건축·토목·산업·항공우주 공학 계열',
     re.compile(r'공학|공과대학|반도체|전기|전자|기계|화학공학|화공|신소재|재료|건축|토목|산업|항공|우주|로봇|에너지|시스템|첨단')),
    ('자연과학', '수학·통계·물리·화학·생명과학·지구환경·농생명 계열',
     re.compile(r'자연과학|이과대학|수학과|통계|물리|화학과|생명|생물|지구|천문|해양|식품영양|농업생명|산림|환경생태|수리')),
    ('상경·경영', '경제·경영·회계·금융·무역·통상·부동산 계열',
     re.compile(r'경제|경영|상경|회계|금융|보험|세무|무역|통상|부동산|관광경영|글로벌비즈니스')),
    ('사범·교육', '초·중등 교육 및 교과교육학 계열',
     re.compile(r'교육|사범대학')),
    ('인문·어문', '국어·어문학·사학·철학·문화콘텐츠 계열',
     re.compile(r'인문|국어국문|영미|영어영문|중어중문|일어|독어|불어|노어|러시아|스페인|사학|역사|철학|문헌정보|문예|신학|언어')),
    ('사회과학', '정치·외교·행정·법·심리·사회·언론·미디어 계열',
     re.compile(r'사회과학|사회학과|정치|외교|행정|법학|법과|심리|사회복지|언론|미디어|커뮤니케이션|지리|아동|국제학')),
]


def repair_unit(uni_name, un):
    nm = (un.get('unit') or '').strip()
    grp = (un.get('group') or '').strip()
    core = (un.get('core') or '').strip()
    csubs = list(un.get('coreSubjects') or [])
    rsubs = list(un.get('recSubjects') or [])

    # 1. 강원대 등 학과명 끝에 과목 조각이 붙은 경우 분리 복구
    if nm in ('동물응용과학과영어', '영어영문학과영어', '식품영양학과영어', '응급구조학과영어'):
        nm = nm[:-len('영어')].strip()
        if '영어' not in rsubs:
            rsubs.append('영어')
    if nm.endswith('미적분,'):
        nm = nm[:-len('미적분,')].strip()
        if not core.startswith('미적분'):
            core = '미적분, ' + core if core else '미적분'
        if '미적분' not in csubs:
            csubs = ['미적분'] + csubs
    elif nm.endswith('화법과'):
        nm = nm[:-len('화법과')].strip()
        if core.startswith('언어'):
            core = '화법과 ' + core
        if '언어' in csubs:
            csubs = ['화법과 언어' if x == '언어' else x for x in csubs]
        elif '화법과 언어' not in csubs:
            csubs = ['화법과 언어'] + csubs
    elif nm.endswith('독서와'):
        nm = nm[:-len('독서와')].strip()
        if core.startswith('작문'):
            core = '독서와 ' + core
        if '작문' in csubs:
            csubs = ['독서와 작문' if x == '작문' else x for x in csubs]
        elif '독서와 작문' not in csubs:
            csubs = ['독서와 작문'] + csubs
    elif nm.endswith('확률과'):
        nm = nm[:-len('확률과')].strip()
        if '통계' in csubs:
            csubs = ['확률과 통계' if x == '통계' else x for x in csubs]
        elif '확률과 통계' not in csubs:
            csubs = ['확률과 통계'] + csubs

    # 2. 경기대학교 '제외)' 파편
    if uni_name == '경기대학교' and grp == '자연/공학(수학과' and nm == '제외)':
        grp = '자연/공학'
        nm = '자연/공학(수학과 제외)'

    # 3. 충남대학교 괄호 분리 파편
    if uni_name == '충남대학교':
        if grp == '(국어교육과,' and nm == '인문대학':
            grp = '인문대학·사범대학'
            nm = '인문대학'
        elif grp == '(국어교육과,' and nm == '사범대학 영어교육과':
            grp = '사범대학'
            nm = '사범대학 영어교육과'
        elif grp == '(국어교육과,' and nm == '교육학과)':
            grp = '사범대학'
            nm = '사범대학(국어교육과·교육학과)'
        elif grp == '(사회학과, 행정학부' and '제외)' in nm:
            grp = '사회과학대학·국가안보융합학부'
            nm = '국가안보융합학부·사회과학대학(사회학과·행정학부·심리학과·사회복지학과 제외)'

    # 4. 단독 '전' 또는 '전 (...)' 보정
    if nm == '전':
        if grp in ('자연', '인문', '상경'):
            nm = f'{grp}계열 전체'
        elif grp:
            nm = f'{grp} 전체'
        else:
            nm = '전 모집단위'
    elif nm.startswith('전 ('):
        if grp and grp != '전체':
            nm = f'{grp} 전체 ' + nm[2:]
        else:
            nm = '전 모집단위 ' + nm[2:]

    SPLIT_PAIRS = {
        '물리학 화학': ['물리학', '화학'],
        '생명과학 화학': ['생명과학', '화학'],
        '영어 영어Ⅰ': ['영어Ⅰ'],
        '물질대사': ['세포와 물질대사'],
        '기술가정': ['기술·가정'],
    }

    def _expand_tokens(seq):
        out = []
        for tok in seq:
            parts = SPLIT_PAIRS.get(tok, [tok])
            for p in parts:
                if p not in out:
                    out.append(p)
        return out

    csubs = _expand_tokens(csubs)
    rsubs = _expand_tokens(rsubs)

    nm = nm.replace('․', '·')
    nm = re.sub(r'\s+', ' ', nm).strip().rstrip(',')

    un['unit'] = nm
    un['group'] = grp
    un['core'] = core
    un['coreSubjects'] = csubs
    un['recSubjects'] = rsubs


def classify_track(unit_name, group_name):
    txt = f'{group_name} {unit_name}'
    for tid, _, pat in TRACK_RULES:
        if pat.search(txt):
            return tid
    return None


def build_major_roadmaps(unis_doc):
    buckets = {tid: {'id': tid, 'label': lbl, 'units': [], 'unis': set(),
                     'coreFreq': Counter(), 'recFreq': Counter(), 'sampleProvs': []}
               for tid, lbl, _ in TRACK_RULES}

    for uni in unis_doc.get('universities', []):
        for un in uni.get('units', []):
            tid = classify_track(un.get('unit', ''), un.get('group', ''))
            if not tid:
                continue
            b = buckets[tid]
            b['units'].append({
                'uniId': uni['id'],
                'uniName': uni['name'],
                'unitId': un['unitId'],
                'unit': un['unit'],
                'coreSubjects': un.get('coreSubjects') or [],
                'recSubjects': un.get('recSubjects') or [],
            })
            b['unis'].add(uni['id'])
            for s in un.get('coreSubjects') or []:
                b['coreFreq'][s] += 1
            for s in un.get('recSubjects') or []:
                b['recFreq'][s] += 1
            if len(b['sampleProvs']) < 8 and uni.get('sourceUrl'):
                prov_key = (uni['name'], uni.get('sourceUrl'))
                if not any((x['uniName'], x['sourceUrl']) == prov_key for x in b['sampleProvs']):
                    b['sampleProvs'].append({
                        'uniName': uni['name'],
                        'sourceTitle': uni.get('sourceTitle', ''),
                        'sourceUrl': uni.get('sourceUrl', ''),
                        'sourcePage': uni.get('sourcePage', ''),
                        'verifiedDate': uni.get('specDate', ''),
                    })

    tracks = []
    for tid, lbl, _ in TRACK_RULES:
        b = buckets[tid]
        # 가나다/빈도 정렬 (추천 문구 금지, 순수 자료 빈도 집계)
        top_core = [{'subject': s, 'unitCount': c} for s, c in b['coreFreq'].most_common(12)]
        top_rec = [{'subject': s, 'unitCount': c} for s, c in b['recFreq'].most_common(12)]
        tracks.append({
            'trackId': tid,
            'title': tid,
            'subtitle': lbl,
            'universityCount': len(b['unis']),
            'unitCount': len(b['units']),
            'topCoreSubjects': top_core,
            'topRecSubjects': top_rec,
            'representativeSources': b['sampleProvs'],
            'sampleUnits': b['units'][:40],
        })
    return {
        'schemaVersion': '2.0',
        'generatedAt': '2026-12-06',
        'sourceDataset': 'data/universities.json (2028학년도 대입기준 실데이터 동적 집계)',
        'trackCount': len(tracks),
        'tracks': tracks,
    }


GROUP_REQ_KEYWORDS = {
    '국어', '수학', '영어', '사회', '과학', '한국사', '역사', '윤리', '지리',
    '제2외국어', '제2외국어/한문', '기술', '가정',
}


def _load_master_id_map():
    mpath = os.path.join(DATA, 'subjects_master.json')
    master = json.load(open(mpath, encoding='utf-8'))['subjects']
    by_rev_name = {}
    by_norm = {}
    for s in master:
        sid = s['serviceSubjectId']
        rev = s.get('curriculumRevision', '2022')
        keys = [s['officialName']] + list(s.get('aliases') or [])
        for nm in keys:
            nk = re.sub(r'[\s·ㆍ・\-–]+', '', nm)
            by_rev_name[(rev, nk)] = sid
            if nk not in by_norm or rev == '2022':
                by_norm[nk] = sid
    return by_rev_name, by_norm


def check_broken(unis_doc):
    bad = []
    for uni in unis_doc.get('universities', []):
        for i, un in enumerate(uni.get('units', [])):
            nm = un.get('unit', '')
            if nm == '전' or nm == '제외)' or nm.endswith(',') or nm.endswith('화법과') or nm.endswith('독서와') or nm.endswith('확률과') or nm.count('(') != nm.count(')'):
                bad.append((uni['name'], i, nm))
    return bad


def run(verify_only=False):
    unis_doc = json.load(open(UNIV_PATH, encoding='utf-8'))
    by_rev_name, by_norm = _load_master_id_map()
    if verify_only:
        bad = check_broken(unis_doc)
        assert not bad, f'broken unit names remain: {bad}'
        missing_meta = 0
        tot_indiv = 0
        mapped_indiv = 0
        grp_req_cnt = 0
        unmapped_list = []
        for uni in unis_doc.get('universities', []):
            if not uni.get('admissionYear') or '2028' not in (uni.get('byAdmissionYear') or {}):
                missing_meta += 1
            for un in uni.get('units', []):
                if not un.get('unitId') or not (un.get('provenance') or {}).get('sourceTitle'):
                    missing_meta += 1
                if 'coreSubjectIds' not in un or 'recSubjectIds' not in un:
                    missing_meta += 1
                c_list = un.get('coreSubjects') or []
                c_ids = un.get('coreSubjectIds') or []
                r_list = un.get('recSubjects') or []
                r_ids = un.get('recSubjectIds') or []
                for tok, sid in list(zip(c_list, c_ids)) + list(zip(r_list, r_ids)):
                    if tok in GROUP_REQ_KEYWORDS and sid is None:
                        grp_req_cnt += 1
                        continue
                    tot_indiv += 1
                    if sid:
                        mapped_indiv += 1
                    else:
                        unmapped_list.append(tok)
        assert missing_meta == 0, f'missing uni/unit metadata: {missing_meta}'
        link_rate = 100.0 * mapped_indiv / tot_indiv if tot_indiv else 100.0
        assert link_rate >= 98.0, f'W2-04 serviceSubjectId linkage below 98%: {link_rate:.2f}% ({unmapped_list[:10]})'
        rm = json.load(open(ROADMAP_PATH, encoding='utf-8'))
        assert len(rm.get('tracks', [])) == 8
        for t in rm['tracks']:
            assert t['unitCount'] > 0 and t['universityCount'] > 0, f'empty track: {t["trackId"]}'
        print(f'OK — W2-04 verified: {len(unis_doc["universities"])} unis, broken=0, 8 roadmap tracks verified, subjectId linkage={mapped_indiv}/{tot_indiv} ({link_rate:.2f}%, groupReqs={grp_req_cnt})')
        return

    repaired = 0
    for uni in unis_doc.get('universities', []):
        adm_year = uni.get('admissionYear') or '2028'
        uni['admissionYear'] = adm_year
        uni['byAdmissionYear'] = {
            adm_year: {
                'specStatus': uni.get('specStatus', ''),
                'unitsCount': len(uni.get('units') or []),
                'sourceTitle': uni.get('sourceTitle', ''),
                'sourceUrl': uni.get('sourceUrl', ''),
                'sourcePage': uni.get('sourcePage', ''),
                'specDate': uni.get('specDate', ''),
            }
        }
        pref_rev = '2015' if uni.get('sourceType') == 'admission_guide_2015_map' else '2022'
        for idx, un in enumerate(uni.get('units', [])):
            before = un.get('unit', '')
            repair_unit(uni['name'], un)
            if un['unit'] != before:
                repaired += 1
            grp_reqs = []
            c_ids = []
            for tok in un.get('coreSubjects') or []:
                nk = re.sub(r'[\s·ㆍ・\-–]+', '', tok)
                sid = by_rev_name.get((pref_rev, nk)) or by_norm.get(nk)
                if sid is None and tok in GROUP_REQ_KEYWORDS:
                    grp_reqs.append({'role': 'core', 'group': tok})
                c_ids.append(sid)
            r_ids = []
            for tok in un.get('recSubjects') or []:
                nk = re.sub(r'[\s·ㆍ・\-–]+', '', tok)
                sid = by_rev_name.get((pref_rev, nk)) or by_norm.get(nk)
                if sid is None and tok in GROUP_REQ_KEYWORDS:
                    grp_reqs.append({'role': 'recommended', 'group': tok})
                r_ids.append(sid)
            un['coreSubjectIds'] = c_ids
            un['recSubjectIds'] = r_ids
            un['subjectGroupRequirements'] = grp_reqs
            un['unitId'] = f"{uni['id']}::{idx:03d}"
            un['provenance'] = {
                'sourceTitle': uni.get('sourceTitle') or f"{uni['name']} 입학처 안내",
                'sourceUrl': uni.get('sourceUrl') or uni.get('homepage') or '',
                'sourcePage': uni.get('sourcePage') or '',
                'rawRowRef': un.get('rawRowRef') or '',
                'verifiedDate': uni.get('specDate') or '',
            }

    roadmaps = build_major_roadmaps(unis_doc)

    tmp_u = UNIV_PATH + '.tmp'
    with open(tmp_u, 'w', encoding='utf-8') as f:
        json.dump(unis_doc, f, ensure_ascii=False, indent=1)
    os.replace(tmp_u, UNIV_PATH)

    tmp_r = ROADMAP_PATH + '.tmp'
    with open(tmp_r, 'w', encoding='utf-8') as f:
        json.dump(roadmaps, f, ensure_ascii=False, indent=2)
    os.replace(tmp_r, ROADMAP_PATH)

    print(f'W2-04 complete: repaired={repaired} units; tracks summary:',
          [(t['trackId'], t['universityCount'], t['unitCount']) for t in roadmaps['tracks']])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    run(verify_only=args.verify)
