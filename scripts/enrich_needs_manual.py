#!/usr/bin/env python3
"""W2-02: needs_manual 123교 사유 코드(reasonCode) 정형화 및 홈페이지 URL 정규화.

규칙:
  - 원본 미수집 상태에서 임의로 과목을 생성하거나 dataStatus를 상향하지 않는다.
  - reasonCode ∈ {NO_ATTACHMENT, NARRATIVE_ONLY, LOW_SCAN_QUALITY, PARTIAL_TABLE, OTHER}
  - homepage URL에 스킴(http://) 누락 시 보정하여 학교 알리미/홈페이지 직결을 지원한다.
"""
import argparse
import glob
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')

VALID_CODES = {'NO_ATTACHMENT', 'NARRATIVE_ONLY', 'LOW_SCAN_QUALITY', 'PARTIAL_TABLE', 'OTHER'}

CODE_SUMMARIES = {
    'NO_ATTACHMENT': '공시 첨부파일 미제공·손상 또는 편제표 아님 (학교 홈페이지에서 직접 확인 필요)',
    'LOW_SCAN_QUALITY': '스캔 이미지 PDF/HWP 또는 텍스트 층 부재로 자동 판독 불가',
    'PARTIAL_TABLE': '편제표 일부만 인식되어 5개 이상 과목 확정 불가 (수동 확인 필요)',
    'NARRATIVE_ONLY': '문서 내 정형화된 과목 편제 표(행/열) 미검출 또는 서술형 문서',
    'OTHER': '기타 사유로 자동 추출 보류 (학교 공식 홈페이지 확인 필요)',
}


def classify_reason(reason_text):
    r = (reason_text or '').strip()
    if not r:
        return 'NO_ATTACHMENT'
    if any(kw in r for kw in ('첨부파일을 내려받지 못했', 'BadZipFile', 'IndexError', '손상·오류',
                               '첨부파일 자체가 없', '편제표 원문이 없')):
        return 'NO_ATTACHMENT'
    if any(kw in r for kw in ('스캔 이미지', '텍스트를 얻지 못함', 'OCR로')):
        return 'LOW_SCAN_QUALITY'
    if any(kw in r for kw in ('편제 행을 찾지 못함', '입학생 연도 구분 표제 미확인', '학년·학기 귀속 미확인')):
        return 'NARRATIVE_ONLY'
    if any(kw in r for kw in ('5개 이상 확인하지 못함', '일부만 인식', '표 구조를 일부만')):
        return 'PARTIAL_TABLE'
    return 'OTHER'


def normalize_url(url):
    u = (url or '').strip()
    if not u:
        return ''
    if not (u.startswith('http://') or u.startswith('https://')):
        return 'http://' + u.lstrip('/')
    return u


def run(verify_only=False):
    files = sorted(glob.glob(os.path.join(DATA, 'schools', '*.json')))
    manual_count = 0
    codes = Counter()
    bad_urls = []
    missing_code = 0

    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        changed = False
        for sc in doc.get('schools', []):
            hp = normalize_url(sc.get('homepage', ''))
            if hp != sc.get('homepage', '') and not verify_only:
                sc['homepage'] = hp
                changed = True
            if sc.get('dataStatus') == 'needs_manual':
                manual_count += 1
                rc = sc.get('reasonCode')
                if verify_only:
                    if rc not in VALID_CODES:
                        missing_code += 1
                    codes[rc] += 1
                    if hp and not (hp.startswith('http://') or hp.startswith('https://')):
                        bad_urls.append((sc['name'], hp))
                else:
                    rc = classify_reason(sc.get('reason', ''))
                    sc['reasonCode'] = rc
                    sc['reasonSummary'] = CODE_SUMMARIES[rc]
                    codes[rc] += 1
                    changed = True
        if changed and not verify_only:
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, path)

    if verify_only:
        assert manual_count <= 123, f'needs_manual grew unexpectedly: {manual_count}'
        assert missing_code == 0, f'missing reasonCode: {missing_code}'
        assert not bad_urls, f'bad urls: {bad_urls}'
        print(f'OK — W2-02 verified: {manual_count} needs_manual schools, codes={dict(codes)}')
    else:
        print(f'W2-02 complete: {manual_count} needs_manual classified -> {dict(codes)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    run(verify_only=args.verify)
