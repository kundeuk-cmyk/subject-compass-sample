#!/usr/bin/env python3
"""Phase 4 — 전국 파싱 결과를 사이트 데이터로 만든다(시도별 분할 + 경량 색인).

21_build_data_v3.py 의 규칙(중복 학교 정리·표준 과목명 필터·학년/학기 귀속 유지·학점·택1 그룹)을
그대로 쓰고, 전국 1,812교 규모에 맞게 산출물을 나눈다.

  data/schools_index.json    초기 로딩용 경량 색인(학교 기본 정보·상태만, 과목 없음)
  data/schools/{slug}.json   시도별 상세(과목·학생 수·출처) — 학교를 열 때 지연 로드
  data/match_index.json      전국 매칭·역방향 조회용 압축 과목 색인(과목 id + 학년 비트 + 택1 비트)
  data/subjects.json         과목 사전(대학 전용 항목 유지)
"""
import glob, json, os, re, sys
from collections import Counter, OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import subjectdict

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
os.makedirs(os.path.join(DATA, 'schools'), exist_ok=True)

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5'}
AREA_ORDER = ['서울', '부산', '대구', '인천', '전남광주', '대전', '울산', '세종',
              '경기', '강원', '충북', '충남', '전북', '경북', '경남', '제주']
SLUG = {'서울': 'seoul', '부산': 'busan', '대구': 'daegu', '인천': 'incheon', '전남광주': 'jeonnam-gwangju',
        '대전': 'daejeon', '울산': 'ulsan', '세종': 'sejong', '경기': 'gyeonggi', '강원': 'gangwon',
        '충북': 'chungbuk', '충남': 'chungnam', '전북': 'jeonbuk', '경북': 'gyeongbuk',
        '경남': 'gyeongnam', '제주': 'jeju'}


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


# 편제표 격자를 읽을 때 과목 칸 앞에 붙어 오는 열 머리글(예: '학 교 지 정 과 목 공통국어1')
HEADER_PREFIX = re.compile(
    r'^(?:학\s*교\s*지\s*정\s*과\s*목|학\s*생\s*선\s*택\s*과\s*목|학\s*교\s*자\s*율\s*과\s*목|'
    r'학\s*년\s*지\s*정\s*과\s*목|과\s*목\s*명|교\s*과\s*목\s*명|교\s*과\s*영\s*역|선\s*택\s*과\s*목|이\s*수\s*과\s*목)\s*')


def strip_header_prefix(nm):
    for _ in range(3):
        nm2 = HEADER_PREFIX.sub('', nm).strip()
        if nm2 == nm or not nm2:
            break
        nm = nm2
    return nm


STRIP_WORDS = set(subjectdict.TYPE_WORDS) | {'과목', '선택과목', '과목명', '지정', '학교'}


def strip_type_artifact(nm):
    """'과목 공통국어1'·'공통국어1 공통 과목'처럼 표 머리글 단어가 과목명 앞뒤에 붙은 것을 되돌린다.
    떼어 낸 나머지가 표준 과목명일 때만 떼어 낸다(임의 변형 금지)."""
    nm = re.sub(r'\s+', ' ', nm or '').strip()
    for _ in range(3):
        parts = nm.split()
        if len(parts) < 2:
            break
        done = False
        for k in (2, 1):
            if len(parts) > k and all(p in STRIP_WORDS for p in parts[-k:]):
                cand = ' '.join(parts[:-k])
                if subjectdict.is_known(cand):
                    nm, done = cand, True
                    break
            if len(parts) > k and all(p in STRIP_WORDS for p in parts[:k]):
                cand = ' '.join(parts[k:])
                if subjectdict.is_known(cand):
                    nm, done = cand, True
                    break
        if not done:
            break
    return nm


def valid_name(nm):
    if not (2 <= len(nm) <= 20):
        return False
    if re.search(r'[\[\]()（）<>{},;:!?→↔~*"\'`%$@#^&=\\|]', nm):
        return False
    if re.search(r'[^\uAC00-\uD7A3a-zA-Z0-9\u2160-\u217F\s·∙・⋅\-/.]', nm):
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
    if nm.replace(' ', '') in ('과학', '국어군', '교과군', '교과영역', '예술', '교과',
                                '공통', '일반', '진로', '융합', '전문', '교양', '기초', '탐구',
                                '선택', '공통과목', '일반선택', '진로선택', '학교지정', '학생선택'):
        return False
    if any(w in nm for w in ('한글날', '제헌절', '성탄절', '재량휴업', '개천절', '삼일절', '광복절',
                             '어린이날', '현충일', '수학여행', '현장학습', '체험학습', '이수시간',
                             '입학식', '시업식', '종업식', '개학식', '활도', '창체', '학급자치')):
        return False
    if any(w in nm for w in ('개별 학생 선택', '학생 선택', '선택군', '택1', '택 1', '교과목',
                             '소계', '합계', '총계', '이수단위', '이수 학점', '이수학점')):
        return False
    return True


def known_count(r):
    """(학년·학기까지 붙은 표준 과목 수, 표준 과목 수) — 결과 후보를 고르는 기준.
    같은 과목 수라면 학기 귀속이 살아 있는 결과를 고른다."""
    n = graded = 0
    for v in (r.get('subjects') or {}).values():
        nm = strip_type_artifact(re.sub(r'\s+', ' ', v.get('name', '')).strip())
        if subjectdict.is_known(nm) or subjectdict.split_merged(nm):
            n += 1
            if v.get('terms'):
                graded += 1
    return graded, n


def load_parsed():
    # 표준 과목명과 일치하는 과목 수를 먼저 본다(잡음이 많은 결과보다 편제표다운 결과를 고른다)
    def rank(r):
        graded, known = known_count(r)
        # 학기 귀속이 있는 과목을 더 높게 본다(같은 과목이면 귀속이 살아 있는 결과가 낫다)
        return (known + 2 * graded, graded, known,
                1 if r.get('dataStatus') == 'verified' else 0,
                len(r.get('subjects') or {}),
                1 if r.get('cohortYear') else 0)
    best = {}
    # Phase 3 수도권 결과
    p3 = os.path.join(BUILD, 'schools_parsed_v3.json')
    if os.path.exists(p3):
        for r in json.load(open(p3)):
            best[r['shlIdfCd']] = r
    # Phase 4 신규 시도 (jsonl 조각)
    files = sorted(glob.glob(os.path.join(BUILD, 'parse_v4_*.jsonl')))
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
    json.dump(out, open(os.path.join(BUILD, 'schools_parsed_v4.json'), 'w'), ensure_ascii=False, indent=1)
    print('파싱 결과', len(out), '| 조각', len(files))
    return out


def main():
    schools = load_parsed()
    base = {s['shlIdfCd']: s for s in json.load(open(os.path.join(BUILD, 'schools_base_v4.json')))}

    def bare(nm):
        return re.sub(r'\([^)]*\)', '', nm).strip()

    by_bare = {}
    for s in schools:
        by_bare.setdefault((bare(s['name']), s.get('area', ''), s.get('district', '')), []).append(s)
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
        # 표준 과목명은 그대로, 그 밖의 이름은 3개 이상 학교에서 확인된 것만 남긴다(한두 학교 OCR 잡음 제거)
        return subjectdict.is_known(nm) or freq.get(k, 0) >= 2

    official = {}
    try:
        prev = json.load(open(os.path.join(DATA, 'subjects.json')))
        for x in prev.get('subjects', []):
            official[key_of(x['name'])] = x['name']
    except Exception:
        pass

    by_area = OrderedDict((a, []) for a in AREA_ORDER)
    status_count = Counter()
    status_by_area = {a: Counter() for a in AREA_ORDER}
    kept = dropped = with_credit = with_group = 0
    for s in schools:
        subs, seen = [], set()
        for k, v in sorted(s['subjects'].items(), key=lambda kv: kv[1]['name']):
            nm = re.sub(r'^[\s★☆※○●◎◇◆*·\-–]+', '', v['name'])
            nm = re.sub(r'[\s★☆※○●◎◇◆*·\-–]+$', '', nm)
            nm = re.sub(r'\s+', ' ', nm).strip()
            nm = strip_header_prefix(nm)
            nm = strip_type_artifact(nm)
            kk = key_of(nm)
            if kk in CANON_DISPLAY:
                nm = CANON_DISPLAY[kk]
            elif subjectdict.is_known(nm):
                nm = subjectdict.DICT_KEYS.get(subjectdict.key_of(nm), nm)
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
            if v.get('group') and len(item['terms']) == 1:
                item['group'] = v['group']
                with_group += 1
            subs.append(item)
        status = s['dataStatus']
        reason = s.get('reason', '')
        if status != 'needs_manual' and len(subs) < 5:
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
        area = b.get('area', s.get('area', ''))
        rec = {
            'id': s['shlIdfCd'], 'name': s['name'],
            'area': area, 'district': b.get('district', s.get('district', '')),
            'gu': b.get('gu', ''),
            'kind': b.get('kind', s.get('kind', '')), 'subkind': b.get('subkind', s.get('subkind', '')),
            'address': s.get('address') or b.get('address', ''),
            'homepage': s.get('homepage', b.get('homepage', '')),
            'students': s.get('students') or {}, 'classes': s.get('classes') or {},
            'dataStatus': status, 'cohortYear': s.get('cohortYear') if status != 'needs_manual' else None,
            'parseFormat': s.get('parseFormat'), 'sourceFile': s.get('sourceFile'),
            'reason': reason, 'subjects': subs,
        }
        if area in by_area:
            by_area[area].append(rec)
            status_by_area[area][status] += 1
        else:
            print('  [지역 키 없음]', rec['name'], area)

    for a in by_area:
        by_area[a].sort(key=lambda r: (0 if r['kind'] in ('특목', '자율고') else 1, r['district'], r['name']))

    # ---- 과목 사전 ----
    subj = {}
    for a, rows in by_area.items():
        for s in rows:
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
    subj_list = sorted(subj.values(), key=lambda x: x['name'])
    subj_order = {key_of(x['name']): i for i, x in enumerate(subj_list)}
    json.dump({'count': len(subj_list), 'aliases': ALIASES, 'subjects': subj_list},
              open(os.path.join(DATA, 'subjects.json'), 'w'), ensure_ascii=False, indent=1)

    # ---- 시도별 상세 + 경량 색인 + 매칭 색인 ----
    index_schools, match_schools = [], {}
    for a, rows in by_area.items():
        with_meta = {'area': a, 'count': len(rows), 'schools': rows}
        with open(os.path.join(DATA, 'schools', SLUG[a] + '.json'), 'w', encoding='utf-8') as f:
            json.dump(with_meta, f, ensure_ascii=False, separators=(',', ':'))
        for r in rows:
            index_schools.append({
                'id': r['id'], 'name': r['name'], 'area': r['area'], 'district': r['district'],
                'gu': r['gu'], 'kind': r['kind'], 'subkind': r['subkind'], 'address': r['address'],
                'dataStatus': r['dataStatus'], 'subjCount': len(r['subjects']),
            })
            compact = []
            for x in r['subjects']:
                sid = subj_order.get(key_of(x['name']))
                if sid is None:
                    continue
                gb = 0
                for g in (x.get('grades') or []):
                    if g in (1, 2, 3):
                        gb |= 1 << (g - 1)
                compact.append([sid, gb, 1 if x.get('conditional') else 0])
            match_schools[r['id']] = compact

    district_groups = {}
    for a, rows in by_area.items():
        ds = sorted({r['district'] for r in rows})
        district_groups[a] = ds
    area_counts = {a: len(rows) for a, rows in by_area.items()}

    meta = {
        'generatedAt': '2026-12-02',
        'phase': 'Phase 4 — 전국 확장',
        'source': '학교알리미 정보공시 2-가(학교교육과정 편성·운영 및 평가에 관한 사항) · 3-가-1(학교 현황) 2026년 공시',
        'cohortNote': '2028학년도 대입 대상 = 2025학년도 고등학교 입학생(2022 개정 교육과정)',
        'statusCount': dict(status_count),
        'total': len(index_schools),
        'areaCount': area_counts,
        'areaOrder': AREA_ORDER,
        'areaSlug': SLUG,
        'districtGroups': district_groups,
        'statusByArea': {a: dict(c) for a, c in status_by_area.items()},
        'split': {'index': 'data/schools_index.json', 'detail': 'data/schools/{sido}.json',
                  'matchIndex': 'data/match_index.json'},
        'duplicateMerged': dropped_dup,
        'subjectKept': kept,
        'subjectDropped': dropped,
        'subjectsWithCredit': with_credit,
        'subjectsWithGroup': with_group,
        'matchIndexDict': 'data/subjects.json#subjects',
    }
    index_schools.sort(key=lambda r: (AREA_ORDER.index(r['area']) if r['area'] in AREA_ORDER else 99,
                                      0 if r['kind'] in ('특목', '자율고') else 1, r['district'], r['name']))
    with open(os.path.join(DATA, 'schools_index.json'), 'w', encoding='utf-8') as f:
        json.dump({'meta': meta, 'schools': index_schools}, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA, 'match_index.json'), 'w', encoding='utf-8') as f:
        json.dump({'meta': {'subjectsFrom': 'data/subjects.json', 'grades': 'bit1=1학년,bit2=2학년,bit4=3학년'},
                   'schools': match_schools}, f, ensure_ascii=False, separators=(',', ':'))

    for a in AREA_ORDER:
        c = status_by_area[a]
        tot = sum(c.values())
        if not tot:
            continue
        auto = (c.get('verified', 0) + c.get('partial', 0)) / tot
        print(f'{a:6s} {tot:4d}교  verified {c.get("verified",0):3d} · partial {c.get("partial",0):3d} · '
              f'needs_manual {c.get("needs_manual",0):3d}  자동 인식률 {auto*100:5.1f}%')
    tot = sum(status_count.values())
    print(f'합계 {tot}교', dict(status_count), f'자동 인식률 {(status_count.get("verified",0)+status_count.get("partial",0))/tot*100:.1f}%',
          f'needs_manual {status_count.get("needs_manual",0)/tot*100:.1f}%')
    print('과목 유지', kept, '제외', dropped, '학점', with_credit, '택1', with_group)
    for fn in ('schools_index.json', 'match_index.json'):
        print(fn, round(os.path.getsize(os.path.join(DATA, fn)) / 1024), 'KB')
    for a in AREA_ORDER:
        p = os.path.join(DATA, 'schools', SLUG[a] + '.json')
        print(' ', a, round(os.path.getsize(p) / 1024), 'KB')


if __name__ == '__main__':
    main()
