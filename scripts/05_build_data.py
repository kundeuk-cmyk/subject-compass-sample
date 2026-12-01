#!/usr/bin/env python3
"""학교·대학 파싱 결과를 사이트가 읽을 data/*.json 으로 정리한다."""
import json, os, re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'build')
REPO = os.path.dirname(os.path.abspath(__file__)) + '/..'
DATA = os.path.join(REPO, 'data')
os.makedirs(DATA, exist_ok=True)

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5'}


def key_of(s):
    k = re.sub(r'\s+', '', s or '')
    for a, b in ROMAN.items():
        k = k.replace(a, b)
    return k.replace('·', '').replace('ㆍ', '').replace('(', '（').replace('（', '(')


ALIASES = {
    '물리학1': '물리학', '물리학2': '물리학', '화학1': '화학', '화학2': '화학',
    '생명과학1': '생명과학', '생명과학2': '생명과학', '지구과학1': '지구과학', '지구과학2': '지구과학',
    '과학탐구실험': '과학탐구실험1',
    '음악': '음악', '미술': '미술',
}

SUBJECT_LIKE = re.compile(r'^[가-힣A-Za-z0-9·ㆍ\s\.\-()（）ⅠⅡⅢ/]{2,26}$')

STOPWORDS = ('과목', '이상', '교과', '계열', '권장', '핵심', '제시', '선택', '이수', '포함', '관련',
             '전공', '진로', '적성', '고려', '위계', '수준', '평가', '활용', '해당', '없음', '제외')


def subjects_from_text(txt):
    if not txt:
        return []
    t = txt.replace('\n', ' ')
    t = re.sub(r'[\[\(（][^\]\)）]*[\]\)）]', ' ', t)
    t = re.sub(r'(또는|및|그리고|중\s*\d+과목)', ',', t)
    parts = re.split(r'[,·ㆍ;]', t)
    out = []
    for p in parts:
        p = p.strip(' .-*·')
        if not p or len(p) < 2 or len(p) > 26:
            continue
        if not SUBJECT_LIKE.match(p):
            continue
        if any(s in p for s in STOPWORDS):
            continue
        if re.fullmatch(r'[\d\s]+', p):
            continue
        out.append(re.sub(r'\s+', ' ', p))
    seen, uniq = set(), []
    for p in out:
        k = key_of(p)
        if k in seen:
            continue
        seen.add(k)
        uniq.append(p)
    return uniq


GA = {'국어': ['국어', '문학', '독서', '화법', '작문', '매체', '언어', '토론', '논술', '고전', '문예', '한국어'],
      '수학': ['수학', '대수', '미적분', '기하', '확률', '통계', '해석', '정수론', '함수', '이산', '선형대수', '미분'],
      '영어': ['영어', '영미', '영문'],
      '사회': ['사회', '역사', '지리', '윤리', '경제', '정치', '법', '문화', '세계사', '시민', '철학', '종교', '국제', '도시', '금융', '민주'],
      '과학': ['과학', '물리', '화학', '생명', '지구', '역학', '에너지', '물질', '세포', '유전', '우주', '환경', '기후', '생태'],
      '체육·예술': ['체육', '운동', '스포츠', '음악', '미술', '연극', '무용', '사진', '영화', '감상'],
      '기술·가정/정보/교양': ['정보', '기술', '가정', '한문', '교양', '진로', '언어생활', '실용', '논리']}


def gua(name):
    for g, kws in GA.items():
        if any(k in name for k in kws):
            return g
    return '기타'


CANON = '''공통국어1 공통국어2 공통수학1 공통수학2 공통영어1 공통영어2 한국사1 한국사2 통합사회1 통합사회2
통합과학1 통합과학2 과학탐구실험1 과학탐구실험2 체육1 체육2 음악 미술
화법과 언어 독서와 작문 문학 주제 탐구 독서 문학과 영화 직무 의사소통 독서 토론과 글쓰기 매체 의사소통
언어생활 탐구 생활 한국어 학습 한국어 대수 미적분Ⅰ 확률과 통계 미적분Ⅱ 기하 인공지능 수학 실용 수학
수학과 문화 수학과제 탐구 경제 수학 직무 수학 영어Ⅰ 영어Ⅱ 영어 독해와 작문 진로 영어 영미 문학 읽기
영어 발표와 토론 심화 영어 심화 영어 회화 심화 영어 독해와 작문 미디어 영어 세계 문화와 영어 실용 영어 영어권 문화
세계시민과 지리 세계사 사회와 문화 현대사회와 윤리 한국지리 탐구 도시의 미래 탐구 동아시아 역사 기행
비교 문화 사회문제 탐구 금융과 경제생활 법과 사회 정치 경제 국제 관계의 이해 국제 경제 국제 정치
사회과제 연구 역사로 탐구하는 현대 세계 여행지리 인문학과 윤리 윤리와 사상 사회·문화
제2외국어 물리학 화학 생명과학 지구과학 역학과 에너지 전자기와 양자 물질과 에너지 화학 반응의 세계
세포와 물질대사 생물의 유전 행성과 우주 지구시스템과학 과학사 생활과학탐구 기후변화와 환경생태
융합과학 탐구 과학과제 연구 데이터과학 과학의 역사와 문화 기후변화와 지속가능한 세계
운동과 건강 스포츠 생활 스포츠 과학 음악 감상과 비평 미술 감상과 비평 연극 무용
기술·가정 정보 인공지능 기초 소프트웨어와 생활 프로그래밍 로봇과 공학 진로와 직업 논리와 사고 논술
철학 교육의 이해 한문 일본어 중국어 프랑스어 독일어 스페인어 러시아어 아랍어 베트남어
일본어 회화 중국어 회화 일본어권 문화 중국어권 문화 독일어권 문화 프랑스어권 문화
스페인어권 문화 러시아어권 문화 한문 고전'''.split()

CANON_KEYS = {key_of(n) for n in CANON}


def main():
    schools = json.load(open(os.path.join(OUT, 'schools_parsed.json')))
    unis = json.load(open(os.path.join(OUT, 'universities_raw.json')))

    # 편제표 과목명 정제: 2개 이상 학교에서 등장했거나 표준 과목명 목록에 있는 이름만 남긴다
    freq = Counter()
    for s in schools:
        for v in s['subjects'].values():
            freq[key_of(v['name'])] += 1

    def valid_name(nm):
        if not (2 <= len(nm) <= 20):
            return False
        if re.search(r'[\[\]()（）<>{},;:!?→↔~]', nm):
            return False
        if re.search(r'(학기|선거|프로그램|학급|학생회|시수|수업|운영|편성|계획|활동|면담|안내|일정)', nm):
            return False
        if len(re.findall(r'\d', nm)) > 1:
            return False
        if nm.count(' ') > 2:
            return False
        return True

    def keep(key):
        return (freq.get(key, 0) >= 2 or key in CANON_KEYS) and valid_name(
            next((v['name'] for s in schools for k, v in s['subjects'].items() if k == key), ''))

    # --- 학교 ---
    out_schools = []
    status_count = Counter()
    dropped = Counter()
    for s in schools:
        subs = []
        for k, v in sorted(s['subjects'].items(), key=lambda kv: kv[1]['name']):
            if not keep(k):
                dropped['school'] += 1
                continue
            subs.append({
                'name': v['name'],
                'gua': gua(v['name']),
                'grades': v.get('grades') or [],
                'conditional': bool(v.get('conditional')),
            })
        st = s['dataStatus']
        status_count[st] += 1
        out_schools.append({
            'id': s['shlIdfCd'],
            'name': s['name'],
            'area': s['area'],
            'district': s['district'],
            'kind': s['kind'],
            'subkind': s['subkind'],
            'address': s['address'],
            'homepage': s.get('homepage', ''),
            'students': s.get('students') or {},
            'classes': s.get('classes') or {},
            'dataStatus': st,
            'cohortYear': s.get('cohortYear'),
            'parseFormat': s.get('parseFormat'),
            'sourceFile': s.get('sourceFile'),
            'reason': s.get('reason', ''),
            'subjects': subs,
        })

    meta = {
        'generatedAt': '2026-12-01',
        'source': '학교알리미 정보공시 2-가(학교교육과정 편성·운영 및 평가에 관한 사항) · 3-가-1(학교 현황) 2026년 공시',
        'cohortNote': '2028학년도 대입 대상 = 2025학년도 고등학교 입학생(2022 개정 교육과정 적용 2년차)',
        'statusCount': dict(status_count),
        'total': len(out_schools),
    }
    json.dump({'meta': meta, 'schools': out_schools},
              open(os.path.join(DATA, 'schools.json'), 'w'), ensure_ascii=False, indent=1)

    # --- 대학 ---
    # 과목 사전: 학교 편제 + 자료집 문구에서 모은 이름
    catalog = set()
    for s in schools:
        for v in s['subjects'].values():
            catalog.add(key_of(v['name']))

    out_unis = []
    dropped_tokens = Counter()
    for u in unis:
        units = []
        for x in u['units']:
            core = [t for t in subjects_from_text(x['core']) if keep(key_of(t))]
            rec = [t for t in subjects_from_text(x['recommended']) if keep(key_of(t))]
            if not core and not rec:
                continue
            units.append({'unit': re.sub(r'\s*\n\s*', ' ', x['unit']).strip(),
                          'core': re.sub(r'\s*\n\s*', ' ', x['core']).strip(),
                          'recommended': re.sub(r'\s*\n\s*', ' ', x['recommended']).strip(),
                          'note': re.sub(r'\s*\n\s*', ' ', x['note']).strip(),
                          'coreSubjects': core, 'recSubjects': rec})
        out_unis.append({'name': u['name'], 'short': u['short'], 'city': u['city'], 'region': u['region'],
                         'page': u.get('page_from'), 'units': units})

    # 자료집에 이름만 있고 권장과목 표가 없는 대학을 목록에 남긴다(선택 시 안내)
    def stub(name, short, city, status, note):
        return {'name': name, 'short': short, 'city': city, 'region': '', 'page': None,
                'units': [], 'status': status, 'note': note}

    for nm in ['건양대학교', '삼육대학교', '상지대학교', '서강대학교', '성균관대학교', '위덕대학교', '한성대학교']:
        out_unis.append(stub(nm, nm.replace('대학교', '대'), '기타', 'unspecified',
                             '2028학년도 모집단위별 권장 이수과목 미지정 대학입니다(자료집 기준).'))
    for nm in ['광신대학교', '광주대학교', '동명대학교', '수원대학교', '창신대학교', '호남대학교']:
        out_unis.append(stub(nm, nm.replace('대학교', '대'), '기타', 'not_parsed',
                             '자료집 표지 목록에는 있으나 상세 표가 수록되지 않아 자동 파싱하지 못했습니다.'))
    out_unis.sort(key=lambda x: (0 if x['city'] == '서울' else 1, x['name']))

    uni_meta = {
        'generatedAt': '2026-12-01',
        'source': '한국대학교육협의회 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」 (대입정보포털 어디가 2025.9.30. 탑재분)',
        'parsed': len(out_unis),
        'unspecified': ['건양대학교', '삼육대학교', '상지대학교', '서강대학교', '성균관대학교', '위덕대학교', '한성대학교'],
        'excluded': ['가야대학교', '감리교신학대학교', '강서대학교', '대전가톨릭대학교', '동양대학교', '부산장신대학교',
                     '송원대학교', '수원대학교', '아신대학교', '인천가톨릭대학교', '제주국제대학교', '화성의과학대학교'],
        'notParsed': ['광신대학교', '광주대학교', '동명대학교', '수원대학교', '창신대학교', '호남대학교'],
        'note': '자료집 표지 목록에는 50개 대학이 실려 있으나, 상세 표가 수록된 45개 대학을 파싱했다. 미지정 7개 대학과 학생부종합전형 미실시 12개 대학은 권장과목이 없다.',
    }
    json.dump({'meta': uni_meta, 'universities': out_unis},
              open(os.path.join(DATA, 'universities.json'), 'w'), ensure_ascii=False, indent=1)

    # --- 과목 사전(참고용) ---
    subj = {}
    for s in schools:
        for v in s['subjects'].values():
            k = key_of(v['name'])
            subj.setdefault(k, {'name': v['name'], 'gua': gua(v['name']), 'schools': 0})
            subj[k]['schools'] += 1
    for u in out_unis:
        for x in u['units']:
            for t in x['coreSubjects'] + x['recSubjects']:
                k = key_of(t)
                subj.setdefault(k, {'name': t, 'gua': gua(t), 'schools': 0, 'unisOnly': True})
    json.dump({'count': len(subj), 'subjects': sorted(subj.values(), key=lambda x: x['name'])},
              open(os.path.join(DATA, 'subjects.json'), 'w'), ensure_ascii=False, indent=1)

    print('학교', len(out_schools), dict(status_count))
    print('대학', len(out_unis), '모집단위', sum(len(u['units']) for u in out_unis),
          '과목 있는 모집단위', sum(1 for u in out_unis for x in u['units']))
    print('과목 사전', len(subj), '학교 과목 제외', dropped['school'])
    print('과목 0개 대학:', [u['name'] for u in out_unis if not u['units']])


if __name__ == '__main__':
    main()
