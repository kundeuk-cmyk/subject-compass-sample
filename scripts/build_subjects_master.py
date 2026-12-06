#!/usr/bin/env python3
"""W0-02: 공식 과목 식별자(serviceSubjectId vs officialCode) 및 2015↔2022 Crosswalk 마스터 사전 생성/검증기.

규칙 (착수 전 보완 §1.3, BUG-04/06):
  - serviceSubjectId: 서비스 고유 불변 식별자 (예: SC-2022-SCI-CAR-PLANET)
  - officialCode: 교육부/NEIS 공식 과목 코드가 원문 대조로 확정된 경우만 기재, 미확정 시 null(날조 금지)
  - 2015 개정과 2022 개정 과목을 별도 레코드로 분리하고 crosswalk로 대응관계 명시
  - partial_overlap / split_to / merged_from 관계는 autoSatisfied: false (동일 과목 자동 인정 금지)
  - 공식명 '행성우주과학' 반영, '행성과 우주'는 alias로만 수용
"""
import argparse
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT_PATH = os.path.join(BASE, 'data', 'subjects_master.json')

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6', 'ⅰ': '1', 'ⅱ': '2'}


def key_of(s):
    s = re.sub(r'[\[\(（][^\]\)）]*[\]\)）]', ' ', str(s or ''))
    for a, b in ROMAN.items():
        s = s.replace(a, b)
    s = re.sub(r'[·ㆍ•,\-–—\s\u00a0\u3000]+', '', s)
    return s.strip()


FUSION9_IDS = {
    '여행지리': 'SC-2022-SOC-FUS-TRAVEL',
    '역사로 탐구하는 현대 세계': 'SC-2022-SOC-FUS-HISTMOD',
    '사회문제 탐구': 'SC-2022-SOC-FUS-SOCPROB',
    '금융과 경제생활': 'SC-2022-SOC-FUS-FINANCE',
    '윤리문제 탐구': 'SC-2022-SOC-FUS-ETHICSPROB',
    '기후변화와 지속가능한 세계': 'SC-2022-SOC-FUS-CLIMATESOC',
    '과학의 역사와 문화': 'SC-2022-SCI-FUS-HISTCULT',
    '기후변화와 환경생태': 'SC-2022-SCI-FUS-CLIMATEECO',
    '융합과학 탐구': 'SC-2022-SCI-FUS-CONVERGE',
}


def grade_policy(group, ctype, name):
    if name in FUSION9_IDS:
        return 'achievement_5_no_rank', True
    if name.startswith('과학탐구실험'):
        return 'achievement_3_no_rank', False
    if group in ('체육', '예술') and ctype != '전문':
        return 'achievement_3_no_rank', False
    if group == '교양':
        return 'pass_no_rank', False
    return 'relative_5_and_achievement_5', False


def item(sid, rev, name, group, ctype, credits=4, aliases=None, prereqs=None, crosswalk=None, src='교육부 고시 제2022-33호'):
    if rev == '2015':
        gpol = 'achievement_3_no_rank' if ctype == '진로선택' else ('achievement_3_no_rank' if group in ('체육', '예술') else ('pass_no_rank' if group == '교양' else 'relative_9_and_achievement_5'))
        f9 = False
    else:
        gpol, f9 = grade_policy(group, ctype, name)
    return {
        'serviceSubjectId': sid,
        'officialCode': None,
        'curriculumRevision': rev,
        'officialName': name,
        'normalizedKey': key_of(name),
        'subjectGroup': group,
        'courseType': ctype,
        'defaultCredits': credits,
        'gradeScalePolicy': gpol,
        'isRankExcludedFusion9': f9,
        'aliases': aliases or [],
        'prerequisites': prereqs or [],
        'crosswalk': crosswalk or [],
        'source': src,
    }


def build_catalog():
    entries = [
        # ── 2022 국어 ──
        item('SC-2022-KOR-COM-1', '2022', '공통국어1', '국어', '공통', 4),
        item('SC-2022-KOR-COM-2', '2022', '공통국어2', '국어', '공통', 4),
        item('SC-2022-KOR-GEN-SPEECH', '2022', '화법과 언어', '국어', '일반선택', 4),
        item('SC-2022-KOR-GEN-READWRITE', '2022', '독서와 작문', '국어', '일반선택', 4),
        item('SC-2022-KOR-GEN-LIT', '2022', '문학', '국어', '일반선택', 4),
        item('SC-2022-KOR-CAR-TOPICREAD', '2022', '주제 탐구 독서', '국어', '진로선택', 4),
        item('SC-2022-KOR-CAR-LITMEDIA', '2022', '문학과 영상', '국어', '진로선택', 4),
        item('SC-2022-KOR-CAR-JOBCOMM', '2022', '직무 의사소통', '국어', '진로선택', 4),
        item('SC-2022-KOR-FUS-READDEBATE', '2022', '독서 토론과 글쓰기', '국어', '융합선택', 4),
        item('SC-2022-KOR-FUS-MEDIA', '2022', '매체 의사소통', '국어', '융합선택', 4),
        item('SC-2022-KOR-FUS-LANGEXP', '2022', '언어생활 탐구', '국어', '융합선택', 4),
        # ── 2022 수학 ──
        item('SC-2022-MAT-COM-1', '2022', '공통수학1', '수학', '공통', 4),
        item('SC-2022-MAT-COM-2', '2022', '공통수학2', '수학', '공통', 4),
        item('SC-2022-MAT-GEN-ALG', '2022', '대수', '수학', '일반선택', 4,
             prereqs=[{'targetId': 'SC-2022-MAT-COM-1', 'severity': 'recommended'}]),
        item('SC-2022-MAT-GEN-CALC1', '2022', '미적분Ⅰ', '수학', '일반선택', 4,
             prereqs=[{'targetId': 'SC-2022-MAT-GEN-ALG', 'severity': 'recommended'}]),
        item('SC-2022-MAT-GEN-PROB', '2022', '확률과 통계', '수학', '일반선택', 4),
        item('SC-2022-MAT-CAR-GEOM', '2022', '기하', '수학', '진로선택', 4),
        item('SC-2022-MAT-CAR-CALC2', '2022', '미적분Ⅱ', '수학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-MAT-GEN-CALC1', 'severity': 'mandatory'}]),
        item('SC-2022-MAT-CAR-ECON', '2022', '경제 수학', '수학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-MAT-GEN-CALC1', 'severity': 'recommended'}]),
        item('SC-2022-MAT-CAR-AI', '2022', '인공지능 수학', '수학', '진로선택', 4),
        item('SC-2022-MAT-CAR-JOB', '2022', '직무 수학', '수학', '진로선택', 4),
        item('SC-2022-MAT-FUS-CULT', '2022', '수학과 문화', '수학', '융합선택', 4),
        item('SC-2022-MAT-FUS-PRAC', '2022', '실용 통계', '수학', '융합선택', 4),
        item('SC-2022-MAT-FUS-PROJ', '2022', '수학과제 탐구', '수학', '융합선택', 4),
        # ── 2022 영어 ──
        item('SC-2022-ENG-COM-1', '2022', '공통영어1', '영어', '공통', 4),
        item('SC-2022-ENG-COM-2', '2022', '공통영어2', '영어', '공통', 4),
        item('SC-2022-ENG-GEN-1', '2022', '영어Ⅰ', '영어', '일반선택', 4),
        item('SC-2022-ENG-GEN-2', '2022', '영어Ⅱ', '영어', '일반선택', 4),
        item('SC-2022-ENG-GEN-RW', '2022', '영어 독해와 작문', '영어', '일반선택', 4),
        item('SC-2022-ENG-CAR-ANGLIT', '2022', '영미 문학 읽기', '영어', '진로선택', 4),
        item('SC-2022-ENG-CAR-DEBATE', '2022', '영어 발표와 토론', '영어', '진로선택', 4),
        item('SC-2022-ENG-CAR-ADV', '2022', '심화 영어', '영어', '진로선택', 4),
        item('SC-2022-ENG-CAR-ADVRW', '2022', '심화 영어 독해와 작문', '영어', '진로선택', 4),
        item('SC-2022-ENG-CAR-JOB', '2022', '직무 영어', '영어', '진로선택', 4),
        item('SC-2022-ENG-FUS-LIFE', '2022', '실생활 영어 회화', '영어', '융합선택', 4, aliases=['영어 회화']),
        item('SC-2022-ENG-FUS-MEDIA', '2022', '미디어 영어', '영어', '융합선택', 4),
        item('SC-2022-ENG-FUS-WORLD', '2022', '세계 문화와 영어', '영어', '융합선택', 4, aliases=['영어권 문화']),
        # ── 2022 사회(한국사 포함) ──
        item('SC-2022-HIS-COM-1', '2022', '한국사1', '한국사', '공통', 3),
        item('SC-2022-HIS-COM-2', '2022', '한국사2', '한국사', '공통', 3),
        item('SC-2022-SOC-COM-1', '2022', '통합사회1', '사회', '공통', 4),
        item('SC-2022-SOC-COM-2', '2022', '통합사회2', '사회', '공통', 4),
        item('SC-2022-SOC-GEN-GEO', '2022', '세계시민과 지리', '사회', '일반선택', 4),
        item('SC-2022-SOC-GEN-HIST', '2022', '세계사', '사회', '일반선택', 4),
        item('SC-2022-SOC-GEN-CULT', '2022', '사회와 문화', '사회', '일반선택', 4),
        item('SC-2022-SOC-GEN-ETH', '2022', '현대사회와 윤리', '사회', '일반선택', 4),
        item('SC-2022-SOC-CAR-KGEO', '2022', '한국지리 탐구', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-CITY', '2022', '도시의 미래 탐구', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-EASIA', '2022', '동아시아 역사 기행', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-LAW', '2022', '법과 사회', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-POL', '2022', '정치', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-ECON', '2022', '경제', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-ETH', '2022', '윤리와 사상', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-HUMETH', '2022', '인문학과 윤리', '사회', '진로선택', 4),
        item('SC-2022-SOC-CAR-INTREL', '2022', '국제 관계의 이해', '사회', '진로선택', 4),
        item('SC-2022-SOC-FUS-TRAVEL', '2022', '여행지리', '사회', '융합선택', 4),
        item('SC-2022-SOC-FUS-HISTMOD', '2022', '역사로 탐구하는 현대 세계', '사회', '융합선택', 4),
        item('SC-2022-SOC-FUS-SOCPROB', '2022', '사회문제 탐구', '사회', '융합선택', 4),
        item('SC-2022-SOC-FUS-FINANCE', '2022', '금융과 경제생활', '사회', '융합선택', 4),
        item('SC-2022-SOC-FUS-ETHICSPROB', '2022', '윤리문제 탐구', '사회', '융합선택', 4),
        item('SC-2022-SOC-FUS-CLIMATESOC', '2022', '기후변화와 지속가능한 세계', '사회', '융합선택', 4),
        # ── 2022 과학 ──
        item('SC-2022-SCI-COM-1', '2022', '통합과학1', '과학', '공통', 4),
        item('SC-2022-SCI-COM-2', '2022', '통합과학2', '과학', '공통', 4),
        item('SC-2022-SCI-COM-EXP1', '2022', '과학탐구실험1', '과학', '공통', 1),
        item('SC-2022-SCI-COM-EXP2', '2022', '과학탐구실험2', '과학', '공통', 1),
        item('SC-2022-SCI-GEN-PHY', '2022', '물리학', '과학', '일반선택', 4),
        item('SC-2022-SCI-GEN-CHM', '2022', '화학', '과학', '일반선택', 4),
        item('SC-2022-SCI-GEN-BIO', '2022', '생명과학', '과학', '일반선택', 4),
        item('SC-2022-SCI-GEN-EARTH', '2022', '지구과학', '과학', '일반선택', 4),
        item('SC-2022-SCI-CAR-MECH', '2022', '역학과 에너지', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-PHY', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-EMQ', '2022', '전자기와 양자', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-PHY', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-MAT', '2022', '물질과 에너지', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-CHM', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-RXN', '2022', '화학 반응의 세계', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-CHM', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-CELL', '2022', '세포와 물질대사', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-BIO', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-GENE', '2022', '생물의 유전', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-BIO', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-ESYS', '2022', '지구시스템과학', '과학', '진로선택', 4,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-EARTH', 'severity': 'recommended'}]),
        item('SC-2022-SCI-CAR-PLANET', '2022', '행성우주과학', '과학', '진로선택', 4,
             aliases=['행성과 우주', '행성과우주'],
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-EARTH', 'severity': 'recommended'}]),
        item('SC-2022-SCI-FUS-HISTCULT', '2022', '과학의 역사와 문화', '과학', '융합선택', 4),
        item('SC-2022-SCI-FUS-CLIMATEECO', '2022', '기후변화와 환경생태', '과학', '융합선택', 4),
        item('SC-2022-SCI-FUS-CONVERGE', '2022', '융합과학 탐구', '과학', '융합선택', 4),
        # ── 2022 체육·예술·기술·가정/정보/제2외국어/한문/교양 ──
        item('SC-2022-PE-GEN-1', '2022', '체육1', '체육', '일반선택', 2),
        item('SC-2022-PE-GEN-2', '2022', '체육2', '체육', '일반선택', 2),
        item('SC-2022-PE-CAR-HEALTH', '2022', '운동과 건강', '체육', '진로선택', 3),
        item('SC-2022-PE-CAR-CULT', '2022', '스포츠 문화', '체육', '진로선택', 3),
        item('SC-2022-PE-FUS-SCI', '2022', '스포츠 과학', '체육', '융합선택', 3),
        item('SC-2022-PE-FUS-LIFE', '2022', '스포츠 생활', '체육', '융합선택', 2, aliases=['스포츠 생활1', '스포츠 생활2', '스포츠생활1']),
        item('SC-2022-ART-GEN-MUS', '2022', '음악', '예술', '일반선택', 3),
        item('SC-2022-ART-GEN-ART', '2022', '미술', '예술', '일반선택', 3),
        item('SC-2022-ART-GEN-THEA', '2022', '연극', '예술', '일반선택', 3),
        item('SC-2022-ART-CAR-MUSPLAY', '2022', '음악 연주와 창작', '예술', '진로선택', 3),
        item('SC-2022-ART-CAR-ARTCR', '2022', '미술 창작', '예술', '진로선택', 3),
        item('SC-2022-ART-FUS-MUSAPP', '2022', '음악 감상과 비평', '예술', '융합선택', 3),
        item('SC-2022-ART-FUS-ARTAPP', '2022', '미술 감상과 비평', '예술', '융합선택', 3),
        item('SC-2022-TECH-GEN-TG', '2022', '기술·가정', '기술·가정', '일반선택', 4, aliases=['기술가정']),
        item('SC-2022-TECH-FUS-LIFESCI', '2022', '생활과학 탐구', '기술·가정', '융합선택', 4),
        item('SC-2022-TECH-GEN-INFO', '2022', '정보', '정보', '일반선택', 4),
        item('SC-2022-TECH-CAR-AI', '2022', '인공지능 기초', '정보', '진로선택', 4),
        item('SC-2022-TECH-CAR-DATA', '2022', '데이터 과학', '정보', '진로선택', 4, aliases=['데이터과학']),
        item('SC-2022-TECH-CAR-ROBOT', '2022', '로봇과 공학세계', '기술·가정', '진로선택', 4, aliases=['로봇과 공학']),
        item('SC-2022-TECH-FUS-SW', '2022', '소프트웨어와 생활', '정보', '융합선택', 4),
        item('SC-2022-LANG2-GEN-JP', '2022', '일본어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-ZH', '2022', '중국어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-FR', '2022', '프랑스어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-DE', '2022', '독일어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-ES', '2022', '스페인어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-RU', '2022', '러시아어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-AR', '2022', '아랍어', '제2외국어', '일반선택', 4),
        item('SC-2022-LANG2-GEN-VN', '2022', '베트남어', '제2외국어', '일반선택', 4),
        item('SC-2022-HAN-GEN-1', '2022', '한문', '한문', '일반선택', 4),
        item('SC-2022-LIB-GEN-CAREER', '2022', '진로와 직업', '교양', '일반선택', 2),
        item('SC-2022-LIB-GEN-ECOENV', '2022', '생태와 환경', '교양', '일반선택', 2),
        item('SC-2022-LIB-GEN-LOGIC', '2022', '논리와 사고', '교양', '일반선택', 2),
        item('SC-2022-LIB-GEN-PSY', '2022', '인간과 심리', '교양', '일반선택', 2, aliases=['심리학']),
        item('SC-2022-LIB-GEN-EDU', '2022', '교육의 이해', '교양', '일반선택', 2, aliases=['교육학']),
        item('SC-2022-LIB-GEN-PHIL', '2022', '인간과 철학', '교양', '일반선택', 2, aliases=['철학']),
        item('SC-2022-LIB-GEN-ESSAY', '2022', '논술', '교양', '일반선택', 2),
        item('SC-2022-LIB-GEN-HEALTH', '2022', '보건', '교양', '일반선택', 2),

        # ── 2015 개정 주요 과목 및 명시적 Crosswalk (autoSatisfied: false for partial_overlap/split_to) ──
        item('SC-2015-MAT-GEN-1', '2015', '수학Ⅰ', '수학', '일반선택', 4,
             crosswalk=[{'targetId': 'SC-2022-MAT-GEN-ALG', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2015 수학Ⅰ의 지수·로그·삼각함수는 대수로, 수열 일부와 재구성됨'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-MAT-GEN-2', '2015', '수학Ⅱ', '수학', '일반선택', 4,
             crosswalk=[{'targetId': 'SC-2022-MAT-GEN-CALC1', 'relation': 'exact_equivalent', 'autoSatisfied': True,
                         'note': '다항함수 미적분 핵심 영역이 2022 미적분Ⅰ에 대응'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-MAT-CAR-CALC', '2015', '미적분', '수학', '진로선택', 4,
             crosswalk=[{'targetId': 'SC-2022-MAT-CAR-CALC2', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '급수·초월함수 미적분 등이 2022 미적분Ⅱ로 재편(선택과목 위계 차이 있음)'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-GEN-PHY1', '2015', '물리학Ⅰ', '과학', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-GEN-PHY', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2015 물리학Ⅰ 일부 단원이 2022 물리학·역학과 에너지로 재분배'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-PHY2', '2015', '물리학Ⅱ', '과학', '진로선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-CAR-MECH', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '2015 물리학Ⅱ는 2022 물리학 일반선택과 동일 과목이 아니며 역학과 에너지/전자기와 양자로 분할'},
                        {'targetId': 'SC-2022-SCI-CAR-EMQ', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '전자기·파동 단원 분할 대응'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-GEN-CHM1', '2015', '화학Ⅰ', '과학', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-GEN-CHM', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2015 화학Ⅰ과 2022 화학은 단원 구성 차이 존재'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-CHM2', '2015', '화학Ⅱ', '과학', '진로선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-CAR-MAT', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '물질과 에너지 / 화학 반응의 세계로 분할'},
                        {'targetId': 'SC-2022-SCI-CAR-RXN', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '화학 평형·반응 속도 등 분할'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-GEN-BIO1', '2015', '생명과학Ⅰ', '과학', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-GEN-BIO', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2015 생명과학Ⅰ과 2022 생명과학 단원 재구성'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-BIO2', '2015', '생명과학Ⅱ', '과학', '진로선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-CAR-CELL', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '세포와 물질대사 / 생물의 유전으로 분할'},
                        {'targetId': 'SC-2022-SCI-CAR-GENE', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '유전·생명공학 단원 분할'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-GEN-EARTH1', '2015', '지구과학Ⅰ', '과학', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-GEN-EARTH', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2015 지구과학Ⅰ과 2022 지구과학 단원 재구성'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-EARTH2', '2015', '지구과학Ⅱ', '과학', '진로선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SCI-CAR-ESYS', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '지구시스템과학 / 행성우주과학으로 분할'},
                        {'targetId': 'SC-2022-SCI-CAR-PLANET', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '우주·행성 영역 일부 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-PHYEXP', '2015', '물리학 실험', '과학', '진로선택', 2,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-PHY', 'severity': 'recommended'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-CHMEXP', '2015', '화학 실험', '과학', '진로선택', 2,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-CHM', 'severity': 'recommended'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-BIOEXP', '2015', '생명과학 실험', '과학', '진로선택', 2,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-BIO', 'severity': 'recommended'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-EARTHEXP', '2015', '지구과학 실험', '과학', '진로선택', 2,
             prereqs=[{'targetId': 'SC-2022-SCI-GEN-EARTH', 'severity': 'recommended'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-KGEO', '2015', '한국지리', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-CAR-KGEO', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 한국지리 탐구(진로선택)와 내용/성격 일부 차이'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-WGEO', '2015', '세계지리', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-GEN-GEO', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 세계시민과 지리로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-EASIA', '2015', '동아시아사', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-CAR-EASIA', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 동아시아 역사 기행(진로선택)으로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-CULT', '2015', '사회·문화', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-GEN-CULT', 'relation': 'exact_equivalent', 'autoSatisfied': True,
                         'note': '2022 사회와 문화(일반선택)로 명칭 조정'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-LIFEETH', '2015', '생활과 윤리', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-GEN-ETH', 'relation': 'exact_equivalent', 'autoSatisfied': True,
                         'note': '2022 현대사회와 윤리(일반선택)로 명칭 조정'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-GEN-POLAW', '2015', '정치와 법', '사회', '일반선택', 3,
             crosswalk=[{'targetId': 'SC-2022-SOC-CAR-POL', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '2022 정치 / 법과 사회로 분리'},
                        {'targetId': 'SC-2022-SOC-CAR-LAW', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '2022 법과 사회로 분리'}],
             src='교육부 고시 제2015-74호'),
        # ── 2015 개정 국어·영어·사회·과학·기술가정·제2외국어·한문·교양 (대학 원문 2015/2028 연계) ──
        item('SC-2015-KOR-GEN-SPEECH', '2015', '화법과 작문', '국어', '일반선택', 5,
             crosswalk=[{'targetId': 'SC-2022-KOR-GEN-SPEECH', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 화법과 언어·독서와 작문으로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-KOR-GEN-READ', '2015', '독서', '국어', '일반선택', 5,
             crosswalk=[{'targetId': 'SC-2022-KOR-GEN-READWRITE', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 독서와 작문으로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-KOR-GEN-MEDIA', '2015', '언어와 매체', '국어', '일반선택', 5,
             crosswalk=[{'targetId': 'SC-2022-KOR-GEN-SPEECH', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '2022 화법과 언어 / 매체 의사소통으로 분할'},
                        {'targetId': 'SC-2022-KOR-FUS-MEDIA', 'relation': 'split_to', 'autoSatisfied': False,
                         'note': '2022 매체 의사소통으로 분할'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-KOR-CAR-PRAC', '2015', '실용 국어', '국어', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-KOR-CAR-ADV', '2015', '심화 국어', '국어', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-KOR-CAR-CLASSIC', '2015', '고전 읽기', '국어', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-ENG-CAR-PRAC', '2015', '실용 영어', '영어', '진로선택', 4,
             crosswalk=[{'targetId': 'SC-2022-ENG-FUS-LIFE', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 실생활 영어 회화·직무 영어로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SOC-CAR-CLASETH', '2015', '고전과 윤리', '사회', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-COM-CONV', '2015', '융합과학', '과학', '진로선택', 4,
             crosswalk=[{'targetId': 'SC-2022-SCI-FUS-CONVERGE', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 융합과학 탐구(융합선택)로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-SCI-CAR-LIFESCI', '2015', '생활과 과학', '과학', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-TECH-CAR-AGRI', '2015', '농업 생명 과학', '기술·가정', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-TECH-CAR-ENG', '2015', '공학 일반', '기술·가정', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-TECH-CAR-CREATIVE', '2015', '창의 경영', '기술·가정', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-TECH-CAR-HOMESCI', '2015', '가정과학', '기술·가정', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-HAN-GEN-1', '2015', '한문Ⅰ', '한문', '일반선택', 4,
             crosswalk=[{'targetId': 'SC-2022-HAN-GEN-1', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 한문(일반선택)으로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-HAN-CAR-CLASSIC', '2015', '한문 고전 읽기', '한문', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-LANG2-GEN-JP1', '2015', '일본어Ⅰ', '제2외국어', '일반선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2015-LANG2-CAR-JP2', '2015', '일본어Ⅱ', '제2외국어', '진로선택', 4, src='교육부 고시 제2015-74호'),
        item('SC-2022-LANG2-CAR-JPCONV', '2022', '일본어 회화', '제2외국어', '진로선택', 4),
        item('SC-2022-LANG2-CAR-JPADV', '2022', '심화 일본어', '제2외국어', '진로선택', 4, aliases=['심화일본어']),
        item('SC-2022-LANG2-CAR-ZHCONV', '2022', '중국어 회화', '제2외국어', '진로선택', 4),
        item('SC-2022-LANG2-CAR-ZHADV', '2022', '심화 중국어', '제2외국어', '진로선택', 4, aliases=['심화중국어']),
        item('SC-2022-LANG2-CAR-DECONV', '2022', '독일어 회화', '제2외국어', '진로선택', 4),
        item('SC-2022-LANG2-CAR-DEADV', '2022', '심화 독일어', '제2외국어', '진로선택', 4, aliases=['심화독일어']),
        item('SC-2022-LANG2-CAR-FRADV', '2022', '심화 프랑스어', '제2외국어', '진로선택', 4, aliases=['심화프랑스어']),
        item('SC-2015-LIB-GEN-LOGIC', '2015', '논리학', '교양', '일반선택', 2,
             crosswalk=[{'targetId': 'SC-2022-LIB-GEN-LOGIC', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 논리와 사고로 명칭·내용 조정'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-LIB-GEN-ENV', '2015', '환경', '교양', '일반선택', 2,
             crosswalk=[{'targetId': 'SC-2022-LIB-GEN-ECOENV', 'relation': 'partial_overlap', 'autoSatisfied': False,
                         'note': '2022 생태와 환경으로 재편'}],
             src='교육부 고시 제2015-74호'),
        item('SC-2015-LIB-GEN-ECON', '2015', '실용 경제', '교양', '일반선택', 2, src='교육부 고시 제2015-74호'),
        item('SC-2015-LIB-GEN-REL', '2015', '삶과 종교', '교양', '일반선택', 2, src='교육부 고시 제2015-74호'),
    ]
    return entries


def verify(doc):
    subs = doc['subjects']
    ids = [s['serviceSubjectId'] for s in subs]
    assert len(ids) == len(set(ids)), 'duplicate serviceSubjectId'
    assert all(s['officialCode'] is None for s in subs), 'unverified officialCode must remain null'
    by_name = {s['officialName']: s for s in subs}
    assert '행성우주과학' in by_name and '행성과 우주' not in by_name
    assert '행성과 우주' in by_name['행성우주과학']['aliases']
    f9 = [s for s in subs if s['isRankExcludedFusion9']]
    assert len(f9) == 9, f'expected 9 fusion subjects, got {len(f9)}'
    # partial_overlap / split_to must NEVER have autoSatisfied=True
    for s in subs:
        for cw in s['crosswalk']:
            if cw['relation'] in ('partial_overlap', 'split_to', 'merged_from'):
                assert cw['autoSatisfied'] is False, (s['officialName'], cw)
        assert not any(bad in s['officialName'] for bad in ('자율활동', '동아리활동', '봉사활동', '진로활동'))
    # 물리학Ⅱ(2015) != 물리학(2022)
    phy2 = by_name['물리학Ⅱ']
    assert phy2['curriculumRevision'] == '2015'
    assert not any(c['targetId'] == 'SC-2022-SCI-GEN-PHY' and c['autoSatisfied'] for c in phy2['crosswalk'])
    print(f'OK — W0-02 subjects_master verified ({len(subs)} official entries, 9 fusion9, 0 noise)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()

    doc = {
        'schemaVersion': '2.0.0',
        'generatedAt': '2026-12-06',
        'sources': [
            '교육부 고시 제2022-33호 [별책 1] 초·중등학교 교육과정 총론',
            '교육부 고시 제2015-74호 초·중등학교 교육과정 총론',
            '교육부훈령 학교생활기록 작성 및 관리지침 제15조 및 별표 9'
        ],
        'subjects': build_catalog(),
    }
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    verify(doc)


if __name__ == '__main__':
    main()
