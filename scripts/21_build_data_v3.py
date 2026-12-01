#!/usr/bin/env python3
"""Phase 3 — 파싱 결과( jsonl 또는 json )를 사이트 데이터(data/schools.json)로 만든다.

16_build_data_v2.py 의 규칙(중복 학교 정리·표준 과목명 필터·학년/학기 귀속 유지)을 그대로 쓰고,
Phase 3에서 늘어난 것만 더한다.
  - 지역(area)별 시·군·구 목록을 meta.districtGroups 로 내보낸다(UI 지역 필터).
  - 과목별 학점(credit)과 택1 그룹(group)을 남긴다(없으면 비운다 — 시뮬레이터는 4학점 가정으로 되돌아간다).
"""
import glob, json, os, re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
os.makedirs(DATA, exist_ok=True)

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5'}
AREA_ORDER = {'서울': 0, '인천': 1, '경기': 2}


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
    if any(w in nm for w in ('개별 학생 선택', '학생 선택', '선택군', '택1', '택 1', '교과목')):
        return False
    return True


def load_parsed():
    """jsonl 조각들을 학교 ID 로 합친다(가장 좋은 결과 유지)."""
    best = {}
    files = sorted(glob.glob(os.path.join(BUILD, 'parse_v3_*.jsonl')))
    target = os.path.join(BUILD, 'schools_parsed_v3.json')
    if not files and os.path.exists(target):
        return json.load(open(target))
    # 상태 → 과목 수 → 입학생 연도 확인 여부 순으로 나은 결과를 남긴다
    rank = lambda r: (1 if r.get('dataStatus') == 'verified' else 0,
                      len(r.get('subjects') or {}),
                      1 if r.get('cohortYear') else 0)
    for f in files:
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            k = r['shlIdfCd']
            if k not in best or rank(r) > rank(best[k]):
                best[k] = r
    out = list(best.values())
    json.dump(out, open(target, 'w'), ensure_ascii=False, indent=1)
    return out


def main():
    schools = load_parsed()
    base = {s['shlIdfCd']: s for s in json.load(open(os.path.join(BUILD, 'schools_base_v3.json')))}

    # 이름만 달리해 두 번 올라온 학교는 하나로
    def bare(nm):
        return re.sub(r'\([^)]*\)', '', nm).strip()

    # 이름이 같아도 지역이 다르면 다른 학교다(예: 서울 성남고 / 경기 성남고)
    by_bare = {}
    for s in schools:
        by_bare.setdefault((bare(s['name']), s['area'], s['district']), []).append(s)
    keep, dropped_dup = [], 0
    for nm, group in by_bare.items():
        if len(group) == 1:
            keep.append(group[0])
            continue
        pick = max(group, key=lambda s: (len(s.get('subjects') or {}), 0 if '(' not in s['name'] else 1))
        keep.append(pick)
        dropped_dup += len(group) - 1
    schools = keep

    freq = Counter()
    for s in schools:
        for k in s['subjects']:
            freq[k] += 1

    def keep_subject(k, nm):
        if not valid_name(nm):
            return False
        return k in CANON_KEYS or freq.get(k, 0) >= 2

    official = {}
    try:
        prev = json.load(open(os.path.join(DATA, 'subjects.json')))
        for x in prev.get('subjects', []):
            official[key_of(x['name'])] = x['name']
    except Exception:
        pass

    out_schools, status_count = [], Counter()
    kept = dropped = 0
    with_credit = with_group = 0
    for s in schools:
        subs, seen = [], set()
        for k, v in sorted(s['subjects'].items(), key=lambda kv: kv[1]['name']):
            nm = re.sub(r'^[\s★☆※○●◎◇◆*·\-–]+', '', v['name'])
            nm = re.sub(r'[\s★☆※○●◎◇◆*·\-–]+$', '', nm)
            nm = re.sub(r'\s+', ' ', nm).strip()
            kk = key_of(nm)
            if kk in CANON_DISPLAY:
                nm = CANON_DISPLAY[kk]
            if kk in seen or not keep_subject(kk, nm):
                dropped += 1
                continue
            seen.add(kk)
            kept += 1
            item = {'name': nm, 'gua': gua(nm), 'grades': v.get('grades') or [],
                    'terms': v.get('terms') or [], 'conditional': bool(v.get('conditional'))}
            cr = v.get('credit')
            if isinstance(cr, (int, float)) and 0 < cr <= 12:
                item['credit'] = int(cr) if float(cr).is_integer() else float(cr)
                with_credit += 1
            # 택1 그룹은 한 학기에 놓이는 선택지 묶음이다. 여러 학기에 걸친 과목에
            # 남아 있는 그룹 표시는 병합 과정의 잔재이므로 쓰지 않는다.
            if v.get('group') and len(item['terms']) == 1:
                item['group'] = v['group']
                with_group += 1
            subs.append(item)
        status = s['dataStatus']
        reason = s.get('reason', '')
        if status != 'needs_manual' and len(subs) < 5:
            # 과목이 5개 미만이면 사실상 편제표를 읽지 못한 것이다 — '부분 확인'으로 부풀리지 않는다
            status = 'needs_manual'
            reason = (f'편제표에서 과목명을 5개 이상 확인하지 못함(확인 {len(subs)}개)'
                      + ((' / ' + reason) if reason else ''))
        if status == 'verified' and len(subs) < 20:
            status = 'partial'
            reason = f'표준 과목명으로 확인된 과목이 {len(subs)}개뿐 — 편제표 일부만 인식' + ((' / ' + reason) if reason else '')
        if not subs and status != 'needs_manual':
            status = 'needs_manual'
            reason = '편제표 표 구조를 인식하지 못해 과목명을 확인하지 못함' + ((' / ' + reason) if reason else '')
        if status == 'partial' and not reason:
            reason = '편제표는 찾았으나 입학생 연도·학기 정보를 확인하지 못함'
        status_count[status] += 1
        b = base.get(s['shlIdfCd'], {})
        out_schools.append({
            'id': s['shlIdfCd'], 'name': s['name'],
            'area': b.get('area', s['area']), 'district': b.get('district', s['district']),
            'kind': b.get('kind', s['kind']), 'subkind': b.get('subkind', s['subkind']),
            'address': s['address'],
            'homepage': s.get('homepage', b.get('homepage', '')),
            'students': s.get('students') or {}, 'classes': s.get('classes') or {},
            'dataStatus': status, 'cohortYear': s.get('cohortYear') if status != 'needs_manual' else None,
            'parseFormat': s.get('parseFormat'), 'sourceFile': s.get('sourceFile'),
            'reason': reason, 'subjects': subs,
        })

    out_schools.sort(key=lambda r: (AREA_ORDER.get(r['area'], 9),
                                    0 if r['district'] == '특목·자사' else 1, r['district'], r['name']))
    district_groups = {}
    for area in ('서울', '인천', '경기'):
        ds = sorted({r['district'] for r in out_schools if r['area'] == area and r['district'] != '특목·자사'},
                    key=lambda x: (0 if x.endswith('구') and area == '서울' else 1, x))
        district_groups[area] = ds

    ocr_fixed = sum(1 for r in out_schools if r.get('parseFormat') in ('pdf-ocr', 'hwp-image', 'pdf-ocr-grid')
                    and r['dataStatus'] != 'needs_manual')
    meta = {
        'generatedAt': '2026-12-01',
        'phase': 'Phase 3 — 수도권 확장',
        'source': '학교알리미 정보공시 2-가(학교교육과정 편성·운영 및 평가에 관한 사항) · 3-가-1(학교 현황) 2026년 공시',
        'cohortNote': '2028학년도 대입 대상 = 2025학년도 고등학교 입학생(2022 개정 교육과정)',
        'statusCount': dict(status_count),
        'total': len(out_schools),
        'areaCount': dict(Counter(r['area'] for r in out_schools)),
        'districts': sorted({r['district'] for r in out_schools}),
        'districtGroups': district_groups,
        'ocrResolved': ocr_fixed,
        'duplicateMerged': dropped_dup,
        'subjectKept': kept,
        'subjectDropped': dropped,
        'subjectsWithCredit': with_credit,
        'subjectsWithGroup': with_group,
    }
    # 750개교 · 과목 4만여 건이라 파일이 커진다 — 정적 배포 크기를 줄이려 들여쓰기 없이 쓴다
    with open(os.path.join(DATA, 'schools.json'), 'w', encoding='utf-8') as f:
        json.dump({'meta': meta, 'schools': out_schools}, f, ensure_ascii=False,
                  separators=(',', ':'))

    # 과목 사전 갱신(대학 전용 항목은 유지)
    subj = {}
    for s in out_schools:
        for x in s['subjects']:
            k = key_of(x['name'])
            subj.setdefault(k, {'name': x['name'], 'gua': gua(x['name']), 'schools': 0})
            subj[k]['schools'] += 1
    try:
        uni_doc = json.load(open(os.path.join(DATA, 'universities.json')))
    except Exception:
        uni_doc = {'universities': []}
    for u in uni_doc.get('universities', []):
        for x in u['units']:
            for t in x.get('coreSubjects', []) + x.get('recSubjects', []):
                k = key_of(t)
                subj.setdefault(k, {'name': t, 'gua': gua(t), 'schools': 0, 'unisOnly': True})
    json.dump({'count': len(subj), 'aliases': ALIASES,
               'subjects': sorted(subj.values(), key=lambda x: x['name'])},
              open(os.path.join(DATA, 'subjects.json'), 'w'), ensure_ascii=False, indent=1)

    print('학교', len(out_schools), dict(status_count), '중복 정리', dropped_dup)
    print('지역', dict(Counter(r['area'] for r in out_schools)))
    print('시·군·구', {k: len(v) for k, v in district_groups.items()})
    print('OCR/이미지로 구제', ocr_fixed)
    print('과목 유지', kept, '제외', dropped, '학점 확인 과목', with_credit, '택1 그룹', with_group)


if __name__ == '__main__':
    main()
