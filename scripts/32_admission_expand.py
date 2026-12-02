#!/usr/bin/env python3
"""3단계 — 주요 대학 2028 권장과목 보완 자료(대학 입학처·대학 공개 원문 확인분).

이 파일은 **사람이 원문을 열어 확인한 값**만 담는다. 추정·보간 금지.
결과는 build/admission_expand.json 으로 저장되고,
scripts/09_build_universities_v2.py 가 data/universities.json 을 만들 때
자료집(45교)·기존 입학처(연세대) 결과 **뒤에** 덮어쓴다.

status
  parsed        원문 표를 확인해 모집단위별 권장과목을 옮김
  needs_manual  원문은 있으나 표를 옮기지 못함(이미지·그림·스캔 등) — 사유 필수
  unspecified   대학이 공개한 2028 자료에서 모집단위별 권장과목을 확인하지 못함 — 근거 필수

원문 확보 경로
  · 대학 입학처가 공개한 PDF(홍익대·UNIST·이화여대)
  · 대학이 공개한 「2028학년도 대학입학전형계획」 PDF — 교육청 배포 미러(cdn013.negagea.net)에
    같은 파일이 올라와 있어 이를 내려받아 전문을 읽었다. 파일 내용은 대학 공개 원문 그대로다.
    (미러 경로 규칙: .../univ_info2026/{대학명}/{대학명}_2028학년도_대학입학전형계획.pdf)

사용: python3 scripts/32_admission_expand.py
출력: build/admission_expand.json
"""
import json
import os
import urllib.parse

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'build', 'admission_expand.json')

CHECKED = '2026-12-02'
CDN = ('https://cdn013.negagea.net/dgsmidc/omr/seoul/web/univ_info2026/'
       '{q}/{q}_2028학년도_대학입학전형계획.pdf')

T_SIHAENG = '2028학년도 대학입학전형계획(대학 공개 원문)'

# ── 1. 원문에서 권장과목 표를 확인해 옮긴 대학 ───────────────────────────────

# 1-1. 이화여자대학교 — 「2028학년도 이화여자대학교 대입전형 권장 이수과목 안내」(2026-04-30)
#      이미지 PDF(텍스트 층 없음) → 페이지 그림을 읽어 3개 그룹 표를 옮겼다.
EWHA_URL = ('https://admission.ewha.ac.kr/common/download.File.asp'
            '?strRealFileName=/upload/BBS0004/20260424112925NMLNE6.PDF&strFileName=x.pdf')
EWHA_NOTE = ('수학 진로선택 1과목과 과학 과목을 권장. 이수 여부는 서류평가 전형에서 정성평가로만 '
             '반영되고 정량 가감점은 없음. 권장과목을 제시하지 않은 모집단위는 자유 선택.')
EWHA_G1 = ('미적분Ⅱ', '기하', '물리학', '화학', '생명과학', '지구과학', '역학과 에너지', '전자기와 양자',
           '물질과 에너지', '화학 반응의 세계', '세포와 물질대사', '생물의 유전', '지구시스템과학', '행성우주과학')
EWHA_G2 = ('미적분Ⅱ', '기하', '물리학', '화학', '생명과학', '역학과 에너지', '전자기와 양자',
           '물질과 에너지', '화학 반응의 세계', '세포와 물질대사', '생물의 유전')
EWHA_G3 = ('미적분Ⅱ', '기하', '화학', '생명과학', '물질과 에너지', '화학 반응의 세계',
           '세포와 물질대사', '생물의 유전')
EWHA = [
    # 그룹1 — 자연·공·신산업·사범 (과학 일반선택 4과목 중 1, 진로선택 8과목 중 2)
    ('자연과학대학', '수학과', EWHA_G1), ('자연과학대학', '통계학과', EWHA_G1),
    ('공과대학', '건축학과', EWHA_G1), ('공과대학', '건축도시시스템공학과', EWHA_G1),
    ('공과대학', '환경공학과', EWHA_G1), ('공과대학', '기후에너지시스템공학과', EWHA_G1),
    ('신산업융합대학', '식품영양학과', EWHA_G1), ('신산업융합대학', '융합보건학과', EWHA_G1),
    ('사범대학', '과학교육과', EWHA_G1), ('사범대학', '수학교육과', EWHA_G1),
    # 그룹2 — AI·이공·생명·간호 (과학 일반선택 3과목 중 1, 진로선택 6과목 중 2)
    ('자연과학대학', '물리학과', EWHA_G2), ('자연과학대학', '화학·나노과학과', EWHA_G2),
    ('자연과학대학', '생명과학과', EWHA_G2),
    ('공과대학', '전자전기공학전공', EWHA_G2), ('공과대학', '지능형반도체공학전공', EWHA_G2),
    ('공과대학', '식품생명공학과', EWHA_G2), ('공과대학', '화공신소재공학과', EWHA_G2),
    ('공과대학', '휴먼기계바이오공학과', EWHA_G2),
    ('인공지능대학', '컴퓨터공학과', EWHA_G2), ('인공지능대학', '사이버보안학과', EWHA_G2),
    ('인공지능대학', '인공지능데이터사이언스학부', EWHA_G2),
    ('간호대학', '간호학부', EWHA_G2), ('스크랜튼대학', '뇌·인지과학부', EWHA_G2),
    # 그룹3 — 의예·약학 (과학 일반선택 화학·생명과학 모두, 진로선택 4과목 중 2)
    ('의과대학', '의예과', EWHA_G3), ('약학대학', '약학전공', EWHA_G3),
]

# 1-2. 한국교원대학교 — 「2028학년도 대학입학전형계획」 붙임1(수학·과학계열 6개 학과)
#      (수학) 수학교육과: 기하, 미적분Ⅱ 중 1과목 이상
#      (과학) 물리·화학·생물·지구과학교육과: 해당 영역 진로선택 1과목 이상 포함 2과목 이상
#      (과학) 환경교육과: 전체 8개 과목 중 2과목 이상
KNUE_NOTE = '학생부종합전형 전공 적합성 평가에 정성 반영. 권장이수과목 미이수여도 지원 가능.'
KNUE = [
    ('수학교육과', ('기하', '미적분Ⅱ'), '수학'),
    ('물리교육과', ('역학과 에너지', '전자기와 양자'), '과학'),
    ('화학교육과', ('물질과 에너지', '화학 반응의 세계'), '과학'),
    ('생물교육과', ('세포와 물질대사', '생물의 유전'), '과학'),
    ('지구과학교육과', ('지구시스템과학', '행성우주과학'), '과학'),
    ('환경교육과', ('역학과 에너지', '전자기와 양자', '물질과 에너지', '화학 반응의 세계',
                '세포와 물질대사', '생물의 유전', '지구시스템과학', '행성우주과학'), '과학'),
]

ENTRIES = [
    {
        'name': '이화여자대학교',
        'status': 'parsed',
        'sourceTitle': '2028학년도 이화여자대학교 대입전형 권장 이수과목 안내',
        'sourceUrl': EWHA_URL,
        'sourceDate': '2026-04-30',
        'note': ('자연·공학·인공지능·간호 계열과 의·약 계열을 3개 그룹으로 나눠 권장과목을 제시했다. '
                 '원문은 이미지 PDF라 페이지 그림을 읽어 옮겼다(자동 텍스트 추출 불가).'),
        'units': [{'unit': u, 'group': g, 'core': '', 'recommended': ', '.join(subj), 'note': EWHA_NOTE}
                  for g, u, subj in EWHA],
    },
    {
        'name': '한국교원대학교',
        'status': 'parsed',
        'sourceTitle': '2028학년도 한국교원대학교 대학입학전형계획 — 붙임1 수학·과학계열 모집단위별 권장이수과목',
        'sourceUrl': CDN.format(q=urllib.parse.quote('한국교원대학교')),
        'sourceDate': '2026-04-30',
        'note': ('수학·과학계열 6개 학과만 권장이수과목을 설정했다(2028학년도 신설). '
                 '가정·기술·컴퓨터교육과 등 제3대학 과학·공학계열은 설정하지 않았다.'),
        'units': [{'unit': u, 'group': g, 'core': '',
                   'recommended': ', '.join(subj), 'note': KNUE_NOTE}
                  for u, subj, g in KNUE],
    },
]

# ── 2. 원문은 있으나 표를 옮기지 못한 대학 ───────────────────────────────────
ENTRIES.append({
    'name': '숙명여자대학교',
    'status': 'needs_manual',
    'sourceTitle': '숙명여자대학교 입학처 「진로진학을 위한 학과탐색 가이드」 중 SM 진로·학업 설계 가이드(선택교과맵)',
    'sourceUrl': 'https://admission.sookmyung.ac.kr/',
    'sourceDate': '2025-07-29',
    'reason': ('권장과목을 41개 학과를 9개 범주로 묶은 「선택교과맵」 그림(10장)으로만 제공한다. '
               '교과별 칸에 색으로 관련성 3단계를 칠하고 권장 과목을 굵은 글씨·밑줄로 표시한 지도 형식이라 '
               '표 구조가 없어 자동 추출이 불가하다. 입학처 가이드 원문을 직접 봐야 한다.'),
})

# ── 3. 2028 시행계획 전문을 확인했으나 모집단위별 권장과목이 없던 대학 ─────────
#      (파일 전문에서 '권장'·'교과이수'·'전공연계' 항목을 확인. 표가 없는 대학)
SIHAENG_NONE = [
    '가천대학교', '강남대학교', '강서대학교', '경상국립대학교', '국립공주대학교',
    '국립한국교통대학교', '나사렛대학교', '남서울대학교', '대진대학교', '동덕여자대학교',
    '명지대학교', '백석대학교', '상명대학교', '서경대학교', '서울여자대학교',
    '서울한영대학교', '선문대학교', '성공회대학교', '성신여자대학교', '세종대학교',
    '수원대학교', '순천향대학교', '신한대학교', '안양대학교', '용인대학교',
    '을지대학교', '인천가톨릭대학교', '인천대학교', '제주대학교', '차의과학대학교',
    '청운대학교', '청주대학교', '총신대학교', '평택대학교', '한경국립대학교',
    '한국공학대학교', '한국성서대학교', '한국외국어대학교', '한림대학교', '한세대학교',
    '한신대학교', '호서대학교',
]
SITE_CHECKED = {'세종대학교', '한국외국어대학교', '홍익대학교'}   # 입학처 공지까지 확인

NOTE_BASE = ('2028학년도 입학전형 시행계획 원문(전문)에 모집단위별 권장과목 항목이 없습니다. '
             '대학이 별도 권장과목 안내를 공개하면 미지정이 아니게 되므로 갱신이 필요합니다.')
NOTE_SITE = ('2028학년도 입학전형 시행계획 원문(전문)과 입학처 공지에서 모집단위별 권장과목 안내를 '
             '확인하지 못했습니다. 대학이 별도 안내를 공개하면 갱신이 필요합니다.')

for _name in SIHAENG_NONE:
    ENTRIES.append({
        'name': _name,
        'status': 'unspecified',
        'sourceTitle': T_SIHAENG,
        'sourceUrl': CDN.format(q=urllib.parse.quote(_name)),
        'sourceDate': '2026-04-30',
        'note': (NOTE_SITE if _name in SITE_CHECKED else NOTE_BASE) + f' ({CHECKED} 확인)',
    })

# 3-1. 홍익대학교 — 입학처 공지 원문 PDF(2028학년도 입학전형 시행계획, 54쪽) 전문 확인
ENTRIES.append({
    'name': '홍익대학교',
    'status': 'unspecified',
    'sourceTitle': '2028학년도 홍익대학교 입학전형 시행계획(서울·세종캠퍼스)',
    'sourceUrl': ('https://www.hongik.ac.kr/kr/admission/notice-admission.do'
                  '?articleNo=151353&attachNo=90076&mode=download'),
    'sourceDate': '2026-04-30',
    'note': NOTE_SITE + f' ({CHECKED} 확인)',
})

# 3-2. 울산과학기술원 — 입학처 공지 원문 PDF(2028학년도 대학입학전형 시행계획, 12쪽) 전문 확인
ENTRIES.append({
    'name': '울산과학기술원',
    'status': 'unspecified',
    'sourceTitle': '2028학년도 울산과학기술원(UNIST) 대학입학전형 시행계획',
    'sourceUrl': ('https://adm-u.unist.ac.kr/admission/community/entire.do'
                  '?articleNo=280136&attachNo=575151&mode=download'),
    'sourceDate': '2026-04-30',
    'note': ('무학과(이공) 선발이라 모집단위별 권장과목을 두지 않았고, 2028 시행계획 전문에도 '
             '권장과목 항목이 없습니다. 서류·면접에서 수학·과학 교과 이수와 진로선택과목 이수를 '
             '정성적으로 본다는 서술만 있습니다.') + f' ({CHECKED} 확인)',
})


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(ENTRIES, open(OUT, 'w'), ensure_ascii=False, indent=1)
    from collections import Counter
    c = Counter(e['status'] for e in ENTRIES)
    print('보완 대상', len(ENTRIES), '교 /',
          sum(len(e.get('units') or []) for e in ENTRIES), '모집단위', dict(c))
    for e in ENTRIES:
        if e['status'] == 'parsed':
            print('  parsed  ', e['name'], len(e['units']))


if __name__ == '__main__':
    main()
