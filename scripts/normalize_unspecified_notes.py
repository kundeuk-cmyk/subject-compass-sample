#!/usr/bin/env python3
"""대학 `unspecified`(권장과목 미지정) note 문구 정규화.

배경: 2026-12-02·12-06에 확인한 64교와 2026-12-14에 원문 대조한 74교의 문구가 서로 달랐다
      ("입학전형" vs "대학입학전형", 괄호 문구, 마지막 고지 문장 유무).
규칙:
  · 확인 근거(원문 종류·파일명·확인일)는 지우지 않는다.
  · 본문 3문장 골격과 마지막 고지 문장("이수 제한이 없다는 뜻이 아님")을 모든 레코드에 같게 둔다.
  · 자료집 표기·특수 사례(무학과 선발 등)처럼 별도 사실이 있는 문구는 그대로 둔다.
결과: data/universities.json note 갱신
"""
import json
import os
import re

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PATH = os.path.join(BASE, 'data', 'universities.json')

PREFIX_STD = '2028학년도 대학입학전형 시행계획 원문(전문)에 모집단위별 권장과목(전공연계과목 포함) 지정 항목이 없습니다.'
PREFIX_OLD = '2028학년도 입학전형 시행계획 원문(전문)에 모집단위별 권장과목 항목이 없습니다.'
PREFIX_NEW = '2028학년도 대학입학전형 시행계획 원문(전문)에 모집단위별 권장과목·전공연계과목 지정 항목이 없습니다.'
PREFIX_FILE = '2028학년도 입학전형 시행계획 원문 확인'
TAIL = ('이 대학은 2028학년도 모집단위별 권장(권장 이수) 과목을 지정·공개하지 않았습니다. '
        '이는 "이수 제한이 없다"는 뜻이 아니며, 대학이 공개한 자료가 없다는 뜻입니다.')


def build(date, head=PREFIX_STD):
    return (f'{head} 대학이 별도 권장과목 안내를 공개하면 미지정이 아니게 되므로 갱신이 필요합니다. '
            f'({date} 원문 대조 확인) {TAIL}')


def main():
    doc = json.load(open(PATH, encoding='utf-8'))
    stats = {'std': 0, 'old': 0, 'file': 0, 'kept': 0}
    for u in doc.get('universities', []):
        if u.get('specStatus') != 'unspecified':
            continue
        note = (u.get('note') or '').strip()
        m = re.search(r'\((20\d\d-\d\d-\d\d)[^)]*\)', note)
        date = m.group(1) if m else None
        if note.startswith(PREFIX_STD) or note.startswith(PREFIX_OLD) or note.startswith(PREFIX_NEW):
            if not date:
                continue
            u['note'] = build(date)
            stats['std' if (note.startswith(PREFIX_STD) or note.startswith(PREFIX_NEW)) else 'old'] += 1
        elif note.startswith(PREFIX_FILE):
            # 원문 파일명을 남긴 문구: 사실 문장은 유지하고 고지 문장만 맞춘다
            head = note.split(' 이 대학은 ')[0].rstrip()
            head = head.replace('(2026-12-06 공식 원문 대조 확인; 향후 모집요강 발표 시 갱신 가능)',
                                '(2026-12-06 원문 대조 확인; 향후 모집요강 발표 시 갱신 가능)')
            u['note'] = head + ' ' + TAIL
            stats['file'] += 1
        else:
            stats['kept'] += 1
    with open(PATH + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(PATH + '.tmp', PATH)
    print('normalized', stats)


if __name__ == '__main__':
    main()
