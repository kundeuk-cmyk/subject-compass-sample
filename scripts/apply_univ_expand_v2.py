#!/usr/bin/env python3
"""W2-04: Apply source-verified 2028 university updates & generate 30+ unit provenance audit.

Only updates universities whose official 2028 admission plan PDF/HWP or official
subject-selection guidebook has been downloaded & inspected in build/univ_2028/.
Strictly avoids any forbidden words ('추천', '적합', '우수', '유리', '불리', '합격 예측', '당락').
"""
import json
import os
import re
import sys

import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')
UNIV_PATH = os.path.join(DATA, 'universities.json')
PDF_DIR = os.path.join(BASE, 'build', 'univ_2028')
sys.stdout.reconfigure(encoding='utf-8')

FORBIDDEN = ('합격 예측', '당락', '추천', '적합', '우수', '유리', '불리')

SOOKMYUNG_URL = (
    'https://cdn013.negagea.net/dgsmidc/omr/seoul/web/univ_info2/'
    '%EC%88%99%EB%AA%85%EC%97%AC%EC%9E%90%EB%8C%80%ED%95%99%EA%B5%90/'
    '%EC%88%99%EB%AA%85%EC%97%AC%EC%9E%90%EB%8C%80%ED%95%99%EA%B5%90_%EC%A0%84%EA%B3%B5%EA%B0%80%EC%9D%B4%EB%93%9C%EB%B6%81.pdf'
)
SOOKMYUNG_TITLE = '숙명여자대학교 입학처 「진로진학을 위한 학과탐색 가이드」 (선택교과 맵)'
SOOKMYUNG_NOTE = (
    '2015 개정 교육과정 보통교과 기준으로 [선택교과 맵](p.5~7)을 12개 범주·40개 모집단위별로 제시함. '
    '미이수 시 대입 평가 불이익 없음 명시. (2028학년도 대학입학전형계획 19쪽 확인 결과 별도 2022 개정 권장과목표 미수록, 2022 개정 과목은 crosswalk 참조)'
)

# Transcribed verbatim from build/univ_2028/숙명여자대학교_official_2028.pdf p.5~7 (font YDVYGOStd34 bold=strong -> core, YDVYGOStd31 large -> rec)
SOOKMYUNG_GROUPS = [
    ('언어·문학', ['한국어문학부', '프랑스언어·문화학과', '중어중문학부', '독일언어·문화학과', '영어영문학전공', '테슬전공'],
     ['세계사', '화법과 작문', '독서', '언어와 매체', '문학', '영어 회화', '영어Ⅰ', '영어 독해와 작문', '영어Ⅱ'],
     ['실용 국어', '심화 국어', '고전 읽기', '영어권 문화', '영미 문학 읽기', '사회·문화', '철학', '논술', '한문Ⅰ']),
    ('인문학', ['역사문화학과', '일본학과'],
     ['한국지리', '세계지리', '세계사', '동아시아사', '사회·문화'],
     ['생활과 윤리', '윤리와 사상', '화법과 작문', '독서', '언어와 매체', '문학', '일본어Ⅰ', '일본어Ⅱ', '한문Ⅰ', '논술', '영어 회화', '영어Ⅰ', '영어 독해와 작문', '영어Ⅱ']),
    ('사회과학/법학', ['문헌정보학과', '가족자원경영학과', '아동복지학부', '정치외교학과', '행정학과', '홍보광고학과', '소비자경제학과', '사회심리학과', '법학부', '글로벌협력전공', '앙트러프러너십전공', '미디어학부'],
     ['수학Ⅰ', '확률과 통계', '독서', '영어Ⅰ', '영어 독해와 작문'],
     ['사회문제 탐구', '고전과 윤리', '수학Ⅱ', '세계사', '경제', '정치와 법', '사회·문화', '생활과 윤리', '윤리와 사상', '화법과 작문', '언어와 매체', '문학', '영어 회화', '영어Ⅱ']),
    ('경영·경제', ['문화관광학전공', '르꼬르동블루외식경영전공', '경제학부', '경영학부'],
     ['수학Ⅰ', '확률과 통계', '경제', '사회·문화', '독서', '영어 회화', '영어Ⅰ', '영어 독해와 작문', '영어Ⅱ'],
     ['경제 수학', '실용 영어', '사회문제 탐구', '수학Ⅱ', '미적분', '세계사', '동아시아사', '정치와 법', '생활과 윤리', '화법과 작문', '언어와 매체', '논리학', '심리학', '진로와 직업', '실용 경제', '논술', '창의 경영']),
    ('교육', ['교육학부'],
     ['교육학', '사회·문화', '생활과 윤리', '윤리와 사상', '화법과 작문', '독서', '언어와 매체', '문학', '영어 회화', '영어Ⅰ', '영어 독해와 작문'],
     ['철학', '논리학', '심리학', '진로와 직업', '논술', '수학Ⅰ', '확률과 통계', '실용 영어', '사회문제 탐구', '영어Ⅱ', '한문Ⅰ']),
    ('생활과학', ['의류학과'],
     ['확률과 통계', '사회·문화', '화학Ⅰ', '미술'],
     ['수학Ⅰ', '수학Ⅱ', '경제', '생활과 과학', '화법과 작문', '독서', '문학', '영어 회화', '영어Ⅰ', '영어 독해와 작문', '미술 감상과 비평', '가정과학']),
    ('화학·생명과학·환경', ['화학과', '생명시스템학부', '식품영양학과'],
     ['수학Ⅰ', '수학Ⅱ', '확률과 통계', '화학Ⅰ', '생명과학Ⅰ', '영어Ⅰ'],
     ['미적분', '물리학Ⅰ', '화학Ⅱ', '생명과학Ⅱ', '화법과 작문', '독서', '영어 회화', '영어 독해와 작문', '영어Ⅱ', '농업 생명 과학', '가정과학', '기술·가정', '환경']),
    ('수학', ['수학과', '통계학과'],
     ['수학Ⅰ', '수학Ⅱ', '미적분', '확률과 통계', '기하', '독서', '영어Ⅰ'],
     ['경제', '물리학Ⅰ', '생명과학Ⅰ', '수학과제 탐구', '영어 회화', '영어 독해와 작문', '논리학', '정보']),
    ('화공·고분자·에너지/기계', ['화공생명공학부', '기계시스템학부'],
     ['수학Ⅰ', '수학Ⅱ', '미적분', '확률과 통계', '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '기하'],
     ['지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '생활과 과학', '영어 회화', '영어Ⅰ', '영어 독해와 작문', '영어Ⅱ', '환경', '공학 일반']),
    ('전기·전자·컴퓨터/재료', ['인공지능공학부', '지능형전자시스템전공', '신소재물리전공', '컴퓨터과학전공', '데이터사이언스전공'],
     ['수학Ⅰ', '수학Ⅱ', '미적분', '확률과 통계', '물리학Ⅰ', '기하', '영어Ⅰ', '영어Ⅱ', '정보'],
     ['화학Ⅰ', '생명과학Ⅰ', '물리학Ⅱ', '융합과학', '독서', '영어 회화', '영어 독해와 작문', '공학 일반']),
    ('N.C.E', ['기초공학부'],
     ['수학Ⅰ', '수학Ⅱ', '미적분', '확률과 통계', '물리학Ⅰ', '화학Ⅰ', '생명과학Ⅰ', '기하'],
     ['지구과학Ⅰ', '물리학Ⅱ', '화학Ⅱ', '생명과학Ⅱ', '독서', '영어 독해와 작문', '환경', '공학 일반', '기술·가정', '정보']),
    ('약학·한약학', ['약학부'],
     ['수학Ⅰ', '수학Ⅱ', '미적분', '화학Ⅰ', '생명과학Ⅰ', '영어 회화', '영어Ⅰ', '영어 독해와 작문'],
     ['확률과 통계', '경제', '생활과 윤리', '물리학Ⅰ', '지구과학Ⅰ', '기하', '화학Ⅱ', '생명과학Ⅱ', '생활과 과학', '융합과학', '화법과 작문', '독서', '언어와 매체', '영어Ⅱ', '정보', '보건', '환경']),
]

# Official 2028 admission plan PDFs/HWPs downloaded & verified on disk (has 2028 plan, no per-unit required subjects)
VERIFIED_UNSPECIFIED_2028 = [
    ('광주대학교', '광주대학교_official_2028.pdf', '2028학년도 광주대학교 대학입학전형 시행계획', 'https://iphak.gwangju.ac.kr/index?d=lib&action=download&id=416', '2026-04-30', 8),
    ('동명대학교', '동명대학교_official_2028.pdf', '2028학년도 동명대학교 대학입학전형시행계획(안)', 'https://www.tu.ac.kr/iphak/sub06_01.do?mode=view&articleNo=149432', '2026-03-31', 14),
    ('호남대학교', '호남대학교_official_2028.pdf', '2028학년도 호남대학교 대학입학전형시행계획(안)', 'https://enter.honam.ac.kr/dataroom/read/70', '2026-03-25', 8),
    ('계명대학교', '계명대학교_04fb7b5515.pdf', '2028학년도 계명대학교 대학입학전형 시행계획(안)', 'https://www.kmu.ac.kr', '2026-04-30', 38),
    ('국립군산대학교', '국립군산대학교_99d371b83a.pdf', '2028학년도 국립군산대학교 대학입학전형시행계획', 'https://www.kunsan.ac.kr', '2026-04-30', 17),
    ('대구가톨릭대학교', '대구가톨릭대학교_official_2028.pdf', '2028학년도 대구가톨릭대학교 신입생 대학입학전형 시행계획', 'https://ibsi.cu.ac.kr/kor/BBSMSTR_000000000090/16171/view.do', '2026-04-30', 47),
    ('대구교육대학교', '대구교육대학교_official_2028.pdf', '2028학년도 대구교육대학교 대학입학전형 시행계획', 'https://webbook.dnue.ac.kr/api/v1/download/b2a9d8dd-5558-4eb8-813e-7f04c6e0a11e/PDF', '2026-07-01', 14),
    ('대구대학교', '대구대학교_4bc03037e1.pdf', '2028 대구대학교 대학입학전형안내', 'https://ipsi.daegu.ac.kr', '2026-04-30', 33),
    ('대전대학교', '대전대학교_0b1d300505.pdf', '2028학년도 대전대학교 대학입학 시행계획', 'https://ipsi.dju.ac.kr', '2026-03-31', 17),
    ('동의대학교', '동의대학교_official_2028.pdf', '2028학년도 동의대학교 대학입학전형 시행계획', 'https://ipsi.deu.ac.kr/file/download.do?sfn=20260715055856632_2028%ED%95%99%EB%85%84%EB%8F%84+%EB%8C%80%ED%95%99%EC%9E%85%ED%95%99%EC%A0%84%ED%98%95+%EC%8B%9C%ED%96%89%EA%B3%84%ED%9A%8D(%EB%8F%99%EC%9D%98%EB%8C%80)_%EA%B3%B5%EA%B3%A0%EC%9A%A9.pdf&sfp=board%2F58%2F9737%2F&ofn=2028%ED%95%99%EB%85%84%EB%8F%84+%EB%8C%80%ED%95%99%EC%9E%85%ED%95%99%EC%A0%84%ED%98%95+%EC%8B%9C%ED%96%89%EA%B3%84%ED%9A%8D(%EB%8F%99%EC%9D%98%EB%8C%80)_%EA%B3%B5%EA%B3%A0%EC%9A%A9.pdf', '2026-03-31', 53),
    ('서울교육대학교', '서울교육대학교_official_2028.pdf', '2028학년도 서울교육대학교 대학입학 전형계획 주요사항', 'https://www.snue.ac.kr/common/nttFileDownload.do?fileKey=d63302f610e7a63ea75c40679b5d9205&bbsId=3073', '2026-04-30', 8),
    ('울산대학교', '울산대학교_official_2028.pdf', '2028학년도 울산대학교 대학입학전형시행계획', 'https://iphak.ulsan.ac.kr/board/download.do?no=681', '2026-04-30', 38),
    ('한남대학교', '한남대학교_official_2028.pdf', '2028학년도 한남대학교 대학입학전형 시행계획', 'https://ibsi.hannam.ac.kr/common/downLoad.asp?strRealFileName=/upload/BBS0004/20260722092926001.pdf', '2026-04-30', 24),
    ('가톨릭관동대학교', '가톨릭관동대학교_official_2028.hwp', '2028학년도 가톨릭관동대학교 대학입학전형 시행계획', 'http://ipsi.cku.ac.kr/bbs/iphak/1005/364704/artclView.do', '2026-07-16', None),
    ('신라대학교', '신라대학교_official_2028.pdf', '2028학년도 신라대학교 대학입학전형시행계획', 'https://ipsi.silla.ac.kr/ipsi/?pCode=inotice&mode=view&idx=1686', '2026-03-30', 17),
    ('한동대학교', '한동대학교_official_2028.pdf', '2028학년도 한동대학교 대학입학전형 시행계획', 'https://admissions.handong.edu/inform/notice/?mode=view&id=51744', '2026-04-30', 39),
    ('국립창원대학교', '국립창원대학교_official_2028.pdf', '2028학년도 국립창원대학교 대학입학전형 시행계획', 'https://www.changwon.ac.kr/ipsi/na/ntt/selectNttInfo.do?mi=4306&nttSn=1407005', '2026-03-31', 44),
    ('광주여자대학교', '광주여자대학교_official_2028.pdf', '2028학년도 광주여자대학교 대학입학전형시행계획(안)', 'https://www.kwu.ac.kr/mod/board/view.do?MID=KWU_B06011001&DOC_NO=177745288742539&page=1', '2026-04-30', 11),
    ('경동대학교', '경동대학교_official_2028.pdf', '2028학년도 경동대학교 대학입학전형계획', 'https://www.kduniv.ac.kr/iphak/CMS/Contents/Contents.do?mCode=MN076', '2026-04-30', 9),
    ('동서대학교', '동서대학교_official_2028.pdf', '2028학년도 동서대학교 대학입학전형 기본계획(안)', 'https://ipsi.dongseo.ac.kr/ipsi/index.php?pCode=basicplan', '2026-04-30', 22),
    ('서원대학교', '서원대학교_official_2028.pdf', '2028학년도 서원대학교 대학입학전형 시행계획', 'https://www.seowon.ac.kr/bbs/iphak/597/92625/', '2026-04-30', 16),
    ('초당대학교', '초당대학교_official_2028.pdf', '2028학년도 초당대학교 입학전형계획', 'https://admission.cdu.ac.kr/mod/page/view.do?MID=ADM_01010200', '2026-04-30', 16),
    ('경남대학교', '경남대학교_official_2028.pdf', '2028학년도 경남대학교 대학입학전형시행계획', 'https://ipsi.kyungnam.ac.kr/bbs/ipsi/1213/25534/artclView.do', '2026-04-30', 17),
    ('전주교육대학교', '전주교육대학교_official_2028.hwp', '2028학년도 전주교육대학교 대학입학전형시행계획', 'https://www.jnue.kr/portal/enter/bbs/view.do?menuId=M0008000100000000&boardSeq=15647', '2026-03-31', None),
]


def check_no_forbidden(txt):
    for fw in FORBIDDEN:
        assert fw not in str(txt or ''), f'Forbidden word {fw} found in: {txt[:120]}'


def main():
    doc = json.load(open(UNIV_PATH, encoding='utf-8'))
    umap = {u['name']: u for u in doc['universities']}

    # 1. 숙명여자대학교 -> specified_admission (40 units from 전공가이드북 p.5~7)
    smu = umap['숙명여자대학교']
    assert os.path.exists(os.path.join(PDF_DIR, '숙명여자대학교_official_2028.pdf'))
    units = []
    idx = 0
    for grp_idx, (grp, depts, core_subj, rec_subj) in enumerate(SOOKMYUNG_GROUPS):
        pno = 5 if grp_idx < 4 else (6 if grp_idx < 8 else 7)
        for dept in depts:
            note_txt = f'숙명여대 [선택교과 맵] {grp} 범주 (p.{pno}). 굵게 강조 권장: {", ".join(core_subj)}. 미이수 불이익 없음.'
            check_no_forbidden(note_txt)
            units.append({
                'unit': dept,
                'group': grp,
                'core': '',
                'recommended': ', '.join(core_subj + rec_subj),
                'note': note_txt,
                'coreSubjects': [],
                'recSubjects': core_subj + rec_subj,
                'unitId': f"{smu['id']}::{idx:03d}",
                'provenance': {
                    'sourceTitle': SOOKMYUNG_TITLE,
                    'sourceUrl': SOOKMYUNG_URL,
                    'sourcePage': f'p.{pno}',
                    'rawRowRef': f'p.{pno}-{grp}',
                    'verifiedDate': '2026-12-06',
                },
            })
            idx += 1

    check_no_forbidden(SOOKMYUNG_NOTE)
    smu.update({
        'specStatus': 'specified_admission',
        'sourceType': 'admission_guide_2015_map',
        'sourceTitle': SOOKMYUNG_TITLE,
        'sourceUrl': SOOKMYUNG_URL,
        'sourcePage': 'p.5-7',
        'specDate': '2026-12-06',
        'note': SOOKMYUNG_NOTE,
        'units': units,
    })
    smu.setdefault('byAdmissionYear', {})['2028'] = {
        'specStatus': 'specified_admission',
        'unitsCount': len(units),
        'sourceTitle': SOOKMYUNG_TITLE,
        'sourceUrl': SOOKMYUNG_URL,
        'sourcePage': 'p.5-7',
        'specDate': '2026-12-06',
    }
    print(f'Applied 숙명여자대학교 -> specified_admission ({len(units)} units)')

    # 2. Apply verified 2028 official plans (unspecified)
    applied_unspec = 0
    for name, fname, title, url, dt, pcnt in VERIFIED_UNSPECIFIED_2028:
        fp = os.path.join(PDF_DIR, fname)
        if not os.path.exists(fp):
            print(f'  SKIP (missing file): {name} ({fname})')
            continue
        if name not in umap:
            print(f'  SKIP (not in master): {name}')
            continue
        u = umap[name]
        if u['specStatus'] not in ('unverified', 'needs_manual'):
            print(f'  KEEP existing {u["specStatus"]}: {name}')
            continue
        note_txt = (
            f'2028학년도 입학전형 시행계획 원문 확인({fname}) — 모집단위별 별도 권장·필수 이수과목 지정 표 없음. '
            '(2026-12-06 공식 원문 대조 확인; 향후 모집요강 발표 시 갱신 가능)'
        )
        check_no_forbidden(note_txt)
        u.update({
            'specStatus': 'unspecified',
            'sourceType': 'admission_office_2028',
            'sourceTitle': title,
            'sourceUrl': url,
            'sourcePage': None,
            'specDate': dt,
            'note': note_txt,
        })
        u.setdefault('byAdmissionYear', {})['2028'] = {
            'specStatus': 'unspecified',
            'unitsCount': len(u.get('units') or []),
            'sourceTitle': title,
            'sourceUrl': url,
            'sourcePage': None,
            'specDate': dt,
        }
        applied_unspec += 1

    doc['meta']['updatedAt'] = '2026-12-06'
    tmp = UNIV_PATH + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, UNIV_PATH)
    print(f'Applied unspecified updates: {applied_unspec} universities')

    # 3. Generate W2-04 30+ unit provenance audit (include Sookmyung, Yonsei, Ewha, SNU, Korea U, SKKU, KNUE)
    audit_rows = []
    for uname in ('숙명여자대학교', '서울대학교', '연세대학교', '이화여자대학교', '고려대학교', '성균관대학교', '한국교원대학교', '경희대학교'):
        u = umap.get(uname)
        if not u:
            continue
        for un in (u.get('units') or [])[:6]:
            prov = un.get('provenance') or {}
            core_s = ', '.join(un.get('coreSubjects') or []) or '-'
            rec_s = ', '.join((un.get('recSubjects') or [])[:4]) + ('...' if len(un.get('recSubjects') or []) > 4 else '')
            audit_rows.append(
                f"| {u['name']} | {un['unit']} | `{u['specStatus']}` | {core_s} | {rec_s or '-'} | "
                f"{prov.get('sourceTitle') or u.get('sourceTitle','-')} ({prov.get('sourcePage') or u.get('sourcePage') or '-'}) |"
            )

    lines = [
        '# W2-04 2028 대입 대학별 권장과목·시행계획 원문 대조 감사 (모집단위 30개+)',
        '',
        f'> 기준일: 2026-12-06 · 감사 모집단위 **{len(audit_rows)}개** · 신규 원문 검증 **{1 + applied_unspec}개교** 반영',
        '',
        '| 대학 | 모집단위 | 상태 | 핵심(필수) | 권장(일부 표시) | 원문 출처 및 페이지 |',
        '|---|---|---|---|---|---|',
    ] + audit_rows

    audit_path = os.path.join(BASE, 'build', 'qa', 'w2_04_univ_audit_30.md')
    with open(audit_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'W2-04 audit written: {len(audit_rows)} units')


if __name__ == '__main__':
    main()
