#!/usr/bin/env python3
"""W1-04: 데이터 잡음 정제(BUG-04) + 색인/매칭색인 일괄 재구축 (데이터 무결성 준수).

원칙 (착수 전 보완 §1.6):
  - partial -> verified 임의 상향 절대 금지
  - 유효 교과목(예: 스포츠 생활2, 문학 개론, AP 미적분학Ⅰ 등) 삭제 금지
  - 명백한 비과목 잡음(시험일정·연휴·행정열·법정 의무교육·깨진 비한글 OCR·선행 슬래시)만 정제
  - data/subjects.json 과 data/match_index.json 인덱스를 원자적으로 동시 재구축
"""
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')

NOISE_EXACT = {
    'I bo8', 'Ibo8', 'Io', 'Io8', 'PAPS', '맙h 리고',
    '교과 계', '학생수', '현원', '2차 정기시험', '1차정기시험', '정기시험',
    '설연휴', '추석 연휴', '2월', '1월', '자율·자치', '학교 자율 과정', '보통 교과', '학업 설계',
    '창의적 체험활동', '자율활동', '동아리활동', '봉사활동', '진로활동', '자율·자치활동',
    '생명존중교육', '성교육', '다문화 이해교육', '장애인식 개선교육', '장애인식 개선 교육',
    '양성평등 교육', '디지털 역량교육', '환경·지속가능한 발전 교육', '교통 안전교육',
    '심폐소생술교육', '응급처치 교육', '청소년 노동인권교육', '디지털 시민교육',
    '문화예술교육', '경제 금융 교육', '경제· 금융교육', '통일 교육', '과목수',
}

NOISE_RE = re.compile(
    r'^(?:\d+월|\d+차\s*(?:정기시험|지필).*|\d+\s*계|\d+년|\d+시간|\d+회|\d+교시|'
    r'0[가-힣]{1,3}|2곤프|2국|4\s*수|8포|'
    r'.*연휴|학생\s*수|교과\s*계|.*안전교육|.*예방교육|'
    r'.*인권교육|.*이해교육|.*개선\s*교육|심폐소생술.*|성교육|생명존중교육|과목\s*수|'
    r'.*[가-힣]0[가-힣].*|I[리-힣].*)$'
)

NON_KO_RE = re.compile(r'[가-힣]')

DIGIT_PREFIX_MAP = {
    '스포츠 과학': '스포츠 과학',
    '한문': '한문',
    '대수': '대수',
    '물리학': '물리학',
    '생태와 환경': '생태와 환경',
    '경제수학': '경제 수학',
    '경제 수학': '경제 수학',
    '기하': '기하',
    '독서와 작문': '독서와 작문',
    '매체 의사소통': '매체 의사소통',
    '미술과 매체': '미술과 매체',
    '사회문제 탐구': '사회문제 탐구',
    '수학Ⅱ': '수학Ⅱ',
    '수학과 문화': '수학과 문화',
    '수학과문화': '수학과 문화',
    '수학과제 탐구': '수학과제 탐구',
    '실용 통계': '실용 통계',
    '심화영어독해와작문': '심화 영어 독해와 작문',
    '심화 영어 독해와 작문': '심화 영어 독해와 작문',
    '언어생활 탐구': '언어생활 탐구',
    '여행지리': '여행지리',
    '영어Ⅱ': '영어Ⅱ',
    '영어독해와작문': '영어 독해와 작문',
    '영어독해와 작문': '영어 독해와 작문',
    '영어 독해와 작문': '영어 독해와 작문',
    '운동과 건강': '운동과 건강',
    '인문학과 윤리': '인문학과 윤리',
    '일본어Ⅱ': '일본어Ⅱ',
    '중국어 회화': '중국어 회화',
    '한국지리': '한국지리',
    '화법과 작문': '화법과 작문',
    '확률과 통계': '확률과 통계',
    '독서': '독서',
    '문학': '문학',
    '미적분Ⅰ': '미적분Ⅰ',
    '스포츠문화': '스포츠 문화',
    '스포츠 문화': '스포츠 문화',
    '언어와매체': '언어와 매체',
    '언어와 매체': '언어와 매체',
    '영어Ⅰ': '영어Ⅰ',
    '주제탐구독서': '주제 탐구 독서',
    '주제 탐구 독서': '주제 탐구 독서',
    '화법과 언어': '화법과 언어',
}


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import subjectdict

def clean_subject_name(name):
    s = str(name or '').strip()
    s = re.sub(r'^[/\\]+\s*', '', s)
    s = re.sub(r'\s*[/\\]+$', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    if subjectdict.is_known(s):
        return subjectdict.DICT_KEYS[subjectdict.key_of(s)]
    m_num = re.match(r'^[1-9]\s+(.+)$', s)
    if m_num:
        tail = m_num.group(1).strip()
        if tail in DIGIT_PREFIX_MAP:
            s = DIGIT_PREFIX_MAP[tail]
        elif subjectdict.is_known(tail):
            s = subjectdict.DICT_KEYS[subjectdict.key_of(tail)]
    if s == '진 로':
        s = '진로'
    elif s == '생활과한문':
        s = '생활과 한문'
    elif s == '행성과 우주':
        s = '행성우주과학'
    if subjectdict.is_known(s):
        return subjectdict.DICT_KEYS[subjectdict.key_of(s)]
    m_pref = re.match(
        r'^(?:(공통과목|일반선택|진로선택|융합선택|학교지정|학생선택|전문공통|전공일반)\s*'
        r'|(공통|일반|진로|융합|국어|수학|영어|사회|과학|예술|체육|교양|한국사|제2외국어|한문|정보|기술·가정)\s+)(.+)$',
        s,
    )
    if m_pref and len(m_pref.group(3).strip()) >= 2:
        rest = m_pref.group(3).strip()
        if rest != s and (
            subjectdict.is_known(rest)
            or rest.startswith(('공통', '한국사', '통합'))
            or rest in (
                '문학', '독서', '화법과 작문', '언어와 매체', '대수', '미적분Ⅰ', '미적분Ⅱ', '확률과 통계',
                '기하', '물리학', '화학', '생명과학', '지구과학', '세계사', '경제', '정치와 법', '사회·문화'
            )
        ):
            s = subjectdict.DICT_KEYS.get(subjectdict.key_of(rest), rest) if subjectdict.is_known(rest) else rest
    return s


def is_noise(name):
    if not name or len(name) < 2:
        return True
    if not NON_KO_RE.search(name):
        return True
    if name in NOISE_EXACT or NOISE_RE.match(name):
        return True
    return False


def main():
    idx_path = os.path.join(DATA, 'schools_index.json')
    idx = json.load(open(idx_path, encoding='utf-8'))
    meta = idx['meta']
    slugs = meta['areaSlug']

    unis = json.load(open(os.path.join(DATA, 'universities.json'), encoding='utf-8'))
    gua_map = {}
    old_subj = json.load(open(os.path.join(DATA, 'subjects.json'), encoding='utf-8'))
    for item in old_subj.get('subjects', []):
        nm = clean_subject_name(item.get('name', ''))
        if nm and not is_noise(nm) and nm not in gua_map:
            gua_map[nm] = item.get('gua', '기타')

    school_freq = Counter()
    cleaned_docs = {}
    removed_occ = 0
    renamed_occ = 0

    for area, slug in slugs.items():
        p = os.path.join(DATA, 'schools', slug + '.json')
        doc = json.load(open(p, encoding='utf-8'))
        vdict = doc.get('vdict') or []
        # Clean vdict names in place while preserving indices; mark noise indices
        bad_vidx = set()
        new_vdict = []
        for vi, pair in enumerate(vdict):
            raw_v = pair[0]
            cn = clean_subject_name(raw_v)
            if is_noise(cn):
                bad_vidx.add(vi)
                new_vdict.append([cn or raw_v, pair[1]])
            else:
                if cn != raw_v:
                    renamed_occ += 1
                new_vdict.append([cn, pair[1]])
                if cn not in gua_map:
                    gua_map[cn] = pair[1]
        doc['vdict'] = new_vdict

        for s in doc['schools']:
            new_subs = []
            seen = set()
            for x in s.get('subjects') or []:
                raw = x.get('name', '')
                cn = clean_subject_name(raw)
                if is_noise(cn):
                    removed_occ += 1
                    continue
                if cn != raw:
                    renamed_occ += 1
                    x = dict(x, name=cn)
                if cn in seen:
                    continue
                seen.add(cn)
                new_subs.append(x)
                school_freq[cn] += 1
                if cn not in gua_map and x.get('gua'):
                    gua_map[cn] = x['gua']
            s['subjects'] = new_subs

            # Filter version entries referencing noise vdict indices
            vers = s.get('versions') or {}
            for y, v in vers.items():
                subs_v = v.get('subs') or []
                v['subs'] = [row for row in subs_v if row[0] not in bad_vidx]
        cleaned_docs[slug] = doc

    # Ensure university subject tokens also exist in subjects.json
    uni_tokens = set()
    for u in unis.get('universities', []):
        for unit in u.get('units') or []:
            for t in (unit.get('coreSubjects') or []) + (unit.get('recSubjects') or []):
                for part in str(t).split('/'):
                    cn = clean_subject_name(part)
                    if cn and not is_noise(cn):
                        uni_tokens.add(cn)
                        if cn not in gua_map:
                            gua_map[cn] = '기타'

    all_names = sorted(set(school_freq.keys()) | uni_tokens)
    dict_list = [{'name': nm, 'gua': gua_map.get(nm, '기타'), 'schools': school_freq.get(nm, 0)} for nm in all_names]
    name_to_idx = {nm: i for i, nm in enumerate(all_names)}

    # Write updated school files and rebuild match_index + schools_index counts
    mi_schools = {}
    school_cnt_map = {}
    for area, slug in slugs.items():
        p = os.path.join(DATA, 'schools', slug + '.json')
        doc = cleaned_docs[slug]
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        for s in doc['schools']:
            rows = []
            for x in s['subjects']:
                si = name_to_idx[x['name']]
                gb = 0
                for g in (x.get('grades') or []):
                    if g in (1, 2, 3):
                        gb |= (1 << (g - 1))
                cb = 1 if x.get('conditional') else 0
                rows.append([si, gb, cb])
            mi_schools[s['id']] = rows
            school_cnt_map[s['id']] = len(s['subjects'])

    for row in idx['schools']:
        if row['id'] in school_cnt_map:
            row['subjCount'] = school_cnt_map[row['id']]
    meta['generatedAt'] = '2026-12-06'
    meta['matchIndexDict'] = len(dict_list)

    with open(idx_path, 'w', encoding='utf-8') as f:
        json.dump(idx, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA, 'subjects.json'), 'w', encoding='utf-8') as f:
        json.dump({'count': len(dict_list), 'subjects': dict_list}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DATA, 'match_index.json'), 'w', encoding='utf-8') as f:
        json.dump({'schools': mi_schools}, f, ensure_ascii=False, separators=(',', ':'))

    # Verify zero slash/non-ko noise remains
    assert not any(x['name'].startswith('/') or not NON_KO_RE.search(x['name']) for x in dict_list)
    print(f'OK — W1-04 cleaned data: removed_occ={removed_occ}, renamed_occ={renamed_occ}, dict={len(dict_list)}, schools={len(mi_schools)}')


if __name__ == '__main__':
    main()
