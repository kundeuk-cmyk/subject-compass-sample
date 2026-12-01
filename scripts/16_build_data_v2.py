#!/usr/bin/env python3
"""Phase 2-A — 파싱 결과(build/schools_parsed_v2.json)를 사이트 데이터(data/*.json)로 만든다.

- 같은 학교가 두 이름으로 공시된 경우(예: '덕수고등학교' / '덕수고등학교(일반고)') 주소로 묶어 하나만 남긴다.
- 과목명은 ①표준 과목명 목록 ②2개 이상 학교에서 확인된 이름 ③표준 사전 수록 이름만 남긴다(OCR 잡음 제거).
- 학년·학기 귀속(`terms`)을 함께 저장한다.
"""
import json, os, re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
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
    '사회문화': '사회와문화', '생활과윤리': '현대사회와윤리',
    '한국지리': '한국지리탐구', '세계지리': '세계시민과지리', '동아시아사': '동아시아역사기행',
}

SUBJECT_LIKE = re.compile(r'^[가-힣A-Za-z0-9·ㆍ\s\.\-()（）ⅠⅡⅢ/]{2,26}$')

STOPWORDS = ('과목', '이상', '교과', '계열', '권장', '핵심', '제시', '선택', '이수', '포함', '관련',
             '전공', '진로', '적성', '고려', '위계', '수준', '평가', '활용', '해당', '없음', '제외',
             '학년', '학기', '시수', '수업', '운영', '편성', '계획', '활동', '일정', '프로그램',
             '안내', '명단', '부서', '협의회', '위원회', '교육청', '학교장', '담임', '상담')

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
사회과제 연구 역사로 탐구하는 현대 세계 여행지리 인문학과 윤리 윤리와 사상
제2외국어 물리학 화학 생명과학 지구과학 역학과 에너지 전자기와 양자 물질과 에너지 화학 반응의 세계
세포와 물질대사 생물의 유전 행성과 우주 지구시스템과학 과학사 생활과학탐구 기후변화와 환경생태
융합과학 탐구 과학과제 연구 데이터과학 과학의 역사와 문화 기후변화와 지속가능한 세계
운동과 건강 스포츠 생활 스포츠 과학 음악 감상과 비평 미술 감상과 비평 연극 무용
기술·가정 정보 인공지능 기초 소프트웨어와 생활 프로그래밍 로봇과 공학 진로와 직업 논리와 사고 논술
철학 교육의 이해 한문 일본어 중국어 프랑스어 독일어 스페인어 러시아어 아랍어 베트남어
일본어 회화 중국어 회화 일본어권 문화 중국어권 문화 독일어권 문화 프랑스어권 문화
스페인어권 문화 러시아어권 문화 한문 고전 기본수학1 기본수학2 기본영어1 기본영어2
국어 수학 영어 한국사 통합사회 통합과학 과학탐구실험 체육 기술·가정 정보 진로와 직업 실용국어 실용수학
언어와 매체 화법과 작문 독서 수학Ⅰ 수학Ⅱ 미적분 확률과 통계 영어Ⅰ 영어Ⅱ 영어 독해와 작문 영어 회화
영어권 문화 생활과 윤리 윤리와 사상 한국지리 세계지리 동아시아사 세계사 정치와 법 사회·문화
물리학Ⅰ 물리학Ⅱ 화학Ⅰ 화학Ⅱ 생명과학Ⅰ 생명과학Ⅱ 지구과학Ⅰ 지구과학Ⅱ 과학과제 연구 생활과 과학
운동과 건강 스포츠 생활 음악 연주 미술 창작 연극 기술·가정/정보 한문Ⅰ 한문Ⅱ 일본어Ⅰ 일본어Ⅱ
중국어Ⅰ 중국어Ⅱ 사회문제 탐구 현대사회와 윤리 인문학과 윤리'''.split()

CANON_KEYS = {key_of(n) for n in CANON}
CANON_DISPLAY = {key_of(n): n for n in CANON}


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


def main():
    schools = json.load(open(os.path.join(BUILD, 'schools_parsed_v2.json')))
    unis = json.load(open(os.path.join(BASE, 'out', 'universities_raw.json')))

    # 같은 학교가 이름만 달리해 두 번 올라온 경우만 정리한다(예: '덕수고등학교' / '덕수고등학교(일반고)').
    # 주소만 같은 형제 학교(세화고·세화여고 등)는 서로 다른 학교이므로 합치지 않는다.
    def bare(nm):
        return re.sub(r'\([^)]*\)', '', nm).strip()

    by_bare = {}
    for s in schools:
        by_bare.setdefault(bare(s['name']), []).append(s)
    keep, dropped_dup = [], 0
    for nm, group in by_bare.items():
        if len(group) == 1:
            keep.append(group[0])
            continue
        # 이름이 짧은(괄호 없는) 쪽을 남기되 과목이 더 많은 쪽을 우선한다
        best = max(group, key=lambda s: (len(s.get('subjects') or {}), 0 if '(' not in s['name'] else 1))
        keep.append(best)
        dropped_dup += len(group) - 1
    schools = keep

    # 학교 편제표에서 이미 확인된 이름 사전
    freq = Counter()
    for s in schools:
        for k in s['subjects']:
            freq[k] += 1

    def valid_name(nm):
        if not (2 <= len(nm) <= 20):
            return False
        if re.search(r'[\[\]()（）<>{},;:!?→↔~*"\'`]', nm):
            return False
        if re.search(r'(학기|선거|프로그램|학급|학생회|시수|수업|운영|편성|계획|활동|면담|안내|일정|평가|예방|교육청)', nm):
            return False
        if len(re.findall(r'\d', nm)) > 1:
            return False
        if nm.count(' ') > 2:
            return False
        if any(s in nm for s in ('학년', '학기', '부서', '위원')):
            return False
        if re.search(r'택\s*\d', nm):
            return False
        if any(w in nm for w in ('지도', '알아보기', '졸업', '학부모', '교사', '연수', '협의', '회의', '점검',
                                 '결과', '보고', '예시', '양식', '서식', '훈련', '캠페인', '축제', '행사',
                                 '체험', '견학', '수련', '봉사', '동아리', '특강', '간담회', '설명회', '입학식',
                                 '졸업식', '개학식', '종업식', '방학식', '시상', '표창', '선거', '투표', '오리엔테이션')):
            return False
        if nm.replace(' ', '') in ('과학', '국어군', '교과군', '교과영역'):
            return False
        return True

    official = {}
    try:
        prev = json.load(open(os.path.join(DATA, 'subjects.json')))
        for x in prev.get('subjects', []):
            official[key_of(x['name'])] = x['name']
    except Exception:
        pass

    def keep(k, nm):
        if not valid_name(nm):
            return False
        # 표준 과목명이거나, 2개 이상 학교에서 확인된 이름만 남긴다(한 학교에서만 잡힌 OCR 잡음 제거)
        return k in CANON_KEYS or freq.get(k, 0) >= 2

    out_schools = []
    status_count = Counter()
    kept, dropped = 0, 0
    for s in schools:
        subs, seen = [], set()
        for k, v in sorted(s['subjects'].items(), key=lambda kv: kv[1]['name']):
            nm = re.sub(r'\s+', ' ', v['name']).strip()
            kk = key_of(nm)
            if kk in CANON_DISPLAY:
                nm = CANON_DISPLAY[kk]
            if kk in seen or not keep(kk, nm):
                dropped += 1
                continue
            seen.add(kk)
            kept += 1
            subs.append({'name': nm, 'gua': gua(nm), 'grades': v.get('grades') or [],
                         'terms': v.get('terms') or [], 'conditional': bool(v.get('conditional'))})
        status = s['dataStatus']
        reason = s.get('reason', '')
        if status == 'verified' and len(subs) < 20:
            status = 'partial'
            reason = f'표준 과목명으로 확인된 과목이 {len(subs)}개뿐 — 편제표 일부만 인식' + ((' / ' + reason) if reason else '')
        if not subs and status != 'needs_manual':
            status = 'needs_manual'
            reason = '편제표 표 구조를 인식하지 못해 과목명을 확인하지 못함' + ((' / ' + reason) if reason else '')
        status_count[status] += 1
        out_schools.append({
            'id': s['shlIdfCd'], 'name': s['name'], 'area': s['area'], 'district': s['district'],
            'kind': s['kind'], 'subkind': s['subkind'], 'address': s['address'],
            'homepage': s.get('homepage', ''),
            'students': s.get('students') or {}, 'classes': s.get('classes') or {},
            'dataStatus': status, 'cohortYear': s.get('cohortYear') if status != 'needs_manual' else None,
            'parseFormat': s.get('parseFormat'), 'sourceFile': s.get('sourceFile'),
            'reason': reason, 'subjects': subs,
        })

    out_schools.sort(key=lambda r: (0 if r['area'] == '서울' else 1,
                                    0 if r['district'] == '특목·자사' else 1, r['district'], r['name']))
    districts = sorted({r['district'] for r in out_schools if r['area'] == '서울' and r['district'] != '특목·자사'})
    ocr_fixed = sum(1 for r in out_schools if r.get('parseFormat') in ('pdf-ocr', 'hwp-image') and r['dataStatus'] != 'needs_manual')

    meta = {
        'generatedAt': '2026-12-01',
        'source': '학교알리미 정보공시 2-가(학교교육과정 편성·운영 및 평가에 관한 사항) · 3-가-1(학교 현황) 2026년 공시',
        'cohortNote': '2028학년도 대입 대상 = 2025학년도 고등학교 입학생(2022 개정 교육과정)',
        'statusCount': dict(status_count),
        'total': len(out_schools),
        'areaCount': dict(Counter(r['area'] for r in out_schools)),
        'districts': districts,
        'ocrResolved': ocr_fixed,
        'duplicateMerged': dropped_dup,
        'subjectKept': kept,
        'subjectDropped': dropped,
    }
    json.dump({'meta': meta, 'schools': out_schools}, open(os.path.join(DATA, 'schools.json'), 'w'),
              ensure_ascii=False, indent=1)

    # --- 대학은 scripts/09_build_universities_v2.py 가 data/schools.json 을 기준으로 다시 만든다 ---
    uni_doc = json.load(open(os.path.join(DATA, 'universities.json')))
    out_unis = uni_doc.get('universities', [])

    # --- 과목 사전 ---
    subj = {}
    for s in out_schools:
        for x in s['subjects']:
            k = key_of(x['name'])
            subj.setdefault(k, {'name': x['name'], 'gua': gua(x['name']), 'schools': 0})
            subj[k]['schools'] += 1
    for u in out_unis:
        for x in u['units']:
            for t in x['coreSubjects'] + x['recSubjects']:
                k = key_of(t)
                subj.setdefault(k, {'name': t, 'gua': gua(t), 'schools': 0, 'unisOnly': True})
    json.dump({'count': len(subj), 'aliases': ALIASES,
               'subjects': sorted(subj.values(), key=lambda x: x['name'])},
              open(os.path.join(DATA, 'subjects.json'), 'w'), ensure_ascii=False, indent=1)

    print('학교', len(out_schools), dict(status_count), '중복 정리', dropped_dup)
    print('자치구', len(districts), 'OCR 구제', ocr_fixed)
    print('과목 유지', kept, '제외', dropped, '사전', len(subj))
    print('대학', len(out_unis), '모집단위', sum(len(u['units']) for u in out_unis))


if __name__ == '__main__':
    main()
